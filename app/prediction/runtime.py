"""Next-day fatigue model, as the app runs it. Pure Python (no numpy): the network is tiny
(5 inputs -> 16 -> 2, ensemble of 5), so a prediction takes well under a millisecond and the app
needs no extra dependency (smaller package, faster start on low-end phones).

    model = DailyModel.load()                                   # daily_model.json next to this file
    days = Database.get_rows('daily_log')                       # oldest first, today last
    pred = with_features(model, days, weather_today, weather_tomorrow)   # rows of daily_weather
    reasons = model.explain_features(pred['features'])
    adapter = PersonalAdapter.new(model)                        # + the patient's own sensitivities
    adapter.observe_phi(phi, population_expected, population_sd, reported_fatigue)
    pred = adapter.adjust(pred, model.events)
    alerts(pred, model.spec['alerts'], daily_log=today_row, weather_today=..., weather_tomorrow=...)

The training code (ml/daily/) builds its rows with build_features() from this file, so the app
computes exactly what the network was trained on. Trained and exported by `python -m ml.daily.train`.
"""
import datetime
import json
import math
import operator
import os

MODEL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'daily_model.json')
LOGISTIC_K = math.sqrt(3) / math.pi          # logistic spread = standard deviation * sqrt(3) / pi

ACT = {
    'tanh': math.tanh,
    'relu': lambda v: v if v > 0 else 0.0,
    'gelu': lambda v: 0.5 * v * (1 + math.erf(v / math.sqrt(2))),
}


def _sigmoid(x):
    if x >= 0:
        return 1 / (1 + math.exp(-x))
    e = math.exp(x)
    return e / (1 + e)


def _logit(p):
    return math.log(p / (1 - p))


def _clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def _num(v):
    """float, or None for missing values (None, NaN, text)."""
    if v is None or isinstance(v, (str, bytes)):
        return None
    v = float(v)
    return None if math.isnan(v) else v


def _date(d):
    return d if isinstance(d, datetime.date) else datetime.date.fromisoformat(str(d)[:10])


# ------------------------------------------------------------------ features (shared with training)

def personal_history(values, prior, sd_prior_days):
    """Usual level and day-to-day spread of one person from their own reports.

    Bayesian running mean: with few days it stays close to the population mean, with many it follows
    the person. k = sigma^2 / tau^2 says how many days the population prior is worth.
      base = (n * mean + k * mu0) / (n + k)
    The personal sd is pooled with the population within-person sd (worth `sd_prior_days` days)."""
    x = [v for v in values if v is not None]
    mu0, tau, sigma = prior['mu0'], prior['tau'], prior['sigma']
    n = len(x)
    if n == 0:
        return {'n': 0, 'base': mu0, 'sd': math.hypot(tau, sigma)}
    k = sigma ** 2 / tau ** 2
    mean = sum(x) / n
    base = (sum(x) + k * mu0) / (n + k)
    ss = sum((v - mean) ** 2 for v in x)
    sd = math.sqrt((sd_prior_days * sigma ** 2 + ss) / (sd_prior_days + n - 1))
    return {'n': n, 'base': base, 'sd': sd}


# Deviations from the person's own baseline (window days, today included, nothing from the future).
# feature -> (daily row key, kind, floor): 'diff' = today - mean, 'pct' = (today - median) / median * 100,
# 'ratio' = today / median (the median resists one exceptional day); `floor` is the smallest denominator
# (a few days without the wristband must not turn 3000 steps into "30 times the usual"). The causal
# version of the engineered columns of the study's master table.
DEV_FEATURES = {
    'steps_ratio': ('steps', 'ratio', 1000.0),       # "walk overload": today's steps / usual steps
    'cadence_dev': ('walk_cadence_mean', 'diff', None),
    'sleep_rmssd_dev_pct': ('sleep_rmssd_mean', 'pct', 1.0),
    'sleep_hr_dev': ('sleep_hr_mean', 'diff', None),
    'skin_temp_p95_dev': ('skin_temp_p95', 'diff', None),
    'wake_stress_dev': ('wake_stress_mean', 'diff', None),
    'eda_dev_pct': ('eda_mean', 'pct', 1.0),
    'stress_dev': ('stress', 'diff', None),           # self-reported stress vs the person's usual stress
    'activity_dev': ('activity', 'diff', None),       # daily log activity 0..3 vs the person's usual
}


