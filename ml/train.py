"""Train the final model and export it for the app.

    ml/.venv/bin/python -m ml.train              # feature set 'app' (what a patient can enter)
    ml/.venv/bin/python -m ml.train clinic       # + clinic measurements

Steps:
  1. grouped CV -> honest metrics, honest uncertainty of each scale, and the prior of the personal adapter
     (between-person vs within-person variance of the errors);
  2. final ensemble on all the data;
  3. export to ml/artifacts/fatigue_model.json (numpy-only format, see runtime.py) and check that the
     numpy runtime gives the same numbers as PyTorch;
  4. plots in ml/reports/training.png (loss curves like data/sinlearn.py, predicted vs real, calibration).
"""
import datetime
import json
import os
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from ml.fatigue import config as C
from ml.fatigue.data import load
from ml.fatigue.evaluate import probabilities, y_with_total
from ml.fatigue.experiment import cross_validate, personal_spec, summarise, variance_components
from ml.fatigue.model import Ensemble
from ml.fatigue.runtime import FatigueModel

MODEL_FILE = os.path.join(C.ARTIFACTS_DIR, 'fatigue_model.json')


def fit(df, features, seed):
    return Ensemble.fit(df, features, seed=seed)


def plot(df, final, oof_mu, sd, path):
    """sd: the exported uncertainty of each scale (points), the one the app will use."""
    oof_s = np.asarray(sd) * np.sqrt(3) / np.pi
    pat = (df['es_pacient'] == 1).to_numpy()
    y = y_with_total(df)
    fig, ax = plt.subplots(1, 3, figsize=(16, 4.8))

    for k, h in enumerate(final.histories):
        ax[0].plot(h['train'], color='C0', alpha=0.6, label='train' if k == 0 else None)
        ax[0].plot(h['val'], color='C1', alpha=0.6, label='validation (unseen people)' if k == 0 else None)
        ax[0].axvline(h['best_epoch'], color='grey', lw=0.5)
    ax[0].set(title='Loss of each ensemble member', xlabel='epoch', ylabel='logistic NLL')
    ax[0].legend()

    ax[1].scatter(y[pat, 2], oof_mu[pat, 2], s=12)
    ax[1].plot([20, 100], [20, 100], color='grey', lw=1)
    for cut in C.CUTOFFS['total'].values():
        ax[1].axvline(cut, color='C3', lw=0.5, ls='--')
    ax[1].set(title='Total FSMC: real vs predicted (cross-validated, patients)', xlabel='real', ylabel='predicted')

    scale, level = C.MAIN_EVENT
    p = probabilities(oof_mu[pat], oof_s)[scale][level]
    event = y[pat, 2] >= C.CUTOFFS[scale][level]
    bins = np.linspace(0, 1, 6)
    idx = np.clip(np.digitize(p, bins) - 1, 0, 4)
    xs = [p[idx == b].mean() for b in range(5) if (idx == b).any()]
    ys = [event[idx == b].mean() for b in range(5) if (idx == b).any()]
    ns = [(idx == b).sum() for b in range(5) if (idx == b).any()]
    ax[2].plot([0, 1], [0, 1], color='grey', lw=1)
    ax[2].plot(xs, ys, marker='o')
    for x_, y_, n in zip(xs, ys, ns):
        ax[2].annotate(f'n={n}', (x_, y_), textcoords='offset points', xytext=(4, -10), fontsize=8)
    ax[2].set(title=f'Calibration: P({scale} >= {level}) (cross-validated)', xlabel='predicted probability',
              ylabel='observed frequency', xlim=(0, 1), ylim=(0, 1))
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def main():
    fset = sys.argv[1] if len(sys.argv) > 1 else 'app'
    if fset == 'all':
        sys.exit("'all' contains fs_cerebral (partly the target itself): only for ml.compare, never exported.")
    features = C.FEATURE_SETS[fset]
    df = load()

    print(f'1/4 cross-validation ({fset}, {len(features)} features)...')
    runs = cross_validate(df, fit, features)
    cv = summarise(df, runs)
    oof_mu = runs[0]['mu']
    prior = variance_components(df, oof_mu)
    for k, (m, s) in cv.items():
        print(f'    {k:14s} {m:.3f} ± {s:.3f}')
    print('    personal prior (points):', {k: {a: round(b, 1) for a, b in v.items()} for k, v in prior.items()})

    print('2/4 final ensemble on all the data...')
    final = Ensemble.fit(df, features, seed=C.TRAIN['seed'])

    print('3/4 export...')
    pat = df[df['es_pacient'] == 1]
    spec = final.to_dict()
    spec.update({
        'format': 1,
        'created': datetime.datetime.now().isoformat(timespec='seconds'),
        'feature_set': fset,
        'reference': {f: float(pat[f].mean()) for f in features},    # 'typical patient' for missing values
        'defaults': {f: v for f, v in C.APP_DEFAULTS.items() if f in features},
        # Uncertainty a new user gets: total CV error = between-person + within-person
        'sd': [float(np.hypot(prior[s]['tau'], prior[s]['sigma'])) for s in ('cognitive', 'motor', 'total')],
        'cutoffs': C.CUTOFFS,
        'groups': C.FEATURE_GROUPS,
        'personal': personal_spec(prior),
        'alerts': C.ALERTS,
        'cv_metrics': {k: v[0] for k, v in cv.items()},
        'training_rows': len(df),
        'training_people': int(df[C.ID_COL].nunique()),
    })
    os.makedirs(C.ARTIFACTS_DIR, exist_ok=True)
    with open(MODEL_FILE, 'w', encoding='utf-8') as f:
        json.dump(spec, f)

    # The app will use runtime.py (numpy): it must give the same numbers as PyTorch.
    runtime = FatigueModel.load(MODEL_FILE)
    torch_mu, _ = final.predict(df)
    numpy_mu = runtime._expected(runtime._matrix(df[features].to_dict('records'))[0])
    gap = np.abs(torch_mu - numpy_mu).max()
    assert gap < 1e-3, f'numpy runtime differs from torch by {gap}'
    print(f'    {MODEL_FILE} ({os.path.getsize(MODEL_FILE) // 1024} KB), numpy == torch (max gap {gap:.3f})')

    print('4/4 plots...')
    os.makedirs(C.REPORTS_DIR, exist_ok=True)
    plot(df, final, oof_mu, spec['sd'], os.path.join(C.REPORTS_DIR, 'training.png'))
    print('    ml/reports/training.png')


if __name__ == '__main__':
    main()
