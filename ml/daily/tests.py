"""Checks of the next-day runtime the app will use. Needs the exported model (run ml.daily.train first).

    ml/.venv/bin/python -m ml.daily.tests
"""
import datetime
import json
import math
import subprocess
import sys

import numpy as np

from ml.daily import config as C
from app.prediction.runtime import DailyModel, PersonalAdapter, alerts, build_features, with_features


def check(name, cond):
    print(f"  {'ok  ' if cond else 'FAIL'} {name}")
    assert cond, name


def history(values, start='2026-06-01', sleep=7.5, steps=5000):
    d0 = datetime.date.fromisoformat(start)
    return [{'date': (d0 + datetime.timedelta(days=i)).isoformat(), 'fatigue': v, 'sleep_hours': sleep, 'steps': steps}
            for i, v in enumerate(values)]


def weather(t_max, pressure=965.0):
    return {'t_max': t_max, 'humidity': 75.0, 'pressure': pressure, 'daylight_hours': 13.0}


def main():
    model = DailyModel.load(C.MODEL_FILE)
    rng = np.random.default_rng(0)
    events = model.spec['events']

    print('population model')
    p = model.predict([{'date': '2026-06-01', 'fatigue': None}])
    check('no reports -> usual level = population mean', abs(p['usual'] - model.history['prior']['mu0']) < 0.01)
    check('no reports -> generic-prediction alert', any(a['code'] == 'prediction_generic'
                                                         for a in alerts(p, model.spec['alerts'])))
    ok = True
    for _ in range(200):
        vals = rng.integers(1, 11, rng.integers(1, 30)).tolist()
        q = model.predict(history(vals, sleep=float(rng.uniform(3, 12)), steps=float(rng.uniform(0, 20000))),
                          weather(rng.uniform(-5, 35)), weather(rng.uniform(-5, 35)))
        ok &= C.SCALE[0] <= q['expected'] <= C.SCALE[1] and all(0 <= v <= 1 for v in q['p'].values()) and q['sd'] > 0
    check('200 random histories -> expected in 1..10, probabilities in 0..1', ok)

    lo = model.predict(history([2] * 10), weather(20), weather(20))
    hi = model.predict(history([7] * 10), weather(20), weather(20))
    check(f"usual level drives tomorrow: 10 days at 2 -> {lo['expected']}, at 7 -> {hi['expected']}",
          lo['expected'] < 3 < 6 < hi['expected'])
    check('P(high) higher for the tired person', hi['p']['high'] > 0.5 > lo['p']['high'])
    n1, n20 = model.predict(history([8])), model.predict(history([8] * 20))
    check(f"usual level shrinks to the population with few days (1 day: {n1['usual']}, 20 days: {n20['usual']})",
          model.history['prior']['mu0'] < n1['usual'] < n20['usual'] < 8)

    print('history window')
    hp = model.history
    recent = history([3] * 10, start='2026-06-21')
    old = history([9] * 20, start='2026-05-01')              # ends 2026-05-20, outside the 28-day window
    check(f"days older than {hp['window_days']} days are ignored (the usual level follows the current state)",
          build_features(old + recent, hp) == build_features(recent, hp))
    long = history([4] * 300)
    f = build_features(long, hp)
    check(f"log_n capped at the training maximum ({hp['max_days']} days): no extrapolation",
          abs(f['log_n'] - math.log(hp['max_days'])) < 1e-12)
    zero = build_features(history([0, 0, 0]), hp)
    check('fatigue values outside 1..10 are clipped (an old 0..10 log cannot break the model)',
          abs(zero['base'] - build_features(history([1, 1, 1]), hp)['base']) < 1e-12)
    code = 'import sys, app.prediction.runtime; print("numpy" in sys.modules)'
    out = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, cwd=C.ROOT).stdout.strip()
    check('the app runtime does not import numpy', out == 'False')

    print('explanations')
    ex = model.explain(history([7] * 10), weather(20), weather(31))
    check('explain returns groups with points and direction', ex and all({'group', 'points', 'direction'} <= set(e) for e in ex))
    usual = [e for e in ex if e['group'] == 'usual_level']
    check(f"a usual level of 7 pushes up ({usual[0]['points'] if usual else None})", usual and usual[0]['points'] > 1)

    print('personal adapter')
    hist = history([4] * 5)
    pred = with_features(model, hist, weather(20), weather(20))
    ad = PersonalAdapter.new(model)
    out = ad.adjust(pred, events)
    check('no observations -> same as the population model', out['expected'] == pred['expected'] and out['p'] == pred['p'])
    # a person whose fatigue rises 1 point per 5 °C above 20 °C (heat-sensitive), 60 days
    for _ in range(60):
        t = float(rng.uniform(10, 32))
        pr = with_features(model, hist, weather(t - 1), weather(t))
        ad.observe(pr, pr['population_expected'] + 1.0 * (t - 20) / 5 + rng.normal(0, 0.5))
    hot = ad.adjust(with_features(model, hist, weather(25), weather(32)), events)
    sens = hot['personal']['sensitivities']['heat']
    check(f'heat-sensitive person: learned heat sensitivity {sens:+.2f} (true +1.00, shrunk by the prior)', 0.4 < sens <= 1.1)
    check(f"and tomorrow at 32 °C is predicted higher ({hot['expected']} vs population {hot['population_expected']})",
          hot['expected'] > hot['population_expected'] + 0.8)
    ad2 = PersonalAdapter.from_dict(json.loads(json.dumps(ad.to_dict())))
    check('JSON round trip gives the same prediction', ad2.adjust(hot, events)['expected'] == hot['expected'])

    print('alerts')
    r = model.spec['alerts']
    a = alerts(hi, r, daily_log={'symptoms_over_24h': 1}, weather_today=weather(22), weather_tomorrow=weather(31))
    codes = {x['code'] for x in a}
    check(f'relapse referral, high risk and heat warning fire: {sorted(codes)}',
          {'possible_relapse', 'fatigue_high_risk', 'heat_warning'} <= codes)
    check('every alert carries its parameters', all('params' in x for x in a))
    print('all checks passed')


if __name__ == '__main__':
    main()
