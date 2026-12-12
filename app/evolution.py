"""Data for the Evolution screen: no UI here, so it can be tested and reused (professional summary...).

    rows, is_demo = load_history(days=14)       # daily_log rows, oldest first (or the demo patient)
    fc = forecasts(rows)                        # {'2026-12-12': {...}, ...} what the model said for each day
    stats = summarize(rows, fc, days=14)

The forecasts are computed again from the log (walk-forward: the prediction for day D only uses the
days before D), so nothing extra has to be stored and the chart always matches the model. The model
only needs the fatigue history: it works without weather and without the weather consent.
"""
import datetime
import json

from app.config import DAILY_MODEL_FILE, DEMO_PATIENT_FILE
from app.db_manager import Database

_model = None
_model_failed = False


def get_model():
    """DailyModel, or None if numpy / the JSON are not available (the chart then has no forecast line)."""
    global _model, _model_failed
    if _model is None and not _model_failed:
        try:
            from ml.daily.runtime import DailyModel
            _model = DailyModel.load(DAILY_MODEL_FILE)
        except (ImportError, OSError, ValueError):
            _model_failed = True
    return _model


# ------------------------------------------------------------------ history

def demo_history(today=None):
    """Fictitious patient (app/demo/demo_patient.json) with its last day on `today`."""
    today = today or datetime.date.today()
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
    today = today or datetime.date.today()
    start = (today - datetime.timedelta(days=days - 1)).isoformat()
    rows = [r for r in Database.get_rows('daily_log', start=start, end=today.isoformat())]
    if any(r.get('fatigue') is not None for r in rows):
        return rows, False
    return [r for r in demo_history(today) if r['date'] >= start], True


# ------------------------------------------------------------------ forecasts

def forecasts(rows):
    """{target_date: prediction} for every day with a logged day before it, plus tomorrow.
    prediction = DailyModel.predict(): 'expected' (1-10), 'sd', 'usual', 'p' {'high', 'worse'}.
    Empty dict without model or without data."""
    model = get_model()
    logged = [r for r in rows if r.get('fatigue') is not None]
    if model is None or not logged:
        return {}
    out = {}
    for i, row in enumerate(logged):
        pred = model.predict(logged[:i + 1])           # made at the end of day `row`, for the next day
        out[(datetime.date.fromisoformat(row['date']) + datetime.timedelta(days=1)).isoformat()] = pred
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