"""Walk-through of what the app will do with the exported model (numpy only, no torch needed).

    ml/.venv/bin/python -m ml.demo
"""
import json

from ml.fatigue.config import GROUP_LABELS
from ml.train import MODEL_FILE
from ml.fatigue.runtime import FatigueModel, PersonalAdapter, alerts, month_features


def show(title, pred):
    p = pred['p']['total']
    print(f"  {title}: expected total {pred['expected']['total']} ± {pred['sd']['total']}  "
          f"P(mild) {p['mild']:.0%}  P(moderate) {p['moderate']:.0%}  P(severe) {p['severe']:.0%}")


def main():
    model = FatigueModel.load(MODEL_FILE)

    # 1. New user: the profile form of the app (a field left out = typical patient)
    no = 0
    profile = {
        'edat': 45, 'dona': 1, 'anys_des_EM': 12, 'anys_des_ED': 10, 'retard_diagnostic': 2, 'edss_visita': 4.0,
        'ms_rrms': no, 'ms_spms': 1, 'ms_ppms': no, 'ms_encephalitis': no, 'progressiva': 1,
        'dmt_qualsevol': 1, 'dmt_anticd20': 1, 'dmt_natalizumab': no, 'dmt_s1p': no, 'dmt_fumarat': no,
        'dmt_ahsct': no, 'dmt_altres': no,
        'med_antidepressiu': 1, 'med_suplement': 1, 'med_cardiovascular': no, 'med_altres': no,
        'med_influeix_hrv': no, 'n_medicaments_actius': 4,
        **month_features(5),                  # season: month of the prediction (May)
    }
    pred = model.predict(profile)
    print('1. New user (population model)')
    show('prediction', pred)
    print(f"  missing inputs filled with a typical patient: {len(pred['missing'])}")

    print('\n2. Why: factors associated with the prediction (compared with a typical patient; not causes)')
    for e in model.explain(profile, top=4):
        print(f"  {GROUP_LABELS.get(e['group'], e['group']):32s} {e['points']:+5.1f} points  {e['p']:+6.1%} P(moderate)")

    print('\n3. The patient reports fatigue several times: the adapter learns their own level')
    adapter = PersonalAdapter.new(model)
    for i, observed in enumerate([{'total': 38, 'cognitive': 17, 'motor': 21},
                                  {'total': 41, 'cognitive': 19, 'motor': 22},
                                  {'total': 36, 'cognitive': 16, 'motor': 20}], 1):
        adapter.observe(pred, observed)
        adj = adapter.adjust(pred)
        show(f'after {i} report(s)', adj)
    print(f"  explanation: 'your own pattern' = {adj['personal']['total']['offset']:+.1f} points vs the model")

    print('\n4. Stored in the app DB as JSON and loaded back')
    stored = json.dumps(adapter.to_dict())
    again = PersonalAdapter.from_dict(json.loads(stored))
    print(f'  {len(stored)} bytes, same result: {again.adjust(pred) == adj}')

    print('\n5. Alerts (rules, thresholds to validate with the clinical team)')
    rules = model.spec['alerts']
    cases = {
        'symptoms > 24 h': dict(daily_log={'symptoms_over_24h': 1}),
        'heat tomorrow': dict(weather_today={'t_max': 24}, weather_tomorrow={'t_max': 31}),
    }
    print(f"  population prediction: {alerts(pred, rules)}")
    for name, kw in cases.items():
        print(f'  {name}: {alerts(adj, rules, **kw)}')


if __name__ == '__main__':
    main()
