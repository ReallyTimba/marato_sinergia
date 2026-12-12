"""Tema visual dels gràfics: tot el que es pot personalitzar, en un sol lloc.

Tres capes, de més general a més concreta (cada una sobreescriu l'anterior):

1. **Tema global**   ``set_default_theme(ChartTheme.soft())``
2. **Tema o estil d'un gràfic**   ``bar_chart(..., theme=ChartTheme.glass())``  o
   ``bar_chart(..., style=Style(line_width=5, legend_position="top"))``
3. **Accés directe al control de Flet**   ``bar_chart(..., customize=lambda c: setattr(c, "opacity", .9))``

Per defecte els gràfics són transparents i usen colors semàntics de Flet
(``ON_SURFACE``...), així que hereten el fons de l'app i funcionen en mode
clar i fosc. Per a fons propis (degradats, imatges) hi ha els presets
``on_dark()``, ``on_light()`` i ``glass()``.
"""
from __future__ import annotations

import colorsys
from dataclasses import dataclass, field, fields, replace
from typing import Any, Mapping

import flet as ft

OKABE_ITO: tuple[str, ...] = (
    "#0072B2", "#E69F00", "#009E73", "#D55E00",
    "#CC79A7", "#56B4E9", "#F0E442", "#999999",
)  # paleta apta per a daltonisme


