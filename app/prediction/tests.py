"""Checks of the prediction service and card on a temporary database (the real one is not touched).

    venv/bin/python -m app.prediction.tests
"""
import datetime
import json
import os
import random
import tempfile
import time

from app.db_manager import Database
from app.encryption import Cipher

Database.DB_FILE = os.path.join(tempfile.mkdtemp(), 'test.db1')
Database.initialize()
Database.set_cipher(Cipher.generate())     # the health tables are encrypted: a throwaway key for the tests

from app.prediction import service                    # noqa: E402  (after the temporary DB is set)
from app.translations import TRANSLATIONS              # noqa: E402

D0 = datetime.date(2026, 6, 1)


def check(name, cond):
    print(f"  {'ok  ' if cond else 'FAIL'} {name}")
    assert cond, name


def day(i):
    return D0 + datetime.timedelta(days=i)


def reset():
    Database.delete_personal_data()


def main():
    rnd = random.Random(0)

    print('states')
    reset()
    v = service.refresh(day(0))
    check('no data -> empty card', v == {'state': 'empty', 'alerts': []})

    Database.save_day('daily_log', day(0).isoformat(), fatigue=5, sleep_hours=7)
    v = service.refresh(day(0))
    check(f"1 day logged -> prediction for tomorrow ({v.get('expected')}), still learning",
          v['state'] == 'ready' and v['target'] == 'tomorrow' and v['date'] == day(1).isoformat() and v['learning'])
    stored = Database.get_rows('predictions')
    check('the prediction is stored for tomorrow', [r['date'] for r in stored] == [day(1).isoformat()])

    v2 = service.refresh(day(1))
    check("next morning, not logged yet -> shows today's prediction made yesterday",
          v2['target'] == 'today' and v2['expected'] == v['expected'])

    Database.save_day('daily_log', day(1).isoformat(), symptoms='vision', symptoms_over_24h=1)
    v3 = service.refresh(day(1))
    check('symptom > 24 h without a fatigue value -> referral shown at once',
          v3['alerts'][0]['code'] == 'possible_relapse')
    reset()
    Database.save_day('daily_log', day(0).isoformat(), symptoms='vision', symptoms_over_24h=1)
    check('... also when there is nothing to predict from',
          service.refresh(day(0))['alerts'][0]['code'] == 'possible_relapse')

    print('old data')
    reset()
    Database.save_day('daily_log', day(0).isoformat(), fatigue=7)
    check('a single report 40 days ago -> empty (the usual level uses the last 28 days)',
          service.refresh(day(40))['state'] == 'empty')

    print('a heat-sensitive patient, 120 days')
    reset()
    temps = {}
    for i in range(121):
        t = 22 + 8 * rnd.uniform(-1, 1)
        temps[i] = t
        Database.save_day('daily_weather', day(i).isoformat(), t_max=t, humidity=70, pressure=965, daylight_hours=14)
    for i in range(120):
        if i > 0:     # fatigue rises 1 point per 5 °C above 20 °C, around a usual level of 4
            f = 4 + (temps[i] - 20) / 5 + rnd.gauss(0, 0.6)
            Database.save_day('daily_log', day(i).isoformat(), fatigue=round(min(10, max(1, f))), sleep_hours=7.5)
        service.refresh(day(i))
    Database.save_day('daily_weather', day(120).isoformat(), t_max=31, humidity=70, pressure=965, daylight_hours=14)
    Database.save_day('daily_weather', day(119).isoformat(), t_max=24, humidity=70, pressure=965, daylight_hours=14)
    v = service.refresh(day(119))
    keys = [r['key'] for r in v['reasons']]
    check(f"hot day ahead (31 °C) -> 'heat_up' among the reasons: {keys}", 'heat_up' in keys)
    check(f"and the heat alert fires: {[a['code'] for a in v['alerts']]}",
          any(a['code'] == 'heat_warning' for a in v['alerts']))

    print('a stress-sensitive patient, 120 days (stress from the daily log, 0-10)')
    reset()
    stress = [rnd.randint(0, 10) for _ in range(121)]
    for i in range(120):
        # tomorrow's fatigue rises 1 point per 2 points of today's stress above 4 (what the model predicts from)
        f = 4 + (stress[i - 1] - 4) / 2 + rnd.gauss(0, 0.6) if i else 4
        Database.save_day('daily_log', day(i).isoformat(), fatigue=round(min(10, max(1, f))), stress=stress[i],
                          activity=1, sleep_hours=7.5)
        service.refresh(day(i))
    Database.save_day('daily_log', day(119).isoformat(), fatigue=4, stress=10, activity=1, sleep_hours=7.5)
    v = service.refresh(day(119))
    keys = [r['key'] for r in v['reasons']]
    check(f"very stressful day -> 'stress_up' among the reasons: {keys}", 'stress_up' in keys)

    print('storage and speed')
    before = {r['date']: r['updated_at'] for r in Database.get_rows('predictions')}
    time.sleep(1.1)
    service.refresh(day(119))
    after = {r['date']: r['updated_at'] for r in Database.get_rows('predictions')}
    check('refresh without changes writes nothing', before == after)
    for i in range(121, 366):
        Database.save_day('daily_log', day(i).isoformat(), fatigue=rnd.randint(2, 7), sleep_hours=7)
    service.refresh(day(300))
    runs = []
    for _ in range(20):
        t0 = time.perf_counter()
        service.refresh(day(365))
        runs.append(time.perf_counter() - t0)
    ms = sorted(runs)[len(runs) // 2] * 1000
    check(f'refresh with a year of data: {ms:.1f} ms (median of 20, this laptop)', ms < 100)
    row = Database.get_rows('predictions')[-1]
    check('stored row has its reasons, alerts and personal factors as JSON',
          all(isinstance(json.loads(row[k]), (list, dict)) for k in ('reasons', 'alerts', 'phi')))
    reset()
    check('delete personal data -> predictions gone, card empty',
          not Database.get_rows('predictions') and service.refresh(day(365))['state'] == 'empty')

    print('patient day')
    check('before 4 a.m. it is still the previous day (same rule as the log screen)',
          service.today(datetime.datetime(2026, 6, 2, 3, 59)) == datetime.date(2026, 6, 1)
          and service.today(datetime.datetime(2026, 6, 2, 4, 0)) == datetime.date(2026, 6, 2))

    print('log screen -> prediction')
    try:
        from app.ui.ui_dailylogger import DailyLogger
    except ImportError:
        print('  (flet not installed: log screen not checked)')
    else:
        class FakeApp:          # what DailyLogger uses of App
            class page:
                @staticmethod
                def update():
                    pass
            requests = []

            def refresh_prediction(self, delay=0.0):
                self.requests.append(delay)

        reset()
        app = FakeApp()
        logger = DailyLogger(app, 'ca')
        logger.refresh()
        logger.fields['fatigue'].value = 7
        logger._on_change()
        row = Database.get_day('daily_log', service.today().isoformat())
        check(f"answer saved at once for the patient's day: fatigue={row['fatigue']}, unanswered sleep={row['sleep_hours']}",
              row['fatigue'] == 7 and row['sleep_hours'] is None and row['stress'] is None)
        check(f'the log asks for a debounced card refresh (delay {app.requests[-1]} s)', app.requests and app.requests[-1] > 0)
        v = service.refresh()
        check('the card then predicts tomorrow from that answer', v['state'] == 'ready' and v['target'] == 'tomorrow')
        logger.fields['symptoms'].value = ['vision']
        logger.fields['symptoms_over_24h'].value = True
        logger._on_change()
        check('symptom > 24 h on the log screen -> referral on the card',
              service.refresh()['alerts'][0]['code'] == 'possible_relapse')
        reset()

    print('evolution screen')
    from app import evolution
    reset()
    today = service.today()
    for k in range(5, -1, -1):
        d = today - datetime.timedelta(days=k)
        Database.save_day('daily_log', d.isoformat(), fatigue=rnd.randint(3, 7), sleep_hours=7)
        service.refresh(d)
    rows, is_demo = evolution.load_history(30)
    fc = evolution.forecasts(rows, is_demo)
    stored = {r['date']: r['expected'] for r in Database.get_rows('predictions')}
    check('real data -> the forecast line is exactly what the home card showed (predictions table)',
          not is_demo and fc == {d: v for d, v in stored.items() if d >= rows[0]['date']})
    check("it includes tomorrow's prediction", (today + datetime.timedelta(days=1)).isoformat() in fc)
    check(f'chart line "high fatigue" = the model\'s cut ({evolution.high_fatigue_cut()})',
          evolution.high_fatigue_cut() == service.get_model().events['high']['cut'])
    reset()
    rows, is_demo = evolution.load_history(30)
    fc = evolution.forecasts(rows, is_demo)
    check(f'no data -> demo patient ({len(rows)} days) with forecasts from the app model, last day = today',
          is_demo and rows[-1]['date'] == today.isoformat() and len(fc) == len(rows))
    try:
        from app.ui.ui_evolution import EvolutionPage
        from app.ui.ui_theme import make_card
    except ImportError as error:
        print(f'  (flet / flet-charts not installed: evolution screen not checked: {error})')
    else:
        class FakeUI:           # what EvolutionPage uses of UIBuilder
            class app:
                class page:
                    @staticmethod
                    def update():
                        pass

            def widget(self, content, **kwargs):
                return make_card(content, **kwargs)

            def small_widget(self, icon, title, value, **kwargs):
                return make_card(value)

        for lang in ('ca', 'es', 'en'):
            page = EvolutionPage(FakeUI(), lang)
            page.refresh()                                   # demo
            page.set_range(7)
        Database.save_day('daily_log', today.isoformat(), fatigue=5, sleep_hours=7)
        service.refresh(today)
        page.refresh()                                       # real data
        check('evolution screen renders demo and real data in ca / es / en, every range', True)

        # clinician view: each note shows the fatigue of its day, coloured as in the day strip
        from app.ui.evolution_visuals import fatigue_color
        cut = evolution.high_fatigue_cut()
        Database.save_day('daily_log', today.isoformat(), fatigue=9, note='Hard day at work')
        Database.save_day('daily_log', (today - datetime.timedelta(days=1)).isoformat(), note='No fatigue logged')
        page.set_view(True)

        def texts(control):
            found = [control.value] if isinstance(getattr(control, 'value', None), str) else []
            for child in (getattr(control, 'controls', None) or []) + [getattr(control, 'content', None)]:
                if child is not None:
                    found += texts(child)
            return found

        def squares(control):
            found = [control.bgcolor] if getattr(control, 'width', None) == 12 and getattr(control, 'bgcolor', None) else []
            for child in (getattr(control, 'controls', None) or []) + [getattr(control, 'content', None)]:
                if child is not None:
                    found += squares(child)
            return found

        notes_card = page.clinician_box.controls[-1]
        words = texts(notes_card)
        i, j = words.index('Hard day at work'), words.index('No fatigue logged')
        check('clinician view: under each note, the fatigue of that day (– when not logged)',
              words[i + 1:i + 3] == [TRANSLATIONS['en']['evolution_day_fatigue'], '9']
              and words[j + 1:j + 3] == [TRANSLATIONS['en']['evolution_day_fatigue'], '–'])
        check('... with the colour of the day strip', squares(notes_card) == [fatigue_color(9, cut), fatigue_color(None, cut)])

        print('colour-blind scheme')
        from app import palette
        from app.ui.evolution_visuals import day_strip
        from app.ui.ui_dailylogger import level_of
        check('both schemes paint the same roles', set(palette.SCHEMES['default']) == set(palette.SCHEMES['colorblind']))
        sims = {   # Machado et al. 2009, full severity, on linear RGB
            'protanopia': ((0.152286, 1.052583, -0.204868), (0.114503, 0.786281, 0.099216), (-0.003882, -0.048116, 1.051998)),
            'deuteranopia': ((0.367322, 0.860646, -0.227968), (0.280085, 0.672501, 0.047413), (-0.011820, 0.042940, 0.968881)),
            'tritanopia': ((1.255528, -0.076749, -0.178779), (-0.078411, 0.930809, 0.147602), (0.004733, 0.691367, 0.303900)),
        }

        def oklab(hex_colour, sim=None):
            rgb = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            rgb = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
            if sim:
                rgb = [min(1, max(0, sum(m * c for m, c in zip(row, rgb)))) for row in sims[sim]]
            lms = [sum(m * c for m, c in zip(row, rgb)) ** (1 / 3) for row in (
                (0.4122214708, 0.5363325363, 0.0514459929), (0.2119034982, 0.6806995451, 0.1073969566),
                (0.0883024619, 0.2817188376, 0.6299787005))]
            return [sum(m * c for m, c in zip(row, lms)) for row in (
                (0.2104542553, 0.7936177850, -0.0040720468), (1.9779984951, -2.4285922050, 0.4505937099),
                (0.0259040371, 0.7827717662, -0.8086757660))]

        def closest(roles, sim):
            colours = [palette.SCHEMES['colorblind'][r] for r in roles] + ['#134E78', '#157D6E']   # + the cards
            pairs = [(a, b) for i, a in enumerate(colours) for b in colours[i + 1:] if not {a, b} <= {'#134E78', '#157D6E'}]
            return min(100 * sum((x - y) ** 2 for x, y in zip(oklab(a, sim), oklab(b, sim))) ** 0.5 for a, b in pairs)
        worst = {sim: round(min(closest(('low', 'mid', 'high'), sim), closest(('good', 'fair', 'warn'), sim)), 1)
                 for sim in sims}
        check(f'colour-blind levels stay apart (OKLab dE >= 15) with every colour blindness {worst}',
              min(worst.values()) >= 15)
        palette.use('colorblind')
        check('the log, the card and the strip take the colour-blind colours',
              level_of('fatigue', 9)[2] == palette.ORANGE and level_of('stress', 0)[2] == palette.BLUE
              and fatigue_color(5, cut) == palette.YELLOW)
        rows = [{'date': (today - datetime.timedelta(days=k)).isoformat(), 'fatigue': f} for k, f in ((2, 2), (1, 5), (0, 9))]
        strip = day_strip(rows, today - datetime.timedelta(days=2), 3, cut, lambda d: None)
        cells = strip.controls[0].controls
        check('high-fatigue days also get a dot (colour is not the only cue)',
              [c.content is not None for c in cells] == [False, False, True])
        for lang in ('ca', 'es', 'en'):
            page = EvolutionPage(FakeUI(), lang)
            page.set_view(True)
            page.refresh()
        check('progress and clinician views render in ca / es / en with the colour-blind scheme', True)
        palette.use('default')
        strip = day_strip(rows, today - datetime.timedelta(days=2), 3, cut, lambda d: None)
        check('default scheme: colours and day strip as before',
              level_of('fatigue', 9)[2] == '#FF8A80' and all(c.content is None for c in strip.controls[0].controls))
        reset()

    print('first days (still learning the usual level)')
    try:
        from app.ui.prediction_card import PredictionCard
        from app.ui.ui_screens import ConsentScreen
    except ImportError:
        print('  (flet not installed: not checked)')
    else:
        reset()
        Database.save_day('daily_log', day(0).isoformat(), fatigue=8)
        v = service.refresh(day(0))
        card = PredictionCard('en', on_log=lambda e: None)
        card.show(v)
        texts = [c.controls[1].value for c in card.items.controls]
        check(f"1 day logged: no 'normal day for you' and no 'more tiring than usual' ({texts})",
              v['learning'] and not card.relative.visible and not any('usual' in x for x in texts))
        for i in range(1, 4):
            Database.save_day('daily_log', day(i).isoformat(), fatigue=5)
            v = service.refresh(day(i))
        card.show(v)
        check('after 3 days the usual level is shown again', not v['learning'] and card.relative.visible)
        reset()

        print('first-launch consent')

        class ConsentApp:
            class page:
                navigation_bar = None

        Database.DB_FILE = os.path.join(tempfile.mkdtemp(), 'consent.db1')
        Database.initialize()
        done = []
        screen = ConsentScreen(ConsentApp(), on_complete=lambda: done.append(1), lang='en')
        screen._save_and_continue(None)
        check('nothing saved before the required switch is on', not done and not any(Database.get_consents().values()))
        screen.consent_switch.value = True
        screen.optional_switches['weather_location'].value = True
        screen._save_and_continue(None)
        c = Database.get_consents()
        check(f'only what was chosen is granted: {c}',
              done and c == {'health_data': True, 'weather_location': True,
                             'share_professional': False, 'research': False})
        check('optional switches start off (opt-in)', all(not sw.value for sw in
              ConsentScreen(ConsentApp(), on_complete=lambda: None, lang='ca').optional_switches.values()))

    print('card')
    try:
        from app.ui.prediction_card import PredictionCard
    except ImportError:
        print('  (flet not installed: card not checked)')
    else:
        Database.save_day('daily_log', day(0).isoformat(), fatigue=6, symptoms_over_24h=1)
        Database.save_day('daily_weather', day(1).isoformat(), t_max=33)
        views = [service.refresh(day(0)), service.refresh(day(1)), {'state': 'empty', 'alerts': []}]
        for lang in ('ca', 'es', 'en'):
            card = PredictionCard(lang, on_log=lambda e: None)
            for view in views:
                card.show(view)
            card.show_unavailable()
        check('card renders every state in ca / es / en', True)
        from app.ui.prediction_card import REASON_ICONS
        model = service.get_model()
        reason_keys = [f'{n}_{d}' for n in model.spec['personal']['dynamic'] for d in ('up', 'down')]
        reason_keys += [f"{g}_{d}" for g in model.groups if g != 'usual_level' for d in ('up', 'down')]
        lacking = [k for k in reason_keys if k not in REASON_ICONS or
                   any(f'pred_reason_{k}' not in TRANSLATIONS[lang] for lang in ('ca', 'es', 'en'))]
        check(f'every reason the model can give has an icon and ca/es/en texts {lacking or ""}', not lacking)
        from app import gamification
        from app.ui.ui_gamification import _two_lines
        bad = [(lang, m) for lang in ('ca', 'es', 'en') for m in gamification.MILESTONES
               if _two_lines(TRANSLATIONS[lang][f'badge_{m}_title']).count('\n') != 1]
        check('every badge name takes exactly two lines in ca / es / en (badges stay in line)', not bad)
        import importlib
        from app.charts.theme import ChartTheme
        heat = importlib.import_module('app.charts.calendar_heatmap')   # the package re-exports the function
        theme = ChartTheme.on_dark()
        column = theme.cell_size + (theme.cell_gap if theme.cell_gap is not None else max(2, theme.cell_size // 6))
        overlaps, missing_starts = [], []
        for lang in ('ca', 'es', 'en'):
            months = TRANSLATIONS[lang]['heatmap_months'].split(',')
            for k in range(366):                       # every possible "today" of a year
                today = datetime.date(2026, 1, 1) + datetime.timedelta(days=k)
                _, start, end = gamification.heatmap_series([], weeks=16, today=today)
                first = start - datetime.timedelta(days=start.weekday())
                n = (end - first).days // 7 + 1
                labels = heat.month_labels(first, n, months, column, theme.label_size)
                cols = sorted(labels)
                for a, b in zip(cols, cols[1:]):
                    if (b - a) * column < len(labels[a]) * theme.label_size * 0.62:
                        overlaps.append((lang, today, labels[a], labels[b]))
                starts = {w for w in range(n) for i in range(7)
                          if (first + datetime.timedelta(weeks=w, days=i)).day == 1}
                if not starts <= set(labels):
                    missing_starts.append((lang, today))
        check(f'calendar month names never overlap, every month start is named {overlaps[:2]}{missing_starts[:2]}',
              not overlaps and not missing_starts)
        missing = [k for k in TRANSLATIONS['en'] if k.startswith('pred_') and
                   any(k not in TRANSLATIONS[lang] for lang in ('ca', 'es'))]
        check('every pred_ text is translated', not missing)

        # a placeholder changed in one language only crashed the home screen in the others
        import string
        from app.costs.texts import COST_TEXTS

        def fields(text):
            return frozenset(f for _, f, _, _ in string.Formatter().parse(text) if f)
        uneven = [key for table in (TRANSLATIONS, COST_TEXTS) for key in table['en']
                  if len({fields(table[lang][key]) for lang in ('ca', 'es', 'en') if key in table[lang]}) > 1]
        check(f'every text has the same {{placeholders}} in ca / es / en {uneven}', not uneven)
        from app.translations import t
        check('a placeholder nobody passes never raises', t('gamification_ring_label', 'ca') and
              t('pred_heat', 'es', wrong=1) is not None)
        from app.ui.ui_gamification import build_gamification_card
        from app.ui.ui_theme import make_card as ring_card

        class RingUI:           # what the ring card uses of UIBuilder
            @staticmethod
            def widget(content, **kwargs):
                return ring_card(content, **kwargs)
        for lang in ('ca', 'es', 'en'):
            for n in (0, 2, 3, 40, 1000):
                build_gamification_card(RingUI(), gamification.progress_summary(n), lang)
        check('the home progress ring builds in ca / es / en, from 0 to every milestone', True)

    print('window size for presentations')
    import flet as ft
    from app import window_presets as wp

    class Window:
        width = height = None
        resizable = True

    def page(platform, web=False):
        return type('Page', (), {'platform': platform, 'web': web, 'window': Window()})()

    check('presets and WxH sizes', wp.size_of('pixel-7') == (412, 915) and wp.size_of('400x850') == (400, 850)
          and wp.size_of('400×850') == (400, 850) and wp.size_of(wp.FREE) is None)
    try:
        wp.size_of('nokia')
        unknown = False
    except ValueError:
        unknown = True
    check('an unknown device is refused', unknown)
    check('--size wins over --device, --fixed is read, Flet arguments are left alone',
          wp.from_command_line(['--device', 'iphone-se', '--size', '420x900', '--fixed', '--other']) == ('420x900', True))
    desktop = page(ft.PagePlatform.LINUX)
    check('a desktop window takes the size', wp.apply(desktop, 'iphone-se', lock=True)
          and (desktop.window.width, desktop.window.height) == (375, 667) and not desktop.window.resizable)
    check('free size makes it resizable again', wp.apply(desktop, wp.FREE) and desktop.window.resizable
          and wp.current == wp.FREE)
    phone, web = page(ft.PagePlatform.ANDROID), page(ft.PagePlatform.LINUX, web=True)
    check('nothing on a phone or in a browser', not wp.apply(phone, 'pixel-7') and phone.window.width is None
          and not wp.apply(web, 'pixel-7'))
    wp.fixed = False
    missing = [k for k in ('window_setting_label', 'window_setting_info', 'window_free')
               if any(k not in TRANSLATIONS[lang] for lang in ('ca', 'es', 'en'))]
    check('window setting texts in ca / es / en', not missing)
    print('all checks passed')


if __name__ == '__main__':
    main()
