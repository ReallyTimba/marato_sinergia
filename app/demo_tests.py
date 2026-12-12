"""Checks of the example patient for presentations (app/demo_mode.py), on temporary databases.

    venv/bin/python -m app.demo_tests
"""
import datetime
import hashlib
import os
import tempfile

from app import demo_mode, encryption
from app.db_manager import Database

SECRET = 'real-patient-note-91c2'


def check(name, cond):
    print(f"  {'ok  ' if cond else 'FAIL'} {name}")
    assert cond, name


def file_hash(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def main():
    folder = tempfile.mkdtemp()
    Database.DB_FILE = os.path.join(folder, 'data.db1')
    encryption.KEY_FILE = os.path.join(folder, '.db_key')
    demo_mode.DEMO_DB_FILE = os.path.join(folder, 'demo.db1')
    Database.initialize()
    encryption.use_key_file()
    from app.prediction import service
    today = service.today()

    # the "real" patient: two days, Spanish, Barcelona, only the required consent
    Database.set(lang='es', lang_selected=1, city_set='Barcelona', lat=41.39, lon=2.17, units='metric')
    Database.set_consent('health_data', True)
    for k, fatigue in ((1, 3), (0, 4)):
        Database.save_day('daily_log', (today - datetime.timedelta(days=k)).isoformat(), fatigue=fatigue, note=SECRET)
    real_file, real_cipher = Database.DB_FILE, Database.get_cipher()
    real_hash = file_hash(real_file)

    print('start')
    demo_mode.start()
    check('demo active, on its own database file', demo_mode.active() and Database.DB_FILE == demo_mode.DEMO_DB_FILE)
    check('with its own key (not the real one)', Database.get_cipher() is not real_cipher)
    log = Database.get_rows('daily_log')
    check(f'30 days of daily log, last one today ({len(log)} rows)',
          len(log) == 30 and log[-1]['date'] == today.isoformat())
    check('the whole daily log is filled (stress, activity, sleep quality, symptoms, notes in Spanish)',
          all(r['stress'] is not None and r['activity'] is not None and r['sleep_quality'] is not None for r in log)
          and any(r['symptoms'] not in (None, 'none') for r in log)
          and any(r['note'] and 'Semana dura' in r['note'] for r in log))
    preds = Database.get_rows('predictions')
    check(f'a stored prediction for every day after the first, and tomorrow ({len(preds)})', len(preds) >= 30)
    check('weather for the 30 days and tomorrow', len(Database.get_rows('daily_weather')) == 31)
    exp, aids, eq = Database.get_rows('expenses'), Database.get_rows('aids'), Database.get_rows('eq5d_log')
    check(f'hidden cost: {len(exp)} expenses, {len(aids)} aids, {len(eq)} EQ-5D check-ins',
          len(exp) == 14 and len(aids) == 2 and len(eq) == 2 and any(a['status'] == 'granted' for a in aids))
    check('settings copied from the real database (language, city)',
          Database.get_lang() == 'es' and Database.get('city_set') == 'Barcelona')
    check('every consent on in the demo (it shows every feature)', all(Database.get_consents().values()))
    view = service.refresh(today)
    check(f"home card ready for tomorrow ({view.get('target')}, expected {view.get('expected')})",
          view['state'] == 'ready' and view['target'] == 'tomorrow' and not view['learning'])
    from app import evolution, gamification
    rows, is_demo = evolution.load_history(30)
    check('progress tab shows the example patient with its stored forecasts',
          not is_demo and len(evolution.forecasts(rows, is_demo)) >= 29)
    check('gamification: 30 logged days', gamification.total_logged_days() == 30)
    from app.costs import db_helper
    snap = db_helper.get_costs_snapshot()
    check('costs snapshot computes', snap['expenses_summary'] is not None and snap['aids'])
    check('the real database file was not touched at all', file_hash(real_file) == real_hash)

    print('inside the demo')
    Database.delete_personal_data()
    check('"delete my data" in the demo empties only the demo', file_hash(real_file) == real_hash)
    demo_mode.start()
    check('start() again while active does nothing', Database.DB_FILE == demo_mode.DEMO_DB_FILE)

    print('stop')
    demo_mode.stop()
    check('back to the real database and key', not demo_mode.active() and Database.DB_FILE == real_file
          and Database.get_cipher() is real_cipher)
    real_log = Database.get_rows('daily_log')
    check('real data intact and readable', len(real_log) == 2 and real_log[0]['note'] == SECRET)
    check('demo database deleted', not os.path.exists(demo_mode.DEMO_DB_FILE))
    demo_mode.stop()
    check('stop() when not active does nothing', Database.DB_FILE == real_file)

    print('a failure while loading')
    original = demo_mode.fill
    demo_mode.fill = lambda *a, **k: (_ for _ in ()).throw(RuntimeError('boom'))
    try:
        demo_mode.start()
    except RuntimeError:
        pass
    finally:
        demo_mode.fill = original
    check('a failed start goes back to the real data', not demo_mode.active() and Database.DB_FILE == real_file
          and Database.get_cipher() is real_cipher and len(Database.get_rows('daily_log')) == 2)

    print('seasonal weather')
    for day, expect in ((datetime.date(2026, 7, 15), True), (datetime.date(2026, 12, 15), False)):
        Database.DB_FILE = os.path.join(tempfile.mkdtemp(), 'season.db1')
        Database.set_cipher(encryption.Cipher.generate())
        Database.initialize()
        demo_mode.fill(today=day, lang='en')
        alerts = [a['code'] for a in service.refresh(day)['alerts']]
        check(f"{day:%B}: heat warning {'shown' if expect else 'not shown'} ({alerts})",
              ('heat_warning' in alerts) == expect)
    Database.DB_FILE, _ = real_file, Database.set_cipher(real_cipher)
    print('all checks passed')


if __name__ == '__main__':
    main()
