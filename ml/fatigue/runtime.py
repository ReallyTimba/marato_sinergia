"""What the app will run: numpy only (PyTorch does not exist for Flet on Android/iOS; numpy does).

    model = FatigueModel.load('ml/artifacts/fatigue_model.json')
    pred = model.predict({'edat': 41, 'dona': 1, 'edss_visita': 3.5, ...})   # missing values -> typical patient
    model.explain({'edat': 41, ...})                 # which factors push the risk up or down
    adapter = PersonalAdapter.new(model)             # one per patient, stored in the app's DB as JSON
    adapter.observe(pred, {'total': 61, 'cognitive': 30, 'motor': 31})
    adapter.adjust(pred)                             # prediction corrected with the patient's own data
    alerts(pred, model.spec['alerts'], daily_log={...}, weather_today={...}, weather_tomorrow={...})

Everything a patient sees comes with its reasons: explain() for the profile, the personal offset
from the adapter, and the rule that fired for each alert. No hidden scores.
"""
import json
import math

import numpy as np

SCALES = ('cognitive', 'motor', 'total')
LOGISTIC_K = math.sqrt(3) / math.pi          # logistic spread = standard deviation * sqrt(3) / pi

_erf = np.vectorize(math.erf)
ACT = {
    'relu': lambda x: np.maximum(x, 0),
    'tanh': np.tanh,
    'gelu': lambda x: 0.5 * x * (1 + _erf(x / math.sqrt(2))),   # same as torch.nn.GELU()
}


def _sigmoid(x):
    return 1 / (1 + np.exp(-x))


def month_features(month):
    """Month (1-12) -> the cyclic season features of the dataset: {'mes_sin', 'mes_cos'}."""
    angle = 2 * math.pi * month / 12
    return {'mes_sin': math.sin(angle), 'mes_cos': math.cos(angle)}


class FatigueModel:
    """Population model: patient profile -> expected FSMC scores and probability of each fatigue level."""

    def __init__(self, spec):
        self.spec = spec
        sc = spec['scaler']
        self.features = sc['features']
        self.mean = np.array(sc['mean'])
        self.std = np.array(sc['std'])
        self.reference = np.array([spec['reference'][f] for f in self.features])   # typical patient (raw values)
        self.defaults = {f: v for f, v in spec.get('defaults', {}).items() if f in self.features}
        self.act = ACT[spec['activation']]
        self.members = [[(np.array(l['W']), np.array(l['b'])) for l in m['layers']] for m in spec['members']]
        lo, hi = np.array(spec['sub_ranges'], dtype=float).T
        self.lo, self.width = lo, hi - lo
        self.sd = np.array(spec['sd'])               # cross-validated uncertainty of each scale (points)
        self.cutoffs = spec['cutoffs']
        self.groups = {g: [f for f in cols if f in self.features] for g, cols in spec['groups'].items()}
        self.groups = {g: cols for g, cols in self.groups.items() if cols}

    @classmethod
    def load(cls, path):
        with open(path, encoding='utf-8') as f:
            return cls(json.load(f))

    # ------------------------------------------------------------- core

    def _matrix(self, rows):
        """List of dicts (raw values) -> raw matrix + mask of the values that were missing."""
        X = np.tile(self.reference, (len(rows), 1))
        missing = np.ones_like(X, dtype=bool)
        for i, row in enumerate(rows):
            for j, f in enumerate(self.features):
                v = row.get(f, self.defaults.get(f))
                if v is not None and not (isinstance(v, float) and math.isnan(v)):
                    X[i, j], missing[i, j] = float(v), False
        return X, missing

    def _expected(self, X_raw):
        """Raw matrix -> expected scores (n, 3): cognitive, motor, total. Average of the ensemble."""
        X = (X_raw - self.mean) / self.std
        outs = []
        for layers in self.members:
            h = X
            for W, b in layers[:-1]:
                h = self.act(h @ W + b)
            W, b = layers[-1]
            outs.append(self.lo + self.width * _sigmoid(h @ W + b))
        sub = np.mean(outs, axis=0)
        return np.column_stack([sub, sub.sum(axis=1)])

    def probabilities(self, expected, sd):
        """{scale: {level: P(score >= cut)}} for one prediction."""
        return {
            scale: {lvl: float(_sigmoid((expected[j] - (cut - 0.5)) / (sd[j] * LOGISTIC_K)))
                    for lvl, cut in self.cutoffs[scale].items()}
            for j, scale in enumerate(SCALES)
        }

    def predict(self, row):
        """One person (dict of raw values) -> prediction dict. Missing values are replaced by the
        typical patient; 'missing' lists them, so the app can say the prediction is less personal."""
        X, missing = self._matrix([row])
        expected = self._expected(X)[0]
        return {
            'expected': dict(zip(SCALES, expected.round(1).tolist())),
            'sd': dict(zip(SCALES, self.sd.round(1).tolist())),
            'p': self.probabilities(expected, self.sd),
            'missing': [f for f, m in zip(self.features, missing[0]) if m],
            'personal': None,
        }

    # ------------------------------------------------------------- explanations

    def explain(self, row, scale='total', level='moderate', top=None):
        """How much each group of factors moves the prediction compared with a typical patient.
        These are ASSOCIATIONS learned from data, not causes: the app must say 'is associated with'.

        For every group: put the typical-patient values in its place and see how the prediction changes.
        Returns a list sorted by importance, e.g.
          {'group': 'disability_edss', 'points': +7.5, 'p': +0.21, 'direction': 'up'}
        = 'your EDSS adds 7.5 points of expected fatigue and +21 % probability of moderate fatigue'.
        `group` is a key for translations.py; the contributions don't add up exactly (the net is not linear)."""
        X, _ = self._matrix([row])
        variants = [X[0]]
        names = []
        for g, cols in self.groups.items():
            idx = [self.features.index(c) for c in cols]
            if not any(row.get(c) is not None for c in cols):
                continue          # nothing entered by the user for this group: nothing to explain
            v = X[0].copy()
            v[idx] = self.reference[idx]
            variants.append(v)
            names.append(g)
        exp = self._expected(np.array(variants))
        j = SCALES.index(scale)
        cut = self.cutoffs[scale][level] - 0.5
        p = _sigmoid((exp[:, j] - cut) / (self.sd[j] * LOGISTIC_K))
        out = [
            {'group': g, 'points': round(float(exp[0, j] - exp[i + 1, j]), 1), 'p': round(float(p[0] - p[i + 1]), 3)}
            for i, g in enumerate(names)
        ]
        for o in out:
            o['direction'] = 'up' if o['points'] > 0 else 'down'
        out.sort(key=lambda o: -abs(o['points']))
        return out[:top] if top else out


