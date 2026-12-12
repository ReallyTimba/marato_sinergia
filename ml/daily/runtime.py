"""What the app runs for the next-day fatigue model: numpy only (no PyTorch on Android/iOS).

    model = DailyModel.load('ml/artifacts/daily_model.json')
    days = [{'date': '2026-06-01', 'fatigue': 4, 'sleep_hours': 7.5, 'steps': 5200}, ...]  # daily_log, oldest first
    pred = model.predict(days, weather_today={...}, weather_tomorrow={...})   # rows of the daily_weather table
    model.explain(days, weather_today, weather_tomorrow)     # which factors move tomorrow's prediction
    adapter = PersonalAdapter.new(model)                    # one per patient, stored as JSON in the app DB
    adapter.observe(pred_made_yesterday, fatigue_reported_today)
    adapter.adjust(pred)                                     # + the patient's own sensitivities (heat, sleep...)
    alerts(pred, model.spec['alerts'], daily_log=..., weather_today=..., weather_tomorrow=...)

The same functions build the training features (ml/daily/data.py calls build_features), so the app
computes exactly what the network was trained on.
"""
import datetime
import json
import math

import numpy as np

LOGISTIC_K = math.sqrt(3) / math.pi          # logistic spread = standard deviation * sqrt(3) / pi

_erf = np.vectorize(math.erf)
ACT = {
    'relu': lambda x: np.maximum(x, 0),
    'tanh': np.tanh,
    'gelu': lambda x: 0.5 * x * (1 + _erf(x / math.sqrt(2))),
}


def _sigmoid(x):
    return 1 / (1 + np.exp(-x))


def _logit(p):
    return np.log(p / (1 - p))


def _num(v):
    """float or None (also for NaN), so missing values are handled the same everywhere."""
    if v is None:
        return None
    v = float(v)
    return None if math.isnan(v) else v


# ------------------------------------------------------------------ features (shared with training)

def personal_history(values, prior, sd_prior_days):
    """Usual level and day-to-day spread of one person from their own reports (oldest first, today last).

    Bayesian running mean: with few days it stays close to the population mean, with many it follows
    the person. k = sigma^2 / tau^2 says how many days are worth as much as the population prior.
      base = (n * mean + k * mu0) / (n + k)
    The personal sd is pooled with the population within-person sd (worth `sd_prior_days` days)."""
    x = np.array([v for v in values if v is not None], dtype=float)
    mu0, tau, sigma = prior['mu0'], prior['tau'], prior['sigma']
    n = len(x)
    if n == 0:
        return {'n': 0, 'base': mu0, 'sd': math.hypot(tau, sigma)}
    k = sigma ** 2 / tau ** 2
    base = (x.sum() + k * mu0) / (n + k)
    ss = ((x - x.mean()) ** 2).sum()
    sd = math.sqrt((sd_prior_days * sigma ** 2 + ss) / (sd_prior_days + n - 1))
    return {'n': n, 'base': float(base), 'sd': sd}


def _running_dev(values):
    """Today's value minus the person's mean of that factor over all their days (today included).
    None if today is missing; 0 on the first day (no baseline yet)."""
    today = _num(values[-1])
    if today is None:
        return None
    past = [v for v in (_num(v) for v in values) if v is not None]
    return today - float(np.mean(past))


def _weekend_tomorrow(date):
    d = datetime.date.fromisoformat(str(date)[:10]) + datetime.timedelta(days=1)
    return float(d.weekday() >= 5)


