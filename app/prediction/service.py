"""Prediction for the home screen: local database -> next-day model -> a plain dict for the UI.

    view = service.refresh()        # call it in a worker thread: asyncio.to_thread(service.refresh)

Works offline (only local data) and is cheap: three small queries and a few milliseconds of pure
Python, so it can run after every daily-log save. What it does:
  1. learns the patient's personal sensitivities again from the stored (prediction, reported fatigue)
     pairs: no adapter state to keep in sync, and edits of past days are taken into account;
  2. predicts tomorrow from the daily log (+ weather of today and tomorrow, if the user allowed it),
     stores it in the `predictions` table (only when something changed);
  3. returns what the card must show: tomorrow's prediction, or today's (made yesterday evening)
     while today has not been logged yet.
"""
import datetime
import json
import threading

from app.config import DAY_START_HOUR
from app.db_manager import Database
from app.prediction.runtime import DailyModel, PersonalAdapter, alerts, with_features

ADAPTER_DAYS = 365          # personal sensitivities are learned from the last year of days
REASON_MIN_POINTS = 0.1     # contributions smaller than this (fatigue points) are not shown as reasons
MAX_REASONS = 3
RELAPSE = {'code': 'possible_relapse', 'level': 'refer', 'params': {}}

_model = None
_model_lock = threading.Lock()


def get_model():
    """The model, loaded once (lazily: nothing is read until the first prediction)."""
    global _model
    with _model_lock:
        if _model is None:
            _model = DailyModel.load()
    return _model


def today(now=None):
    """The patient's current day: before DAY_START_HOUR it is still yesterday (same rule as the log screen)."""
    now = now or datetime.datetime.now()
    return (now - datetime.timedelta(hours=DAY_START_HOUR)).date()


def _iso(d):
    return d.isoformat()


def _adapter(model, stored, reported, until):
    """Personal sensitivities from every past day (up to `until`) that has both a prediction and a report."""
    adapter = PersonalAdapter.new(model)
    for date in sorted(stored):
        row = stored[date]
        if date <= until and date in reported and row['phi'] and row['population_sd']:
            adapter.observe_phi(json.loads(row['phi']), row['population_expected'], row['population_sd'],
                                reported[date])
    return adapter


def _reasons(model, pred):
    """What moves the prediction away from the usual level, largest first, as translation keys:
    'fatigue_today_up', 'heat_down'... The usual level itself is shown separately."""
    out = []
    for e in model.explain_features(pred['features']):
        if e['group'] != 'usual_level' and abs(e['points']) >= REASON_MIN_POINTS:
            out.append({'key': f"{e['group']}_{e['direction']}", 'points': e['points']})
    for name, effect in (pred.get('personal') or {}).get('effects', {}).items():
        if abs(effect) >= REASON_MIN_POINTS:
            out.append({'key': f"{name}_{'up' if effect > 0 else 'down'}", 'points': effect})
    out.sort(key=lambda r: -abs(r['points']))
    return out[:MAX_REASONS]


def _row(pred, made_on, reasons, alert_list, model):
    return {
        'made_on': made_on,
        'expected': pred['expected'],
        'sd': pred['sd'],
        'usual': pred['usual'],
        'p_high': pred['p']['high'],
        'p_worse': pred['p']['worse'],
        'population_expected': pred['population_expected'],
        'population_sd': pred['population_sd'],
        'phi': json.dumps({k: round(v, 4) for k, v in pred['phi'].items()}, sort_keys=True),
        'reasons': json.dumps(reasons, sort_keys=True),
        'alerts': json.dumps(alert_list, sort_keys=True),
        'days': pred['days'],
        'model_version': model.version,
    }


def _changed(old, new):
    if old is None:
        return True
    for k, v in new.items():
        o = old.get(k)
        if isinstance(v, float) and isinstance(o, (int, float)):
            if abs(v - o) > 1e-9:
                return True
        elif o != v:
            return True
    return False


def _view(target, date, row, rules):
    p_high = row['p_high']
    level = ('high' if p_high >= rules['high_probability']
             else 'moderate' if p_high >= rules['moderate_probability'] else 'low')
    return {
        'state': 'ready',
        'target': target,                       # 'tomorrow' or 'today' (made yesterday)
        'date': date,
        'expected': row['expected'],
        'usual': row['usual'],
        'diff': round(row['expected'] - row['usual'], 2),
        'sd': row['sd'],
        'p_high': p_high,
        'p_worse': row['p_worse'],
        'level': level,                         # from P(high): low / moderate / high
        'reasons': json.loads(row['reasons'] or '[]'),
        'alerts': json.loads(row['alerts'] or '[]'),
        'days': row['days'],
        'min_days': rules['min_days'],
        'learning': row['days'] < rules['min_days'],
    }


