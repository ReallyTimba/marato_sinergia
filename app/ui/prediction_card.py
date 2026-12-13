"""Home screen: how the patient will probably feel tomorrow, made to be read at a glance.

    card = PredictionCard(lang, units, on_log=app.open_log)
    page.add(card.control)          # hidden until the first show()
    card.show(view)                 # view = app/prediction/service.refresh(); then page.update()

Only what helps the patient: a face, a colour, one word and the same 1-10 coloured scale as the daily
log (same levels, colours and faces, so there is one visual language to learn), whether it looks like a
normal day for them, at most two short reasons and one piece of advice. No decimals, probabilities or
statistics: they are stored in the `predictions` table for a future professional mode.
"""
import datetime

import flet as ft

from app.config import ICON_COLOR, SUN_ICON_COLOR
from app.translations import t
from app.ui.ui_dailylogger import BAD, SLEEP_FACES, level_of
from app.ui.ui_theme import make_card

MUTED = ft.Colors.WHITE_70
CIRCLE_BG = '#1FFFFFFF'
WEEKDAYS = ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday')
FACES = SLEEP_FACES[::-1]           # fatigue: higher is worse (same faces as the daily log)
REASON_ICONS = {
    'fatigue_today_up': ft.Icons.TRENDING_UP, 'fatigue_today_down': ft.Icons.TRENDING_DOWN,
    'heat_up': ft.Icons.THERMOSTAT, 'heat_down': ft.Icons.THERMOSTAT,
    'sleep_up': ft.Icons.BEDTIME, 'sleep_down': ft.Icons.BEDTIME,
    'activity_up': ft.Icons.DIRECTIONS_RUN, 'activity_down': ft.Icons.DIRECTIONS_RUN,
    'steps_up': ft.Icons.DIRECTIONS_WALK, 'steps_down': ft.Icons.DIRECTIONS_WALK,
    'stress_up': ft.Icons.PSYCHOLOGY, 'stress_down': ft.Icons.PSYCHOLOGY,
    'weekend_up': ft.Icons.WEEKEND, 'weekend_down': ft.Icons.WEEKEND,
}
MAX_REASONS = 2
NORMAL_DAY = 0.5          # within +-0.5 points of the usual level it is "a normal day for you"


