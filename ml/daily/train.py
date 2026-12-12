"""Train the next-day fatigue model on all the data and export it for the app.

    ml/.venv/bin/python -m ml.daily.train

1. Cross-validation by person of the final configuration (honest metrics, stored in the model file).
2. Final ensemble on everybody (population prior from everybody).
3. Export app/prediction/daily_model.json (shipped with the app, commit it) and check that the app's
   pure-Python runtime (app/prediction/runtime.py) gives the same numbers as torch.
4. ml/reports/daily_training.png: loss curves, calibration of the probabilities, error vs days of history,
   and two example patients.
"""
import datetime
import json
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch

from ml.daily import config as C
from ml.daily import data as D
from ml.daily.experiment import cross_validate, personal_spec, summarise
from ml.daily.model import Ensemble
from app.prediction.runtime import LOGISTIC_K, DailyModel, PersonalAdapter, with_features

INK, INK2, GRID_INK = '#191919', '#666666', '#e5e5e5'
SERIES = ['#257de0', '#f47230', '#00b894']        # categorical slots 1-3 (validated all-pairs)


def export(ens, prior, cv, max_days):
    spec = ens.to_dict(C.FINAL.get('model'))
    spec.update({
        'kind': 'daily_fatigue', 'version': 1, 'created': datetime.date.today().isoformat(),
        'feature_set': C.FINAL['features'], 'scale': list(C.SCALE),
        'history': D.history_params(prior, max_days),
        'events': C.EVENTS, 'groups': C.FEATURE_GROUPS,
        'personal': personal_spec(), 'alerts': C.ALERTS, 'weather_point': C.WEATHER_POINT,
        'cv_metrics': {k: round(float(v), 4) for k, v in cv.items()},
    })
    os.makedirs(os.path.dirname(C.MODEL_FILE), exist_ok=True)
    with open(C.MODEL_FILE, 'w', encoding='utf-8') as f:
        json.dump(spec, f, separators=(',', ':'))
    return spec


def check_runtime(ens, rows):
    """The app's pure-Python runtime must reproduce the torch ensemble exactly."""
    model = DailyModel.load(C.MODEL_FILE)
    mu_t, s_t = ens.predict(rows)
    gap = 0.0
    for i, row in enumerate(rows[model.features].to_dict('records')):
        mu, s = model.forward(model.vector(row)[0], row['base'])
        gap = max(gap, abs(mu - mu_t[i]), abs(s - s_t[i]))
    print(f'app runtime vs torch: max gap {gap:.2e}')
    assert gap < 1e-4, gap
    return model


