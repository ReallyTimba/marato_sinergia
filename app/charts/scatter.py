"""Gràfic de dispersió (relació entre dues variables)."""
from __future__ import annotations

from typing import Mapping

from datetime import date, datetime
from typing import Any, Callable

import flet as ft
import flet_charts as fch

from . import formatters as fmt
from ._common import (LegendItem, axis_border, customized, finish, framed, grid, nice_ticks,
                      positioned_axis, tip, tooltip_kwargs, value_axis)
from .models import to_series
from .theme import ChartTheme, resolve


def scatter_chart(
    series: Any,
    *,
    title: str | None = None,
    subtitle: str | None = None,
    x_title: str | None = None,
    y_title: str | None = None,
    x_format: Callable[[float], str] | None = None,
    value_format: Callable[[float], str] | None = None,
    point_size: int | None = None,
    height: int | None = None,
    width: int | None = None,
    show_legend: bool | None = None,
    toggle_legend: bool = True,
    card: bool | None = None,
    theme: ChartTheme | None = None,
    style: Mapping[str, Any] | None = None,
    customize: Callable[[Any], Any] | None = None,
    empty_text: str | None = None,
) -> ft.Control:
    """Gràfic de dispersió. Cada ``Series`` aporta els punts ``(x, y)``:
    ``Series("Nom", values=[y...], x=[x...])``. ``x`` pot ser numèric o ``date``.
    Els parells amb ``None`` s'ometen."""
    theme = resolve(theme, style)
    value_format = value_format or fmt.number()
    all_series = to_series(series)
    is_date = any(isinstance(v, (date, datetime)) for s in all_series for v in (s.x or [])[:1])
    x_format = x_format or (fmt.date_label("%d/%m") if is_date else fmt.number())
    colors = [s.color or theme.color(i) for i, s in enumerate(all_series)]

    def xnum(v: Any) -> float:
        return float(v.toordinal()) if is_date else float(v)

    data = []   # per sèrie: llista de (x, y)
    for s in all_series:
        if s.x is None or len(s.x) != len(s.values):
            raise ValueError(f"La sèrie '{s.name}' necessita 'x' amb tants valors com 'values'.")
        data.append([(xnum(x), y) for x, y in zip(s.x, s.values) if x is not None and y is not None])
    items = [LegendItem(s.name, s.name, colors[i]) for i, s in enumerate(all_series) if s.name]
    if show_legend is None:
        show_legend = len(items) > 1

    def render(hidden: set[str]) -> ft.Control:
        vis = [i for i, s in enumerate(all_series) if s.name not in hidden]
        pts = [p for i in vis for p in data[i]]
        xt = nice_ticks(min(p[0] for p in pts), max(p[0] for p in pts), 6)
        yt = nice_ticks(min(p[1] for p in pts), max(p[1] for p in pts))
        spots = [
            fch.ScatterChartSpot(x=x, y=y, radius=point_size or theme.scatter_radius, color=colors[i],
                                 tooltip=tip(fch.ScatterChartSpotTooltip,
                                         f"{all_series[i].name + chr(10) if all_series[i].name else ''}"
                                         f"{x_format(x)} · {value_format(y)}", theme))
            for i in vis for x, y in data[i]
        ]
        chart = fch.ScatterChart(
            spots=spots, min_x=xt[0], max_x=xt[-1], min_y=yt[0], max_y=yt[-1],
            left_axis=value_axis(yt, value_format, theme, y_title),
            bottom_axis=positioned_axis(xt, [x_format(t) for t in xt], theme, x_title),
            horizontal_grid_lines=grid(yt, theme), vertical_grid_lines=grid(xt, theme),
            border=axis_border(theme), interactive=True,
            tooltip=fch.ScatterChartTooltip(**tooltip_kwargs(theme)))
        finish(chart, theme, height, width)
        return customized(chart, customize)

    return framed(render, items=items, has_data=any(data), theme=theme, title=title, subtitle=subtitle,
                  show_legend=show_legend, toggle_legend=toggle_legend, card=card, empty_text=empty_text)
