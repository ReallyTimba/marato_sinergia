"""Gràfic circular i d'anell (donut)."""
from __future__ import annotations

from typing import Mapping

from typing import Any, Callable

import flet as ft
import flet_charts as fch

from . import formatters as fmt
from ._common import LegendItem, customized, framed, on_color, txt
from .models import Slice, to_slices
from .theme import ChartTheme, resolve


def pie_chart(
    data: Any,
    *,
    donut: bool = False,
    center: str | ft.Control | None = None,
    show_percent: bool = True,
    title: str | None = None,
    subtitle: str | None = None,
    value_format: Callable[[float], str] | None = None,
    size: int | None = None,
    show_legend: bool = True,
    toggle_legend: bool = True,
    card: bool | None = None,
    theme: ChartTheme | None = None,
    style: Mapping[str, Any] | None = None,
    customize: Callable[[Any], Any] | None = None,
    empty_text: str | None = None,
    on_select: Callable[[str, float], None] | None = None,
) -> ft.Control:
    """Gràfic circular.

    ``data``          ``{"etiqueta": valor}``, llista de ``Slice`` o de tuples ``(etiqueta, valor[, color])``.
    ``donut``         fa un forat al mig; allà es pot posar ``center`` (text o qualsevol control).
    ``show_percent``  mostra el % dins de cada porció (només si ocupa prou).
    ``on_select``     ``f(etiqueta, valor)`` en tocar una porció.

    La llegenda mostra etiqueta, valor i percentatge; tocar-la amaga/mostra la porció.
    """
    theme = resolve(theme, style)
    value_format = value_format or fmt.number()
    slices: list[Slice] = [s for s in to_slices(data) if s.value is not None and s.value > 0]
    colors = [s.color or theme.color(i) for i, s in enumerate(slices)]
    pct = fmt.percent(0)

    def legend_text(s: Slice, total: float) -> str:
        return f"{s.label} · {value_format(s.value)} ({pct(100 * s.value / total)})" if total else s.label

    grand_total = sum(s.value for s in slices)
    items = [LegendItem(s.label, legend_text(s, grand_total), colors[i]) for i, s in enumerate(slices)]
    d = size or theme.pie_size

    def render(hidden: set[str]) -> ft.Control:
        vis = [(i, s) for i, s in enumerate(slices) if s.label not in hidden]
        total = sum(s.value for _, s in vis)
        half = d / 2
        hole = half * theme.donut_ratio if donut else 0
        sections = [
            fch.PieChartSection(
                value=s.value, color=colors[i], radius=half - hole,
                title=pct(100 * s.value / total) if show_percent and s.value / total >= 0.06 else "",
                title_style=ft.TextStyle(size=theme.pie_label_size, weight=ft.FontWeight.W_600,
                                         color=on_color(colors[i]), font_family=theme.font_family),
                border_side=ft.BorderSide(theme.pie_border_width, theme.pie_border_color or ft.Colors.TRANSPARENT),
            )
            for i, s in vis
        ]
        pie = fch.PieChart(sections=sections, center_space_radius=hole, sections_space=theme.pie_gap,
                           start_degree_offset=theme.pie_start_angle, width=d, height=d)
        if on_select:
            def on_event(e: fch.PieChartEvent) -> None:
                k = e.section_index
                if e.type == fch.ChartEventType.TAP_UP and k is not None and 0 <= k < len(vis):
                    on_select(vis[k][1].label, vis[k][1].value)
            pie.on_event = on_event
        pie = customized(pie, customize)
        if donut and center is not None:
            content = (txt(theme, center, size=theme.pie_center_size, weight=ft.FontWeight.W_700, color=theme.text_color,
                               text_align=ft.TextAlign.CENTER) if isinstance(center, str) else center)
            return ft.Stack(
                [pie, ft.Container(content=content, alignment=ft.Alignment.CENTER,
                                   left=0, top=0, right=0, bottom=0)],
                width=d, height=d)
        return pie

    return framed(render, items=items, has_data=bool(slices), theme=theme, title=title, subtitle=subtitle,
                  show_legend=show_legend, toggle_legend=toggle_legend, card=card,
                  empty_text=empty_text, empty_height=d)