def build_features(days, prior, sd_prior_days, weather_today=None, weather_tomorrow=None):
    """days: the person's daily rows up to today (oldest first, today last), each a dict with
    'date', 'fatigue' (1..10) and optional 'sleep_hours', 'steps' and wristband values (same names
    as the study tables). weather_*: rows like the app's daily_weather table (t_max, humidity, pressure...).
    Returns {feature: value or None}; None = missing (the model uses a typical value)."""
    today = days[-1]
    fatigue = [_num(d.get('fatigue')) for d in days]
    h = personal_history(fatigue, prior, sd_prior_days)
    f = {
        'base': h['base'],
        'log_n': math.log(max(h['n'], 1)),
        'sd': h['sd'],
        'today_dev': None if fatigue[-1] is None else fatigue[-1] - h['base'],
        'prev_dev': 0.0,
    }
    if len(days) >= 2 and fatigue[-2] is not None:
        gap = (datetime.date.fromisoformat(str(today['date'])[:10])
               - datetime.date.fromisoformat(str(days[-2]['date'])[:10])).days
        if gap == 1:
            f['prev_dev'] = fatigue[-2] - h['base']

    sleep = [d.get('sleep_hours') for d in days]
    steps = [None if _num(d.get('steps')) is None else d['steps'] / 1000 for d in days]
    f['sleep_hours'] = _num(sleep[-1])
    f['sleep_hours_dev'] = _running_dev(sleep)
    f['steps_k'] = _num(steps[-1])
    f['steps_k_dev'] = _running_dev(steps)
    f['weekend_tomorrow'] = _weekend_tomorrow(today['date'])

    wt, wm = weather_today or {}, weather_tomorrow or {}
    f['tom_t_max'] = _num(wm.get('t_max'))
    f['tom_humidity'] = _num(wm.get('humidity'))
    f['tom_daylight_hours'] = _num(wm.get('daylight_hours'))
    both = lambda k: None if _num(wm.get(k)) is None or _num(wt.get(k)) is None else wm[k] - wt[k]
    f['t_max_change'] = both('t_max')
    f['pressure_change'] = both('pressure')

    for k, v in today.items():       # wristband values pass through unchanged (only used if the model has them)
        if k not in f and k not in ('date', 'fatigue', 'sleep_hours', 'steps'):
            f[k] = _num(v) if isinstance(v, (int, float)) or v is None else v
    return f


# ------------------------------------------------------------------ population model

class DailyModel:
    """Population network: personal history + today's factors + weather -> tomorrow's fatigue (1..10),
    its spread, and the probability of each event (config.EVENTS)."""

    def __init__(self, spec):
        self.spec = spec
        self.features = spec['features']
        self.mean = np.array(spec['scaler']['mean'])
        self.std = np.array(spec['scaler']['std'])
        self.clip = spec['scaler']['clip']
        self.reference = np.array([spec['reference'][f] for f in self.features])
        self.act = ACT[spec['activation']]
        self.members = [[(np.array(l['W']), np.array(l['b'])) for l in m['layers']] for m in spec['members']]
        self.lo, self.hi = spec['scale']
        self.prior = spec['prior']
        self.events = spec['events']
        self.groups = {g: [f for f in cols if f in self.features] for g, cols in spec['groups'].items()}
        self.groups = {g: c for g, c in self.groups.items() if c}

    @classmethod
    def load(cls, path):
        with open(path, encoding='utf-8') as f:
            return cls(json.load(f))

    def features_for(self, days, weather_today=None, weather_tomorrow=None):
        return build_features(days, self.prior, self.spec['sd_prior_days'], weather_today, weather_tomorrow)

    def _matrix(self, rows):
        X = np.tile(self.reference, (len(rows), 1))
        missing = np.ones_like(X, dtype=bool)
        for i, row in enumerate(rows):
            for j, f in enumerate(self.features):
                v = _num(row.get(f))
                if v is not None:
                    X[i, j], missing[i, j] = v, False
        return X, missing

    def forward(self, X_raw, base):
        """Raw matrix + personal base (n,) -> expected fatigue (n,) and logistic spread (n,).
        The network gives a correction in logit space on top of the personal base, so the result
        always stays inside 1..10 (sigmoid output), and a correction of the spread."""
        X = np.clip((X_raw - self.mean) / self.std, -self.clip, self.clip)
        width = self.hi - self.lo
        p0 = np.clip((base - self.lo) / width, 0.01, 0.99)
        mus, ss = [], []
        for layers in self.members:
            h = X
            for W, b in layers[:-1]:
                h = self.act(h @ W + b)
            W, b = layers[-1]
            out = h @ W + b
            mus.append(self.lo + width * _sigmoid(_logit(p0) + out[:, 0]))
            ss.append(np.exp(out[:, 1]))
        return np.mean(mus, axis=0), np.mean(ss, axis=0)

    def predict_features(self, f):
        X, missing = self._matrix([f])
        mu, s = self.forward(X, np.array([f['base']]))
        return self._result(float(mu[0]), float(s[0]), f['base'],
                            [k for k, m in zip(self.features, missing[0]) if m])

    def _result(self, mu, s, base, missing):
        return {
            'expected': round(mu, 2),
            'sd': round(s / LOGISTIC_K, 2),
            'usual': round(base, 2),
            'p': probabilities(mu, s, base, self.events),
            'missing': missing,
            'personal': None,
            # unrounded, used by the PersonalAdapter (the rounded values above are for display)
            'population_expected': mu,
            'population_sd': s / LOGISTIC_K,
        }

    def predict(self, days, weather_today=None, weather_tomorrow=None):
        """Tomorrow's prediction for one person. days: daily log rows up to today (see build_features)."""
        out = self.predict_features(self.features_for(days, weather_today, weather_tomorrow))
        out['days'] = sum(1 for d in days if _num(d.get('fatigue')) is not None)
        return out

    def explain(self, days, weather_today=None, weather_tomorrow=None, top=None):
        """How much each group of factors moves tomorrow's expected fatigue, compared with a normal day
        for this person (factors at their reference: 0 deviation, typical weather...). The usual level is
        compared with the population mean. ASSOCIATIONS learned from data, not causes.
        Returns e.g. [{'group': 'heat', 'points': +0.4, 'direction': 'up'}, ...] sorted by size."""
        f = self.features_for(days, weather_today, weather_tomorrow)
        X, _ = self._matrix([f])
        variants, names, bases = [X[0]], [], [f['base']]
        for g, cols in self.groups.items():
            if all(_num(f.get(c)) is None for c in cols):
                continue
            v = X[0].copy()
            idx = [self.features.index(c) for c in cols]
            v[idx] = self.reference[idx]
            variants.append(v)
            names.append(g)
            bases.append(self.prior['mu0'] if 'base' in cols else f['base'])
        mu, _ = self.forward(np.array(variants), np.array(bases))
        out = [{'group': g, 'points': round(float(mu[0] - mu[i + 1]), 2)} for i, g in enumerate(names)]
        for o in out:
            o['direction'] = 'up' if o['points'] > 0 else 'down'
        out.sort(key=lambda o: -abs(o['points']))
        return out[:top] if top else out