def _median(xs):
    xs = sorted(xs)
    n = len(xs)
    return (xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2) if n else None


def _dev(values, kind, floor=None):
    today = _num(values[-1])
    if today is None:
        return None
    past = [v for v in (_num(v) for v in values) if v is not None]
    if kind == 'diff':
        return today - sum(past) / len(past)
    med = max(_median(past), floor or 1e-9)
    return today / med if kind == 'ratio' else (today - med) / med * 100


def _running_dev(values):
    """Today's value minus the person's mean of that factor (today included).
    None if today is missing; 0 on the first day (no baseline yet)."""
    today = _num(values[-1])
    if today is None:
        return None
    past = [v for v in (_num(v) for v in values) if v is not None]
    return today - sum(past) / len(past)


def build_features(days, history, weather_today=None, weather_tomorrow=None):
    """Features of tomorrow's prediction from the person's daily rows up to today.

    days: daily_log rows, oldest first, today last ('date', 'fatigue' 1..10, optional 'sleep_hours',
          'steps', 'stress' 0..10, wristband values with the study's names and the profile: 'age',
          'female', 'patient', 'progressive', 'edss'). Other keys are ignored.
    history: {'prior': {mu0, tau, sigma}, 'sd_prior_days', 'scale', 'window_days', 'max_days'}
          window_days: only the last N days are used (the usual level follows the current state);
          max_days: more reported days than this count as this many (the training data had ~14).
    weather_*: daily_weather rows (t_max, humidity, pressure, daylight_hours...).
    Returns {feature: value or None}; None = missing (the model uses a typical value)."""
    today = _date(days[-1]['date'])
    window = history.get('window_days')
    if window:
        first = today - datetime.timedelta(days=window - 1)
        days = [d for d in days if _date(d['date']) >= first]
    lo, hi = history['scale']
    fatigue = [None if _num(d.get('fatigue')) is None else _clip(float(d['fatigue']), lo, hi) for d in days]
    h = personal_history(fatigue, history['prior'], history['sd_prior_days'])
    n = max(h['n'], 1)
    if history.get('max_days'):
        n = min(n, history['max_days'])
    f = {
        'base': h['base'],
        'log_n': math.log(n),
        'sd': h['sd'],
        'today_dev': None if fatigue[-1] is None else fatigue[-1] - h['base'],
        'prev_dev': 0.0,
    }
    if len(days) >= 2 and fatigue[-2] is not None and (today - _date(days[-2]['date'])).days == 1:
        f['prev_dev'] = fatigue[-2] - h['base']

    sleep = [d.get('sleep_hours') for d in days]
    steps = [None if _num(d.get('steps')) is None else float(d['steps']) / 1000 for d in days]
    f['sleep_hours'] = _num(sleep[-1])
    f['sleep_hours_dev'] = _running_dev(sleep)
    f['steps_k'] = _num(steps[-1])
    f['steps_k_dev'] = _running_dev(steps)
    f['weekend_tomorrow'] = float((today + datetime.timedelta(days=1)).weekday() >= 5)
    f['stress'] = _num(days[-1].get('stress'))
    f['has_stress'] = float(f['stress'] is not None)     # a missing stress is not "no stress"
    for name, (key, kind, floor) in DEV_FEATURES.items():
        f[name] = _dev([d.get(key) for d in days], kind, floor)

    wt, wm = weather_today or {}, weather_tomorrow or {}
    f['tom_t_max'] = _num(wm.get('t_max'))
    f['tom_humidity'] = _num(wm.get('humidity'))
    f['tom_daylight_hours'] = _num(wm.get('daylight_hours'))
    for name, key in (('t_max_change', 't_max'), ('pressure_change', 'pressure')):
        a, b = _num(wm.get(key)), _num(wt.get(key))
        f[name] = None if a is None or b is None else a - b

    for k, v in days[-1].items():      # wristband values pass through (only used if the model has them)
        if k not in f and k not in ('date', 'fatigue', 'sleep_hours', 'steps', 'stress', 'activity'):
            v = _num(v) if not isinstance(v, (str, bytes)) else None
            if v is not None:
                f[k] = v
    return f


