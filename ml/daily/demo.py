"""What the app would show, day by day, for one patient of the study (needs ml.daily.train first).

    ml/.venv/bin/python -m ml.daily.demo [user_id]

Each evening: tomorrow's expected fatigue, the probabilities, the top reasons and the alerts.
Next day: the real report goes into the personal adapter. Shows the same data the app has
(fatigue, sleep, steps, weather of the city), not the wristband extras.
"""
import sys

import pandas as pd

from ml.daily import config as C
from ml.daily import data as D
from app.prediction.runtime import DailyModel, PersonalAdapter, alerts, with_features


def main(user=None):
    model = DailyModel.load(C.MODEL_FILE)
    days = D.load()
    pats = days[days['patient'] == 1]
    user = user or pats[C.ID_COL].iloc[0]
    g = days[days[C.ID_COL] == user]
    w = days.attrs['weather'].to_dict('index')
    adapter = PersonalAdapter.new(model)
    hist, last = [], None
    print(f'patient {user}: {len(g)} days\n')
    for _, r in g.iterrows():
        today = D._day_dict(r)
        today = {k: today[k] for k in ('date', 'fatigue', 'sleep_hours', 'steps')}    # what the app collects
        if last is not None and last['date_tomorrow'] == today['date']:
            adapter.observe(last, today['fatigue'])
            print(f"   real: {today['fatigue']:.1f}  (predicted {last['expected']:.1f})\n")
        hist.append(today)
        tom = (pd.Timestamp(today['date']) + pd.Timedelta(days=1)).strftime('%Y-%m-%d')
        wt, wm = w.get(today['date']), w.get(tom)
        pred = adapter.adjust(with_features(model, hist, wt, wm), model.events)
        reasons = ', '.join(f"{e['group']} {e['points']:+.2f}" for e in model.explain(hist, wt, wm, top=3))
        codes = [a['code'] for a in alerts(pred, model.spec['alerts'], weather_today=wt, weather_tomorrow=wm)]
        print(f"{today['date']}  today {today['fatigue']:.1f}  sleep {today['sleep_hours'] or float('nan'):.1f} h  "
              f"tomorrow {wm['t_max']:.0f} °C")
        print(f"   tomorrow: {pred['expected']:.1f} ± {pred['sd']:.1f}  (usual {pred['usual']:.1f})  "
              f"P(high) {pred['p']['high']:.0%}  P(worse than usual) {pred['p']['worse']:.0%}")
        print(f'   why: {reasons}')
        if codes:
            print(f'   alerts: {codes}')
        pred['date_tomorrow'] = tom
        last = pred
    print('personal sensitivities learned:', last['personal'])


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else None)
