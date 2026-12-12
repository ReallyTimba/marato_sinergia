"""Calendar heatmap: one cell per day, grouped by weeks."""
from __future__ import annotations

from typing import Mapping

from datetime import date, timedelta
from typing import Callable, Mapping, Sequence

import flet as ft

from . import formatters as fmt
from ._common import customized, framed, txt
from .theme import ChartTheme, resolve

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
WEEKDAYS = ("Mo", "", "We", "", "Fr", "", "")   # Monday to Sunday


def calendar_heatmap(
    data: Mapping[date, float],
    *,
    start: date | None = None,
    end: date | None = None,
    color: str | None = None,
    vmin: float | None = None,
    vmax: float | None = None,
    value_format: Callable[[float], str] | None = None,
    month_names: Sequence[str] = MONTHS,
    weekday_labels: Sequence[str] = WEEKDAYS,
    cell: int | None = None,
    title: str | None = None,
    subtitle: str | None = None,
    show_scale: bool = True,
    card: bool | None = None,
    theme: ChartTheme | None = None,
    style: Mapping[str, Any] | None = None,
    customize: Callable[[Any], Any] | None = None,
    empty_text: str | None = None,
    on_select: Callable[[date, float | None], None] | None = None,
) -> ft.Control:
    """``data`` is ``{date: value}``. The higher the value, the more intense the ``color``.
    Days without data are painted grey. ``vmin``/``vmax`` set the scale
    (by default, the minimum and maximum of the data). If there are more weeks
    than fit, you can scroll horizontally."""
    theme = resolve(theme, style)
    value_format = value_format or fmt.number()
    color = color or theme.color(0)
    cell = cell or theme.cell_size
    data = {d: v for d, v in data.items() if v is not None}

    def render(_hidden: set[str]) -> ft.Control:
        d0, d1 = start or min(data), end or max(data)
        lo = vmin if vmin is not None else min(data.values())
        hi = vmax if vmax is not None else max(data.values())

        def shade(v: float) -> str:
            t = 1.0 if hi == lo else min(max((v - lo) / (hi - lo), 0.0), 1.0)
            return ft.Colors.with_opacity(theme.heat_min_opacity + (1 - theme.heat_min_opacity) * t, color)

        first = d0 - timedelta(days=d0.weekday())          # Monday of the 1st week
        n_weeks = (d1 - first).days // 7 + 1
        gap = theme.cell_gap if theme.cell_gap is not None else max(2, cell // 6)
        columns = []
        for w in range(n_weeks):
            monday = first + timedelta(weeks=w)
            # month label: on the week containing the 1st of the month (and on the first one)
            new_month = [monday + timedelta(days=i) for i in range(7) if (monday + timedelta(days=i)).day == 1]
            name = month_names[new_month[0].month - 1] if new_month else (month_names[monday.month - 1] if w == 0 else "")
            cells = []
            for i in range(7):
                day = monday + timedelta(days=i)
                if not d0 <= day <= d1:
                    cells.append(ft.Container(width=cell, height=cell))
                    continue
                v = data.get(day)
                cells.append(ft.Container(
                    width=cell, height=cell, border_radius=theme.cell_radius,
                    bgcolor=shade(v) if v is not None else (theme.empty_cell_color or theme.grid_color),
                    tooltip=f"{day.strftime('%d/%m/%Y')}: {value_format(v)}" if v is not None else day.strftime("%d/%m/%Y"),
                    on_click=(lambda e, d=day: on_select(d, data.get(d))) if on_select else None))
            columns.append(ft.Column(
                [ft.Stack([txt(theme, name, size=theme.label_size, color=theme.muted_color, no_wrap=True, left=0)],
                          width=cell, height=16, clip_behavior=ft.ClipBehavior.NONE)] + cells,
                spacing=gap))

        wd = ft.Column(
            [ft.Container(height=16)] + [
                ft.Container(width=22, height=cell, alignment=ft.Alignment.CENTER_LEFT,
                             content=txt(theme, weekday_labels[i], size=theme.label_size - 1, color=theme.muted_color))
                for i in range(7)],
            spacing=gap)
        grid_row = ft.Row([wd] + columns, spacing=gap, scroll=ft.ScrollMode.AUTO, vertical_alignment=ft.CrossAxisAlignment.START)

        parts: list[ft.Control] = [grid_row]
        if show_scale:
            steps = [ft.Container(width=12, height=12, border_radius=2, bgcolor=shade(lo + (hi - lo) * k / 4))
                     for k in range(5)]
            parts.append(ft.Row(
                [txt(theme, value_format(lo), size=theme.label_size, color=theme.muted_color)] + steps +
                [txt(theme, value_format(hi), size=theme.label_size, color=theme.muted_color)],
                spacing=4, alignment=ft.MainAxisAlignment.END))
        return customized(ft.Column(parts, spacing=8, expand=True), customize)

    return framed(render, items=[], has_data=bool(data), theme=theme, title=title, subtitle=subtitle,
                  show_legend=False, toggle_legend=False, card=card, empty_text=empty_text,
                  empty_height=120)
