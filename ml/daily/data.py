"""Loading the cleaned daily tables, adding the weather, and building the model rows.

    days = load()                          # one row per person x day, 4 tables merged + weather
    prior = population_prior(days)         # mu0, tau, sigma: estimate it on the TRAINING people only
    rows = build_rows(days, prior)         # features of each day (runtime.build_features) + target

The features are built by the same function the app uses (runtime.build_features), day by day,
with the person's data up to that day only: nothing from the future leaks into a row.
"""
import json
import os
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

from ml.daily import config as C
from app.prediction.runtime import DEV_FEATURES, build_features

KEYS = [C.ID_COL, 'category', C.DATE_COL]
WEATHER_VARS = {             # Open-Meteo -> column of the app's daily_weather table (app/weather.py)
    'temperature_2m_max': 't_max',
    'temperature_2m_min': 't_min',
    'temperature_2m_mean': 't_mean',
    'relative_humidity_2m_mean': 'humidity',
    'surface_pressure_mean': 'pressure',
    'daylight_duration': 'daylight_hours',
    'precipitation_sum': 'precipitation',
}
# columns passed to build_features as they are: wristband values, the sources of the deviation features
# and the profile. steps / stress come under the app's names in _day_dict; activity (0..3) exists only in
# the app's daily log, not in the study.
APP_ONLY = ('steps', 'stress', 'activity')
SENSOR_COLUMNS = list(dict.fromkeys(
    C.WEARABLE + [key for key, *_ in DEV_FEATURES.values() if key not in APP_ONLY] + C.CLINICAL))


def load_master(data_dir=C.DATA_DIR):
    """The master table (4 daily tables + profile) with the self-reported stress joined.
    Rows = days with at least one fatigue report. The leaky engineered columns are dropped."""
    m = pd.read_csv(os.path.join(data_dir, C.MASTER_FILE), encoding='utf-8-sig')     # the files have a BOM
    if m.duplicated(KEYS).any():
        raise ValueError(f'{C.MASTER_FILE}: duplicated (user, date) rows')
    m = m.drop(columns=[c for c in C.LEAKY_COLUMNS if c in m.columns])
    # profile as numbers (what the app's profile screen would ask)
    m['patient'] = (m['category'] == C.PATIENT_CATEGORY).astype(int)
    m['female'] = (m['gender'] == 'w').astype(float)
    m['progressive'] = m['MS_type'].isin(['SPMS', 'PPMS']).astype(float)
    m['edss'] = m['EDSS'].where(m['patient'] == 1, 0.0)      # healthy controls: no disability, EDSS 0
    s = pd.read_csv(os.path.join(data_dir, C.STRESS_FILE), encoding='utf-8-sig')
    s = s[KEYS + ['subj_stress_mean']].rename(columns={'subj_stress_mean': 'stress'})
    m = m.merge(s, on=KEYS, how='left')
    return m.sort_values([C.ID_COL, C.DATE_COL]).reset_index(drop=True)


def weather(start, end, point=C.WEATHER_POINT, cache_dir=C.CACHE_DIR):
    """Daily weather of the study place from the Open-Meteo archive (CC BY 4.0), cached on disk.
    DataFrame indexed by date with the columns of the app's daily_weather table."""
    path = os.path.join(cache_dir, f"weather_{point['name']}_{start}_{end}.csv")
    if os.path.exists(path):
        return pd.read_csv(path, index_col='date')
    query = urllib.parse.urlencode({
        'latitude': point['lat'], 'longitude': point['lon'], 'start_date': start, 'end_date': end,
        'daily': ','.join(WEATHER_VARS), 'timezone': point['timezone'],
    })
    with urllib.request.urlopen(f'https://archive-api.open-meteo.com/v1/archive?{query}', timeout=30) as r:
        daily = json.load(r)['daily']
    w = pd.DataFrame({col: daily[var] for var, col in WEATHER_VARS.items()}, index=pd.Index(daily['time'], name='date'))
    w['daylight_hours'] = (w['daylight_hours'] / 3600).round(2)
    os.makedirs(cache_dir, exist_ok=True)
    w.to_csv(path)
    return w


