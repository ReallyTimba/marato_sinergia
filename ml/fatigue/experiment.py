"""Cross-validation grouped by person, variance decomposition, and the test of personal adaptation.

Personal adaptation is tested the way the app will use it: for each person with 2 visits who was NOT
in the training data, the adapter sees the first visit and predicts the second one.
"""
import numpy as np

from ml.fatigue import config as C
from ml.fatigue.data import group_folds
from ml.fatigue.evaluate import metrics, y_with_total
from ml.fatigue.runtime import SCALES, PersonalAdapter

PATIENT_COL = 'es_pacient'


def cross_validate(df, fit, features, folds=None, repeats=None, seed=0):
    """fit(df_train, features, seed) -> model with predict(df) -> (mu, s).
    Returns a list (one per repeat) of out-of-fold predictions: {'mu': (n, 3), 's': (n, 3)}."""
    folds, repeats = folds or C.CV['folds'], repeats or C.CV['repeats']
    runs = []
    for r in range(repeats):
        mu, s = np.zeros((len(df), 3)), np.zeros((len(df), 3))
        for k, (tr, te) in enumerate(group_folds(df[C.ID_COL], folds, seed=seed + r)):
            model = fit(df.iloc[tr], features, seed=seed + 100 * r + k)
            mu[te], s_te = model.predict(df.iloc[te])
            s[te] = s_te
        runs.append({'mu': mu, 's': s})
    return runs


def summarise(df, runs):
    """Metrics on PATIENTS only (the app's users), mean and sd over the repeats."""
    pat = (df[PATIENT_COL] == 1).to_numpy()
    per_run = [metrics(df[pat], r['mu'][pat], r['s'][pat]) for r in runs]
    return {k: (float(np.mean([m[k] for m in per_run])), float(np.std([m[k] for m in per_run])))
            for k in per_run[0]}


def variance_components(df, mu, exclude_id=None):
    """Split the out-of-fold error of each scale into
      tau:   how much people differ from the model in a stable way (personal offset),
      sigma: how much one person varies between visits (noise the adapter can't remove).
    Patients only. These become the prior of the PersonalAdapter."""
    pat = (df[PATIENT_COL] == 1).to_numpy().copy()
    if exclude_id is not None:
        pat &= (df[C.ID_COL] != exclude_id).to_numpy()
    res = y_with_total(df)[pat] - mu[pat]
    ids = df[C.ID_COL].to_numpy()[pat]
    out = {}
    for j, scale in enumerate(SCALES):
        within_ss, within_df, means, ns = 0.0, 0, [], []
        for pid in np.unique(ids):
            r = res[ids == pid, j]
            means.append(r.mean())
            ns.append(len(r))
            if len(r) > 1:
                within_ss += ((r - r.mean()) ** 2).sum()
                within_df += len(r) - 1
        sigma2 = within_ss / within_df
        tau2 = np.var(means, ddof=1) - sigma2 * np.mean(1 / np.array(ns))
        out[scale] = {'tau': float(np.sqrt(max(tau2, 1.0))), 'sigma': float(np.sqrt(max(sigma2, 1.0)))}
    return out


def personal_spec(prior):
    return {
        'prior': prior,
        'dynamic_features': C.DYNAMIC_FEATURES,
        'dynamic_prior_sd': C.DYNAMIC_PRIOR_SD,
        'cutoffs': C.CUTOFFS,
        'ranges': {s: list(C.SCALE_RANGE[s]) for s in SCALES},
    }


def test_personalisation(df, mu, s):
    """Patients with 2 visits: predict the 2nd visit
       - population: the model alone (out-of-fold, never saw this person);
       - adapter:    the model + PersonalAdapter that saw the 1st visit;
       - last value: simply repeat the 1st visit (naive personal baseline).
    The adapter's prior is estimated without the person being tested."""
    y = y_with_total(df)
    pat = (df[PATIENT_COL] == 1).to_numpy()
    rows = {'population': [], 'adapter': [], 'last_value': [], 'truth': [], 'p_pop': [], 'p_ada': []}
    scale, level = C.MAIN_EVENT
    j = SCALES.index(scale)
    for pid, g in df[pat].groupby(C.ID_COL):
        if len(g) < 2:
            continue
        first, second = g.index[0], g.index[1]          # df is sorted by date within person
        prior = variance_components(df, mu, exclude_id=pid)
        adapter = PersonalAdapter(personal_spec(prior))

        def pred(i):
            return {'expected': dict(zip(SCALES, mu[i])), 'missing': []}

        adapter.observe(pred(first), dict(zip(SCALES, y[first])))
        adj = adapter.adjust(pred(second))
        rows['population'].append(mu[second])
        rows['adapter'].append([adj['expected'][k] for k in SCALES])
        rows['last_value'].append(y[first])
        rows['truth'].append(y[second])
        rows['p_ada'].append(adj['p'][scale][level])
        z = (mu[second, j] - (C.CUTOFFS[scale][level] - 0.5)) / s[second, j]
        rows['p_pop'].append(1 / (1 + np.exp(-z)))

    truth = np.array(rows['truth'])
    event = truth[:, j] >= C.CUTOFFS[scale][level]
    out = {'people': len(truth)}
    for name in ('population', 'adapter', 'last_value'):
        out[f'mae_total_{name}'] = float(np.abs(np.array(rows[name])[:, 2] - truth[:, 2]).mean())
    out['brier_population'] = float(np.mean((np.array(rows['p_pop']) - event) ** 2))
    out['brier_adapter'] = float(np.mean((np.array(rows['p_ada']) - event) ** 2))
    return out
