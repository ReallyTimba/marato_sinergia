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
    trend = (sum(recent) / len(recent) - sum(before) / len(before)) if len(recent) >= 3 and len(before) >= 3 else None
    return {'mean': sum(nums) / len(nums), 'trend': trend, 'peak': peak, 'peak_date': peak_date}