# ------------------------------------------------------------------ population model

class DailyModel:
    """Population network: personal history (+ factors) -> tomorrow's fatigue (1..10), spread and
    the probability of each event (spec['events'])."""

    def __init__(self, spec):
        self.spec = spec
        self.version = spec.get('created', '')
        self.features = spec['features']
        self.mean = spec['scaler']['mean']
        self.std = spec['scaler']['std']
        self.clip = spec['scaler']['clip']
        self.reference = [spec['reference'][f] for f in self.features]
        self.act = ACT[spec['activation']]
        # W is stored (inputs x outputs); keep one weight row per output unit for fast dot products
        self.members = [[([list(col) for col in zip(*layer['W'])], layer['b']) for layer in m['layers']]
                        for m in spec['members']]
        self.lo, self.hi = spec['scale']
        self.history = spec['history']
        self.events = spec['events']
        self.groups = {}
        for g, cols in spec['groups'].items():
            idx = [self.features.index(c) for c in cols if c in self.features]
            if idx:
                self.groups[g] = idx

    @classmethod
    def load(cls, path=MODEL_FILE):
        with open(path, encoding='utf-8') as f:
            return cls(json.load(f))

    def features_for(self, days, weather_today=None, weather_tomorrow=None):
        return build_features(days, self.history, weather_today, weather_tomorrow)

    def vector(self, f):
        """Feature dict -> raw input list (missing -> reference) and the names that were missing."""
        x, missing = [], []
        for name, ref in zip(self.features, self.reference):
            v = _num(f.get(name))
            if v is None:
                missing.append(name)
                v = ref
            x.append(v)
        return x, missing

    def forward(self, x_raw, base):
        """Raw inputs + personal base -> (expected fatigue, logistic spread), ensemble average.
        The network corrects the personal base in logit space, so the result stays inside 1..10."""
        c = self.clip
        x = [_clip((v - m) / s, -c, c) for v, m, s in zip(x_raw, self.mean, self.std)]
        width = self.hi - self.lo
        z0 = _logit(_clip((base - self.lo) / width, 0.01, 0.99))
        act, mul = self.act, operator.mul
        mu = s = 0.0
        for layers in self.members:
            h = x
            for rows, b in layers[:-1]:
                h = [act(bj + sum(map(mul, h, row))) for row, bj in zip(rows, b)]
            rows, b = layers[-1]
            o0 = b[0] + sum(map(mul, h, rows[0]))
            o1 = b[1] + sum(map(mul, h, rows[1]))
            mu += self.lo + width * _sigmoid(z0 + o0)
            s += math.exp(o1)
        k = len(self.members)
        return mu / k, s / k

    def predict_features(self, f):
        x, missing = self.vector(f)
        mu, s = self.forward(x, f['base'])
        sd = s / LOGISTIC_K
        return {
            'expected': round(mu, 2),
            'sd': round(sd, 2),
            'usual': round(f['base'], 2),
            'p': probabilities(mu, s, f['base'], self.events),
            'missing': missing,
            'personal': None,
            # unrounded, used by the PersonalAdapter (the rounded values above are for display)
            'population_expected': mu,
            'population_sd': sd,
        }

    def predict(self, days, weather_today=None, weather_tomorrow=None):
        """Tomorrow's prediction for one person. days: daily_log rows up to today (see build_features)."""
        out = self.predict_features(self.features_for(days, weather_today, weather_tomorrow))
        out['days'] = sum(1 for d in days if _num(d.get('fatigue')) is not None)
        return out

    def explain_features(self, f, top=None):
        """How much each group of factors moves tomorrow's expected fatigue compared with a normal day
        for this person (factors at their reference); the usual level is compared with the population
        mean. ASSOCIATIONS learned from data, not causes.
        Returns [{'group': 'fatigue_today', 'points': +0.3, 'direction': 'up'}, ...] sorted by size."""
        x, _ = self.vector(f)
        mu0, _ = self.forward(x, f['base'])
        out = []
        for g, idx in self.groups.items():
            if all(_num(f.get(self.features[i])) is None for i in idx):
                continue
            v = list(x)
            for i in idx:
                v[i] = self.reference[i]
            base = self.history['prior']['mu0'] if 'base' in (self.features[i] for i in idx) else f['base']
            mu, _ = self.forward(v, base)
            points = round(mu0 - mu, 2)
            out.append({'group': g, 'points': points, 'direction': 'up' if points > 0 else 'down'})
        out.sort(key=lambda o: -abs(o['points']))
        return out[:top] if top else out

    def explain(self, days, weather_today=None, weather_tomorrow=None, top=None):
        return self.explain_features(self.features_for(days, weather_today, weather_tomorrow), top)


