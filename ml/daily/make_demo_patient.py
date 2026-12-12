"""Write app/demo/demo_patient.json: the fictitious patient the Progress tab shows until the user has data.

    ml/.venv/bin/python -m ml.daily.make_demo_patient

30 days, so every range of the tab (7 / 14 / 30 days) is full. Not a real person: generated with the
day-to-day statistics of the wristband study (ml/reports/daily_analysis.md) and a simple story, so the
screen shows what it is for:
  - usual level ~4.5 on the 1-10 scale, day-to-day sd ~1 point, a little persistence from one day to
    the next (no weekday effect: the screen puts the last day on today, whatever weekday it is);
  - a harder week in the middle (+1.5 points: e.g. a bad week, heat, an infection), then recovery,
    so the trend, the highest day and the forecast line have something to show;
  - sleep ~8 h (shorter on harder days), steps ~5000 (fewer on harder days);
  - the rest of the daily log, from a second random stream (so fatigue and sleep above never change):
    stress, activity 0-3, sleep quality 1-5, a few symptoms in the harder week (never over 24 h) and two
    notes in ca / es / en;
  - a hidden-cost story for the Support tab: weekly physiotherapy and transport, a home adaptation, family
    care hours, a dependency aid still pending and a granted disability certificate, two EQ-5D check-ins.
Dates are offsets from the last day ('day' 0..29 for the log, negative days before the last one for the rest):
app/demo_mode.py puts the last day on today. Deterministic (fixed seeds): running it again gives the same file.
"""
import json
import os
import random

from ml.daily import config as C

OUT = os.path.join(C.ROOT, 'app', 'demo', 'demo_patient.json')
DAYS = 30
SEED = 7
USUAL = 4.5
DAY_SD = 0.9
PERSISTENCE = 0.25
HARD_WEEK = range(15, 22)       # days of the harder week
HARD_EXTRA = 1.5


def main():
    rnd = random.Random(SEED)
    days, prev_dev = [], 0.0
    for d in range(DAYS):
        hard = HARD_EXTRA if d in HARD_WEEK else 0.0
        if d == HARD_WEEK.stop:                      # recovery is gradual
            hard = HARD_EXTRA / 2
        dev = PERSISTENCE * prev_dev + rnd.gauss(0, DAY_SD)
        prev_dev = dev
        level = USUAL + hard + dev
        fatigue = int(min(10, max(1, round(level))))
        sleep = round(min(11, max(5, rnd.gauss(8.0, 0.8) - 0.4 * hard)) * 2) / 2
        steps = int(max(300, rnd.gauss(5200, 1500) - 1200 * hard))
        days.append({'day': d, 'fatigue': fatigue, 'sleep_hours': None if d == 3 else sleep, 'steps': steps})

    extra = random.Random(SEED + 1)                  # second stream: the values above stay the same
    for day in days:
        d = day['day']
        hard = 1.0 if d in HARD_WEEK else 0.5 if d == HARD_WEEK.stop else 0.0
        day['stress'] = int(min(10, max(0, round(extra.gauss(3 + 3 * hard, 1.3)))))
        day['activity'] = int(min(3, max(0, round(extra.gauss(1.6 - 1.0 * hard, 0.6)))))
        day['sleep_quality'] = int(min(5, max(1, round(extra.gauss(3.6 - 1.2 * hard, 0.6)))))
        if hard and extra.random() < 0.6:
            day['symptoms'] = extra.choice(['numbness', 'cognition', 'numbness,cognition', 'balance'])
            day['symptoms_over_24h'] = 0
        else:
            day['symptoms'] = 'none'
    days[HARD_WEEK.start]['note'] = {'ca': 'Setmana dura a la feina, poc descans.',
                                     'es': 'Semana dura en el trabajo, poco descanso.',
                                     'en': 'Hard week at work, little rest.'}
    days[HARD_WEEK.stop + 2]['note'] = {'ca': 'Sessió de fisio i passeig curt: millor.',
                                        'es': 'Sesión de fisio y paseo corto: mejor.',
                                        'en': 'Physio session and a short walk: better.'}

    costs = {
        'expenses': (
            [{'day': -d, 'category': 'therapy', 'amount': 45.0,
              'description': {'ca': 'Fisioteràpia', 'es': 'Fisioterapia', 'en': 'Physiotherapy'}} for d in (27, 20, 13, 6)]
            + [{'day': -d, 'category': 'transport', 'amount': 8.4,
                'description': {'ca': 'Taxi a la fisio', 'es': 'Taxi a la fisio', 'en': 'Taxi to physio'}}
               for d in (27, 20, 13, 6)]
            + [{'day': -18, 'category': 'adaptation', 'amount': 185.0,
                'description': {'ca': 'Barres al bany', 'es': 'Barras en el baño', 'en': 'Bathroom grab bars'}},
               {'day': -10, 'category': 'other', 'amount': 12.3,
                'description': {'ca': 'Copagament de medicació', 'es': 'Copago de medicación',
                                'en': 'Medication co-payment'}}]
            + [{'day': -d, 'category': 'care', 'amount': 0.0, 'hours': h,
                'description': {'ca': 'Ajuda de la família', 'es': 'Ayuda de la familia', 'en': 'Help from family'}}
               for d, h in ((26, 6.0), (19, 8.0), (12, 10.0), (5, 6.0))]
        ),
        'aids': [
            {'type': 'dependency', 'applied_day': -95, 'status': 'pending',
             'name': {'ca': 'Grau de dependència', 'es': 'Grado de dependencia', 'en': 'Dependency grade'}},
            {'type': 'disability', 'applied_day': -240, 'resolved_day': -40, 'status': 'granted',
             'name': {'ca': 'Certificat de discapacitat', 'es': 'Certificado de discapacidad',
                      'en': 'Disability certificate'}},
        ],
        'eq5d': [
            {'day': -60, 'scores': {'mobility': 1, 'self_care': 1, 'usual_activities': 2, 'pain': 2, 'anxiety': 1}},
            {'day': -1, 'scores': {'mobility': 2, 'self_care': 1, 'usual_activities': 3, 'pain': 2, 'anxiety': 2}},
        ],
    }
    data = {
        'description': ('Fictitious patient (not a real person), generated by ml/daily/make_demo_patient.py with '
                        'the day-to-day statistics of the wristband study: usual level ~4.5, day-to-day sd ~1, '
                        'a harder week in the middle and recovery. Shown on the Progress tab until the user '
                        'has logged a fatigue value.'),
        'days': days,
        'costs': costs,
    }
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=1)
        f.write('\n')
    print(f'{DAYS} days -> {OUT}')
    print('fatigue:', ' '.join(str(x['fatigue']) for x in days))


if __name__ == '__main__':
    main()
