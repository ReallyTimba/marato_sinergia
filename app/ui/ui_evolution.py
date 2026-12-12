import datetime

import flet as ft

from app import evolution
from app.charts import ChartTheme, Series, Threshold, formatters as fmt, line_chart
from app.config import (
    ACCENT, BORDER_COLOR, BUTTON_BG, EVOLUTION_DEFAULT_RANGE, EVOLUTION_RANGES,
    FATIGUE_HIGH, ICON_COLOR, SUN_ICON_COLOR,
)
from app.translations import t

CHART_HEIGHT = 250


class EvolutionPage:
    """'Evolution' tab: fatigue history + the model's forecasts, and a few summary tiles.

    Built by UIBuilder (`self.evolution = EvolutionPage(self, lang)`); `page` is the control that goes
    in nav_pages. Call `refresh()` every time the tab is opened: it reads daily_log again, so what the
    patient saves in the Diary shows up here with no extra code.
    """

    def __init__(self, ui, lang):
        from app.ui.ui_builder import GAP   # here (not at the top): ui_builder imports this file
        self.ui = ui            # UIBuilder: widget(), small_widget()...
        self.lang = lang
        self.days = EVOLUTION_DEFAULT_RANGE

        self.demo_notice = ft.Container(
            ft.Row([ft.Icon(ft.Icons.INFO_OUTLINE, size=18, color=SUN_ICON_COLOR),
                    ft.Text(t('evolution_demo_notice', lang), size=12, color=ft.Colors.WHITE_70, expand=True)],
                   spacing=8, vertical_alignment=ft.CrossAxisAlignment.START),
            padding=10, border_radius=12, bgcolor='#1AFFFFFF', border=ft.Border.all(1, BORDER_COLOR),
            visible=False,
        )

        self.range_buttons = {n: self._range_button(n) for n in EVOLUTION_RANGES}

        self.avg_text = self._value_text()
        self.trend_text = self._value_text()
        self.peak_text = self._value_text()
        self.tiles = ft.Row(
            [
                ui.small_widget(ft.Icons.SHOW_CHART, t('evolution_average', lang), self.avg_text),
                ui.small_widget(ft.Icons.TRENDING_UP, t('evolution_trend', lang), self.trend_text),
                ui.small_widget(ft.Icons.ARROW_UPWARD, t('evolution_peak', lang), self.peak_text),
            ],
            spacing=GAP,
        )

        self.tomorrow_text = ft.Text('', size=14, color=ft.Colors.WHITE)
        self.tomorrow_card = ui.widget(
            ft.Column(
                [ft.Text(t('evolution_tomorrow', lang), size=14, color=ft.Colors.WHITE_70), self.tomorrow_text],
                spacing=4, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=12, expand=False, visible=False,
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
                    ft.Row(list(self.range_buttons.values()), spacing=8),
                    self.tiles,
                    self.tomorrow_card,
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

    @staticmethod
    def _value_text():
        return ft.Text('–', size=19, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)

    def _range_button(self, n):
        return ft.Container(
            ft.Text(t('evolution_days', self.lang, n=n), size=13, weight=ft.FontWeight.W_600, color=ft.Colors.WHITE),
            padding=ft.Padding.symmetric(horizontal=14, vertical=7),
            border_radius=16,
            border=ft.Border.all(1, BORDER_COLOR),
            on_click=lambda e, n=n: self.set_range(n),
        )

    def set_range(self, n):
        self.days = n
        self.refresh()
        self.ui.app.page.update()

    # ---------------------------------------------------------------- data -> controls

    def refresh(self):
        """Reload daily_log and redraw. Cheap (local SQLite + a tiny numpy model), so no thread is needed."""
        lang = self.lang
        fmt.set_locale(lang)
        today = datetime.date.today()
        rows, is_demo = evolution.load_history(max(EVOLUTION_RANGES), today)   # one load; the range is a view
        fc = evolution.forecasts(rows)

        start = today - datetime.timedelta(days=self.days - 1)
        dates = [start + datetime.timedelta(days=i) for i in range(self.days + 1)]   # +1: tomorrow
        by_date = {r['date']: r for r in rows}

        def fatigue_at(d):
            r = by_date.get(d.isoformat())
            return r.get('fatigue') if r else None

        def forecast_at(d):
            p = fc.get(d.isoformat())
            return p['expected'] if p else None

        for n, button in self.range_buttons.items():
            button.bgcolor = BUTTON_BG if n == self.days else None

        self.demo_notice.visible = is_demo
        self._fill_tiles(evolution.summarize([r for r in rows if r['date'] >= start.isoformat()], fc, self.days))
        self._fill_tomorrow(fc.get((today + datetime.timedelta(days=1)).isoformat()))

        theme = ChartTheme.on_dark()
        series = [Series(t('evolution_fatigue', lang), [fatigue_at(d) for d in dates], x=dates, color=ACCENT)]
        if fc:
            series.append(Series(t('evolution_forecast', lang), [forecast_at(d) for d in dates], x=dates,
                                 color=SUN_ICON_COLOR, dash=True, show_points=False))
        self.fatigue_box.content = self.ui.widget(
            line_chart(series, title=t('evolution_fatigue_chart', lang), theme=theme, height=CHART_HEIGHT,
                       y_min=1, y_max=10, value_format=fmt.number(1),
                       thresholds=[Threshold(FATIGUE_HIGH, t('evolution_high_line', lang), '#FF8A80')],
                       empty_text=t('evolution_no_data', lang)),
            padding=14, expand=False,
        )

        sleep = [(d, by_date.get(d.isoformat(), {}).get('sleep_hours')) for d in dates]
        if sum(v is not None for _, v in sleep) >= 2:
            self.sleep_box.content = self.ui.widget(
                line_chart(Series(t('evolution_sleep_chart', lang), [v for _, v in sleep], x=[d for d, _ in sleep],
                                  color=ICON_COLOR),
                           title=t('evolution_sleep_chart', lang), theme=theme, height=200,
                           value_format=fmt.number(1, ' h'), include_zero=False,
                           empty_text=t('evolution_no_data', lang)),
                padding=14, expand=False,
            )
        else:
            self.sleep_box.content = None

    def _fill_tiles(self, s):
        lang = self.lang
        self.avg_text.value = f"{s['mean']:.1f}" if s['mean'] is not None else '–'
        self.peak_text.value = f"{s['peak']:g}" if s['peak'] is not None else '–'
        if s['trend'] is None:
            self.trend_text.value = '–'
        elif abs(s['trend']) < 0.5:
            self.trend_text.value = t('evolution_trend_flat', lang)
        else:
            self.trend_text.value = t('evolution_trend_up' if s['trend'] > 0 else 'evolution_trend_down', lang)

    def _fill_tomorrow(self, pred):
        self.tomorrow_card.visible = pred is not None
        if pred:
            self.tomorrow_text.value = t('evolution_tomorrow_info', self.lang,
                                         expected=f"{pred['expected']:.1f}", high=round(pred['p']['high'] * 100))