def probabilities(mu, s, base, events):
    """{event: P(event)} with a logistic distribution centred on mu with spread s."""
    out = {}
    for name, e in events.items():
        cut = e['cut'] if e['kind'] == 'absolute' else base + e['cut']
        out[name] = round(_sigmoid((mu - cut) / s), 3)
    return out


def with_features(model, days, weather_today=None, weather_tomorrow=None):
    """Prediction that keeps what the explanations and the PersonalAdapter need (features, phi)."""
    f = model.features_for(days, weather_today, weather_tomorrow)
    pred = model.predict_features(f)
    pred['days'] = sum(1 for d in days if _num(d.get('fatigue')) is not None)
    pred['features'] = f
    return pred


# ------------------------------------------------------------------ personal sensitivities

def _inverse(m):
    """Inverse of a small symmetric positive-definite matrix (Gauss-Jordan, lists of lists)."""
    n = len(m)
    a = [list(row) + [1.0 if i == j else 0.0 for j in range(n)] for i, row in enumerate(m)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(a[r][col]))
        a[col], a[piv] = a[piv], a[col]
        p = a[col][col]
        a[col] = [v / p for v in a[col]]
        for r in range(n):
            if r != col and a[r][col]:
                factor = a[r][col]
                a[r] = [v - factor * w for v, w in zip(a[r], a[col])]
    return [row[n:] for row in a]


