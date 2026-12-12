"""Gràfic de línies (amb dates, categories o números a l'eix X)."""
from __future__ import annotations

from typing import Mapping

from datetime import date, datetime
from typing import Any, Callable, Sequence

import flet as ft
import flet_charts as fch

from . import formatters as fmt
from ._common import (LegendItem, axis_border, customized, every_nth, finish, framed, grid,
                      nice_ticks, positioned_axis, tip, tooltip_kwargs, value_axis)
from .models import Series, Threshold, to_series
from .theme import ChartTheme, resolve


def _x_mode(series: list[Series], categories: Sequence[Any] | None) -> str:
    if categories:
        return "category"
    for s in series:
        first = next((v for v in (s.x or []) if v is not None), None)
        if first is None:
            continue
        if isinstance(first, (date, datetime)):
            return "date"
        return "category" if isinstance(first, str) else "number"
    return "number"


def _to_num(v: Any, mode: str, cats: dict[str, int]) -> float:
    if mode == "date":
        if isinstance(v, datetime):
            return v.toordinal() + (v.hour * 3600 + v.minute * 60 + v.second) / 86400
        return float(v.toordinal())
    if mode == "category" and isinstance(v, str):
        return float(cats.setdefault(v, len(cats)))
    return float(v)


def line_chart(
    series: Any,
    *,
    categories: Sequence[Any] | None = None,
    thresholds: Sequence[Threshold] | None = None,
    title: str | None = None,
    subtitle: str | None = None,
    x_title: str | None = None,
    y_title: str | None = None,
    value_format: Callable[[float], str] | None = None,
    x_format: Callable[[float], str] | None = None,
    curved: bool = False,
    show_points: bool | None = None,
    fill: bool = False,
    include_zero: bool = False,
    y_min: float | None = None,
    y_max: float | None = None,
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
    """Gràfic de línies amb una o més sèries.

    ``series``      ``Series`` (amb ``x`` opcional: números, dates o text), llista de
                    ``Series``, ``{"nom": [valors]}`` o llista de números.
    ``categories``  etiquetes de l'eix X si les sèries no porten ``x``.
    ``thresholds``  línies horitzontals de referència (``Threshold``).
    ``curved``      línia suavitzada · ``fill`` àrea sota la línia.
    ``show_points`` punts a cada dada (per defecte, només si n'hi ha pocs).
    ``include_zero`` força que l'eix Y inclogui el 0.

    Els valors ``None`` deixen un forat a la línia. Tocar la llegenda amaga/mostra sèries.
    """
    theme = resolve(theme, style)
    value_format = value_format or fmt.number()
    all_series = to_series(series)
    thresholds = list(thresholds or [])
    mode = _x_mode(all_series, categories)

    # --- X numèrica de cada sèrie, calculada una sola vegada -----------------
    cat_index: dict[str, int] = {str(c): i for i, c in enumerate(categories or [])}
    xs: list[list[float]] = []
    for s in all_series:
        raw = s.x if s.x is not None else range(len(s.values))
        if len(raw) != len(s.values):
            raise ValueError(f"La sèrie '{s.name}' té {len(s.values)} valors però {len(raw)} valors d'X.")
        xs.append([_to_num(str(v) if mode == "category" and isinstance(v, str) else v, mode, cat_index)
                   for v in raw])
    cat_labels = list(cat_index)

    colors = [s.color or theme.color(i) for i, s in enumerate(all_series)]
    t_colors = [t.color or theme.muted_color for t in thresholds]
    items = [LegendItem(s.name, s.name, colors[i]) for i, s in enumerate(all_series) if s.name]
    items += [LegendItem(f"__t{i}", t.label, t_colors[i], toggleable=False, dashed=True)
              for i, t in enumerate(thresholds) if t.label]
    has_data = any(v is not None for s in all_series for v in s.values)
    if show_legend is None:
        show_legend = len(items) > 1

    def render(hidden: set[str]) -> ft.Control:
        vis = [i for i, s in enumerate(all_series) if s.name not in hidden]
        pts = [(xs[i][j], v) for i in vis for j, v in enumerate(all_series[i].values) if v is not None]
        x_lo, x_hi = min(p[0] for p in pts), max(p[0] for p in pts)
        y_lo = min([p[1] for p in pts] + [t.value for t in thresholds])
        y_hi = max([p[1] for p in pts] + [t.value for t in thresholds])
        if include_zero:
            y_lo, y_hi = min(y_lo, 0), max(y_hi, 0)
        y_lo = y_min if y_min is not None else y_lo
        y_hi = y_max if y_max is not None else y_hi
        y_ticks = nice_ticks(y_lo, y_hi)

        # --- eix X segons el tipus de dada -----------------------------------
        if mode == "category":
            n = len(cat_labels)
            k = every_nth(n)
            pos = [float(i) for i in range(n) if i % k == 0]
            texts = [cat_labels[int(p)] for p in pos]
            min_x, max_x = (-0.3, n - 0.7) if n > 1 else (-1.0, 1.0)
            x_text = lambda v: cat_labels[int(round(v))] if 0 <= round(v) < n else ""
        elif mode == "date":
            span = x_hi - x_lo
            f = x_format or fmt.date_label("%d/%m/%y" if span > 400 else "%d/%m")
            k = max(2, min(5, int(span) + 1))
            pos = sorted({float(round(x_lo + i * span / (k - 1))) for i in range(k)}) if span else [x_lo]
            texts = [f(p) for p in pos]
            min_x, max_x = (x_lo, x_hi) if span else (x_lo - 1, x_hi + 1)
            x_text = f
        else:
            xt = nice_ticks(x_lo, x_hi, 6)
            f = x_format or fmt.number()
            pos, texts, min_x, max_x = xt, [f(t) for t in xt], xt[0], xt[-1]
            x_text = f

        # --- línies (una per tram sense forats) ------------------------------
        show_pts = show_points if show_points is not None else len(pts) <= 40
        lines = []
        for i in vis:
            s, color = all_series[i], colors[i]
            segment: list[fch.LineChartDataPoint] = []

            s_curved = curved if s.curved is None else s.curved
            s_fill = fill if s.fill is None else s.fill
            s_pts = show_pts if s.show_points is None else s.show_points
            s_dash = [6, 4] if s.dash is True else (list(s.dash) if s.dash else None)

            def flush() -> None:
                if segment:
                    lines.append(fch.LineChartData(
                        points=list(segment), color=color, stroke_width=s.line_width or theme.line_width,
                        curved=s_curved, rounded_stroke_cap=True, dash_pattern=s_dash,
                        point=fch.ChartCirclePoint(color=color, radius=theme.point_radius, stroke_width=0) if s_pts else False,
                        below_line_bgcolor=ft.Colors.with_opacity(theme.area_opacity, color) if s_fill else None))
                    segment.clear()

            for j, v in enumerate(s.values):
                if v is None:
                    flush()
                    continue
                head = f"{s.name}\n" if s.name else ""
                segment.append(fch.LineChartDataPoint(
                    xs[i][j], v, tooltip=tip(fch.LineChartDataPointTooltip, f"{head}{x_text(xs[i][j])}: {value_format(v)}", theme)))
            flush()
        for t, c in zip(thresholds, t_colors):
            lines.append(fch.LineChartData(
                points=[fch.LineChartDataPoint(min_x, t.value, show_tooltip=False),
                        fch.LineChartDataPoint(max_x, t.value, show_tooltip=False)],
                color=c, stroke_width=1.5, dash_pattern=[6, 4], point=False))

        chart = fch.LineChart(
            data_series=lines,
            min_x=min_x, max_x=max_x, min_y=y_ticks[0], max_y=y_ticks[-1],
            left_axis=value_axis(y_ticks, value_format, theme, y_title),
            bottom_axis=positioned_axis(pos, texts, theme, x_title),
            horizontal_grid_lines=grid(y_ticks, theme),
            border=axis_border(theme),
            interactive=True,
            tooltip=fch.LineChartTooltip(**tooltip_kwargs(theme)),
        )
        finish(chart, theme, height, width)
        return customized(chart, customize)

    return framed(render, items=items, has_data=has_data, theme=theme, title=title, subtitle=subtitle,
                  show_legend=show_legend, toggle_legend=toggle_legend, card=card, empty_text=empty_text)
