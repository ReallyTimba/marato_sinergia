"""Tema visual compartit per tots els gràfics.

Els colors de text, graelles i eixos usen colors semàntics de Flet
(``ft.Colors.ON_SURFACE`` ...), així que s'adapten sols al mode clar/fosc.
La paleta de sèries és la d'Okabe-Ito, pensada perquè es distingeixi bé
amb daltonisme.
"""
from __future__ import annotations

from dataclasses import dataclass

import flet as ft

OKABE_ITO: tuple[str, ...] = (
    "#0072B2",  # blau
    "#E69F00",  # taronja
    "#009E73",  # verd
    "#D55E00",  # vermelló
    "#CC79A7",  # rosa
    "#56B4E9",  # blau cel
    "#F0E442",  # groc
    "#999999",  # gris
)


@dataclass
class ChartTheme:
    """Tots els valors visuals en un sol lloc. Es pot crear una còpia
    modificada amb ``dataclasses.replace(theme, height=300)``."""

    palette: tuple[str, ...] = OKABE_ITO
    text_color: str = ft.Colors.ON_SURFACE
    muted_color: str = ft.Colors.ON_SURFACE_VARIANT
    grid_color: str = ft.Colors.with_opacity(0.12, ft.Colors.ON_SURFACE)
    axis_color: str = ft.Colors.with_opacity(0.4, ft.Colors.ON_SURFACE)

    title_size: int = 16
    subtitle_size: int = 12
    label_size: int = 11

    height: int = 260          # alçada per defecte dels gràfics cartesians
    pie_size: int = 220        # diàmetre per defecte dels gràfics circulars
    bar_radius: int = 4
    line_width: int = 3

    empty_text: str = "Sense dades"   # text quan no hi ha dades (traduïble)

    def color(self, index: int) -> str:
        """Color de la paleta per a l'índex donat (cíclic)."""
        return self.palette[index % len(self.palette)]


_default_theme = ChartTheme()


def get_default_theme() -> ChartTheme:
    return _default_theme


def set_default_theme(theme: ChartTheme) -> None:
    """Canvia el tema que usen tots els gràfics que no en rebin un de propi."""
    global _default_theme
    _default_theme = theme
