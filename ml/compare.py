"""Compare the network with simpler models, feature sets, activations and sizes.

    ml/.venv/bin/python -m ml.compare            # writes ml/reports/comparison.md

All numbers are cross-validated by PERSON and measured on patients only. Choosing the best row of this
table with the same CV makes that row slightly optimistic: prefer a simpler model when the gap is small.
"""
import os
import sys
import time

import torch
from joblib import Parallel, delayed

from ml.fatigue import config as C
from ml.fatigue.data import load
from ml.fatigue.evaluate import MeanModel, RidgeModel
from ml.fatigue.experiment import cross_validate, summarise, test_personalisation
from ml.fatigue.model import Ensemble


def nn(**model_cfg):
    train_cfg = model_cfg.pop('train', {})
    return lambda df, features, seed: Ensemble.fit(df, features, seed=seed, model_cfg=model_cfg, train_cfg=train_cfg)


def ridge(df, features, seed):
    return RidgeModel.fit(df, features)


def mean(df, features, seed):
    return MeanModel.fit(df, features)


EXPERIMENTS = [
    # name, fit, feature set
    ('mean (reference)', mean, 'app'),
    ('ridge', ridge, 'app'),
    ('ridge', ridge, 'clinic'),
    ('ridge', ridge, 'all'),
    ('nn tanh 32-16', nn(), 'app'),
    ('nn tanh 32-16', nn(), 'clinic'),
    ('nn tanh 32-16', nn(), 'all'),
    ('nn relu 32-16', nn(activation='relu'), 'app'),
    ('nn relu 32-16', nn(activation='relu'), 'clinic'),
    ('nn gelu 32-16', nn(activation='gelu'), 'app'),
    ('nn gelu 32-16', nn(activation='gelu'), 'clinic'),
    ('nn tanh 16', nn(hidden=[16]), 'app'),
    ('nn tanh 16', nn(hidden=[16]), 'clinic'),
    ('nn tanh 64-32 wd1e-2', nn(hidden=[64, 32], train={'weight_decay': 1e-2}), 'app'),
    ('nn tanh 64-32 wd1e-2', nn(hidden=[64, 32], train={'weight_decay': 1e-2}), 'clinic'),
    ('nn tanh 32-16 lr1e-3', nn(train={'lr': 1e-3}), 'app'),
    ('nn tanh 32-16 lr1e-3', nn(train={'lr': 1e-3}), 'clinic'),
]


def run(name, fit, fset, df):
    torch.set_num_threads(1)
    t = time.time()
    runs = cross_validate(df, fit, C.FEATURE_SETS[fset])
    res = summarise(df, runs)
    pers = test_personalisation(df, runs[0]['mu'], runs[0]['s'])
    return {'name': name, 'features': fset, 'cv': res, 'personal': pers, 'seconds': time.time() - t}


def fmt(m, k, d=1):
    mean_, sd = m[k]
    return f'{mean_:.{d}f} ± {sd:.{d}f}'


def main():
    df = load()
    only = sys.argv[1:]          # optional: names to run, e.g. python -m ml.compare ridge
    exps = [e for e in EXPERIMENTS if not only or any(o in e[0] for o in only)]
    results = Parallel(n_jobs=min(len(exps), os.cpu_count() or 1))(delayed(run)(n, f, s, df) for n, f, s in exps)

    pat = df[df['es_pacient'] == 1]
    lines = [
        '# Fatigue model: comparison',
        '',
        f'Data: {len(df)} visits of {df[C.ID_COL].nunique()} people '
        f'({len(pat)} visits of {pat[C.ID_COL].nunique()} patients). '
        f"Grouped CV by person: {C.CV['folds']} folds x {C.CV['repeats']} repeats, metrics on patients only.",
        f'Event for AUC/Brier: {C.MAIN_EVENT[0]} fatigue >= {C.MAIN_EVENT[1]} '
        f'(FSMC >= {C.CUTOFFS[C.MAIN_EVENT[0]][C.MAIN_EVENT[1]]}). Lower MAE/Brier is better, higher AUC is better.',
        '',
        '**Population** = profile only (a new user). **Personal** = patients with 2 visits; the 2nd visit is predicted '
        'after the PersonalAdapter has seen the 1st (repeat 1 of the CV).',
        '',
        '| model | features | MAE total (points) | AUC | Brier (base rate) | personal MAE: model / adapter / last value '
        '| personal Brier: model / adapter |',
        '|---|---|---|---|---|---|---|',
    ]
    for r in results:
        cv, p = r['cv'], r['personal']
        lines.append(
            f"| {r['name']} | {r['features']} | {fmt(cv, 'mae_total')} | {fmt(cv, 'auc', 3)} "
            f"| {fmt(cv, 'brier', 3)} ({cv['brier_base'][0]:.3f}) "
            f"| {p['mae_total_population']:.1f} / {p['mae_total_adapter']:.1f} / {p['mae_total_last_value']:.1f} "
            f"| {p['brier_population']:.3f} / {p['brier_adapter']:.3f} |"
        )
    lines += ['', '*mean (reference)* gives (almost) the same number to everybody: its AUC has no meaning.',
              'Brier in parentheses: always answering the base rate. A useful probability must be below it.']
    text = '\n'.join(lines) + '\n'
    os.makedirs(C.REPORTS_DIR, exist_ok=True)
    with open(os.path.join(C.REPORTS_DIR, 'comparison.md'), 'w', encoding='utf-8') as f:
        f.write(text)
    print(text)


if __name__ == '__main__':
    main()