def load(data_dir=C.DATA_DIR):
    days = load_master(data_dir)
    d = pd.to_datetime(days[C.DATE_COL])
    start = (d.min() - pd.Timedelta(days=1)).strftime('%Y-%m-%d')
    end = (d.max() + pd.Timedelta(days=1)).strftime('%Y-%m-%d')
    w = weather(start, end)
    days.attrs['weather'] = w
    return days


def population_prior(days):
    """Population mean of fatigue (mu0), between-person sd (tau) and within-person sd (sigma),
    from the people in `days` (one-way random effects, method of moments)."""
    g = days.groupby(C.ID_COL)[C.TODAY]
    means, var, n = g.mean(), g.var(), g.size()
    sigma2 = float((var * (n - 1)).sum() / (n - 1).sum())
    tau2 = max(float(means.var() - sigma2 * (1 / n).mean()), 0.05)
    return {'mu0': float(means.mean()), 'tau': tau2 ** 0.5, 'sigma': sigma2 ** 0.5}


def history_params(prior, max_days=None):
    """Parameters of the personal history features (runtime.build_features), stored in the model."""
    return {'prior': prior, 'sd_prior_days': C.SD_PRIOR_DAYS, 'scale': list(C.SCALE),
            'window_days': C.HISTORY_WINDOW_DAYS, 'max_days': max_days}


def _day_dict(r):
    d = {'date': r[C.DATE_COL], 'fatigue': r[C.TODAY], 'sleep_hours': r['sleep_hours'], 'steps': r['walk_total_steps'],
         'stress': r['stress']}
    for c in SENSOR_COLUMNS:
        d[c] = r[c]
    return d


def build_rows(days, prior):
    """One row per person x day: features (runtime.build_features with the history up to that day)
    + target (tomorrow's fatigue) + meta columns. Rows without tomorrow are kept (target NaN) and
    removed by the caller when training."""
    w = days.attrs['weather']
    w_rows = w.to_dict('index')
    history = history_params(prior)
    rows = []
    for uid, g in days.groupby(C.ID_COL, sort=False):
        hist = []
        for _, r in g.iterrows():
            hist.append(_day_dict(r))
            date = r[C.DATE_COL]
            tomorrow = (pd.Timestamp(date) + pd.Timedelta(days=1)).strftime('%Y-%m-%d')
            f = build_features(hist, history, w_rows.get(date), w_rows.get(tomorrow))
            f.update({C.ID_COL: uid, C.DATE_COL: date, 'patient': r['patient'], 'day_index': len(hist),
                      'target': r[C.TARGET], 'target_max': r['fatigue_tomorrow_max'], 'today': r[C.TODAY],
                      'spike_label': r[C.SPIKE_LABEL]})
            rows.append(f)
    out = pd.DataFrame(rows)
    for c in out.columns:
        if c not in (C.ID_COL, C.DATE_COL):
            out[c] = pd.to_numeric(out[c], errors='coerce')
    return out


def event_labels(rows):
    """{event: 0/1 array} from the target, for the rows with a target."""
    y = rows['target'].to_numpy()
    out = {}
    for name, e in C.EVENTS.items():
        cut = e['cut'] if e['kind'] == 'absolute' else rows['base'].to_numpy() + e['cut']
        out[name] = (y >= cut).astype(int)
    return out


def group_folds(ids, folds, seed):
    """Fold number per row, all the days of one person in the same fold."""
    people = np.array(sorted(set(ids)))
    perm = np.random.default_rng(seed).permutation(people)
    fold = {p: i % folds for i, p in enumerate(perm)}
    return np.array([fold[i] for i in ids])


def group_holdout(ids, fraction, seed):
    """(train_mask, val_mask) by person."""
    people = np.array(sorted(set(ids)))
    rng = np.random.default_rng(seed)
    val_people = set(rng.choice(people, max(1, int(round(len(people) * fraction))), replace=False))
    val = np.array([i in val_people for i in ids])
    return ~val, val
