"""Home-screen card with the fatigue prediction (tomorrow, or today while today is not logged yet),
its reasons and its alerts. It only displays the dict returned by app/prediction/service.py.

    card = PredictionCard(lang, units, on_log=app.open_log)
    page.add(card.control)          # hidden until the first show()
    card.show(view)                 # then page.update()

The controls are built once; show() only changes values and rebuilds the short reason/alert lists.
Risk levels use an icon and a label, never colour alone.
"""
import datetime

import flet as ft

from app.config import ACCENT, ICON_COLOR, SUN_ICON_COLOR
from app.translations import t
from app.ui.ui_theme import make_card

LEVELS = {     # level -> (colour, icon)
    'low': (ACCENT, ft.Icons.CHECK_CIRCLE_OUTLINE),
    'moderate': (SUN_ICON_COLOR, ft.Icons.INFO_OUTLINE),
    'high': ('#FF8A80', ft.Icons.WARNING_AMBER_ROUNDED),
}
ALERT_STYLE = {   # alert code -> (colour, icon); codes not listed are not shown as banners
    'possible_relapse': ('#FF8A80', ft.Icons.LOCAL_HOSPITAL_OUTLINED),
    'heat_warning': (SUN_ICON_COLOR, ft.Icons.THERMOSTAT),
    'fatigue_worse_than_usual': (SUN_ICON_COLOR, ft.Icons.TRENDING_UP),
    'fatigue_high_risk': (ICON_COLOR, ft.Icons.EVENT_SEAT_OUTLINED),
}
MUTED = ft.Colors.WHITE_70
WEEKDAYS = ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday')


def _fmt(x, lang, sign=False):
    """One decimal, with a decimal comma in Catalan and Spanish."""
    s = f'{x:+.1f}' if sign else f'{x:.1f}'
    return s.replace('.', ',') if lang in ('ca', 'es') else s


