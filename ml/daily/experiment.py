"""Honest evaluation of next-day models: cross-validation by PERSON, features rebuilt in every fold
(the population prior comes from the training people only), metrics on the patients of the test fold.

Models share one interface: fit(train_rows) -> self, predict(test_rows) -> (expected, logistic spread).
"""
import math

import numpy as np
import pandas as pd
from sklearn.linear_model import RidgeCV
from sklearn.metrics import roc_auc_score

from ml.daily import config as C
from ml.daily import data as D
from ml.daily.model import Ensemble, Preprocessor
from app.prediction.runtime import LOGISTIC_K, PersonalAdapter

GRID = np.exp(np.linspace(-1.5, 1.5, 301))


def _logistic_nll(y, mu, s):
    z = (y - mu) / s
    return z + 2 * np.logaddexp(0, -z) + np.log(s)


def _fit_spread(y, mu, s_unit):
    """Factor c so that c * s_unit is the best logistic spread on these rows (max likelihood)."""
    return GRID[int(np.argmin([_logistic_nll(y, mu, c * s_unit).mean() for c in GRID]))]


# ------------------------------------------------------------------ models

class GlobalMean:
    def fit(self, rows):
        y = rows['target'].to_numpy()
        self.mu, self.s = y.mean(), y.std() * LOGISTIC_K
        return self

    def predict(self, rows):
        n = len(rows)
        return np.full(n, self.mu), np.full(n, self.s)


class Persistence:
    """Tomorrow = today."""
    def fit(self, rows):
        r = rows['target'] - rows['today']
        self.s = r.std() * LOGISTIC_K
        return self

    def predict(self, rows):
        return rows['today'].to_numpy(), np.full(len(rows), self.s)


class Baseline:
    """Tomorrow = the person's usual level (Bayesian running mean); spread = personal sd x factor."""
    def fit(self, rows):
        self.c = _fit_spread(rows['target'].to_numpy(), rows['base'].to_numpy(), rows['sd'].to_numpy())
        return self

    def predict(self, rows):
        return rows['base'].to_numpy(), self.c * rows['sd'].to_numpy()


class Ridge:
    """Linear model of (tomorrow - usual level) on the features; spread = personal sd x factor."""
    def __init__(self, features):
        self.features = features

    def fit(self, rows):
        self.prep = Preprocessor(self.features).fit(rows)
        X = self.prep.transform(rows)
        r = rows['target'].to_numpy() - rows['base'].to_numpy()
        self.m = RidgeCV(alphas=np.logspace(-2, 4, 40)).fit(X, r)
        mu = self._mu(rows, X)
        self.c = _fit_spread(rows['target'].to_numpy(), mu, rows['sd'].to_numpy())
        return self

    def _mu(self, rows, X):
        return np.clip(rows['base'].to_numpy() + self.m.predict(X), *C.SCALE)

    def predict(self, rows):
        return self._mu(rows, self.prep.transform(rows)), self.c * rows['sd'].to_numpy()


class NN:
    def __init__(self, features, model_cfg=None, train_cfg=None, seed=0):
        self.features, self.model_cfg, self.train_cfg, self.seed = features, model_cfg, train_cfg, seed

    def fit(self, rows):
        self.ens = Ensemble.fit(rows, self.features, self.seed, self.model_cfg, self.train_cfg)
        return self

    def predict(self, rows):
        return self.ens.predict(rows)


def make_model(spec, seed=0):
    kind = spec['kind']
    if kind == 'global_mean':
        return GlobalMean()
    if kind == 'persistence':
        return Persistence()
    if kind == 'baseline':
        return Baseline()
    feats = C.FEATURE_SETS[spec['features']]
    if kind == 'ridge':
        return Ridge(feats)
    return NN(feats, spec.get('model'), spec.get('train'), seed)


# ------------------------------------------------------------------ cross-validation

def fold_rows(days, train_ids):
    """Rows of every person built with the prior of the training people (what the app would ship)."""
    prior = D.population_prior(days[days[C.ID_COL].isin(train_ids)])
    rows = D.build_rows(days, prior)
    return rows[rows['target'].notna()].reset_index(drop=True), prior


def cross_validate(days, spec, folds=C.CV['folds'], repeats=C.CV['repeats'], seed=0, keep_rows=False):
    """Out-of-fold predictions for every repeat: list of DataFrames with expected/spread per row."""
    ids_all = days[C.ID_COL].to_numpy()
    out = []
    for rep in range(repeats):
        fold_of = dict(zip(ids_all, D.group_folds(ids_all, folds, seed + rep)))
        parts = []
        for k in range(folds):
            train_ids = {i for i, f in fold_of.items() if f != k}
            rows, _ = fold_rows(days, train_ids)
            tr = rows[C.ID_COL].isin(train_ids).to_numpy().copy()
            if not (spec.get('train') or {}).get('train_on_controls', True):
                tr &= rows['patient'].to_numpy() == 1
            model = make_model(spec, seed=seed + rep * 100 + k).fit(rows[tr])
            te = rows[~rows[C.ID_COL].isin(train_ids)].copy()
            te['expected'], te['spread'] = model.predict(te)
            te['repeat'] = rep
            parts.append(te)
        out.append(pd.concat(parts, ignore_index=True))
    return out


