"""Visual theme of the charts: everything that can be customized, in one place.

Three layers, from most general to most specific (each one overrides the previous one):

1. **Global theme**   ``set_default_theme(ChartTheme.soft())``
2. **Theme or style of one chart**   ``bar_chart(..., theme=ChartTheme.glass())``  or
   ``bar_chart(..., style=Style(line_width=5, legend_position="top"))``
3. **Direct access to the Flet control**   ``bar_chart(..., customize=lambda c: setattr(c, "opacity", .9))``

By default charts are transparent and use Flet's semantic colors
(``ON_SURFACE``...), so they inherit the app's background and work in light
and dark mode. For custom backgrounds (gradients, images) there are the
``on_dark()``, ``on_light()`` and ``glass()`` presets.
"""
from __future__ import annotations

import colorsys
from dataclasses import dataclass, field, fields, replace
from typing import Any, Mapping

import flet as ft

OKABE_ITO: tuple[str, ...] = (
    "#0072B2", "#E69F00", "#009E73", "#D55E00",
    "#CC79A7", "#56B4E9", "#F0E442", "#999999",
)  # colorblind-friendly palette


@dataclass
class ChartTheme:
    """All the visual values. ``None`` means "automatic / default"."""

    # ---- Colors -----------------------------------------------------------
    palette: tuple[str, ...] = OKABE_ITO
    text_color: str = ft.Colors.ON_SURFACE
    muted_color: str = ft.Colors.ON_SURFACE_VARIANT
    grid_color: str = ft.Colors.with_opacity(0.12, ft.Colors.ON_SURFACE)
    axis_color: str = ft.Colors.with_opacity(0.4, ft.Colors.ON_SURFACE)
    plot_bgcolor: str | None = None              # chart area background

    # ---- Typography -------------------------------------------------------
    font_family: str | None = None
    title_size: int = 16
    title_weight: ft.FontWeight = ft.FontWeight.W_600
    title_align: str = "start"                   # "start" | "center"
    subtitle_size: int = 12
    label_size: int = 11                         # axis labels
    legend_size: int = 12

    # ---- Card (card=True) -------------------------------------------------
    card: bool = False                           # enables the card by default
    card_bgcolor: str | None = None              # None = SURFACE_CONTAINER_LOW
    card_gradient: ft.Gradient | None = None     # if set, replaces the background
    card_border_color: str | None = None         # None = OUTLINE_VARIANT
    card_border_width: float = 1
    card_radius: int = 12
    card_padding: int | ft.Padding = 16
    card_shadow: ft.BoxShadow | list[ft.BoxShadow] | None = None
    card_blur: float | None = None               # background blur (glass effect)

    # ---- Legend -----------------------------------------------------------
    legend_position: str = "bottom"              # "bottom" | "top" | "left" | "right" | "none"
    legend_align: str = "center"                 # "start" | "center" | "end"
    legend_marker: str = "circle"                # "circle" | "square" | "line"
    legend_marker_size: int = 10

    # ---- Gridlines and axes -----------------------------------------------
    show_grid: bool = True
    grid_dash: list[int] | None = None           # e.g. [4, 4] for dashed lines
    grid_width: float = 1
    show_axis_line: bool = True
    show_x_labels: bool = True
    show_y_labels: bool = True

    # ---- Tooltips ---------------------------------------------------------
    tooltip_bgcolor: str | None = None
    tooltip_text_color: str | None = None
    tooltip_radius: int | None = None
    tooltip_padding: int | None = None

    # ---- Sizes and shapes -------------------------------------------------
    height: int = 260
    plot_padding: ft.Margin | int | None = None  # margin around the chart
    animation: bool | int | None = None          # None = Flet default; int = ms
    bar_radius: int = 4
    bar_round_bottom: bool = False               # round the base of the bar too
    bar_width: int | None = None
    bar_track_color: str | None = None           # "track" behind each bar
    line_width: float = 3
    point_radius: float = 3
    area_opacity: float = 0.15
    scatter_radius: float = 5
    pie_size: int = 220
    donut_ratio: float = 0.55                    # donut hole (0..1 of the radius)
    pie_gap: float = 1
    pie_start_angle: float = 0
    pie_label_size: int = 12
    pie_center_size: int = 20
    pie_border_width: float = 0
    pie_border_color: str | None = None
    cell_size: int = 16                          # calendar
    cell_radius: int = 3
    cell_gap: int | None = None
    empty_cell_color: str | None = None
    heat_min_opacity: float = 0.18
    row_height: int = 28                         # timeline
    show_row_dividers: bool = True

    # ---- Texts ------------------------------------------------------------
    empty_text: str = "No data"

    # -----------------------------------------------------------------------
    def color(self, index: int) -> str:
        """Palette color for the given index (cyclic)."""
        return self.palette[index % len(self.palette)]

    def copy(self, **changes: Any) -> "ChartTheme":
        """Copy with changes: ``theme.copy(height=300, card=True)``."""
        return replace(self, **changes)

    # ---- Presets (they accept any field to override it) --------------------
    @classmethod
    def default(cls, **kw) -> "ChartTheme":
        return cls(**kw)

    @classmethod
    def minimal(cls, **kw) -> "ChartTheme":
        """Clean: no axis lines, very soft dashed gridlines."""
        base = dict(show_axis_line=False, grid_dash=[3, 5], bar_radius=2, line_width=2,
                    grid_color=ft.Colors.with_opacity(0.18, ft.Colors.ON_SURFACE))
        return cls(**{**base, **kw})

    @classmethod
    def compact(cls, **kw) -> "ChartTheme":
        """For small spaces: reduced typography and heights."""
        base = dict(height=180, pie_size=150, title_size=14, subtitle_size=11, label_size=10,
                    legend_size=11, card_padding=10, card_radius=10, line_width=2, point_radius=2,
                    cell_size=12, row_height=22, pie_label_size=10, pie_center_size=16)
        return cls(**{**base, **kw})

    @classmethod
    def high_contrast(cls, **kw) -> "ChartTheme":
        """More readable: large text, thick lines and strong gridlines."""
        base = dict(label_size=13, legend_size=14, title_size=18, subtitle_size=14, line_width=4,
                    point_radius=4, grid_color=ft.Colors.with_opacity(0.35, ft.Colors.ON_SURFACE),
                    axis_color=ft.Colors.ON_SURFACE, muted_color=ft.Colors.ON_SURFACE,
                    pie_label_size=14, pie_border_width=2)
        return cls(**{**base, **kw})

    @classmethod
    def soft(cls, **kw) -> "ChartTheme":
        """Rounded, friendly style: very rounded card with shadow, pill-shaped bars."""
        base = dict(card=True, card_radius=28, card_padding=22, card_border_width=0,
                    card_shadow=ft.BoxShadow(blur_radius=18, color=ft.Colors.with_opacity(0.10, "#000000"),
                                             offset=ft.Offset(0, 6)),
                    bar_radius=10, bar_round_bottom=True, bar_track_color=ft.Colors.with_opacity(0.07, ft.Colors.ON_SURFACE),
                    grid_dash=[2, 6], show_axis_line=False, line_width=4, point_radius=4, pie_gap=3,
                    cell_radius=6, legend_marker="circle", title_weight=ft.FontWeight.W_700)
        return cls(**{**base, **kw})

    @classmethod
    def on_dark(cls, **kw) -> "ChartTheme":
        """Fixed light text, for dark backgrounds or gradients that don't follow the Flet theme."""
        base = dict(text_color="#FFFFFF", muted_color=ft.Colors.with_opacity(0.72, "#FFFFFF"),
                    grid_color=ft.Colors.with_opacity(0.16, "#FFFFFF"), axis_color=ft.Colors.with_opacity(0.45, "#FFFFFF"),
                    tooltip_bgcolor="#FFFFFF", tooltip_text_color="#111111",
                    card_border_color=ft.Colors.with_opacity(0.2, "#FFFFFF"))
        return cls(**{**base, **kw})

    @classmethod
    def on_light(cls, **kw) -> "ChartTheme":
        """Fixed dark text, for light backgrounds or soft gradients."""
        base = dict(text_color="#1B1B1F", muted_color=ft.Colors.with_opacity(0.65, "#1B1B1F"),
                    grid_color=ft.Colors.with_opacity(0.12, "#1B1B1F"), axis_color=ft.Colors.with_opacity(0.4, "#1B1B1F"),
                    tooltip_bgcolor="#1B1B1F", tooltip_text_color="#FFFFFF",
                    card_border_color=ft.Colors.with_opacity(0.12, "#1B1B1F"))
        return cls(**{**base, **kw})

    @classmethod
    def glass(cls, **kw) -> "ChartTheme":
        """Translucent card with blur ("glass") on top of a gradient or image.
        Meant for dark/saturated backgrounds (white text)."""
        base = dict(card=True, card_bgcolor=ft.Colors.with_opacity(0.14, "#FFFFFF"),
                    card_border_color=ft.Colors.with_opacity(0.28, "#FFFFFF"), card_border_width=1,
                    card_radius=24, card_padding=20, card_blur=14, bar_radius=8, bar_round_bottom=True,
                    show_axis_line=False, grid_dash=[3, 5],
                    palette=("#FFFFFF", "#FFD166", "#06D6A0", "#EF476F", "#73D2DE", "#B8B8FF", "#FF9F1C", "#CCCCCC"))
        return cls.on_dark(**{**base, **kw})

    @classmethod
    def from_color(cls, seed: str, n: int = 6, **kw) -> "ChartTheme":
        """Monochrome palette derived from a hexadecimal color (e.g. the brand color)."""
        r, g, b = (int(seed[i:i + 2], 16) / 255 for i in (1, 3, 5))
        h, _, s = colorsys.rgb_to_hls(r, g, b)
        shades = []
        for k in range(n):
            light = 0.32 + 0.45 * k / max(n - 1, 1)
            rr, gg, bb = colorsys.hls_to_rgb(h, light, max(s, 0.35))
            shades.append("#%02X%02X%02X" % (round(rr * 255), round(gg * 255), round(bb * 255)))
        return cls(**{"palette": tuple(shades), **kw})


# --------------------------------------------------------------------------- #
# Global theme and layer resolution
# --------------------------------------------------------------------------- #
_default_theme = ChartTheme()
_FIELD_NAMES = {f.name for f in fields(ChartTheme)}


def get_default_theme() -> ChartTheme:
    return _default_theme


def set_default_theme(theme: ChartTheme) -> None:
    """Change the theme of the charts that don't get their own."""
    global _default_theme
    _default_theme = theme


def Style(**overrides: Any) -> dict[str, Any]:
    """One-off changes for a single chart: ``style=Style(line_width=5, legend_position="top")``.
    Accepts any ``ChartTheme`` field and warns you if you get the name wrong."""
    unknown = set(overrides) - _FIELD_NAMES
    if unknown:
        raise TypeError(f"Unknown style fields: {sorted(unknown)}. See ChartTheme.")
    return overrides


def resolve(theme: ChartTheme | None, style: Mapping[str, Any] | None) -> ChartTheme:
    """Final theme of a chart = theme (or the global one) + ``style`` changes."""
    base = theme or _default_theme
    return replace(base, **Style(**style)) if style else base