def refresh(day=None):
    """Compute and store tomorrow's prediction; return the view for the card.
    {'state': 'empty', 'alerts': [...]} when there is nothing recent to predict from."""
    model = get_model()
    rules = model.spec['alerts']
    day = day or today()
    t_iso, tom_iso = _iso(day), _iso(day + datetime.timedelta(days=1))
    first = _iso(day - datetime.timedelta(days=ADAPTER_DAYS))

    log = Database.get_rows('daily_log', start=first, end=t_iso)
    stored = {r['date']: r for r in Database.get_rows('predictions', start=first, end=tom_iso)}
    weather = {r['date']: r for r in Database.get_rows('daily_weather', start=t_iso, end=tom_iso)}
    reported = {r['date']: r['fatigue'] for r in log if r['fatigue'] is not None}

    today_row = log[-1] if log and log[-1]['date'] == t_iso else None
    # A symptom lasting more than 24 h must reach the patient at once, whatever else is shown.
    relapse = [RELAPSE] if today_row and today_row.get('symptoms_over_24h') else []

    window_first = _iso(day - datetime.timedelta(days=model.history['window_days'] - 1))
    recent = [r for r in log if r['date'] >= window_first]
    if not any(r['date'] in reported for r in recent):
        return {'state': 'empty', 'alerts': relapse}

    days = recent if today_row else recent + [{'date': t_iso}]    # the model needs today as the last day
    adapter = _adapter(model, stored, reported, t_iso)
    pred = adapter.adjust(with_features(model, days, weather.get(t_iso), weather.get(tom_iso)), model.events)
    reasons = _reasons(model, pred)
    alert_list = alerts(pred, rules, daily_log=today_row,
                        weather_today=weather.get(t_iso), weather_tomorrow=weather.get(tom_iso))
    row = _row(pred, t_iso, reasons, alert_list, model)
    if _changed(stored.get(tom_iso), row):
        Database.save_day('predictions', tom_iso, **row)

    if t_iso not in reported and t_iso in stored:
        view = _view('today', t_iso, stored[t_iso], rules)
        if relapse and not any(a['code'] == 'possible_relapse' for a in view['alerts']):
            view['alerts'].insert(0, RELAPSE)
        return view
    return _view('tomorrow', tom_iso, row, rules)


def replay(start, end):
    """Write the predictions refresh() would have stored evening after evening from `start` to `end`
    (dates, inclusive), for a history imported in one go (the example patient). Same features, model,
    personal adapter, reasons and alerts as refresh(), but the log and the weather are read once, the adapter
    learns day by day and everything is written in one transaction. Days already stored before `start` count
    for the adapter, as in refresh(); keep end - start under ADAPTER_DAYS for the same result.
    Returns how many predictions were written."""
    model = get_model()
    rules = model.spec['alerts']
    first = _iso(start - datetime.timedelta(days=ADAPTER_DAYS))
    stop = end + datetime.timedelta(days=1)
    log = {r['date']: r for r in Database.get_rows('daily_log', start=first, end=_iso(end))}
    weather = {r['date']: r for r in Database.get_rows('daily_weather', start=_iso(start), end=_iso(stop))}
    stored = {r['date']: r for r in Database.get_rows('predictions', start=first, end=_iso(stop))}
    reported = {d: r['fatigue'] for d, r in log.items() if r['fatigue'] is not None}
    adapter = _adapter(model, stored, reported, _iso(start - datetime.timedelta(days=1)))
    window = model.history['window_days']
    rows = {}
    day = start
    while day <= end:
        t_iso, tom_iso = _iso(day), _iso(day + datetime.timedelta(days=1))
        made = rows.get(t_iso) or stored.get(t_iso)          # yesterday's prediction for today: learn from it
        if made and t_iso in reported and made['phi'] and made['population_sd']:
            adapter.observe_phi(json.loads(made['phi']), made['population_expected'], made['population_sd'],
                                reported[t_iso])
        recent = [log[d] for d in (_iso(day - datetime.timedelta(days=k)) for k in range(window - 1, -1, -1))
                  if d in log]
        if any(r['date'] in reported for r in recent):
            today_row = log.get(t_iso)
            days = recent if today_row else recent + [{'date': t_iso}]
            pred = adapter.adjust(with_features(model, days, weather.get(t_iso), weather.get(tom_iso)), model.events)
            alert_list = alerts(pred, rules, daily_log=today_row,
                                weather_today=weather.get(t_iso), weather_tomorrow=weather.get(tom_iso))
            rows[tom_iso] = _row(pred, t_iso, _reasons(model, pred), alert_list, model)
        day += datetime.timedelta(days=1)
    Database.save_days('predictions', [dict(row, date=d) for d, row in rows.items()])
    return len(rows)
