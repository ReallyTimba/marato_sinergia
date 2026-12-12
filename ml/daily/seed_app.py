"""Fill the app's local database with the real days of one study patient, for development and demos.

    ml/.venv/bin/python -m ml.daily.seed_app                    # first patient, last day = today
    ml/.venv/bin/python -m ml.daily.seed_app --user arosio --until yesterday
    venv/bin/python -m ml.daily.seed_app --fictitious           # the fictitious patient: app venv, no study data
    FLET_APP_STORAGE_DATA=/tmp/demo ml/.venv/bin/python -m ml.daily.seed_app    # another database

- --fictitious uses app/demo/demo_patient.json (generated, not a real person: see make_demo_patient.py), so
  it works without data/ (which is not in git) and is the one to use for screenshots and public demos.
- Dates are shifted so the patient's last day is today (the card shows tomorrow) or yesterday (the card
  shows today's prediction, made yesterday evening).
- Only what the app's daily log collects: fatigue (1-10, rounded) and hours slept.
- The app's own prediction service is replayed day by day, so the stored predictions and the personal
  sensitivities are exactly what the app would have produced.
- Weather is not written: the app downloads the real weather of the user's city when it starts.
- Refuses to touch a database that already has a daily log, unless --replace (which first deletes the
  personal data, like the button in Settings).
- The health data is encrypted: the script uses the development key file next to the database
  (app/encryption.py). If the app already encrypted that database with its secure-storage key, the script
  refuses unless --replace; the app then picks the script's key up at its next start.
"""
import argparse
import datetime
import math

from app import encryption
from app.db_manager import Database
from ml.daily import config as C


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--user', help='user_id of a study patient (default: the first patient)')
    ap.add_argument('--fictitious', action='store_true', help='the fictitious patient of app/demo (no study data)')
    ap.add_argument('--until', choices=('today', 'yesterday'), default='today')
    ap.add_argument('--replace', action='store_true', help='delete the personal data of the app database first')
    args = ap.parse_args()

    Database.initialize()
    try:
        encryption.use_key_file(reset_personal_data=args.replace)
    except RuntimeError as error:
        raise SystemExit(f'{error}\nUse --replace to overwrite it.')
    if Database.get_rows('daily_log') and not args.replace:
        raise SystemExit(f'{Database.DB_FILE} already has a daily log: use --replace to overwrite it.')

    from app.prediction import service     # after initialize(): the service reads the same database

    last = service.today() - datetime.timedelta(days=args.until == 'yesterday')
    if args.fictitious:
        from app.evolution import demo_history
        user = 'the fictitious patient'
        days = [(d['date'], d['fatigue'], d['sleep_hours']) for d in demo_history(last)]
    else:
        from ml.daily import data as D      # pandas: only for the study patients (ml/.venv)
        table = D.load_master()
        patients = table[table['category'] == C.PATIENT_CATEGORY]
        user = args.user or patients[C.ID_COL].iloc[0]
        g = table[table[C.ID_COL] == user]
        if g.empty:
            raise SystemExit(f'unknown user {user!r}; patients: {", ".join(sorted(patients[C.ID_COL].unique()))}')
        shift = last - datetime.date.fromisoformat(g[C.DATE_COL].iloc[-1])
        days = [((datetime.date.fromisoformat(r[C.DATE_COL]) + shift).isoformat(), int(round(r[C.TODAY])),
                 None if math.isnan(r['sleep_hours']) else round(r['sleep_hours'] * 2) / 2)
                for _, r in g.iterrows()]
    for date, fatigue, sleep in days:
        Database.save_day('daily_log', date, fatigue=fatigue, sleep_hours=sleep)
        service.refresh(datetime.date.fromisoformat(date))
    view = service.refresh()
    print(f'{len(days)} days of {user} written to {Database.DB_FILE} (last day {last}).')
    print('card:', {k: view.get(k) for k in ('target', 'expected', 'usual', 'level', 'p_high', 'reasons', 'alerts')})


if __name__ == '__main__':
    main()