@dataclass
class ChartTheme:
    """Tots els valors visuals. ``None`` vol dir "automàtic / per defecte"."""

    # ---- Colors -----------------------------------------------------------
    palette: tuple[str, ...] = OKABE_ITO
    text_color: str = ft.Colors.ON_SURFACE
    muted_color: str = ft.Colors.ON_SURFACE_VARIANT
    grid_color: str = ft.Colors.with_opacity(0.12, ft.Colors.ON_SURFACE)
    axis_color: str = ft.Colors.with_opacity(0.4, ft.Colors.ON_SURFACE)
    plot_bgcolor: str | None = None              # fons de l'àrea del gràfic

    # ---- Tipografia -------------------------------------------------------
    font_family: str | None = None
    title_size: int = 16
    title_weight: ft.FontWeight = ft.FontWeight.W_600
    title_align: str = "start"                   # "start" | "center"
    subtitle_size: int = 12
    label_size: int = 11                         # etiquetes d'eixos
    legend_size: int = 12

    # ---- Targeta (card=True) ----------------------------------------------
    card: bool = False                           # activa la targeta per defecte
    card_bgcolor: str | None = None              # None = SURFACE_CONTAINER_LOW
    card_gradient: ft.Gradient | None = None     # si hi és, substitueix el fons
    card_border_color: str | None = None         # None = OUTLINE_VARIANT
    card_border_width: float = 1
    card_radius: int = 12
    card_padding: int | ft.Padding = 16
    card_shadow: ft.BoxShadow | list[ft.BoxShadow] | None = None
    card_blur: float | None = None               # desenfocament del fons (efecte vidre)

    # ---- Llegenda ---------------------------------------------------------
    legend_position: str = "bottom"              # "bottom" | "top" | "left" | "right" | "none"
    legend_align: str = "center"                 # "start" | "center" | "end"
    legend_marker: str = "circle"                # "circle" | "square" | "line"
    legend_marker_size: int = 10

    # ---- Graelles i eixos -------------------------------------------------
    show_grid: bool = True
    grid_dash: list[int] | None = None           # p. ex. [4, 4] per a línies discontínues
    grid_width: float = 1
    show_axis_line: bool = True
    show_x_labels: bool = True
    show_y_labels: bool = True

    # ---- Tooltips ---------------------------------------------------------
    tooltip_bgcolor: str | None = None
    tooltip_text_color: str | None = None
    tooltip_radius: int | None = None
    tooltip_padding: int | None = None

    # ---- Mides i formes ---------------------------------------------------
    height: int = 260
    plot_padding: ft.Margin | int | None = None  # marge al voltant del gràfic
    animation: bool | int | None = None          # None = per defecte de Flet; int = ms
    bar_radius: int = 4
    bar_round_bottom: bool = False               # arrodonir també la base de la barra
    bar_width: int | None = None
    bar_track_color: str | None = None           # "carril" darrere de cada barra
    line_width: float = 3
    point_radius: float = 3
    area_opacity: float = 0.15
    scatter_radius: float = 5
    pie_size: int = 220
    donut_ratio: float = 0.55                    # forat del donut (0..1 del radi)
    pie_gap: float = 1
    pie_start_angle: float = 0
    pie_label_size: int = 12
    pie_center_size: int = 20
    pie_border_width: float = 0
    pie_border_color: str | None = None
    cell_size: int = 16                          # calendari
    cell_radius: int = 3
    cell_gap: int | None = None
    empty_cell_color: str | None = None
    heat_min_opacity: float = 0.18
    row_height: int = 28                         # línia de temps
    show_row_dividers: bool = True

    # ---- Textos -----------------------------------------------------------
    empty_text: str = "Sense dades"

    # -----------------------------------------------------------------------
    def color(self, index: int) -> str:
        """Color de la paleta per a l'índex donat (cíclic)."""
        return self.palette[index % len(self.palette)]

    def copy(self, **changes: Any) -> "ChartTheme":
        """Còpia amb canvis: ``theme.copy(height=300, card=True)``."""
        return replace(self, **changes)

    # ---- Presets (accepten qualsevol camp per sobreescriure'l) -------------
    @classmethod
    def default(cls, **kw) -> "ChartTheme":
        return cls(**kw)

    @classmethod
    def minimal(cls, **kw) -> "ChartTheme":
        """Net: sense línia d'eixos, graelles molt suaus i discontínues."""
        base = dict(show_axis_line=False, grid_dash=[3, 5], bar_radius=2, line_width=2,
                    grid_color=ft.Colors.with_opacity(0.18, ft.Colors.ON_SURFACE))
        return cls(**{**base, **kw})

    @classmethod
    def compact(cls, **kw) -> "ChartTheme":
        """Per a espais petits: tipografia i alçades reduïdes."""
        base = dict(height=180, pie_size=150, title_size=14, subtitle_size=11, label_size=10,
                    legend_size=11, card_padding=10, card_radius=10, line_width=2, point_radius=2,
                    cell_size=12, row_height=22, pie_label_size=10, pie_center_size=16)
        return cls(**{**base, **kw})

    @classmethod
    def high_contrast(cls, **kw) -> "ChartTheme":
        """Més llegible: text gran, línies gruixudes i graelles marcades."""
        base = dict(label_size=13, legend_size=14, title_size=18, subtitle_size=14, line_width=4,
                    point_radius=4, grid_color=ft.Colors.with_opacity(0.35, ft.Colors.ON_SURFACE),
                    axis_color=ft.Colors.ON_SURFACE, muted_color=ft.Colors.ON_SURFACE,
                    pie_label_size=14, pie_border_width=2)
        return cls(**{**base, **kw})

    @classmethod
    def soft(cls, **kw) -> "ChartTheme":
        """Estil arrodonit i amable: targeta molt rodona amb ombra, barres en pastilla."""
        base = dict(card=True, card_radius=28, card_padding=22, card_border_width=0,
                    card_shadow=ft.BoxShadow(blur_radius=18, color=ft.Colors.with_opacity(0.10, "#000000"),
                                             offset=ft.Offset(0, 6)),
                    bar_radius=10, bar_round_bottom=True, bar_track_color=ft.Colors.with_opacity(0.07, ft.Colors.ON_SURFACE),
                    grid_dash=[2, 6], show_axis_line=False, line_width=4, point_radius=4, pie_gap=3,
                    cell_radius=6, legend_marker="circle", title_weight=ft.FontWeight.W_700)
        return cls(**{**base, **kw})

    @classmethod
    def on_dark(cls, **kw) -> "ChartTheme":
        """Text clar fix, per a fons foscos o degradats que no segueixen el tema de Flet."""
        base = dict(text_color="#FFFFFF", muted_color=ft.Colors.with_opacity(0.72, "#FFFFFF"),
                    grid_color=ft.Colors.with_opacity(0.16, "#FFFFFF"), axis_color=ft.Colors.with_opacity(0.45, "#FFFFFF"),
                    tooltip_bgcolor="#FFFFFF", tooltip_text_color="#111111",
                    card_border_color=ft.Colors.with_opacity(0.2, "#FFFFFF"))
        return cls(**{**base, **kw})

    @classmethod
    def on_light(cls, **kw) -> "ChartTheme":
        """Text fosc fix, per a fons clars o degradats suaus."""
        base = dict(text_color="#1B1B1F", muted_color=ft.Colors.with_opacity(0.65, "#1B1B1F"),
                    grid_color=ft.Colors.with_opacity(0.12, "#1B1B1F"), axis_color=ft.Colors.with_opacity(0.4, "#1B1B1F"),
                    tooltip_bgcolor="#1B1B1F", tooltip_text_color="#FFFFFF",
                    card_border_color=ft.Colors.with_opacity(0.12, "#1B1B1F"))
        return cls(**{**base, **kw})

    @classmethod
    def glass(cls, **kw) -> "ChartTheme":
        """Targeta translúcida amb desenfocament ("vidre") per sobre d'un degradat o imatge.
        Pensat per a fons foscos/saturats (text blanc)."""
        base = dict(card=True, card_bgcolor=ft.Colors.with_opacity(0.14, "#FFFFFF"),
                    card_border_color=ft.Colors.with_opacity(0.28, "#FFFFFF"), card_border_width=1,
                    card_radius=24, card_padding=20, card_blur=14, bar_radius=8, bar_round_bottom=True,
                    show_axis_line=False, grid_dash=[3, 5],
                    palette=("#FFFFFF", "#FFD166", "#06D6A0", "#EF476F", "#73D2DE", "#B8B8FF", "#FF9F1C", "#CCCCCC"))
        return cls.on_dark(**{**base, **kw})

    @classmethod
    def from_color(cls, seed: str, n: int = 6, **kw) -> "ChartTheme":
        """Paleta monocroma derivada d'un color hexadecimal (p. ex. el color de la marca)."""
        r, g, b = (int(seed[i:i + 2], 16) / 255 for i in (1, 3, 5))
        h, _, s = colorsys.rgb_to_hls(r, g, b)
        shades = []
        for k in range(n):
            light = 0.32 + 0.45 * k / max(n - 1, 1)
            rr, gg, bb = colorsys.hls_to_rgb(h, light, max(s, 0.35))
            shades.append("#%02X%02X%02X" % (round(rr * 255), round(gg * 255), round(bb * 255)))
        return cls(**{"palette": tuple(shades), **kw})


# --------------------------------------------------------------------------- #
# Tema global i resolució de capes
# --------------------------------------------------------------------------- #
_default_theme = ChartTheme()
_FIELD_NAMES = {f.name for f in fields(ChartTheme)}


def get_default_theme() -> ChartTheme:
    return _default_theme


def set_default_theme(theme: ChartTheme) -> None:
    """Canvia el tema dels gràfics que no en rebin un de propi."""
    global _default_theme
    _default_theme = theme


def Style(**overrides: Any) -> dict[str, Any]:
    """Canvis puntuals d'un sol gràfic: ``style=Style(line_width=5, legend_position="top")``.
    Accepta qualsevol camp de ``ChartTheme`` i avisa si t'equivoques en el nom."""
    unknown = set(overrides) - _FIELD_NAMES
    if unknown:
        raise TypeError(f"Camps d'estil desconeguts: {sorted(unknown)}. Consulta ChartTheme.")
    return overrides


def resolve(theme: ChartTheme | None, style: Mapping[str, Any] | None) -> ChartTheme:
    """Tema final d'un gràfic = tema (o el global) + canvis de ``style``."""
    base = theme or _default_theme
    return replace(base, **Style(**style)) if style else base