def probabilities(mu, s, base, events):
    """{event: P(event)} with a logistic distribution centred on mu with spread s."""
    out = {}
    for name, e in events.items():
        cut = e['cut'] if e['kind'] == 'absolute' else base + e['cut']
        out[name] = round(float(_sigmoid((mu - cut) / s)), 3)
    return out


# ------------------------------------------------------------------ personal sensitivities

class PersonalAdapter:
    """Learns how strongly THIS patient reacts to each dynamic factor (heat, sleep, activity, weekend).

    The usual level is already personal (DailyModel uses the person's own history); what the population
    network cannot know is that one person gets tired with heat and another does not. Per factor:
        personal = population + sum(sensitivity_j * phi_j)
    Bayesian linear regression with prior 0 (= population model) and prior sd `prior_sd`: with few days
    nothing changes, with many days the sensitivities follow the patient. Only sums are stored, so the
    state is a small JSON for the app's DB. `decay` < 1 forgets old days (the disease changes).
    """

    def __init__(self, spec, decay=1.0, state=None):
        # spec = model.spec['personal']: {'dynamic': {name: [feature, centre, unit]}, 'prior_sd', 'scale'}
        self.spec = spec
        self.names = list(spec['dynamic'])
        self.decay = decay
        k = len(self.names)
        state = state or {'A': np.zeros((k, k)).tolist(), 'b': [0.0] * k, 'n': 0.0}
        self.A = np.array(state['A'])
        self.b = np.array(state['b'])
        self.n = state['n']

    @classmethod
    def new(cls, model, decay=1.0):
        return cls(model.spec['personal'], decay)

    def phi(self, features):
        """Dynamic factors of a prediction, in units (0 = normal day; missing -> 0)."""
        out = []
        for name in self.names:
            feat, centre, unit = self.spec['dynamic'][name]
            v = _num(features.get(feat))
            out.append(0.0 if v is None else (v - centre) / unit)
        return np.array(out)

    def observe(self, prediction, observed):
        """prediction: what the model said yesterday for today (must contain 'features' and 'sd');
        observed: today's reported fatigue (daily mean)."""
        if _num(observed) is None:
            return
        phi = self.phi(prediction['features'])
        w = 1 / prediction['population_sd'] ** 2
        self.A = self.decay * self.A + w * np.outer(phi, phi)
        self.b = self.decay * self.b + w * phi * (observed - prediction['population_expected'])
        self.n = self.decay * self.n + 1

    def posterior(self):
        k = len(self.names)
        prec = self.A + np.eye(k) / self.spec['prior_sd'] ** 2
        cov = np.linalg.inv(prec)
        return cov @ self.b, cov

    def adjust(self, prediction, events):
        """Prediction + personal sensitivities. Without observations it equals the population one."""
        mean, cov = self.posterior()
        phi = self.phi(prediction['features'])
        lo, hi = self.spec['scale']
        mu = float(np.clip(prediction['population_expected'] + phi @ mean, lo, hi))
        # The population spread is measured on unseen people, so it already contains how much people's
        # sensitivities differ (the prior). Only what the patient's data removed from that is subtracted.
        prior_var = self.spec['prior_sd'] ** 2 * (phi @ phi)
        sd = math.sqrt(max(prediction['population_sd'] ** 2 + phi @ cov @ phi - prior_var,
                           0.25 * prediction['population_sd'] ** 2))
        out = dict(prediction, expected=round(mu, 2), sd=round(sd, 2))
        out['p'] = probabilities(mu, sd * LOGISTIC_K, prediction['usual'], events)
        out['personal'] = {
            'sensitivities': dict(zip(self.names, np.round(mean, 2).tolist())),   # points per unit
            'sensitivity_sd': dict(zip(self.names, np.round(np.sqrt(np.diag(cov)), 2).tolist())),
            'effects': dict(zip(self.names, np.round(phi * mean, 2).tolist())),   # points added tomorrow
            'observations': round(self.n, 1),
        }
        return out

    def to_dict(self):
        return {'spec': self.spec, 'decay': self.decay,
                'state': {'A': self.A.tolist(), 'b': self.b.tolist(), 'n': self.n}}

    @classmethod
    def from_dict(cls, d):
        return cls(d['spec'], d['decay'], d['state'])


