"""Gràfic de barres (agrupades o apilades)."""
from __future__ import annotations

from typing import Mapping

from typing import Any, Callable, Sequence

import flet as ft
import flet_charts as fch

from . import formatters as fmt
from ._common import (LegendItem, axis_border, customized, every_nth, finish, framed, grid,
                      nice_ticks, positioned_axis, tip, tooltip_kwargs, value_axis)
from .models import Series, to_series
from .theme import ChartTheme, resolve


def bar_chart(
    categories: Sequence[Any],
    series: Any,
    *,
    stacked: bool = False,
    title: str | None = None,
    subtitle: str | None = None,
    x_title: str | None = None,
    y_title: str | None = None,
    value_format: Callable[[float], str] | None = None,
    y_min: float | None = None,
    y_max: float | None = None,
    bar_width: int | None = None,
    height: int | None = None,
    width: int | None = None,
    show_legend: bool | None = None,
    toggle_legend: bool = True,
    card: bool | None = None,
    theme: ChartTheme | None = None,
    style: Mapping[str, Any] | None = None,
    customize: Callable[[Any], Any] | None = None,
    empty_text: str | None = None,
    on_select: Callable[[str, str | None, float | None], None] | None = None,
) -> ft.Control:
    """Gràfic de barres.

    ``categories``  etiquetes de l'eix X (una per grup de barres).
    ``series``      ``Series``, llista de ``Series``, ``{"nom": [valors]}`` o llista de números.
                    Cada sèrie ha de tenir un valor per categoria (``None`` = sense barra).
    ``stacked``     apila les sèries en una sola barra per categoria.
    ``on_select``   ``f(categoria, nom_sèrie, valor)`` en tocar una barra.

    Tocar un element de la llegenda amaga o mostra aquella sèrie.
    """
    theme = resolve(theme, style)
    value_format = value_format or fmt.number()
    cats = [str(c) for c in categories]
    all_series: list[Series] = to_series(series)
    for s in all_series:
        if len(s.values) != len(cats):
            raise ValueError(
                f"La sèrie '{s.name}' té {len(s.values)} valors però hi ha {len(cats)} categories.")

    colors = [s.color or theme.color(i) for i, s in enumerate(all_series)]
    items = [LegendItem(s.name, s.name, colors[i]) for i, s in enumerate(all_series) if s.name]
    has_data = bool(cats) and any(v is not None for s in all_series for v in s.values)
    if show_legend is None:
        show_legend = len(all_series) > 1

    def render(hidden: set[str]) -> ft.Control:
        vis = [(i, s) for i, s in enumerate(all_series) if s.name not in hidden]
        n = len(cats)

        # --- rang de l'eix Y ------------------------------------------------
        lo = hi = 0.0
        for ci in range(n):
            vals = [s.values[ci] or 0 for _, s in vis]
            if stacked:
                lo = min(lo, sum(v for v in vals if v < 0))
                hi = max(hi, sum(v for v in vals if v > 0))
            else:
                lo, hi = min(lo, *vals), max(hi, *vals)
        if y_min is not None:
            lo = y_min
        if y_max is not None:
            hi = y_max
        if hi == lo:
            hi = lo + 1
        ticks = nice_ticks(lo, hi)

        # --- barres ---------------------------------------------------------
        per_group = 22 if n <= 7 else 14 if n <= 14 else 8 if n <= 31 else 4
        w = bar_width or theme.bar_width or (per_group if stacked else max(4, per_group // max(len(vis), 1)))
        r = theme.bar_radius
        radius = (ft.BorderRadius.all(r) if theme.bar_round_bottom
                  else ft.BorderRadius.only(top_left=r, top_right=r))
        groups = []
        for ci in range(n):
            if stacked:
                pos = neg = 0.0
                stack, lines = [], [cats[ci]]
                for si, s in vis:
                    v = s.values[ci] or 0
                    if v >= 0:
                        stack.append(fch.BarChartRodStackItem(from_y=pos, to_y=pos + v, color=colors[si]))
                        pos += v
                    else:
                        stack.append(fch.BarChartRodStackItem(from_y=neg + v, to_y=neg, color=colors[si]))
                        neg += v
                    lines.append(f"{s.name}: {value_format(v)}" if s.name else value_format(v))
                if len(vis) > 1:
                    lines.append(f"Total: {value_format(pos + neg)}")
                rods = [fch.BarChartRod(from_y=neg, to_y=pos, width=w, stack_items=stack,
                                        border_radius=radius, tooltip=tip(fch.BarChartRodTooltip, "\n".join(lines), theme))]
            else:
                rods = []
                for si, s in vis:
                    v = s.values[ci]
                    head = f"{s.name}\n" if s.name else ""
                    rods.append(fch.BarChartRod(
                        from_y=0, to_y=v or 0, width=w, color=colors[si], border_radius=radius,
                        tooltip=tip(fch.BarChartRodTooltip, f"{head}{cats[ci]}: {value_format(v)}", theme) if v is not None else None,
                        show_tooltip=v is not None))
            groups.append(fch.BarChartGroup(x=ci, rods=rods, spacing=2))

        if theme.bar_track_color:   # "carril" darrere de cada barra
            for g in groups:
                for rod in g.rods:
                    rod.bgcolor, rod.bg_from_y, rod.bg_to_y = theme.bar_track_color, ticks[0], ticks[-1]

        # --- gràfic ---------------------------------------------------------
        step = every_nth(n)
        chart = fch.BarChart(
            groups=groups,
            group_alignment=ft.MainAxisAlignment.SPACE_AROUND,
            min_y=ticks[0], max_y=ticks[-1],
            left_axis=value_axis(ticks, value_format, theme, y_title),
            bottom_axis=positioned_axis([i for i in range(n) if i % step == 0],
                                        [cats[i] for i in range(n) if i % step == 0], theme, x_title),
            horizontal_grid_lines=grid(ticks, theme),
            border=axis_border(theme),
            interactive=True,
            tooltip=fch.BarChartTooltip(**tooltip_kwargs(theme)),
        )
        finish(chart, theme, height, width)

        if on_select:
            def on_event(e: fch.BarChartEvent) -> None:
                if e.type != fch.ChartEventType.TAP_UP or e.group_index is None or e.group_index < 0:
                    return
                ci = e.group_index
                if stacked:
                    k = e.stack_item_index
                    s = vis[k][1] if k is not None and 0 <= k < len(vis) else None
                else:
                    k = e.rod_index
                    s = vis[k][1] if k is not None and 0 <= k < len(vis) else None
                on_select(cats[ci], s.name if s else None, s.values[ci] if s else None)
            chart.on_event = on_event
        return customized(chart, customize)

    return framed(render, items=items, has_data=has_data, theme=theme, title=title, subtitle=subtitle,
                  show_legend=show_legend, toggle_legend=toggle_legend, card=card, empty_text=empty_text)
