"""Fill the app's local database with the real days of one study patient, for development and demos.

    ml/.venv/bin/python -m ml.daily.seed_app                    # first patient, last day = today
    ml/.venv/bin/python -m ml.daily.seed_app --user arosio --until yesterday
    FLET_APP_STORAGE_DATA=/tmp/demo ml/.venv/bin/python -m ml.daily.seed_app    # another database

- Dates are shifted so the patient's last day is today (the card shows tomorrow) or yesterday (the card
  shows today's prediction, made yesterday evening).
- Only what the app's daily log collects: fatigue (1-10, rounded) and hours slept.
- The app's own prediction service is replayed day by day, so the stored predictions and the personal
  sensitivities are exactly what the app would have produced.
- Weather is not written: the app downloads the real weather of the user's city when it starts.
- Refuses to touch a database that already has a daily log, unless --replace (which first deletes the
  personal data, like the button in Settings).
"""
import argparse
import datetime
import math

from app.db_manager import Database
from ml.daily import config as C
from ml.daily import data as D


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--user', help='user_id of a study patient (default: the first patient)')
    ap.add_argument('--until', choices=('today', 'yesterday'), default='today')
    ap.add_argument('--replace', action='store_true', help='delete the personal data of the app database first')
    args = ap.parse_args()

    Database.initialize()
    if Database.get_rows('daily_log') and not args.replace:
        raise SystemExit(f'{Database.DB_FILE} already has a daily log: use --replace to overwrite it.')
    if args.replace:
        Database.delete_personal_data()

    from app.prediction import service     # after initialize(): the service reads the same database

    days = D.load_tables()
    patients = days[days['category'] == C.PATIENT_CATEGORY]
    user = args.user or patients[C.ID_COL].iloc[0]
    g = days[days[C.ID_COL] == user]
    if g.empty:
        raise SystemExit(f'unknown user {user!r}; patients: {", ".join(sorted(patients[C.ID_COL].unique()))}')

    last = datetime.date.today() - datetime.timedelta(days=args.until == 'yesterday')
    shift = last - datetime.date.fromisoformat(g[C.DATE_COL].iloc[-1])
    for _, r in g.iterrows():
        date = datetime.date.fromisoformat(r[C.DATE_COL]) + shift
        sleep = r['sleep_hours']
        Database.save_day('daily_log', date.isoformat(), fatigue=int(round(r[C.TODAY])),
                          sleep_hours=None if math.isnan(sleep) else round(sleep * 2) / 2)
        service.refresh(date)
    view = service.refresh(datetime.date.today())
    print(f'{len(g)} days of {user} written to {Database.DB_FILE} (last day {last}).')
    print('card:', {k: view.get(k) for k in ('target', 'expected', 'usual', 'level', 'p_high', 'reasons', 'alerts')})


if __name__ == '__main__':
    main()
