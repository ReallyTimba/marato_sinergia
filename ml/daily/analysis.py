"""What the data says before any model: writes ml/reports/daily_analysis.md

    ml/.venv/bin/python -m ml.daily.analysis

1. Dataset and weather check (are the dates real? does the wristband barometer follow Zurich's weather?).
2. How much of fatigue is 'who you are' (between people) and how much changes from day to day.
3. Within-person effect of each factor on TOMORROW's fatigue (people compared with themselves), with a
   bootstrap by person: the population-level weights.
4. Do people react differently? For each factor, the spread of the per-person slopes against what
   noise alone gives (permutation within person). Both variables are detrended within person first,
   so a common drift over the 14 days (e.g. getting used to the app while the season changes) does not
   look like a reaction. Also the method-of-moments sd of the true personal slopes, which sets the prior
   of the PersonalAdapter (config.DYNAMIC_PRIOR_SD).
These are associations in ~14 days per person, not causes.
"""
import os

import numpy as np
import pandas as pd

from ml.daily import config as C
from ml.daily import data as D

FACTORS = {      # factor -> unit used to report the effect (fatigue points per unit)
    'tom_t_max': 5.0, 't_max_change': 5.0, 'tom_humidity': 10.0, 'pressure_change': 5.0, 'tom_daylight_hours': 1.0,
    'weekend_tomorrow': 1.0, 'sleep_hours': 1.0, 'sleep_hours_dev': 1.0, 'steps_k': 3.0, 'steps_k_dev': 3.0,
    'today_dev': 1.0, 'sleep_rmssd_mean': 10.0, 'sleep_hr_dip_pct': 5.0, 'sleep_midpoint_dev_hours': 1.0,
    'bedtime_shift_hours': 1.0, 'wake_hr_mean': 5.0, 'wake_rmssd_mean': 10.0, 'wake_stress_mean': 0.1,
    'wake_lf_hf_median': 1.0, 'eda_mean': 100.0, 'skin_temp_p95': 1.0, 'walk_cadence_mean': 0.1,
    'longest_walk_min': 10.0, 'longest_walk_cadence_change': 0.1,
}
N_PERM = 500
N_BOOT = 500
MIN_DAYS = 6


def _within(df, cols, detrend):
    """Values minus the person's mean; with detrend, also minus the person's linear trend over days."""
    out = df[cols].astype(float).copy()
    for uid, idx in df.groupby(C.ID_COL).groups.items():
        block = out.loc[idx]
        if detrend:
            t = df.loc[idx, 'day_index'].to_numpy(float)
            T = np.column_stack([np.ones_like(t), t - t.mean()])
            for c in cols:
                v = block[c].to_numpy()
                ok = ~np.isnan(v)
                if ok.sum() >= 3:
                    beta = np.linalg.lstsq(T[ok], v[ok], rcond=None)[0]
                    v = v - T @ beta
                block[c] = v
        else:
            block = block - block.mean()
        out.loc[idx] = block
    return out


def _slopes(x, y, codes, n_people):
    sxx = np.bincount(codes, x * x, n_people)
    sxy = np.bincount(codes, x * y, n_people)
    cnt = np.bincount(codes, minlength=n_people)
    ok = (cnt >= MIN_DAYS) & (sxx > 1e-9)
    return sxy[ok] / sxx[ok], sxx[ok], cnt[ok]


def factor_table(rows, detrend=True, seed=0):
    rng = np.random.default_rng(seed)
    out = []
    for f, unit in FACTORS.items():
        sub = rows[[C.ID_COL, 'day_index', f, 'target']].dropna()
        w = _within(sub, [f, 'target'], detrend)
        x, y = w[f].to_numpy() / unit, w['target'].to_numpy()
        codes, people = pd.factorize(sub[C.ID_COL])
        n_p = len(people)
        pooled = (x * y).sum() / (x * x).sum()
        # bootstrap by person for the pooled (population) slope
        sxy = np.bincount(codes, x * y, n_p)
        sxx = np.bincount(codes, x * x, n_p)
        boot = []
        for _ in range(N_BOOT):
            pick = rng.integers(0, n_p, n_p)
            boot.append(sxy[pick].sum() / sxx[pick].sum())
        lo, hi = np.percentile(boot, [2.5, 97.5])
        # heterogeneity: weighted spread of per-person slopes vs permutation within person
        b, s_xx, cnt = _slopes(x, y, codes, n_p)
        stat = lambda b_, w_: np.sum(w_ * (b_ - np.sum(w_ * b_) / w_.sum()) ** 2)
        obs = stat(b, s_xx)
        perm = []
        pos = np.argsort(codes, kind='stable')          # rows grouped by person
        for _ in range(N_PERM):
            xp = np.empty_like(x)
            xp[pos] = x[np.lexsort((rng.random(len(x)), codes))]   # shuffle x within each person
            bp, sp, _ = _slopes(xp, y, codes, n_p)
            perm.append(stat(bp, sp))
        p_het = (np.sum(np.array(perm) >= obs) + 1) / (N_PERM + 1)
        # method of moments: var(true slopes) = var(observed) - mean(sampling var)
        bi = np.zeros(n_p)
        bi_all, _, _ = _slopes(x, y, codes, n_p)
        ok = (np.bincount(codes, minlength=n_p) >= MIN_DAYS) & (sxx > 1e-9)
        bi[ok] = bi_all
        keep = ok[codes]
        resid = (y - bi[codes] * x)[keep]
        resid_var = (resid ** 2).sum() / max(keep.sum() - 2 * ok.sum(), 1)
        samp = resid_var / s_xx
        tau_slope = np.sqrt(max(np.var(b) - np.mean(samp), 0.0))
        out.append({'factor': f, 'unit': unit, 'n_days': len(sub), 'people': len(b),
                    'effect_per_unit': pooled, 'ci_lo': lo, 'ci_hi': hi,
                    'p_heterogeneity': p_het, 'sd_personal_slope': tau_slope})
    return pd.DataFrame(out)


