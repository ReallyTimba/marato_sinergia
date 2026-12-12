"""Write app/demo/demo_patient.json: the fictitious example patient (presentation mode, empty Progress tab).

    ml/.venv/bin/python -m ml.daily.make_demo_patient

Two years of daily records, so every card has something to show, the long-term ones included (months,
3-month trend, seasons with two years behind each, heat). Not a real person: generated with the day-to-day
statistics of the wristband study (ml/reports/daily_analysis.md) and a simple story:
  - usual level ~4.5 on the 1-10 scale, day-to-day sd ~1 point, a little persistence from one day to
    the next. Stored as 'level', WITHOUT the season: app/demo_mode.py adds the season by the real calendar
    month when it puts the last day on today (summer harder: heat, Uhthoff phenomenon), so the summer peak
    always falls in summer whatever the day of the presentation;
  - a relapse about 10 months before the last day (three weeks harder, new symptoms lasting more than 24 h,
    a note about calling the clinical team) and a harder week in the last month, then recovery;
  - ~8 % of the days without a record (never in the last month), as a real diary;
  - sleep ~8 h, steps ~5000, stress, activity 0-3, sleep quality 1-5, symptoms on the harder days, notes in
    ca / es / en;
  - a hidden-cost story for the Support tab: weekly physiotherapy and transport, a home adaptation, family
    care hours, a dependency aid still pending, a granted disability certificate, an EQ-5D check-in every
    three months.
'day' runs 0..DAYS-1 (the last one is today in the app); the hidden-cost dates are negative offsets from the
last day. Deterministic (fixed seeds): running it again gives the same file.
"""
import json
import os
import random

from ml.daily import config as C

OUT = os.path.join(C.ROOT, 'app', 'demo', 'demo_patient.json')
DAYS = 730
SEED = 7
USUAL = 4.5
DAY_SD = 0.9
PERSISTENCE = 0.25
HARD_WEEK = range(DAYS - 15, DAYS - 8)     # a harder week in the last month, then recovery
HARD_EXTRA = 1.5
RELAPSE = range(DAYS - 305, DAYS - 284)   # three weeks, about ten months ago
RELAPSE_EXTRA = 1.8
SKIP_RATE = 0.08
KEEP_LAST = 30                            # the last month has every day


def _note(ca, es, en):
    return {'ca': ca, 'es': es, 'en': en}