class PersonalAdapter:
    """Learns how one patient differs from the population model, with their own data.

    Per scale, a Bayesian linear correction:  personal = population + offset + sensitivities . dynamic
      - offset: 'your fatigue is usually N points above/below what the model expects for your profile';
      - sensitivities: how much YOUR fatigue moves with each dynamic factor (heat, sleep... when we have
        daily data). People react differently to the same factor, so these are personal, not global.
    The prior keeps everything at 0 (= population model) and the patient's data moves it gradually:
    after 1 observation the offset moves part of the way, after many it follows the patient.
    Only sums are stored (no raw history): a small JSON for the app's database (to_dict / from_dict).
    `decay` < 1 makes old observations count less (the disease changes over time).
    """

    def __init__(self, spec, decay=1.0, state=None):
        # spec = model.spec['personal']: prior {scale: {'tau', 'sigma'}}, dynamic_features, dynamic_prior_sd,
        # cutoffs, ranges. Written by train.py.
        self.spec = spec
        self.dynamic = list(spec['dynamic_features'])
        self.decay = decay
        k = 1 + len(self.dynamic)
        state = state or {s: {'A': np.zeros((k, k)).tolist(), 'b': [0.0] * k, 'n': 0.0} for s in SCALES}
        self.A = {s: np.array(state[s]['A']) for s in SCALES}    # sum of phi phi^T
        self.b = {s: np.array(state[s]['b']) for s in SCALES}    # sum of phi * residual
        self.n = {s: state[s]['n'] for s in SCALES}

    @classmethod
    def new(cls, model, decay=1.0):
        return cls(model.spec['personal'], decay)

    def _phi(self, dynamic):
        return np.array([1.0] + [float((dynamic or {}).get(f, 0.0)) for f in self.dynamic])

    def observe(self, prediction, observed, dynamic=None):
        """Add one observation: the population prediction for that moment and what the patient reported
        (any of 'cognitive', 'motor', 'total')."""
        phi = self._phi(dynamic)
        for s in SCALES:
            if observed.get(s) is None:
                continue
            self.A[s] = self.decay * self.A[s] + np.outer(phi, phi)
            self.b[s] = self.decay * self.b[s] + phi * (observed[s] - prediction['expected'][s])
            self.n[s] = self.decay * self.n[s] + 1

    def posterior(self, scale):
        """(mean, covariance) of [offset, sensitivities...] for one scale."""
        prior = self.spec['prior'][scale]
        sig2 = prior['sigma'] ** 2
        prior_var = [prior['tau'] ** 2] + [self.spec['dynamic_prior_sd'] ** 2] * len(self.dynamic)
        cov = np.linalg.inv(self.A[scale] / sig2 + np.diag(1 / np.array(prior_var)))
        return cov @ self.b[scale] / sig2, cov

    def adjust(self, prediction, dynamic=None):
        """Prediction corrected for this patient. Without observations it equals the population prediction
        (same expected value; uncertainty sqrt(sigma^2 + tau^2) = the population one), so it is always safe."""
        phi = self._phi(dynamic)
        out = dict(prediction, expected={}, sd={}, personal={})
        for s in SCALES:
            mean, cov = self.posterior(s)
            lo, hi = self.spec['ranges'][s]
            out['expected'][s] = round(float(np.clip(prediction['expected'][s] + phi @ mean, lo, hi)), 1)
            out['sd'][s] = round(float(math.sqrt(self.spec['prior'][s]['sigma'] ** 2 + phi @ cov @ phi)), 1)
            out['personal'][s] = {
                'offset': round(float(mean[0]), 1),           # explanation: 'your own pattern'
                'sensitivities': dict(zip(self.dynamic, np.round(mean[1:], 2).tolist())),
                'observations': round(self.n[s], 1),
            }
        out['p'] = {
            s: {lvl: float(_sigmoid((out['expected'][s] - (cut - 0.5)) / (out['sd'][s] * LOGISTIC_K)))
                for lvl, cut in self.spec['cutoffs'][s].items()}
            for s in SCALES
        }
        return out

    def to_dict(self):
        return {'spec': self.spec, 'decay': self.decay,
                'state': {s: {'A': self.A[s].tolist(), 'b': self.b[s].tolist(), 'n': self.n[s]} for s in SCALES}}

    @classmethod
    def from_dict(cls, d):
        return cls(d['spec'], d['decay'], d['state'])