class PredictionCard:

    def __init__(self, lang='ca', units='metric', on_log=None):
        self.lang = lang
        self.units = units
        self.on_log = on_log

        self.title = ft.Text('', size=18, weight=ft.FontWeight.W_700, color=ft.Colors.WHITE)
        self.subtitle = ft.Text('', size=13, color=MUTED)
        self.value = ft.Text('', size=44, weight=ft.FontWeight.W_800, color=ft.Colors.WHITE)
        self.level_icon = ft.Icon(ft.Icons.CHECK_CIRCLE_OUTLINE, size=18)
        self.level_text = ft.Text('', size=13, weight=ft.FontWeight.W_600)
        self.level_chip = ft.Container(
            ft.Row([self.level_icon, self.level_text], spacing=6, tight=True),
            padding=ft.Padding.symmetric(horizontal=10, vertical=6),
            border_radius=14,
        )
        self.gauge = ft.ProgressBar(value=0, bar_height=8, border_radius=4, bgcolor='#26FFFFFF')
        self.usual = ft.Text('', size=13, color=MUTED)
        self.p_high = ft.Text('', size=13, color=MUTED)
        self.reasons_title = ft.Text(t('pred_reasons', lang), size=14, weight=ft.FontWeight.W_600, color=ft.Colors.WHITE)
        self.reasons = ft.Column(spacing=6)
        self.alerts = ft.Column(spacing=8)
        self.learning_text = ft.Text('', size=12, color=MUTED)
        self.learning_bar = ft.ProgressBar(value=0, bar_height=4, border_radius=2, color=ICON_COLOR,
                                           bgcolor='#26FFFFFF')
        self.learning = ft.Column([self.learning_text, self.learning_bar], spacing=4)
        self.message = ft.Text('', size=14, color=ft.Colors.WHITE)
        # shown while today has no log yet: the prediction improves with today's answers
        self.log_button = ft.OutlinedButton(
            t('pred_log_today', lang), icon=ft.Icons.EDIT_NOTE, visible=False,
            style=ft.ButtonStyle(color=ft.Colors.WHITE, side=ft.BorderSide(1, ICON_COLOR),
                                 shape=ft.RoundedRectangleBorder(radius=12)),
            on_click=on_log,
        )

        self.prediction = ft.Column(
            [
                ft.Row(
                    [ft.Row([self.value, ft.Text('/10', size=16, color=MUTED)], spacing=4, tight=True,
                            vertical_alignment=ft.CrossAxisAlignment.END),
                     self.level_chip],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    wrap=True,
                ),
                self.gauge,
                self.usual,
                self.p_high,
                ft.Divider(height=12, color='#26FFFFFF'),
                self.reasons_title,
                self.reasons,
            ],
            spacing=8,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
        header = ft.Row(
            [ft.Icon(ft.Icons.INSIGHTS, size=26, color=ICON_COLOR),
             ft.Column([self.title, self.subtitle], spacing=0, tight=True)],
            spacing=10,
        )
        self.card = make_card(
            ft.Column(
                [header, self.message, self.prediction, self.alerts, self.learning, self.log_button,
                 ft.Text(t('pred_disclaimer', lang), size=11, color=ft.Colors.WHITE_60)],
                spacing=10,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            padding=16,
            alignment=ft.Alignment.TOP_LEFT,
            expand=True,
        )
        self.control = ft.Row([self.card], visible=False)    # full width inside the page column

    # ------------------------------------------------------------------ helpers

    def _temperature(self, celsius):
        if self.units == 'imperial':
            return f'{round(celsius * 9 / 5 + 32)} °F'
        return f'{round(celsius)} °C'

    def _alert(self, a):
        colour, icon = ALERT_STYLE[a['code']]
        params = dict(a.get('params') or {})
        if 't_max' in params:
            params['t_max'] = self._temperature(params['t_max'])
        return ft.Container(
            ft.Row([ft.Icon(icon, size=20, color=colour),
                    ft.Text(t(f"pred_alert_{a['code']}", self.lang, **params), size=13,
                            color=ft.Colors.WHITE, expand=True)],
                   spacing=8, vertical_alignment=ft.CrossAxisAlignment.START),
            padding=10,
            border_radius=12,
            bgcolor='#1FFFFFFF',
            border=ft.Border.all(1, colour),
        )

    def _set_alerts(self, alerts):
        shown = sorted((a for a in alerts if a['code'] in ALERT_STYLE),
                       key=lambda a: a['code'] != 'possible_relapse')      # the referral always first
        self.alerts.controls = [self._alert(a) for a in shown]
        self.alerts.visible = bool(shown)

    def _set_title(self, key, date=None):
        title = t(key, self.lang)
        if date:
            title += ' · ' + t(WEEKDAYS[datetime.date.fromisoformat(date).weekday()], self.lang)
        self.title.value = title

    # ------------------------------------------------------------------ states

    def show(self, view):
        """Display a view from service.refresh()."""
        self.control.visible = True
        if view.get('state') != 'ready':
            self._set_title('pred_title_tomorrow')
            self.subtitle.value = t('pred_expected', self.lang)
            self.message.value = t('pred_empty', self.lang)
            self.message.visible = True
            self.prediction.visible = self.learning.visible = False
            self.log_button.visible = self.on_log is not None
            self._set_alerts(view.get('alerts', []))
            return

        lang = self.lang
        colour, icon = LEVELS[view['level']]
        self._set_title('pred_title_today' if view['target'] == 'today' else 'pred_title_tomorrow', view['date'])
        self.subtitle.value = t('pred_made_yesterday' if view['target'] == 'today' else 'pred_expected', lang)
        self.message.visible = False
        self.prediction.visible = True
        self.log_button.visible = self.on_log is not None and view['target'] == 'today'

        self.value.value = _fmt(view['expected'], lang)
        self.level_icon.icon = icon
        self.level_icon.color = colour
        self.level_text.value = t(f"pred_level_{view['level']}", lang)
        self.level_text.color = colour
        self.level_chip.border = ft.Border.all(1, colour)
        self.gauge.value = max(0.0, min(1.0, (view['expected'] - 1) / 9))
        self.gauge.color = colour
        self.usual.value = t('pred_usual', lang, usual=_fmt(view['usual'], lang),
                             diff=_fmt(view['diff'], lang, sign=True))
        self.p_high.value = t('pred_p_high', lang, p=round(view['p_high'] * 100))

        reasons = view['reasons'] or [{'key': 'usual_day', 'points': 0}]
        self.reasons.controls = [
            ft.Row([ft.Icon(ft.Icons.NORTH_EAST if r['points'] > 0 else ft.Icons.SOUTH_EAST if r['points'] < 0
                            else ft.Icons.REMOVE, size=18, color=ICON_COLOR),
                    ft.Text(t(f"pred_reason_{r['key']}", lang), size=14, color=ft.Colors.WHITE, expand=True)],
                   spacing=8, vertical_alignment=ft.CrossAxisAlignment.START)
            for r in reasons
        ]
        self._set_alerts(view['alerts'])

        self.learning.visible = view['learning']
        if view['learning']:
            self.learning_text.value = t('pred_learning', lang, days=view['days'], min_days=view['min_days'])
            self.learning_bar.value = view['days'] / view['min_days']

    def show_unavailable(self):
        self.control.visible = True
        self._set_title('pred_title_tomorrow')
        self.subtitle.value = ''
        self.message.value = t('pred_unavailable', self.lang)
        self.message.visible = True
        self.prediction.visible = self.learning.visible = self.alerts.visible = False
        self.log_button.visible = False