class PersonalAdapter:
    """Learns how strongly THIS patient reacts to each dynamic factor (heat, sleep, activity, weekend).

    The usual level is already personal (the model uses the person's own history); what the population
    network cannot know is that one person gets tired with heat and another does not. Per factor:
        personal = population + sum(sensitivity_j * phi_j)
    Bayesian linear regression with prior 0 (= population model) and prior sd `prior_sd`: with few days
    nothing changes, with many days the sensitivities follow the patient. The state is only sums
    (to_dict / from_dict), or it can be rebuilt from the stored predictions (observe_phi).
    `decay` < 1 forgets old days (the disease changes).
    """

    def __init__(self, spec, decay=1.0, state=None):
        # spec = model.spec['personal']: {'dynamic': {name: [feature, centre, unit]}, 'prior_sd', 'scale'}
        self.spec = spec
        self.names = list(spec['dynamic'])
        self.decay = decay
        k = len(self.names)
        state = state or {'A': [[0.0] * k for _ in range(k)], 'b': [0.0] * k, 'n': 0.0}
        self.A = [list(row) for row in state['A']]
        self.b = list(state['b'])
        self.n = state['n']

    @classmethod
    def new(cls, model, decay=1.0):
        return cls(model.spec['personal'], decay)

    def phi(self, features):
        """Dynamic factors of a prediction, in units (0 = normal day; missing -> 0), in `names` order."""
        out = []
        for name in self.names:
            feat, centre, unit = self.spec['dynamic'][name]
            v = _num(features.get(feat))
            out.append(0.0 if v is None else (v - centre) / unit)
        return out

    def phi_dict(self, features):
        return dict(zip(self.names, self.phi(features)))

    def observe_phi(self, phi, population_expected, population_sd, observed):
        """Add one day: the factors and the population prediction made for that day, and what the
        patient reported. phi: list in `names` order or {name: value} (missing names -> 0)."""
        if _num(observed) is None:
            return
        if isinstance(phi, dict):
            phi = [float(phi.get(n, 0.0)) for n in self.names]
        w = 1 / population_sd ** 2
        r = observed - population_expected
        d = self.decay
        k = len(self.names)
        for i in range(k):
            self.b[i] = d * self.b[i] + w * phi[i] * r
            for j in range(k):
                self.A[i][j] = d * self.A[i][j] + w * phi[i] * phi[j]
        self.n = d * self.n + 1

    def observe(self, prediction, observed):
        """prediction: what the model said yesterday for today (with 'features')."""
        self.observe_phi(self.phi(prediction['features']), prediction['population_expected'],
                         prediction['population_sd'], observed)

    def posterior(self):
        k = len(self.names)
        prec = 1 / self.spec['prior_sd'] ** 2
        cov = _inverse([[self.A[i][j] + (prec if i == j else 0.0) for j in range(k)] for i in range(k)])
        mean = [sum(cov[i][j] * self.b[j] for j in range(k)) for i in range(k)]
        return mean, cov

    def adjust(self, prediction, events):
        """Prediction + personal sensitivities. Without observations it equals the population one."""
        mean, cov = self.posterior()
        phi = self.phi(prediction['features'])
        k = len(phi)
        lo, hi = self.spec['scale']
        mu = _clip(prediction['population_expected'] + sum(p * m for p, m in zip(phi, mean)), lo, hi)
        # The population spread is measured on unseen people, so it already contains how much people's
        # sensitivities differ (the prior). Only what the patient's data removed from that is subtracted.
        quad = sum(phi[i] * cov[i][j] * phi[j] for i in range(k) for j in range(k))
        prior_var = self.spec['prior_sd'] ** 2 * sum(p * p for p in phi)
        pop_var = prediction['population_sd'] ** 2
        sd = math.sqrt(max(pop_var + quad - prior_var, 0.25 * pop_var))
        out = dict(prediction, expected=round(mu, 2), sd=round(sd, 2))
        out['p'] = probabilities(mu, sd * LOGISTIC_K, prediction['features']['base'], events)
        out['phi'] = dict(zip(self.names, phi))
        out['personal'] = {
            'sensitivities': {n: round(m, 2) for n, m in zip(self.names, mean)},     # points per unit
            'sensitivity_sd': {n: round(math.sqrt(cov[i][i]), 2) for i, n in enumerate(self.names)},
            'effects': {n: round(p * m, 2) for n, p, m in zip(self.names, phi, mean)},  # points added
            'observations': round(self.n, 1),
        }
        return out

    def to_dict(self):
        return {'spec': self.spec, 'decay': self.decay, 'state': {'A': self.A, 'b': self.b, 'n': self.n}}

    @classmethod
    def from_dict(cls, d):
        return cls(d['spec'], d['decay'], d['state'])


# ------------------------------------------------------------------ alerts

def alerts(prediction, rules, daily_log=None, weather_today=None, weather_tomorrow=None):
    """Warnings with the rule that produced each one: {'code', 'level', 'params'} (codes are keys
    for translations.py). RULES from the clinical context, thresholds to validate with the clinical
    team (config.ALERTS of ml/daily). Never a diagnosis: a possible relapse only refers to the clinic."""
    out = []
    if daily_log and daily_log.get('symptoms_over_24h'):
        out.append({'code': 'possible_relapse', 'level': 'refer', 'params': {}})
    p = prediction['p']
    if p['high'] >= rules['high_probability']:
        out.append({'code': 'fatigue_high_risk', 'level': 'high', 'params': {'p': p['high']}})
    if p['worse'] >= rules['worse_probability']:
        out.append({'code': 'fatigue_worse_than_usual', 'level': 'medium', 'params': {'p': p['worse']}})
    t_tom = _num((weather_tomorrow or {}).get('t_max'))
    if t_tom is not None:
        t_today = _num((weather_today or {}).get('t_max'))
        rise = None if t_today is None else t_tom - t_today
        if (rise is not None and rise >= rules['heat_rise_c']) or t_tom >= rules['heat_max_c']:
            out.append({'code': 'heat_warning', 'level': 'medium',
                        'params': {'t_max': t_tom, 'rise': None if rise is None else round(rise, 1)}})
    if prediction.get('days', 0) < rules['min_days']:
        out.append({'code': 'prediction_generic', 'level': 'info',
                    'params': {'days': prediction.get('days', 0), 'min_days': rules['min_days']}})
    return out