def alerts(prediction, rules, daily_log=None, weather_today=None, weather_tomorrow=None):
    """Warnings for the patient, each with the rule that produced it (codes are keys for translations.py).

    These are RULES, not learned: they come from the clinical context (CLAUDE.md) and their thresholds
    (config.ALERTS) must be validated by the clinical team. The app never diagnoses: the relapse rule only
    refers the patient to the clinical team."""
    out = []
    if daily_log and daily_log.get('symptoms_over_24h'):
        # New or worse symptoms for more than 24 h may be a real relapse: outside the model's scope.
        out.append({'code': 'possible_relapse', 'level': 'refer', 'because': ['symptoms_over_24h']})

    p_sev = prediction['p']['total']['severe']
    p_mod = prediction['p']['total']['moderate']
    if p_sev >= rules['severe_probability']:
        out.append({'code': 'fatigue_severe_risk', 'level': 'high', 'because': [f'p_severe={p_sev:.2f}']})
    elif p_mod >= rules['moderate_probability']:
        out.append({'code': 'fatigue_moderate_risk', 'level': 'medium', 'because': [f'p_moderate={p_mod:.2f}']})

    if weather_today and weather_tomorrow:
        rise = weather_tomorrow['t_max'] - weather_today['t_max']
        reasons = []
        if rise >= rules['heat_rise_c']:
            reasons.append(f't_max_rise={rise:+.1f}C')
        if weather_tomorrow['t_max'] >= rules['heat_max_c']:
            reasons.append(f"t_max={weather_tomorrow['t_max']:.1f}C")
        if reasons:
            # Uhthoff phenomenon: heat can temporarily worsen symptoms (pseudo-relapse).
            out.append({'code': 'heat_warning', 'level': 'medium', 'because': reasons})

    if len(prediction.get('missing', [])) > rules['max_missing']:
        out.append({'code': 'prediction_generic', 'level': 'info',
                    'because': [f"missing={len(prediction['missing'])}"]})
    return out