def main():
    rnd = random.Random(SEED)              # fatigue, sleep, steps
    extra = random.Random(SEED + 1)        # the rest of the daily log
    skip = random.Random(SEED + 2)         # missing days
    days, prev_dev = [], 0.0
    for d in range(DAYS):
        hard = HARD_EXTRA if d in HARD_WEEK else HARD_EXTRA / 2 if d == HARD_WEEK.stop else 0.0
        relapse = RELAPSE_EXTRA if d in RELAPSE else 0.0
        dev = PERSISTENCE * prev_dev + rnd.gauss(0, DAY_SD)
        prev_dev = dev
        load = hard + relapse
        day = {
            'day': d,
            'level': round(USUAL + load + dev, 2),
            'sleep_hours': round(min(11, max(5, rnd.gauss(8.0, 0.8) - 0.3 * load)) * 2) / 2,
            'steps': int(max(300, rnd.gauss(5200, 1500) - 1000 * load)),
        }
        strain = min(1.0, load / HARD_EXTRA)
        day['stress'] = int(min(10, max(0, round(extra.gauss(3 + 3 * strain, 1.3)))))
        day['activity'] = int(min(3, max(0, round(extra.gauss(1.6 - 1.0 * strain, 0.6)))))
        day['sleep_quality'] = int(min(5, max(1, round(extra.gauss(3.6 - 1.2 * strain, 0.6)))))
        if relapse:
            day['symptoms'] = extra.choice(['vision', 'walking', 'vision,walking', 'numbness,walking'])
            day['symptoms_over_24h'] = 1 if d - RELAPSE.start < 4 else 0
        elif hard and extra.random() < 0.6:
            day['symptoms'] = extra.choice(['numbness', 'cognition', 'numbness,cognition', 'balance'])
            day['symptoms_over_24h'] = 0
        elif extra.random() < 0.06:
            day['symptoms'] = extra.choice(['numbness', 'pain', 'spasticity', 'bladder'])
        else:
            day['symptoms'] = 'none'
        if d < DAYS - KEEP_LAST and d not in RELAPSE and skip.random() < SKIP_RATE:
            day['skip'] = True             # no record that day
        days.append(day)

    notes = {
        RELAPSE.start: _note('Visió borrosa i em costa caminar des d\'ahir. He trucat a l\'equip clínic.',
                             'Visión borrosa y me cuesta caminar desde ayer. He llamado al equipo clínico.',
                             'Blurred vision and walking is hard since yesterday. I called the clinical team.'),
        RELAPSE.start + 6: _note('Tractament de corticoides, repòs a casa.', 'Tratamiento con corticoides, reposo en casa.',
                                 'Steroid treatment, resting at home.'),
        RELAPSE.stop + 10: _note('Gairebé com abans del brot.', 'Casi como antes del brote.',
                                 'Almost as before the relapse.'),
        DAYS - 380: _note('Onada de calor: no he sortit de casa.', 'Ola de calor: no he salido de casa.',
                          'Heat wave: I did not go out.'),
        HARD_WEEK.start: _note('Setmana dura a la feina, poc descans.', 'Semana dura en el trabajo, poco descanso.',
                               'Hard week at work, little rest.'),
        HARD_WEEK.stop + 2: _note('Sessió de fisio i passeig curt: millor.', 'Sesión de fisio y paseo corto: mejor.',
                                  'Physio session and a short walk: better.'),
    }
    for d, note in notes.items():
        days[d]['note'] = note
        days[d].pop('skip', None)

    eq5d = [(-720, (1, 1, 1, 2, 1)), (-630, (1, 1, 2, 2, 1)), (-540, (1, 1, 2, 2, 2)), (-450, (1, 1, 1, 2, 1)),
            (-300, (2, 2, 3, 2, 3)), (-270, (2, 1, 3, 2, 2)), (-180, (1, 1, 2, 2, 1)), (-90, (2, 1, 2, 2, 1)),
            (-1, (2, 1, 3, 2, 2))]
    dims = ('mobility', 'self_care', 'usual_activities', 'pain', 'anxiety')
    costs = {
        'expenses': (
            [{'day': -d, 'category': 'therapy', 'amount': 45.0,
              'description': _note('Fisioteràpia', 'Fisioterapia', 'Physiotherapy')} for d in (27, 20, 13, 6)]
            + [{'day': -d, 'category': 'transport', 'amount': 8.4,
                'description': _note('Taxi a la fisio', 'Taxi a la fisio', 'Taxi to physio')} for d in (27, 20, 13, 6)]
            + [{'day': -18, 'category': 'adaptation', 'amount': 185.0,
                'description': _note('Barres al bany', 'Barras en el baño', 'Bathroom grab bars')},
               {'day': -10, 'category': 'other', 'amount': 12.3,
                'description': _note('Copagament de medicació', 'Copago de medicación', 'Medication co-payment')}]
            + [{'day': -d, 'category': 'care', 'amount': 0.0, 'hours': h,
                'description': _note('Ajuda de la família', 'Ayuda de la familia', 'Help from family')}
               for d, h in ((26, 6.0), (19, 8.0), (12, 10.0), (5, 6.0))]
        ),
        'aids': [
            {'type': 'dependency', 'applied_day': -95, 'status': 'pending',
             'name': _note('Grau de dependència', 'Grado de dependencia', 'Dependency grade')},
            {'type': 'disability', 'applied_day': -240, 'resolved_day': -40, 'status': 'granted',
             'name': _note('Certificat de discapacitat', 'Certificado de discapacidad', 'Disability certificate')},
        ],
        'eq5d': [{'day': d, 'scores': dict(zip(dims, s))} for d, s in eq5d],
    }
    data = {
        'description': ('Fictitious patient (not a real person), generated by ml/daily/make_demo_patient.py: two years '
                        'of daily log with the day-to-day statistics of the wristband study, a relapse ten months '
                        'ago and a harder week in the last month. "level" is the fatigue before the season, which '
                        'app/demo_mode.py adds by the real calendar month.'),
        'days': days,
        'costs': costs,
    }
    with open(OUT, 'w', encoding='utf-8') as f:     # one day per line: readable, and a small diff
        f.write('{\n "description": ' + json.dumps(data['description']) + ',\n "days": [\n')
        f.write(',\n'.join('  ' + json.dumps(d, ensure_ascii=False) for d in days))
        f.write('\n ],\n "costs": ' + json.dumps(costs, ensure_ascii=False, indent=1).replace('\n', '\n ') + '\n}\n')
    logged = sum(not d.get('skip') for d in days)
    print(f'{DAYS} days ({logged} with a record) -> {OUT}')


if __name__ == '__main__':
    main()