def _style(ax, title, xlabel, ylabel):
    ax.set_title(title, color=INK, fontsize=11, loc='left')
    ax.set_xlabel(xlabel, color=INK2)
    ax.set_ylabel(ylabel, color=INK2)
    ax.grid(color=GRID_INK, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ('top', 'right'):
        ax.spines[side].set_visible(False)
    for side in ('left', 'bottom'):
        ax.spines[side].set_color(GRID_INK)
    ax.tick_params(colors=INK2)


def plot(ens, oof, oof_base, oof_mean, rows, path):
    fig, axes = plt.subplots(2, 2, figsize=(12, 9))

    ax = axes[0, 0]
    for i, h in enumerate(ens.histories):
        ax.plot(h['train'], color=SERIES[0], lw=1.2, alpha=0.8, label='train' if i == 0 else None)
        ax.plot(h['val'], color=SERIES[1], lw=1.2, alpha=0.8, label='held-out people' if i == 0 else None)
        ax.axvline(h['best_epoch'], color=INK2, lw=0.6, ls=':')
    _style(ax, 'Loss of the 5 networks (dotted: early stop)', 'epoch', 'logistic NLL')
    ax.legend(frameon=False)

    ax = axes[0, 1]
    p = oof[oof['patient'] == 1]
    labels = D.event_labels(p)
    for k, (name, e) in enumerate(C.EVENTS.items()):
        cut = e['cut'] if e['kind'] == 'absolute' else p['base'] + e['cut']
        prob = 1 / (1 + np.exp(-(p['expected'] - cut) / p['spread']))
        bins = pd.qcut(prob, 8, duplicates='drop')
        t = pd.DataFrame({'p': prob, 'y': labels[name]}).groupby(bins, observed=True).agg(p=('p', 'mean'), y=('y', 'mean'), n=('y', 'size'))
        ax.plot(t['p'], t['y'], '-o', color=SERIES[k], lw=2, ms=8, mec='white', mew=2, label=f'P({name})')
    ax.plot([0, 1], [0, 1], color=INK2, lw=1, ls='--', label='perfect calibration')
    _style(ax, 'Calibration (cross-validated, patients)', 'predicted probability', 'observed frequency')
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.legend(frameon=False, loc='upper left')

    ax = axes[1, 0]
    for k, (name, pr) in enumerate(((f"network ({C.FINAL['features']} features)", oof), ('usual level only', oof_base),
                                    ('population mean', oof_mean))):
        pp = pr[pr['patient'] == 1]
        e = (pp['expected'] - pp['target']).abs().groupby(pp['day_index']).mean()
        ax.plot(e.index, e.values, '-o', color=SERIES[k], lw=2, ms=6, mec='white', mew=1.5, label=name)
    _style(ax, 'Error of tomorrow vs days the person has reported', 'days reported so far', 'mean absolute error (VAS points)')
    ax.legend(frameon=False)

    ax = axes[1, 1]
    pat = oof[(oof['patient'] == 1) & (oof['repeat'] == 0)]
    sds = pat.groupby(C.ID_COL)['target'].std().sort_values()
    examples = [sds.index[len(sds) // 2], sds.index[-3]]          # a typical and a very variable patient
    for k, uid in enumerate(examples):
        g = pat[pat[C.ID_COL] == uid].sort_values('day_index')
        x = g['day_index'] + 1
        sd = g['spread'] / LOGISTIC_K
        ax.fill_between(x, g['expected'] - sd, g['expected'] + sd, color=SERIES[k], alpha=0.15, lw=0)
        ax.plot(x, g['expected'], color=SERIES[k], lw=2, label=f'patient {k + 1}: predicted ± 1 sd')
        ax.plot(x, g['target'], 'o', color=SERIES[k], ms=8, mec='white', mew=2, label=f'patient {k + 1}: reported')
    _style(ax, 'Two test patients (cross-validated)', 'day', 'fatigue VAS (1-10)')
    ax.set_ylim(*C.SCALE)
    ax.legend(frameon=False, fontsize=8, ncol=2)

    fig.tight_layout()
    fig.savefig(path, dpi=130)
    print('->', path)


def main():
    torch.set_num_threads(os.cpu_count())
    days = D.load()
    print('cross-validation of', C.FINAL)
    oof_runs = cross_validate(days, C.FINAL)
    cv, cv_sd = summarise(oof_runs)
    for k in ('mae', 'rmse', 'nll', 'auc_high', 'brier_high', 'brier0_high', 'auc_worse', 'brier_worse', 'brier0_worse'):
        print(f'  {k:13s} {cv[k]:.3f} ± {cv_sd[k]:.3f}')
    oof_base = cross_validate(days, {'kind': 'baseline'}, repeats=1)[0]
    oof_mean = cross_validate(days, {'kind': 'global_mean'}, repeats=1)[0]

    prior = D.population_prior(days)
    rows = D.build_rows(days, prior)
    train = rows[rows['target'].notna()].reset_index(drop=True)
    ens = Ensemble.fit(train, C.FEATURE_SETS[C.FINAL['features']], C.TRAIN['seed'],
                       C.FINAL.get('model'), C.FINAL.get('train'))
    print('epochs:', [h['best_epoch'] for h in ens.histories],
          'spread factors:', [round(h['spread_factor'], 2) for h in ens.histories])
    spec = export(ens, prior, cv, max_days=int(train['day_index'].max()))
    print('->', C.MODEL_FILE, f'({os.path.getsize(C.MODEL_FILE) / 1024:.0f} KB)')
    model = check_runtime(ens, train)

    # one full app-style call, to be sure the whole path works on raw daily rows
    g = days[days[C.ID_COL] == days[C.ID_COL].iloc[0]]
    hist = [D._day_dict(r) for _, r in g.iterrows()]
    w = days.attrs['weather'].to_dict('index')
    tom = (pd.Timestamp(hist[-1]['date']) + pd.Timedelta(days=1)).strftime('%Y-%m-%d')
    pred = with_features(model, hist, w.get(hist[-1]['date']), w.get(tom))
    print('example:', {k: pred[k] for k in ('expected', 'sd', 'usual', 'p', 'days')})
    print('explain:', model.explain(hist, w.get(hist[-1]['date']), w.get(tom), top=4))
    print('adapter (no data):', PersonalAdapter.new(model).adjust(pred, spec['events'])['expected'])

    os.makedirs(C.REPORTS_DIR, exist_ok=True)
    plot(ens, pd.concat(oof_runs, ignore_index=True), oof_base, oof_mean, train,
         os.path.join(C.REPORTS_DIR, 'daily_training.png'))
    print('final metrics (patients, CV):', {k: round(float(cv[k]), 3) for k in ('mae', 'auc_high', 'auc_worse')})


if __name__ == '__main__':
    main()
