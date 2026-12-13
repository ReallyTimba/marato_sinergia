"""Small visual components that go next to the numbers of the Evolution screen (plain Flet containers)."""
import datetime

import flet as ft

from app import palette

EMPTY = '#26FFFFFF'          # a day without a record
DOT = '#0B2230'              # colour-blind scheme: the dot on high-fatigue days


def _text(value, size=13, color=ft.Colors.WHITE_70, **kwargs):
    return ft.Text(value, size=size, color=color, **kwargs)


def _track(segments, height=8):
    """A bar made of (share, colour) segments; shares are relative weights."""
    return ft.Row([ft.Container(expand=int(share * 100), height=height, bgcolor=color)
                   for share, color in segments if int(share * 100) > 0], spacing=0)


def meter(label, shown, value, top, color=None):
    """Label and number, with a bar showing `value` out of `top` (empty if there is no value)."""
    share = 0 if value is None or not top else max(0, min(1, value / top))
    bar = _track([(share, color or palette.color('low')), (1 - share, EMPTY)])
    return ft.Column([ft.Row([_text(label, expand=True),
                              _text(shown, 14, ft.Colors.WHITE, weight=ft.FontWeight.BOLD)]),
                      ft.Container(bar, border_radius=4, clip_behavior=ft.ClipBehavior.HARD_EDGE)], spacing=3)


def range_bar(low, high, mean, sd):
    """The 1-10 scale: min-max band, mean ± SD band and a marker on the mean."""
    sd = sd or 0
    a, b = max(low, mean - sd), min(high, mean + sd)
    wide, core = '#5599E6DC', '#B399E6DC'
    marker = ft.Container(width=3, height=22, bgcolor=ft.Colors.WHITE)
    left = _track([(low - 1, EMPTY), (a - low, wide), (mean - a, core)], 14)
    right = _track([(b - mean, core), (high - b, wide), (10 - high, EMPTY)], 14)
    left.expand, right.expand = max(1, int((mean - 1) * 100)), max(1, int((10 - mean) * 100))
    ends = ft.Row([_text('1', 11), _text('10', 11)], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
    return ft.Column([ft.Row([left, marker, right], spacing=0), ends], spacing=2)


def fatigue_color(value, cut):
    """Colour of a day's fatigue, as in the day strip: none, 1-3, moderate, high (>= the model's cut)."""
    if value is None:
        return EMPTY
    return palette.color('high' if cut is not None and value >= cut else 'mid' if value >= 4 else 'low')


def day_strip(rows, start, days, cut, on_day):
    """One square per day, coloured by fatigue; a white outline marks a symptom lasting over 24 h."""
    by_date = {r['date']: r for r in rows}
    cells = []
    for i in range(days):
        day = start + datetime.timedelta(days=i)
        row = by_date.get(day.isoformat(), {})
        value = row.get('fatigue')
        high = value is not None and cut is not None and value >= cut
        # colour-blind scheme: high days also get a dot, so colour is not the only cue
        dot = ft.Container(width=6, height=6, border_radius=3, bgcolor=DOT) if high and palette.colorblind() else None
        cells.append(ft.Container(
            dot, alignment=ft.Alignment.CENTER if dot else None,
            width=18, height=18, border_radius=4, bgcolor=fatigue_color(value, cut),
            on_click=lambda e, day=day: on_day(day),
            border=ft.Border.all(2, ft.Colors.WHITE) if row.get('symptoms_over_24h') else None,
            tooltip=f"{day:%d/%m}: {'–' if value is None else value}"))
    ends = ft.Row([_text(f'{start:%d/%m}', 11),
                   _text(f'{start + datetime.timedelta(days=days - 1):%d/%m}', 11)],
                  alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
    return ft.Column([ft.Row(cells, wrap=True, spacing=3, run_spacing=3), ends], spacing=4)
