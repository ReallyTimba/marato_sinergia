import datetime
import json
import logging

import flet as ft

from app import evolution
from app.charts import ChartTheme, Series, Threshold, formatters as fmt, line_chart
from app.db_manager import Database
from app.config import (
    ACCENT, BORDER_COLOR, BUTTON_BG, EVOLUTION_DEFAULT_RANGE, EVOLUTION_RANGES, ICON_COLOR, SUN_ICON_COLOR,
    SWITCH_ACTIVE, SWITCH_INACTIVE,
)
from app.prediction import service
from app.translations import t
from app.ui.evolution_visuals import HIGH, MID, day_strip, fatigue_color, meter, range_bar
from app.ui.ui_dailylogger import SYMPTOMS

CHART_HEIGHT = 250
CLINICIAN_RANGES = (30, 90, 180)   # days: the time between visits


def _decimal(value):
    """Whole numbers as they are; decimals in the language's format (7,5)."""
    return f'{value:g}' if value == int(value) else fmt.number(1)(value)


def _signed(value):
    return ('+' if value > 0 else '') + fmt.number(1)(value)


class EvolutionPage:
    """'Evolution' tab: fatigue history + what the home screen predicted for each day, and a few tiles.
    Tomorrow's prediction itself is on the home screen (not repeated here).

    Built by UIBuilder (`self.evolution = EvolutionPage(self, lang)`); `page` is the control that goes
    in nav_pages. Call `refresh()` every time the tab is opened: it reads daily_log again, so what the
    patient saves in the Diary shows up here with no extra code.
    """

    def __init__(self, ui, lang):
        from app.ui.ui_builder import GAP   # here (not at the top): ui_builder imports this file
        self.ui = ui            # UIBuilder: widget(), small_widget()...
        self.lang = lang
        self.days = EVOLUTION_DEFAULT_RANGE
        self.clinician = False
        self.other_days = CLINICIAN_RANGES[1]   # range remembered by the view not on screen

        self.demo_notice = ft.Container(
            ft.Row([ft.Icon(ft.Icons.INFO_OUTLINE, size=18, color=SUN_ICON_COLOR),
                    ft.Text(t('evolution_demo_notice', lang), size=12, color=ft.Colors.WHITE_70, expand=True)],
                   spacing=8, vertical_alignment=ft.CrossAxisAlignment.START),
            padding=10, border_radius=12, bgcolor='#1AFFFFFF', border=ft.Border.all(1, BORDER_COLOR),
            visible=False,
        )

        self.view_switch = ft.Row(
            [ft.Text(self._tr('clinician'), size=14, weight=ft.FontWeight.W_600, color=ft.Colors.WHITE),
             ft.CupertinoSwitch(value=False, active_track_color=SWITCH_ACTIVE, inactive_track_color=SWITCH_INACTIVE,
                                on_change=lambda e: self.set_view(e.control.value))],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
        self.range_row = ft.Row(spacing=8)
        self.why_open = False
        self.why_button = self._chip(self._tr('why'), self.toggle_why)
        self.why_box = ft.Container(visible=False)
        self.clinician_box = ft.Column(spacing=GAP)

        self.avg_text = self._value_text()
        # words ("Més baixa") are longer than numbers: smaller, so they fit one line in a phone-width tile
        self.trend_text = ft.Text('–', size=15, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE,
                                  text_align=ft.TextAlign.CENTER, no_wrap=True)
        self.peak_text = self._value_text()
        self.tile_info = ft.Text(size=12, color=ft.Colors.WHITE_70, visible=False)
        self.tile_texts, self.open_tile = {}, None
        self.trend_tile = self._tile('trend', ft.Icons.TRENDING_UP, self.trend_text)
        self.tiles = ft.Row(
            [
                ui.small_widget(ft.Icons.SHOW_CHART, t('evolution_average', lang), self.avg_text),
                self.trend_tile,
                self._tile('peak', ft.Icons.ARROW_UPWARD, self.peak_text),
            ],
            spacing=GAP,
        )

        self.fatigue_box = ft.Container()   # the charts are rebuilt in refresh()
        self.sleep_box = ft.Container()

        self.page = ft.Container(
            ft.Column(
                [
                    ft.Container(
                        ft.Column(
                            [ft.Text(t('evolution_title', lang), size=30, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
                             ft.Text(t('evolution_subtitle', lang), size=13, color=ft.Colors.WHITE_70)],
                            spacing=2),
                        padding=ft.Padding(left=4, top=30, bottom=10),
                    ),
                    self.demo_notice,
                    self.view_switch,
                    self.range_row,
                    self.tiles,
                    self.tile_info,
                    self.why_button,
                    self.why_box,
                    self.clinician_box,
                    self.fatigue_box,
                    self.sleep_box,
                ],
                spacing=GAP,
                expand=True,
                scroll=ft.ScrollMode.AUTO,
            ),
            padding=20,
            expand=True,
        )

    # ---------------------------------------------------------------- pieces

    def _tr(self, key, **kwargs):
        return t(f'evolution_{key}', self.lang, **kwargs)

    def _tile(self, key, icon, value):
        """A tile the patient can tap to see where its number comes from."""
        title = t(f'evolution_{key}', self.lang)
        content = ft.Row([value, ft.Icon(ft.Icons.INFO_OUTLINE, size=20, color=ft.Colors.WHITE_70)],
                         spacing=4, alignment=ft.MainAxisAlignment.CENTER)
        return ft.Container(self.ui.small_widget(icon, title, content), expand=True,
                            on_click=lambda e: self.show_tile_info(key))

    def show_tile_info(self, key):
        self.open_tile = None if key == self.open_tile else key
        self.tile_info.value = self.tile_texts.get(self.open_tile, '')
        self.tile_info.visible = self.open_tile is not None
        self.ui.app.page.update()

    def _info(self, explanation, controls=()):
        """'Where does this come from?' button that opens an explanation below it."""
        body = ft.Column([ft.Text(explanation, size=12, color=ft.Colors.WHITE_70), *controls], visible=False)

        def toggle(e):
            body.visible = not body.visible
            self.ui.app.page.update()

        button = ft.Row([ft.Icon(ft.Icons.INFO_OUTLINE, size=20, color=ft.Colors.WHITE_70),
                         ft.Text(self._tr('source'), size=14, color=ft.Colors.WHITE_70)], spacing=6)
        return ft.Column([ft.Container(button, on_click=toggle, padding=8), body], spacing=4)

    @staticmethod
    def _value_text():
        return ft.Text('–', size=19, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)

    @staticmethod
    def _chip(label, on_click):
        return ft.Container(
            ft.Text(label, size=13, weight=ft.FontWeight.W_600, color=ft.Colors.WHITE),
            padding=ft.Padding.symmetric(horizontal=14, vertical=7),
            border_radius=16,
            border=ft.Border.all(1, BORDER_COLOR),
            on_click=on_click,
        )

    def set_range(self, n):
        self.days = n
        self.refresh()
        self.ui.app.page.update()

    def set_view(self, clinician):
        if clinician != self.clinician:
            self.clinician = clinician
            self.days, self.other_days = self.other_days, self.days
            self.refresh()
            self.ui.app.page.update()

    def toggle_why(self, e):
        self.why_open = not self.why_open
        self.why_box.visible = self.why_open
        self.why_button.content.value = self._tr('hide' if self.why_open else 'why')
        self.ui.app.page.update()

    # ---------------------------------------------------------------- cards

    def _card(self, title, controls):
        heading = ft.Text(title, size=16, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)
        return self.ui.widget(ft.Column([heading, *controls], spacing=8), padding=14, expand=False)

    @staticmethod
    def _line(label, value):
        return ft.Row([ft.Text(label, size=13, color=ft.Colors.WHITE_70, expand=True),
                       ft.Text(value, size=14, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)])

    def _dropdown(self, title, controls, size=14):
        """A title that shows / hides its content when tapped."""
        body = ft.Column(controls, spacing=6, visible=False)
        arrow = ft.Icon(ft.Icons.KEYBOARD_ARROW_DOWN, size=22, color=ft.Colors.WHITE)

        def toggle(e):
            body.visible = not body.visible
            arrow.icon = ft.Icons.KEYBOARD_ARROW_UP if body.visible else ft.Icons.KEYBOARD_ARROW_DOWN
            self.ui.app.page.update()

        header = ft.Row([ft.Text(title, size=size, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE, expand=True),
                         arrow])
        return ft.Column([ft.Container(header, on_click=toggle, padding=6), body], spacing=2)

    def _notes_card(self, period, cut):
        """The diary notes of the period, newest first, each one closed under its date."""
        notes = [(r['date'], r['note'].strip(), r.get('fatigue')) for r in reversed(period) if (r.get('note') or '').strip()]
        items = [self._dropdown(f'{datetime.date.fromisoformat(d):%d/%m/%Y}',
                                [ft.Text(note, size=13, color=ft.Colors.WHITE_70), self._note_fatigue(f, cut)])
                 for d, note, f in notes]
        items = items or [ft.Text(self._tr('no_notes'), size=13, color=ft.Colors.WHITE_70)]
        title = f"{self._tr('notes')} ({len(notes)})"
        return self.ui.widget(self._dropdown(title, items, size=16), padding=10, expand=False)

    def _note_fatigue(self, value, cut):
        """Fatigue of the note's day, with the colour of the day strip."""
        return ft.Row([ft.Container(width=12, height=12, border_radius=3, bgcolor=fatigue_color(value, cut)),
                       ft.Text(self._tr('day_fatigue'), size=12, color=ft.Colors.WHITE_70),
                       ft.Text('–' if value is None else _decimal(value), size=12, weight=ft.FontWeight.BOLD,
                               color=ft.Colors.WHITE)], spacing=6)

    def _split_bars(self, p, limit):
        one = fmt.number(1)
        bars = []
        for label, group in (('up_to', 'low'), ('above', 'high')):
            name = f"{self._tr(label, cut=limit)} · {self._tr('n_days', n=p['n_' + group])}"
            bars.append(meter(name, one(p[group]), p[group], 10, MID))
        gap = p['high'] - p['low']
        verdict = self._tr('same') if abs(gap) < 0.5 else self._tr('diff', d=_signed(round(p['high'], 1) - round(p['low'], 1)))
        return bars + [ft.Text(verdict, size=12, color=ft.Colors.WHITE)]

    def _long_cards(self, history, is_demo, cut):
        """Months, 3-month trend, seasons and heat: independent of the period buttons."""
        one, today = fmt.number(1), service.today()

        def note(key):
            return ft.Text(self._tr(key), size=12, color=ft.Colors.WHITE_70)

        trend = evolution.long_trend(history, today)
        if trend is None:
            lines = [note('long_none')]
        else:
            gap = trend[0] - trend[1]
            word = 'stable' if abs(gap) < 0.5 else 'worse' if gap > 0 else 'better'
            lines = [self._line(self._tr(word), f'{one(trend[1])} → {one(trend[0])}'), note('long_how')]
        for m in evolution.monthly(history, today, cut):
            label = f"{m['month']:02d}/{m['year']} · " + self._tr(
                'month_line', n=m['n'], high='–' if m['high'] is None else m['high'], sym=m['symptom_days'])
            lines.append(meter(label, one(m['mean']), m['mean'], 10))

        by_season = evolution.seasons(history)
        if not by_season:
            season_lines = [note('seasons_none')]
        else:
            season_lines = [meter(f"{self._tr(x['season'])} · {self._tr('n_days', n=x['n'])}",
                                  one(x['mean']), x['mean'], 10) for x in by_season]
            if min(x['years'] for x in by_season) < 2:
                season_lines.append(note('seasons_one_year'))

        # never pair the fictitious patient with the real weather
        heat = None if is_demo else evolution.heat_pattern(history)
        if heat and heat['enough']:
            metric = Database.get_units() == 'metric'
            limit = f"{heat['cut']:.0f} °C" if metric else f"{heat['cut'] * 9 / 5 + 32:.0f} °F"
            heat_lines = [note('t_max'), *self._split_bars(heat, limit), note('note')]
        else:
            heat_lines = [note('none')]

        return [self._card(self._tr('long_title'), lines), self._card(self._tr('seasons_title'), season_lines),
                self._card(self._tr('heat_title'), heat_lines)]

    def _day_detail(self, day, rows, fc, is_demo):
        """Everything stored about one day, to see what was going on around it."""
        one = fmt.number(1)
        by_date = {r['date']: r for r in rows}
        row = by_date.get(day.isoformat(), {})
        before = by_date.get((day - datetime.timedelta(days=1)).isoformat(), {})

        def value(source, key):
            return '–' if source.get(key) is None else _decimal(source[key])

        temp, factors = '–', []
        if not is_demo:   # never pair the fictitious patient with real weather or forecasts
            iso = day.isoformat()
            for w in Database.get_rows('daily_weather', start=iso, end=iso):
                if w['t_max'] is not None:
                    metric = Database.get_units() == 'metric'
                    temp = f"{w['t_max']:.0f} °C" if metric else f"{w['t_max'] * 9 / 5 + 32:.0f} °F"
            for p in Database.get_rows('predictions', start=iso, end=iso):
                for r in json.loads(p['reasons'] or '[]'):
                    # worded as seen from that day: "today" in the key was the day before it
                    key = r['key'] + ('_yesterday' if r['key'].startswith('fatigue_today') else '')
                    factors.append(self._line(t(f'pred_reason_{key}', self.lang), _signed(r['points'])))

        symptoms = [SYMPTOMS[k][self.lang] if k in SYMPTOMS else k
                    for k in (x.strip() for x in (row.get('symptoms') or '').split(',')) if k and k != 'none']
        over = row.get('symptoms_over_24h')
        values = (
            ('day_fatigue', value(row, 'fatigue')),
            ('day_forecast', '–' if fc.get(day.isoformat()) is None else one(fc[day.isoformat()])),
            ('day_sleep', value(row, 'sleep_hours')),
            ('day_quality', value(row, 'sleep_quality')),
            ('day_stress', value(row, 'stress')),
            ('day_activity', value(row, 'activity')),
            ('day_activity_before', value(before, 'activity')),
            ('day_temp', temp),
            ('day_over24', '–' if over is None else self._tr('yes' if over else 'no')),
        )
        controls = [ft.Text(f'{day:%d/%m/%Y}', size=15, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)]
        if not row:
            controls.append(ft.Text(self._tr('day_no_record'), size=13, color=ft.Colors.WHITE_70))
        controls += [self._line(self._tr(k), v) for k, v in values]
        for key, text in (('day_symptoms', ', '.join(symptoms)), ('day_note', (row.get('note') or '').strip())):
            controls += [ft.Text(self._tr(key), size=13, color=ft.Colors.WHITE_70),
                         ft.Text(text or '–', size=13, color=ft.Colors.WHITE)]
        if factors:
            controls += [ft.Text(self._tr('day_factors'), size=13, weight=ft.FontWeight.W_600,
                                 color=ft.Colors.WHITE), *factors]
        return controls

    def _patterns_card(self, rows):
        """Same card (and same data) for patient and clinician."""
        one = fmt.number(1)
        controls = [ft.Text(self._tr('patterns_intro'), size=12, color=ft.Colors.WHITE_70)]
        for p in evolution.patterns(rows):
            controls.append(ft.Text(self._tr(p['key']), size=14, weight=ft.FontWeight.W_600, color=ft.Colors.WHITE))
            if not p['enough']:
                controls.append(ft.Text(self._tr('none'), size=13, color=ft.Colors.WHITE_70))
                continue
            limit = one(p['cut']) + ' h' if p['key'] == 'sleep_hours' else _decimal(p['cut'])
            controls += self._split_bars(p, limit)
        controls += [ft.Text(self._tr('note'), size=11, color=ft.Colors.WHITE_60),
                     self._info(self._tr('info_pattern', days=max(CLINICIAN_RANGES)))]
        return self._card(self._tr('patterns'), controls)

    def _reasons_card(self, today):
        """The factors the model saved with its latest forecast; None if there is none."""
        p = evolution.latest_prediction(today)
        if not p:
            return None
        date = datetime.date.fromisoformat(p['date'])
        lines = []
        for r in p['reasons']:
            key = r['key']
            if date == today and key.startswith('fatigue_today'):   # made yesterday evening
                key += '_yesterday'
            lines.append(self._line(t(f'pred_reason_{key}', self.lang), _signed(r['points'])))
        lines = lines or [ft.Text(self._tr('no_reasons'), size=13, color=ft.Colors.WHITE_70)]
        lines.append(self._info(self._tr('info_reasons', n=p['days'], usual=fmt.number(1)(p['usual']))))
        return self._card(self._tr('reasons', date=f'{date:%d/%m}'), lines)

    def _clinician_cards(self, period, rows, s, cut, is_demo, fc):
        one = fmt.number(1)

        def show(value, f=one):
            return '–' if value is None else f(value)

        def bar(key, field, top, color=None, shown=None):
            args = (self._tr(key), shown or show(s[field]), s[field], top)
            return meter(*args, color) if color else meter(*args)

        fatigue = [self._line(self._tr('mean'), show(s['mean']))]
        if s['mean'] is not None:
            fatigue += [range_bar(s['min'], s['max'], s['mean'], s['sd']),
                        self._line(self._tr('range'), f"{_decimal(s['min'])} – {_decimal(s['max'])}"),
                        self._line(self._tr('sd'), show(s['sd'])),
                        ft.Text(self._tr('range_legend'), size=11, color=ft.Colors.WHITE_60)]
        arrow = '' if s['trend'] is None or abs(s['trend']) < 0.5 else '↑ ' if s['trend'] > 0 else '↓ '
        fatigue += [self._line(self._tr('change'), arrow + show(s['trend'], _signed)),
                    self._line(self._tr('error'), show(s['error']))]

        start = service.today() - datetime.timedelta(days=s['days'] - 1)
        detail = ft.Column(spacing=6, visible=False)

        def close_day(e=None):
            detail.visible = False
            self.ui.app.page.update()

        def close_button(icon):
            return ft.Container(ft.Icon(icon, size=26, color=ft.Colors.WHITE), on_click=close_day, padding=8,
                                alignment=ft.Alignment.CENTER)

        def open_day(day):
            if detail.visible and detail.data == day:   # tapping the same square again closes it
                close_day()
                return
            date, *values = self._day_detail(day, rows, fc, is_demo)
            header = ft.Row([ft.Container(date, expand=True), close_button(ft.Icons.CLOSE)])
            # a second button at the end: the detail can be taller than a phone screen
            detail.controls = [header, *values, close_button(ft.Icons.KEYBOARD_ARROW_UP)]
            detail.data, detail.visible = day, True
            self.ui.app.page.update()

        daily = [day_strip(period, start, s['days'], cut, open_day),
                 ft.Text(self._tr('tap_hint'), size=12, color=ft.Colors.WHITE), detail,
                 ft.Text(self._tr('legend'), size=11, color=ft.Colors.WHITE_60),
                 bar('high', 'high', s['logged'], HIGH, show(s['high'], lambda v: f"{v} / {s['logged']}")),
                 self._line(self._tr('streak'), show(s['streak'], str))]

        habits = [bar('logged', 'logged', s['days'], shown=f"{s['logged']} / {s['days']}"),
                  bar('sleep', 'sleep', 12), bar('quality', 'quality', 5),
                  bar('avg_stress', 'stress', 10), bar('avg_activity', 'activity', 3)]

        symptoms = [bar('symptom_days', 'symptom_days', s['logged'], MID, str(s['symptom_days'])),
                    bar('over_24h', 'over_24h', s['logged'], HIGH, str(s['over_24h']))]
        # days with each symptom, most frequent first: diary names, or the patient's own words
        symptoms += [meter(SYMPTOMS[k][self.lang] if k in SYMPTOMS else k, str(n), n, s['logged'], MID)
                     for k, n in s['symptoms'].most_common()]

        return [self._card(self._tr('fatigue_card'), fatigue), self._card(self._tr('daily'), daily),
                self._card(self._tr('summary'), habits), self._card(self._tr('symptoms_card'), symptoms),
                # the whole history (the example patient's two years too), not just the period on screen
                *self._long_cards(evolution.load_history(evolution.LONG_DAYS)[0], is_demo, cut),
                self._patterns_card(rows), self._notes_card(period, cut)]

    # ---------------------------------------------------------------- data -> controls

    def refresh(self):
        """Reload daily_log and redraw. Cheap (local SQLite, stored predictions), so no thread is needed."""
        lang = self.lang
        fmt.set_locale(lang)
        today = service.today()             # the patient's day (starts at 4 a.m.), as the log and the home
        rows, is_demo = evolution.load_history(max(CLINICIAN_RANGES), today)   # one load; the range is a view
        try:
            fc = evolution.forecasts(rows, is_demo)
            cut = evolution.high_fatigue_cut()
            thresholds = [Threshold(cut, t('evolution_high_line', lang), '#FF8A80')]
        except Exception:   # the model is an extra here: the history must show anyway
            logging.exception('evolution: forecasts not available')
            fc, thresholds, cut = {}, [], None

        start = today - datetime.timedelta(days=self.days - 1)
        dates = [start + datetime.timedelta(days=i) for i in range(self.days + 1)]   # +1: tomorrow
        by_date = {r['date']: r for r in rows}

        def fatigue_at(d):
            r = by_date.get(d.isoformat())
            return r.get('fatigue') if r else None

        def forecast_at(d):
            return fc.get(d.isoformat())

        ranges = CLINICIAN_RANGES if self.clinician else EVOLUTION_RANGES
        self.range_row.controls = [self._chip(t('evolution_days', lang, n=n), lambda e, n=n: self.set_range(n))
                                   for n in ranges]
        for n, button in zip(ranges, self.range_row.controls):
            button.bgcolor = BUTTON_BG if n == self.days else None

        self.demo_notice.visible = is_demo
        period = [r for r in rows if r['date'] >= start.isoformat()]
        self.tiles.visible = self.why_button.visible = not self.clinician
        self.trend_tile.visible = self.days > 7     # 7 days have no earlier records to compare with
        self.why_box.visible = self.why_open and not self.clinician
        self.clinician_box.visible = self.clinician
        if self.clinician:
            summary = evolution.clinical_summary(period, fc, self.days, cut)
            self.clinician_box.controls = self._clinician_cards(period, rows, summary, cut, is_demo, fc)
        else:
            self._fill_tiles(evolution.summarize(period, fc, self.days))
            # patterns need more history than the shortest range, so they use everything loaded
            reasons = None if is_demo else self._reasons_card(today)
            self.why_box.content = ft.Column([c for c in (reasons, self._patterns_card(rows)) if c], spacing=10)

        theme = ChartTheme.on_dark()
        series = [Series(t('evolution_fatigue', lang), [fatigue_at(d) for d in dates], x=dates, color=ACCENT)]
        if fc:
            forecast = [forecast_at(d) for d in dates]
            # a single forecast (the first days) has no line to draw: show it as a point instead
            few = sum(v is not None for v in forecast) < 2
            series.append(Series(t('evolution_forecast', lang), forecast, x=dates,
                                 color=SUN_ICON_COLOR, dash=True, show_points=few))
        fatigue_chart = (
            line_chart(series, title=t('evolution_fatigue_chart', lang), theme=theme, height=CHART_HEIGHT,
                       y_min=1, y_max=10, value_format=fmt.number(1),
                       thresholds=thresholds,
                       empty_text=t('evolution_no_data', lang)))
        self.fatigue_box.content = self.ui.widget(
            ft.Column([fatigue_chart, self._info(self._tr('info_fatigue_chart'))]), padding=14, expand=False)

        sleep = [(d, by_date.get(d.isoformat(), {}).get('sleep_hours')) for d in dates]
        if sum(v is not None for _, v in sleep) >= 2:
            sleep_chart = (
                line_chart(Series(t('evolution_sleep_chart', lang), [v for _, v in sleep], x=[d for d, _ in sleep],
                                  color=ICON_COLOR),
                           title=t('evolution_sleep_chart', lang), theme=theme, height=200,
                           value_format=fmt.number(1, ' h'), include_zero=False,
                           empty_text=t('evolution_no_data', lang)))
            self.sleep_box.content = self.ui.widget(
                ft.Column([sleep_chart, self._info(self._tr('info_sleep_chart'))]), padding=14, expand=False)
        else:
            self.sleep_box.content = None

    def _fill_tiles(self, s):
        lang = self.lang
        self._explain_tiles(s)
        self.avg_text.value = fmt.number(1)(s['mean']) if s['mean'] is not None else '–'   # 4,6 in ca/es
        self.peak_text.value = f"{s['peak']:g}" if s['peak'] is not None else '–'
        if s['trend'] is None:
            self.trend_text.value = '–'
        elif abs(s['trend']) < 0.5:
            self.trend_text.value = t('evolution_trend_flat', lang)
        else:
            self.trend_text.value = t('evolution_trend_up' if s['trend'] > 0 else 'evolution_trend_down', lang)

    def _explain_tiles(self, s):
        one = fmt.number(1)

        def day(iso):
            return f'{datetime.date.fromisoformat(iso):%d/%m}'

        self.open_tile, self.tile_info.visible = None, False
        if s['mean'] is None:
            self.tile_texts = dict.fromkeys(('trend', 'peak'), t('evolution_no_data', self.lang))
            return
        self.tile_texts = {
            'trend': self._tr('info_trend_none') if s['trend'] is None else self._tr(
                'info_trend', recent=one(s['recent_mean']), before=one(s['before_mean'])),
            'peak': self._tr('info_peak', peak=f"{s['peak']:g}",
                             dates=', '.join(day(d) for d in s['peak_dates'])),
        }
