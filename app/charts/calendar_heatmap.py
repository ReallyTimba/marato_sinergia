"""Calendar heatmap: one cell per day, grouped by weeks."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Callable, Mapping, Sequence

import flet as ft

from . import formatters as fmt
from ._common import customized, framed, txt
from .theme import ChartTheme, resolve

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
WEEKDAYS = ("Mo", "", "We", "", "Fr", "", "")   # Monday to Sunday


def month_labels(first: date, n_weeks: int, month_names: Sequence[str], column_px: float,
                 label_size: float) -> dict[int, str]:
    """{week column: month name}. A month is named on the week that holds its 1st day; the first column
    gets its own month too, unless the next month starts too close. A name is skipped when the previous one
    still covers its column (names are wider than a column), so names never overlap."""
    def columns_for(name: str) -> int:
        width = len(name) * label_size * 0.62 + 4          # rough width of the text, in pixels
        return max(1, -(-int(width) // max(1, int(column_px))))

    wanted = []
    for w in range(n_weeks):
        monday = first + timedelta(weeks=w)
        starts = [monday + timedelta(days=i) for i in range(7) if (monday + timedelta(days=i)).day == 1]
        if starts:
            wanted.append((w, month_names[starts[0].month - 1], True))
        elif w == 0:
            wanted.append((0, month_names[monday.month - 1], False))
    labels: dict[int, str] = {}
    free_from = 0
    for i, (w, name, real) in enumerate(wanted):
        if not real and i + 1 < len(wanted) and wanted[i + 1][0] < w + columns_for(name):
            continue                                     # the 1st of the next month is right after it
        if w >= free_from:
            labels[w] = name
            free_from = w + columns_for(name)
    return labels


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
    month_names = month_names or MONTHS
    weekday_labels = weekday_labels or WEEKDAYS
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
        labels = month_labels(first, n_weeks, month_names, cell + gap, theme.label_size)
        columns = []
        for w in range(n_weeks):
            monday = first + timedelta(weeks=w)
            name = labels.get(w, "")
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
