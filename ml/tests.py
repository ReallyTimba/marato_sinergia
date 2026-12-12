"""Checks of the runtime the app will use. Needs the exported model (run ml.train first).

    ml/.venv/bin/python -m ml.tests
"""
import json

import numpy as np

from ml.fatigue.runtime import SCALES, FatigueModel, PersonalAdapter, alerts
from ml.train import MODEL_FILE


def check(name, cond):
    print(f"  {'ok  ' if cond else 'FAIL'} {name}")
    assert cond, name


def main():
    model = FatigueModel.load(MODEL_FILE)
    rng = np.random.default_rng(0)

    print('population model')
    pred = model.predict({})
    check('empty profile -> every input without app default reported missing',
          set(pred['missing']) == set(model.features) - set(model.defaults))
    for _ in range(50):
        row = {f: float(rng.normal(model.reference[i], 1 + abs(model.reference[i]) * 0.3))
               for i, f in enumerate(model.features)}
        p = model.predict(row)
        for s in SCALES:
            lo, hi = model.spec['personal']['ranges'][s]
            ok_range = lo <= p['expected'][s] <= hi
            ok_order = p['p'][s]['mild'] >= p['p'][s]['moderate'] >= p['p'][s]['severe']
            if not (ok_range and ok_order):
                break
    check('expected scores inside the scale range', ok_range)
    check('P(mild) >= P(moderate) >= P(severe) always', ok_order)
    e = model.explain({'edss_visita': 7.0})
    check('only given groups are explained', [x['group'] for x in e] == ['disability_edss'])
    check('high EDSS raises expected fatigue', e[0]['points'] > 0)

    print('personal adapter')
    pred = model.predict({'edss_visita': 3.0})
    ad = PersonalAdapter.new(model)
    adj = ad.adjust(pred)
    check('no observations -> same as population', adj['expected'] == pred['expected'])
    check('no observations -> same uncertainty (within 0.2)',
          all(abs(adj['sd'][s] - pred['sd'][s]) <= 0.2 for s in SCALES))
    target = pred['expected']['total'] + 15
    for _ in range(10):
        ad.observe(pred, {'total': target + rng.normal(0, 3)})
    adj = ad.adjust(pred)
    check('after 10 reports follows the patient (+15 points)', abs(adj['expected']['total'] - target) < 4)
    check('and is more certain', adj['sd']['total'] < pred['sd']['total'] / 2)
    check('JSON round trip', PersonalAdapter.from_dict(json.loads(json.dumps(ad.to_dict()))).adjust(pred) == adj)

    # Different people react differently to the same factor: the adapter must learn it per person.
    spec = dict(model.spec['personal'], dynamic_features=['heat'])
    for true_sens in (+4.0, -2.0, 0.0):
        ad = PersonalAdapter(spec)
        for _ in range(60):
            heat = rng.normal()
            ad.observe(pred, {'total': pred['expected']['total'] + 6 + true_sens * heat + rng.normal(0, 3)},
                       dynamic={'heat': heat})
        sens = ad.adjust(pred, dynamic={'heat': 0})['personal']['total']['sensitivities']['heat']
        check(f'learns a personal sensitivity of {true_sens:+.0f} (got {sens:+.2f})', abs(sens - true_sens) < 1.0)

    print('alerts')
    rules = model.spec['alerts']
    check('symptoms > 24 h -> refer to the clinical team',
          alerts(pred, rules, daily_log={'symptoms_over_24h': 1})[0]['code'] == 'possible_relapse')
    heat = alerts(pred, rules, weather_today={'t_max': 20}, weather_tomorrow={'t_max': 28})
    check('+8 °C tomorrow -> heat warning with its reason', any(a['code'] == 'heat_warning' for a in heat))
    print('all checks passed')


if __name__ == '__main__':
    main()