class PredictionCard:

    def __init__(self, lang='ca', units='metric', on_log=None):
        self.lang = lang
        self.units = units
        self.on_log = on_log

        self.title = ft.Text('', size=26, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)
        self.subtitle = ft.Text('', size=15, color=MUTED)

        self.face = ft.Icon(FACES[2], size=56)
        self.face_box = ft.Container(self.face, width=84, height=84, border_radius=42, bgcolor=CIRCLE_BG,
                                     alignment=ft.Alignment.CENTER)
        self.word = ft.Text('', size=30, weight=ft.FontWeight.BOLD)
        self.relative = ft.Text('', size=16, color=ft.Colors.WHITE)
        self.blocks = [ft.Container(expand=True, border_radius=5) for _ in range(10)]
        self.prediction = ft.Column(
            [
                ft.Row([self.face_box,
                        ft.Column([ft.Text(t('pred_expected', lang), size=14, color=MUTED), self.word, self.relative],
                                  spacing=0, expand=True)],
                       spacing=16, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ft.Row(self.blocks, spacing=3, height=30, vertical_alignment=ft.CrossAxisAlignment.END),
            ],
            spacing=16,
        )

        self.relapse = self._item(ft.Icons.LOCAL_HOSPITAL, t('pred_alert_possible_relapse', lang), BAD, bold=True)
        self.relapse_box = ft.Container(self.relapse, padding=12, border_radius=14, border=ft.Border.all(2, BAD),
                                        bgcolor=CIRCLE_BG, visible=False)
        self.items = ft.Column(spacing=12)

        self.dots = ft.Row(spacing=6, tight=True)
        self.learning = ft.Row([self.dots, ft.Text(t('pred_learning', lang), size=14, color=MUTED)], spacing=10)

        self.empty_icon = ft.Container(ft.Icon(ft.Icons.EDIT_NOTE, size=48, color=ICON_COLOR), width=84, height=84,
                                       border_radius=42, bgcolor=CIRCLE_BG, alignment=ft.Alignment.CENTER)
        self.message = ft.Text('', size=18, color=ft.Colors.WHITE, expand=True)
        self.empty = ft.Row([self.empty_icon, self.message], spacing=16, visible=False)

        self.log_button = ft.FilledButton(
            t('pred_log_today', lang), icon=ft.Icons.EDIT_NOTE, height=52, visible=False,
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=14),
                                 text_style=ft.TextStyle(size=17, weight=ft.FontWeight.W_600)),
            on_click=on_log,
        )

        self.card = make_card(
            ft.Column(
                [
                    ft.Column([self.title, self.subtitle], spacing=0),
                    self.relapse_box,
                    self.empty,
                    self.prediction,
                    self.items,
                    self.learning,
                    self.log_button,
                    ft.Text(t('pred_disclaimer', lang), size=12, color=ft.Colors.WHITE_60),
                ],
                spacing=18,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            padding=20,
            alignment=ft.Alignment.TOP_LEFT,
            expand=True,
        )
        self.control = ft.Row([self.card], visible=False)    # full width inside the page column

    # ------------------------------------------------------------------ helpers

    @staticmethod
    def _item(icon, text, colour=ICON_COLOR, bold=False):
        """One line with an icon in a circle: a reason, an advice or a warning."""
        return ft.Row(
            [ft.Container(ft.Icon(icon, size=22, color=colour), width=40, height=40, border_radius=20,
                          bgcolor=CIRCLE_BG, alignment=ft.Alignment.CENTER),
             ft.Text(text, size=16, color=ft.Colors.WHITE, expand=True,
                     weight=ft.FontWeight.W_600 if bold else ft.FontWeight.NORMAL)],
            spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def _temperature(self, celsius):
        if self.units == 'imperial':
            return f'{round(celsius * 9 / 5 + 32)} °F'
        return f'{round(celsius)} °C'

    def _set_title(self, target, date):
        self.title.value = t('pred_title_today' if target == 'today' else 'pred_title_tomorrow', self.lang)
        weekday = t(WEEKDAYS[datetime.date.fromisoformat(date).weekday()], self.lang) if date else ''
        self.subtitle.value = t('pred_made_yesterday', self.lang) if target == 'today' else weekday
        self.subtitle.visible = bool(self.subtitle.value)

    def _set_relapse(self, alerts):
        self.relapse_box.visible = any(a['code'] == 'possible_relapse' for a in alerts)

    def _set_scale(self, value):
        """Same look as the daily log scale: blocks up to the value filled, the value itself highlighted."""
        for v, block in enumerate(self.blocks, start=1):
            colour = level_of('fatigue', v)[2]
            block.bgcolor = colour if v <= value else ft.Colors.with_opacity(0.3, colour)
            block.height = 30 if v == value else 18
            block.border = ft.Border.all(3, ft.Colors.WHITE) if v == value else None

    def _set_items(self, view):
        alerts = {a['code']: a for a in view['alerts']}
        items = []
        heat = alerts.get('heat_warning')
        for r in view['reasons']:
            if len(items) == MAX_REASONS:
                break
            key = r['key']
            if heat and key.startswith('heat'):
                continue                                   # the heat warning below says it better
            if view['learning'] and key.startswith('fatigue_today'):
                continue                                   # no "usual" yet in the first days: nothing to compare with
            text_key = f'pred_reason_{key}'
            if key.startswith('fatigue_today') and view['target'] == 'today':
                text_key += '_yesterday'                   # made yesterday: "today" was yesterday
            items.append(self._item(REASON_ICONS.get(key, ft.Icons.INFO_OUTLINE), t(text_key, self.lang)))
        if heat:
            items.append(self._item(ft.Icons.WB_SUNNY_OUTLINED,
                                    t('pred_heat', self.lang, t_max=self._temperature(heat['params']['t_max'])),
                                    SUN_ICON_COLOR))
        if 'fatigue_high_risk' in alerts:
            items.append(self._item(ft.Icons.SELF_IMPROVEMENT, t('pred_rest', self.lang)))
        self.items.controls = items
        self.items.visible = bool(items)

    def _set_learning(self, view):
        self.learning.visible = view['learning']
        if view['learning']:
            self.dots.controls = [
                ft.Container(width=12, height=12, border_radius=6,
                             bgcolor=ICON_COLOR if i < view['days'] else ft.Colors.with_opacity(0.3, ICON_COLOR))
                for i in range(view['min_days'])
            ]

    # ------------------------------------------------------------------ states

    def show(self, view):
        """Display a view from service.refresh()."""
        self.control.visible = True
        self._set_relapse(view.get('alerts', []))
        if view.get('state') != 'ready':
            self._set_title('tomorrow', None)
            self.message.value = t('pred_empty', self.lang)
            self.empty.visible = True
            self.prediction.visible = self.items.visible = self.learning.visible = False
            self.log_button.visible = self.on_log is not None
            return

        value = min(10, max(1, round(view['expected'])))     # patients log whole numbers: so does the card
        index, word, colour = level_of('fatigue', value)
        self._set_title(view['target'], view['date'])
        self.empty.visible = False
        self.prediction.visible = True
        self.face.icon = FACES[min(index, 4)]
        self.face.color = colour
        self.face_box.border = ft.Border.all(2, colour)
        self.word.value = word.get(self.lang, word['en'])
        self.word.color = colour
        diff = view['diff']
        self.relative.value = t('pred_rel_more' if diff >= NORMAL_DAY else
                                'pred_rel_less' if diff <= -NORMAL_DAY else 'pred_rel_usual', self.lang)
        # the usual level is only known after a few days: until then "normal for you" would be a guess
        self.relative.visible = not view['learning']
        self._set_scale(value)
        self._set_items(view)
        self._set_learning(view)
        self.log_button.visible = self.on_log is not None and view['target'] == 'today'

    def show_unavailable(self):
        self.control.visible = True
        self._set_title('tomorrow', None)
        self.message.value = t('pred_unavailable', self.lang)
        self.empty.visible = True
        self.prediction.visible = self.items.visible = self.learning.visible = False
        self.relapse_box.visible = self.log_button.visible = False