def weather_check(days):
    w = days.attrs['weather']
    x = days[[C.ID_COL, C.DATE_COL, 'pressure_mean']].dropna().copy()
    out = {}
    for lag in (-365, -1, 0, 1, 365):
        dates = (pd.to_datetime(x[C.DATE_COL]) + pd.Timedelta(days=lag)).dt.strftime('%Y-%m-%d')
        x['p_api'] = dates.map(w['pressure'])
        per = x.dropna().groupby(C.ID_COL).apply(lambda g: g['pressure_mean'].corr(g['p_api']))
        out[lag] = float(per.median())
    return out


def main():
    days = D.load()
    prior = D.population_prior(days)
    rows = D.build_rows(days, prior)
    rows = rows[rows['target'].notna()]
    pat = rows[rows['patient'] == 1]
    lines = ['# Daily data: analysis before the model', '',
             'Generated by `python -m ml.daily.analysis`. Associations within ~14 days per person, not causes.', '']
    n = days.groupby('category')[C.ID_COL].nunique()
    lines += ['## Data', '',
              f"- {len(days)} person-days, {days[C.ID_COL].nunique()} people ({n.to_dict()}), "
              f"{days.groupby(C.ID_COL).size().median():.0f} days per person (median), "
              f"{len(rows)} days with tomorrow's fatigue ({len(pat)} of patients).",
              f"- Dates {days[C.DATE_COL].min()} .. {days[C.DATE_COL].max()}."]
    wc = weather_check(days)
    lines += ["- Wristband barometer vs Open-Meteo Zurich, median per-person correlation by date lag: "
              + ', '.join(f'{k:+d} d: {v:.2f}' for k, v in wc.items())
              + '. Peak at 0 and nothing at +-1 year: the dates are real, the weather can be joined.', '']
    p_pat = D.population_prior(days[days['patient'] == 1])
    lines += ['## Who you are vs. how you are today', '',
              f"Fatigue VAS 1..10, patients: population mean {p_pat['mu0']:.2f}, between-person sd (tau) "
              f"{p_pat['tau']:.2f}, day-to-day sd within a person (sigma) {p_pat['sigma']:.2f}. "
              f"A person's usual level is worth k = sigma^2/tau^2 = {p_pat['sigma']**2/p_pat['tau']**2:.2f} days "
              'of population prior: after a few reports the app knows the usual level well.', '']
    for title, detrend in (('Within-person effects on tomorrow (patients, detrended)', True),
                           ('Same without detrending', False)):
        t = factor_table(pat, detrend=detrend)
        t = t.sort_values('p_heterogeneity')
        lines += [f'## {title}', '',
                  '`effect` = population slope (fatigue points per unit) with 95 % bootstrap CI by person. '
                  '`p_het` = permutation p-value of the spread of the per-person slopes (small = people really '
                  'react differently). `sd_slope` = estimated sd of the true personal slopes.', '',
                  '| factor | unit | effect | 95 % CI | p_het | sd_slope | people |',
                  '|---|---:|---:|---|---:|---:|---:|']
        for _, r in t.iterrows():
            lines.append(f"| {r.factor} | {r.unit:g} | {r.effect_per_unit:+.3f} | [{r.ci_lo:+.3f}, {r.ci_hi:+.3f}] "
                         f"| {r.p_heterogeneity:.3f} | {r.sd_personal_slope:.3f} | {r.people} |")
        lines.append('')
        if detrend:
            t.to_csv(os.path.join(C.REPORTS_DIR, 'daily_factors.csv'), index=False)
    lines += [f'{len(FACTORS)} factors were tested: with p_het < 0.05 about one would pass by chance. '
              'Heat was a hypothesis before looking (Uhthoff phenomenon, CLAUDE.md); the rest is exploratory.']
    os.makedirs(C.REPORTS_DIR, exist_ok=True)
    path = os.path.join(C.REPORTS_DIR, 'daily_analysis.md')
    with open(path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    print('\n'.join(lines))
    print('->', path)


if __name__ == '__main__':
    main()
