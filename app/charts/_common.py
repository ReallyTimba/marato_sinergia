"""Peces internes compartides per tots els gràfics (no formen part de l'API pública)."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Callable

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
# Textos i colors
# --------------------------------------------------------------------------- #
def on_color(bg: str) -> str:
    """Negre o blanc segons el color de fons (només si és hexadecimal)."""
    if isinstance(bg, str) and bg.startswith("#") and len(bg) == 7:
        r, g, b = (int(bg[i:i + 2], 16) for i in (1, 3, 5))
        return "#000000" if 0.299 * r + 0.587 * g + 0.114 * b > 160 else "#FFFFFF"
    return "#FFFFFF"


def txt(theme: ChartTheme, text: str, **kw) -> ft.Text:
    """``ft.Text`` amb la tipografia del tema."""
    if theme.font_family:
        kw.setdefault("font_family", theme.font_family)
    return ft.Text(text, **kw)


def label(text: str, theme: ChartTheme, **kw) -> ft.Text:
    """Text petit i atenuat (etiquetes d'eixos)."""
    kw.setdefault("size", theme.label_size)
    kw.setdefault("color", theme.muted_color)
    return txt(theme, text, **kw)


def tip(kind: type, text: str, theme: ChartTheme):
    """Tooltip amb text estilitzat. ``kind`` és la classe de tooltip del gràfic."""
    return kind(text=text, text_style=ft.TextStyle(
        size=theme.label_size + 1, color=theme.tooltip_text_color, font_family=theme.font_family))


def tooltip_kwargs(theme: ChartTheme) -> dict[str, Any]:
    """Estil del globus de tooltip (només el que s'ha definit)."""
    kw = dict(bgcolor=theme.tooltip_bgcolor, border_radius=theme.tooltip_radius, padding=theme.tooltip_padding)
    return {k: v for k, v in kw.items() if v is not None}


# --------------------------------------------------------------------------- #
# Eixos, quadrícula i acabats dels gràfics cartesians
# --------------------------------------------------------------------------- #
def value_axis(ticks: list[float], fmt: Callable[[float], str], theme: ChartTheme,
               title: str | None = None) -> fch.ChartAxis:
    texts = [fmt(t) for t in ticks]
    width = max(len(t) for t in texts) * 6.5 + 10 if theme.show_y_labels else 0
    return fch.ChartAxis(
        labels=[fch.ChartAxisLabel(value=t, label=label(s, theme)) for t, s in zip(ticks, texts)],
        show_labels=theme.show_y_labels, label_size=width,
        title=label(title, theme) if title else None, title_size=22 if title else 0)


def positioned_axis(positions: list[float], texts: list[str], theme: ChartTheme,
                    title: str | None = None) -> fch.ChartAxis:
    return fch.ChartAxis(
        labels=[fch.ChartAxisLabel(value=p, label=label(t, theme)) for p, t in zip(positions, texts)],
        show_labels=theme.show_x_labels, label_size=26 if theme.show_x_labels else 0,
        title=label(title, theme) if title else None, title_size=22 if title else 0)


def grid(ticks: list[float], theme: ChartTheme) -> fch.ChartGridLines | None:
    if not theme.show_grid:
        return None
    step = ticks[1] - ticks[0] if len(ticks) > 1 else None
    return fch.ChartGridLines(interval=step, color=theme.grid_color, width=theme.grid_width,
                              dash_pattern=theme.grid_dash)


def axis_border(theme: ChartTheme) -> ft.Border | None:
    if not theme.show_axis_line:
        return None
    side = ft.BorderSide(1, theme.axis_color)
    return ft.Border(bottom=side, left=side)


def finish(chart: Any, theme: ChartTheme, height: int | None, width: int | None) -> Any:
    """Mida, fons, marges i animació comuns als gràfics cartesians."""
    chart.height = height or theme.height
    if width:
        chart.width = width
    else:
        chart.expand = True
    if theme.plot_bgcolor:
        chart.bgcolor = theme.plot_bgcolor
    if theme.plot_padding is not None:
        chart.margin = theme.plot_padding
    if theme.animation is not None:
        chart.animation = theme.animation
    return chart


def customized(control: Any, customize: Callable[[Any], Any] | None) -> Any:
    """Aplica el ``customize`` de l'usuari (pot modificar el control o retornar-ne un de nou)."""
    if customize is None:
        return control
    result = customize(control)
    return control if result is None else result


# --------------------------------------------------------------------------- #
# Marc comú: títol, subtítol, gràfic, llegenda, estat buit, targeta
# --------------------------------------------------------------------------- #
@dataclass
class LegendItem:
    key: str
    text: str
    color: str
    toggleable: bool = True   # es pot amagar/mostrar tocant-lo
    dashed: bool = False      # marcador de línia en lloc de cercle


def _marker(it: LegendItem, theme: ChartTheme) -> ft.Container:
    s = theme.legend_marker_size
    if it.dashed or theme.legend_marker == "line":
        return ft.Container(width=s + 6, height=3, bgcolor=it.color, border_radius=2)
    return ft.Container(width=s, height=s, bgcolor=it.color,
                        border_radius=s / 2 if theme.legend_marker == "circle" else 2)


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
    card: bool | None = None,
    empty_text: str | None = None,
    empty_height: int | None = None,
) -> ft.Control:
    """Munta el gràfic amb títol, llegenda interactiva i estat buit.

    ``render(hidden)`` retorna el gràfic sense les sèries amb ``key`` a ``hidden``;
    es torna a cridar cada cop que l'usuari amaga o mostra una sèrie.
    """
    card = theme.card if card is None else card
    hidden: set[str] = set()
    head_align = ft.CrossAxisAlignment.CENTER if theme.title_align == "center" else ft.CrossAxisAlignment.START
    header: list[ft.Control] = []
    if title:
        header.append(txt(theme, title, size=theme.title_size, weight=theme.title_weight, color=theme.text_color))
    if subtitle:
        header.append(txt(theme, subtitle, size=theme.subtitle_size, color=theme.muted_color))
    head = [ft.Column(header, spacing=2, horizontal_alignment=head_align)] if header else []

    if not has_data:
        body = ft.Container(height=empty_height or theme.height, alignment=ft.Alignment.CENTER,
                            content=txt(theme, empty_text or theme.empty_text, color=theme.muted_color))
        return _wrap(ft.Column(head + [body], spacing=8, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
                     card, theme)

    pos = theme.legend_position
    horizontal = pos in ("top", "bottom", "none")
    align = {"start": ft.MainAxisAlignment.START, "center": ft.MainAxisAlignment.CENTER,
             "end": ft.MainAxisAlignment.END}[theme.legend_align]
    body_row = ft.Row([render(hidden)], alignment=ft.MainAxisAlignment.CENTER)
    legend: ft.Control = (ft.Row(wrap=True, spacing=12, run_spacing=4, alignment=align) if horizontal
                          else ft.Column(spacing=2, alignment=ft.MainAxisAlignment.CENTER))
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
            if len([i for i in items if i.toggleable and i.key not in hidden]) <= 1:
                return   # sempre n'ha de quedar una de visible
            hidden.add(key)
        refresh()

    for it in items:
        w = ft.Container(
            content=ft.Row([_marker(it, theme), txt(theme, it.text, size=theme.legend_size, color=theme.text_color)],
                           spacing=6, tight=True),
            padding=ft.Padding.symmetric(horizontal=6, vertical=4), border_radius=6,
            on_click=(lambda e, k=it.key: toggle(k)) if (toggle_legend and it.toggleable) else None)
        widgets[it.key] = w
        legend.controls.append(w)

    show = show_legend and items and pos != "none"
    if show and pos in ("left", "right"):
        body_row.expand = True
        pair = [body_row, legend] if pos == "right" else [legend, body_row]
        parts = head + [ft.Row(pair, vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=12)]
    elif show and pos == "top":
        parts = head + [legend, body_row]
    else:
        parts = head + [body_row] + ([legend] if show else [])
    column = ft.Column(parts, spacing=8, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
    return _wrap(column, card, theme)


def _wrap(content: ft.Control, card: bool, theme: ChartTheme) -> ft.Control:
    """Targeta opcional, totalment configurable des del tema."""
    if not card:
        return content
    border = (ft.Border.all(theme.card_border_width, theme.card_border_color or ft.Colors.OUTLINE_VARIANT)
              if theme.card_border_width else None)
    return ft.Container(
        content=content, padding=theme.card_padding, border_radius=theme.card_radius,
        bgcolor=None if theme.card_gradient else (theme.card_bgcolor or ft.Colors.SURFACE_CONTAINER_LOW),
        gradient=theme.card_gradient, border=border, shadow=theme.card_shadow, blur=theme.card_blur,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS)