SPIKE_CUT = 1.2     # the team's spike: tomorrow >= the person's level + 1.2


def metrics(pred, patients_only=True, people=None):
    """Point and probability metrics. Probabilities of each event from the logistic distribution.
    people: only these user_ids (e.g. the ones with self-reported stress)."""
    p = pred[pred['patient'] == 1] if patients_only else pred
    if people is not None:
        p = p[p[C.ID_COL].isin(people)]
    y, mu, s = p['target'].to_numpy(), p['expected'].to_numpy(), p['spread'].to_numpy()
    out = {'mae': np.abs(mu - y).mean(), 'rmse': math.sqrt(((mu - y) ** 2).mean()),
           'nll': _logistic_nll(y, mu, s).mean()}
    labels = D.event_labels(p)
    for name, e in C.EVENTS.items():
        cut = e['cut'] if e['kind'] == 'absolute' else p['base'].to_numpy() + e['cut']
        prob = 1 / (1 + np.exp(-(mu - cut) / s))
        lab = labels[name]
        out[f'auc_{name}'] = roc_auc_score(lab, prob) if 0 < lab.sum() < len(lab) else np.nan
        out[f'brier_{name}'] = ((prob - lab) ** 2).mean()
        out[f'brier0_{name}'] = lab.mean() * (1 - lab.mean())      # always predicting the base rate
        out[f'rate_{name}'] = lab.mean()
        out[f'mean_p_{name}'] = prob.mean()
    # the team's spike label (master table: tomorrow >= the person's median of the whole period + 1.2),
    # scored with the causal probability of tomorrow >= usual level + 1.2
    if 'spike_label' in p:
        ok = p['spike_label'].notna().to_numpy()
        lab = p['spike_label'].to_numpy()[ok].astype(int)
        prob = 1 / (1 + np.exp(-(mu - p['base'].to_numpy() - SPIKE_CUT) / s))[ok]
        out['auc_spike'] = roc_auc_score(lab, prob) if 0 < lab.sum() < len(lab) else np.nan
    for lo, hi in ((1, 3), (4, 7), (8, 14)):
        m = (p['day_index'] >= lo) & (p['day_index'] <= hi)
        out[f'mae_days_{lo}_{hi}'] = np.abs(mu - y)[m.to_numpy()].mean()
    return out


def summarise(preds, people=None):
    """Mean and sd over the CV repeats."""
    ms = pd.DataFrame([metrics(p, people=people) for p in preds])
    return ms.mean(), ms.std()


# ------------------------------------------------------------------ personal adapter, day by day

def run_adapter(pred, personal_spec, prior_sd, synthetic=None, seed=0):
    """Walk through each test person's days in order, as the app would: predict tomorrow with the adapter
    learned from the days before, then observe the real value. Returns adapted expected and sd per row.

    synthetic: {'factor': name, 'sd': x} adds a made-up personal sensitivity to the targets (each person
    gets slope ~ N(0, x) on that dynamic factor) to check that the adapter can find real differences."""
    spec = dict(personal_spec, prior_sd=prior_sd)
    rng = np.random.default_rng(seed)
    pred = pred.sort_values([C.ID_COL, 'day_index']).copy()
    new_mu, new_sd, targets = [], [], []
    for _, g in pred.groupby(C.ID_COL, sort=False):
        ad = PersonalAdapter(spec)
        slope = rng.normal(0, synthetic['sd']) if synthetic else 0.0
        for _, r in g.iterrows():
            f = r.to_dict()
            pop = {'features': f, 'population_expected': r['expected'], 'population_sd': r['spread'] / LOGISTIC_K,
                   'usual': r['base'], 'p': {}}
            y = r['target']
            if synthetic:
                y = float(np.clip(y + slope * ad.phi(f)[ad.names.index(synthetic['factor'])], *C.SCALE))
            out = ad.adjust(pop, {})
            new_mu.append(out['expected'])
            new_sd.append(out['sd'])
            targets.append(y)
            ad.observe(pop, y)
    pred['expected'] = new_mu
    pred['spread'] = np.array(new_sd) * LOGISTIC_K
    pred['target'] = targets
    return pred


def personal_spec():
    return {'dynamic': {k: list(v) for k, v in C.DYNAMIC.items()}, 'prior_sd': C.DYNAMIC_PRIOR_SD,
            'scale': list(C.SCALE)}
