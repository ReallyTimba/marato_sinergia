"""Peces internes compartides per tots els gràfics (no formen part de l'API pública)."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

import flet as ft
import flet_charts as fch

from .theme import ChartTheme


# --------------------------------------------------------------------------- #
# Càlcul d'eixos
# --------------------------------------------------------------------------- #
def nice_ticks(lo: float, hi: float, target: int = 5) -> list[float]:
    """Marques "rodones" que cobreixen [lo, hi] (p. ex. 0, 10, 20, 30)."""
    if hi < lo:
        lo, hi = hi, lo
    if hi == lo:
        pad = abs(hi) * 0.1 or 1.0
        lo, hi = lo - pad, hi + pad
    raw = (hi - lo) / max(target, 1)
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if raw <= m * mag)
    start = math.floor(lo / step + 1e-9) * step
    n = int(math.ceil(hi / step - 1e-9) - math.floor(lo / step + 1e-9))
    return [round(start + i * step, 10) for i in range(n + 1)]


def every_nth(n_items: int, max_labels: int = 7) -> int:
    """Cada quantes etiquetes en mostrem una perquè no se solapin."""
    return max(1, math.ceil(n_items / max_labels))


# --------------------------------------------------------------------------- #
# Colors i textos
# --------------------------------------------------------------------------- #
def on_color(bg: str) -> str:
    """Negre o blanc segons el color de fons (només si és hexadecimal)."""
    if isinstance(bg, str) and bg.startswith("#") and len(bg) == 7:
        r, g, b = (int(bg[i:i + 2], 16) for i in (1, 3, 5))
        return "#000000" if 0.299 * r + 0.587 * g + 0.114 * b > 160 else "#FFFFFF"
    return "#FFFFFF"


def label(text: str, theme: ChartTheme, **kw) -> ft.Text:
    kw.setdefault("size", theme.label_size)
    kw.setdefault("color", theme.muted_color)
    return ft.Text(text, **kw)


# --------------------------------------------------------------------------- #
# Eixos i quadrícula
# --------------------------------------------------------------------------- #
def value_axis(ticks: list[float], fmt: Callable[[float], str], theme: ChartTheme,
               title: str | None = None) -> fch.ChartAxis:
    texts = [fmt(t) for t in ticks]
    width = max(len(t) for t in texts) * 6.5 + 10
    return fch.ChartAxis(
        labels=[fch.ChartAxisLabel(value=t, label=label(s, theme)) for t, s in zip(ticks, texts)],
        label_size=width,
        title=label(title, theme) if title else None,
        title_size=22 if title else 0,
    )


def positioned_axis(positions: list[float], texts: list[str], theme: ChartTheme,
                    title: str | None = None) -> fch.ChartAxis:
    return fch.ChartAxis(
        labels=[fch.ChartAxisLabel(value=p, label=label(t, theme)) for p, t in zip(positions, texts)],
        label_size=26,
        title=label(title, theme) if title else None,
        title_size=22 if title else 0,
    )


def grid(ticks: list[float], theme: ChartTheme) -> fch.ChartGridLines:
    step = ticks[1] - ticks[0] if len(ticks) > 1 else None
    return fch.ChartGridLines(interval=step, color=theme.grid_color, width=1)


def axis_border(theme: ChartTheme) -> ft.Border:
    side = ft.BorderSide(1, theme.axis_color)
    return ft.Border(bottom=side, left=side)


# --------------------------------------------------------------------------- #
# Marc comú: títol, subtítol, gràfic, llegenda, estat buit
# --------------------------------------------------------------------------- #
@dataclass
class LegendItem:
    key: str
    text: str
    color: str
    toggleable: bool = True   # es pot amagar/mostrar tocant-lo
    dashed: bool = False      # marcador de línia en lloc de cercle


def framed(
    render: Callable[[set[str]], ft.Control],
    *,
    items: list[LegendItem],
    has_data: bool,
    theme: ChartTheme,
    title: str | None = None,
    subtitle: str | None = None,
    show_legend: bool = True,
    toggle_legend: bool = True,
    card: bool = False,
    empty_text: str | None = None,
    empty_height: int | None = None,
) -> ft.Control:
    """Munta el gràfic amb títol, llegenda interactiva i estat buit.

    ``render(hidden)`` ha de retornar el gràfic de Flet sense les sèries
    el ``key`` de les quals sigui a ``hidden``. Es torna a cridar cada
    vegada que l'usuari amaga o mostra una sèrie des de la llegenda.
    """
    hidden: set[str] = set()
    header: list[ft.Control] = []
    if title:
        header.append(ft.Text(title, size=theme.title_size, weight=ft.FontWeight.W_600, color=theme.text_color))
    if subtitle:
        header.append(ft.Text(subtitle, size=theme.subtitle_size, color=theme.muted_color))

    if not has_data:
        body: ft.Control = ft.Container(
            height=empty_height or theme.height,
            alignment=ft.Alignment.CENTER,
            content=ft.Text(empty_text or theme.empty_text, color=theme.muted_color),
        )
        return _wrap(ft.Column(header + [body], spacing=8), card)

    body_row = ft.Row([render(hidden)], alignment=ft.MainAxisAlignment.CENTER)
    legend_row = ft.Row(wrap=True, spacing=12, run_spacing=4, alignment=ft.MainAxisAlignment.CENTER)
    widgets: dict[str, ft.Container] = {}

    def refresh() -> None:
        body_row.controls = [render(hidden)]
        for k, w in widgets.items():
            w.opacity = 0.4 if k in hidden else 1.0
        try:
            column.update()
        except RuntimeError:  # encara no està afegit a la pàgina
            pass

    def toggle(key: str) -> None:
        if key in hidden:
            hidden.discard(key)
        else:
            visible = [i for i in items if i.toggleable and i.key not in hidden]
            if len(visible) <= 1:   # sempre n'ha de quedar una de visible
                return
            hidden.add(key)
        refresh()

    for it in items:
        marker = ft.Container(
            width=14 if it.dashed else 10, height=3 if it.dashed else 10,
            bgcolor=it.color, border_radius=5 if not it.dashed else 0,
        )
        w = ft.Container(
            content=ft.Row([marker, ft.Text(it.text, size=theme.label_size + 1, color=theme.text_color)],
                           spacing=6, tight=True),
            padding=ft.Padding.symmetric(horizontal=6, vertical=4),
            border_radius=6,
            on_click=(lambda e, k=it.key: toggle(k)) if (toggle_legend and it.toggleable) else None,
        )
        widgets[it.key] = w
        legend_row.controls.append(w)

    parts = header + [body_row]
    if show_legend and items:
        parts.append(legend_row)
    column = ft.Column(parts, spacing=8, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
    return _wrap(column, card)


def _wrap(content: ft.Control, card: bool) -> ft.Control:
    if not card:
        return content
    return ft.Container(
        content=content,
        padding=16,
        border_radius=12,
        bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
        border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
    )
