"""Data for the Evolution screen: no UI here, so it can be tested and reused (professional summary...).

    rows, is_demo = load_history(days=30)       # daily_log rows, oldest first (or the demo patient)
    fc = forecasts(rows, is_demo)               # {'2026-12-12': 5.4, ...} expected fatigue for each day
    stats = summarize(rows, fc, days=14)

The forecast line is what the patient was actually shown on the home screen: the `predictions` table,
written by app/prediction/service.py (with the personal sensitivities). Only the demo patient, who has
no stored predictions, gets them computed with the same model (walk-forward: the prediction for day D
only uses the days before D). Dates follow the patient's day (service.today(): it starts at 4 a.m.).
"""
import datetime
import json
import statistics
from collections import Counter

from app.config import DEMO_PATIENT_FILE
from app.db_manager import Database
from app.prediction import service


def high_fatigue_cut():
    """The model's "high fatigue" threshold (same event as the home card), for the chart line."""
    return service.get_model().events['high']['cut']


# ------------------------------------------------------------------ history

def demo_history(today=None):
    """Fictitious patient (app/demo/demo_patient.json) with its last day on `today`."""
    today = today or service.today()
    with open(DEMO_PATIENT_FILE, encoding='utf-8') as f:
        days = json.load(f)['days']
    last = days[-1]['day']
    return [
        {'date': (today - datetime.timedelta(days=last - d['day'])).isoformat(),
         'fatigue': d['fatigue'], 'sleep_hours': d['sleep_hours'], 'steps': d['steps']}
        for d in days
    ]


def load_history(days=30, today=None):
    """(rows, is_demo). Real rows of daily_log of the last `days` days; if the patient has not
    logged any fatigue yet, the demo patient, so the screen is never empty."""
    today = today or service.today()
    start = (today - datetime.timedelta(days=days - 1)).isoformat()
    rows = Database.get_rows('daily_log', start=start, end=today.isoformat())
    if any(r.get('fatigue') is not None for r in rows):
        return rows, False
    return [r for r in demo_history(today) if r['date'] >= start], True


# ------------------------------------------------------------------ forecasts

def forecasts(rows, is_demo=False):
    """{target_date: expected fatigue 1..10} for the days of `rows` and the day after the last one."""
    if not rows:
        return {}
    first = rows[0]['date']
    last = (datetime.date.fromisoformat(rows[-1]['date']) + datetime.timedelta(days=1)).isoformat()
    if not is_demo:
        return {r['date']: r['expected'] for r in Database.get_rows('predictions', start=first, end=last)
                if r['expected'] is not None}
    model = service.get_model()
    logged = [r for r in rows if r.get('fatigue') is not None]
    out = {}
    for i, row in enumerate(logged):
        target = (datetime.date.fromisoformat(row['date']) + datetime.timedelta(days=1)).isoformat()
        out[target] = model.predict(logged[:i + 1])['expected']      # made at the end of `row`'s day
    return out


# ------------------------------------------------------------------ summary

def summarize(rows, fc, days):
    """Numbers for the tiles. Anything that cannot be computed is None."""
    values = [(r['date'], r['fatigue']) for r in rows if r.get('fatigue') is not None]
    if not values:
        return {'mean': None, 'trend': None, 'peak': None, 'peak_date': None}
    nums = [v for _, v in values]
    peak_date, peak = max(values, key=lambda x: x[1])
    recent, before = nums[-7:], nums[:-7]
    enough = len(recent) >= 3 and len(before) >= 3
    recent_mean = sum(recent) / len(recent) if enough else None
    before_mean = sum(before) / len(before) if enough else None
    return {'mean': sum(nums) / len(nums), 'trend': recent_mean - before_mean if enough else None,
            'peak': peak, 'peak_date': peak_date,
            # the ingredients, to explain each number to the patient
            'total': sum(nums), 'n': len(nums), 'first_date': values[0][0], 'last_date': values[-1][0],
            'recent_mean': recent_mean, 'before_mean': before_mean,
            'peak_dates': [d for d, v in values if v == peak]}


# ------------------------------------------------------------------ clinical summary

MIN_GROUP = 5   # days needed in each group before comparing them


def clinical_summary(rows, fc, days, cut=None):
    """Numbers for the clinician view. `rows` are already limited to the period; None = not computable.
    A "high" day is fatigue >= cut; a streak counts consecutive calendar days."""
    logged = [r for r in rows if r.get('fatigue') is not None]
    nums = [r['fatigue'] for r in logged]
    high = streak = run = 0
    previous = None
    for r in logged:
        day = datetime.date.fromisoformat(r['date'])
        if cut is not None and r['fatigue'] >= cut:
            high += 1
            run = run + 1 if run and (day - previous).days == 1 else 1
        else:
            run = 0
        streak, previous = max(streak, run), day
    errors = [abs(fc[r['date']] - r['fatigue']) for r in logged if r['date'] in fc]

    def mean(values):
        values = [v for v in values if v is not None]
        return sum(values) / len(values) if values else None

    # 'none' is the diary's "no symptoms" answer, not a symptom
    symptoms = [[k.strip() for k in (r.get('symptoms') or '').split(',') if k.strip() not in ('', 'none')]
                for r in rows]

    return {
        'logged': len(nums), 'days': days,
        'mean': mean(nums), 'min': min(nums, default=None), 'max': max(nums, default=None),
        'sd': statistics.stdev(nums) if len(nums) > 1 else None,
        'trend': summarize(rows, fc, days)['trend'],
        'high': high if cut is not None and nums else None,
        'streak': streak if cut is not None and nums else None,
        'sleep': mean(r.get('sleep_hours') for r in rows),
        'stress': mean(r.get('stress') for r in rows),
        'activity': mean(r.get('activity') for r in rows),
        'quality': mean(r.get('sleep_quality') for r in rows),
        'symptom_days': sum(bool(keys) for keys in symptoms),
        'over_24h': sum(bool(r.get('symptoms_over_24h')) for r in rows),
        'symptoms': Counter(k for keys in symptoms for k in keys),
        'error': mean(errors),
    }


def patterns(rows):
    """Fatigue on the patient's lower vs higher days of sleep and stress (same day) and activity (day before),
    split at the personal median. These are associations, not proven causes."""
    by_date = {r['date']: r for r in rows}
    out = []
    for key, lag in (('sleep_hours', 0), ('stress', 0), ('activity', 1)):
        pairs = []
        for r in rows:
            source = by_date.get((datetime.date.fromisoformat(r['date']) - datetime.timedelta(days=lag)).isoformat())
            if r.get('fatigue') is not None and source and source.get(key) is not None:
                pairs.append((source[key], r['fatigue']))
        if not pairs:
            out.append({'key': key, 'enough': False})
            continue
        cut = statistics.median(x for x, _ in pairs)
        low = [f for x, f in pairs if x <= cut]
        top = [f for x, f in pairs if x > cut]
        if min(len(low), len(top)) < MIN_GROUP:
            out.append({'key': key, 'enough': False})
            continue
        out.append({'key': key, 'enough': True, 'cut': cut, 'n_low': len(low), 'n_high': len(top),
                    'low': sum(low) / len(low), 'high': sum(top) / len(top)})
    return out


def latest_prediction(today):
    """The newest stored forecast (for tomorrow, else today) with its reasons, or None. Read only."""
    rows = Database.get_rows('predictions', start=today.isoformat(),
                             end=(today + datetime.timedelta(days=1)).isoformat())
    if not rows:
        return None
    row = rows[-1]
    return {**row, 'reasons': json.loads(row.get('reasons') or '[]')}