def with_features(model, days, weather_today=None, weather_tomorrow=None):
    """Prediction that keeps what the PersonalAdapter needs later (features and population values)."""
    f = model.features_for(days, weather_today, weather_tomorrow)
    pred = model.predict_features(f)
    pred['days'] = sum(1 for d in days if _num(d.get('fatigue')) is not None)
    pred['features'] = f
    return pred


# ------------------------------------------------------------------ alerts

def alerts(prediction, rules, daily_log=None, weather_today=None, weather_tomorrow=None):
    """Warnings with the rule that produced each one (codes are keys for translations.py).
    RULES from the clinical context, thresholds to validate with the clinical team. Never a diagnosis."""
    out = []
    if daily_log and daily_log.get('symptoms_over_24h'):
        out.append({'code': 'possible_relapse', 'level': 'refer', 'because': ['symptoms_over_24h']})
    p = prediction['p']
    if p['high'] >= rules['high_probability']:
        out.append({'code': 'fatigue_high_risk', 'level': 'high', 'because': [f"p_high={p['high']:.2f}"]})
    if p['worse'] >= rules['worse_probability']:
        out.append({'code': 'fatigue_worse_than_usual', 'level': 'medium', 'because': [f"p_worse={p['worse']:.2f}"]})
    if weather_today and weather_tomorrow and _num(weather_tomorrow.get('t_max')) is not None:
        reasons = []
        if _num(weather_today.get('t_max')) is not None:
            rise = weather_tomorrow['t_max'] - weather_today['t_max']
            if rise >= rules['heat_rise_c']:
                reasons.append(f't_max_rise={rise:+.1f}C')
        if weather_tomorrow['t_max'] >= rules['heat_max_c']:
            reasons.append(f"t_max={weather_tomorrow['t_max']:.1f}C")
        if reasons:
            out.append({'code': 'heat_warning', 'level': 'medium', 'because': reasons})
    if prediction.get('days', 0) < rules['min_days']:
        out.append({'code': 'prediction_generic', 'level': 'info', 'because': [f"days={prediction.get('days', 0)}"]})
    return out
