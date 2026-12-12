"""Gràfic d'àrees: un gràfic de línies amb l'espai sota la línia omplert."""
from __future__ import annotations

from typing import Any

import flet as ft

from .line import line_chart


def area_chart(series: Any, **kwargs) -> ft.Control:
    """Admet exactament els mateixos paràmetres que ``line_chart`` (``fill`` ja ve activat)."""
    kwargs.setdefault("fill", True)
    return line_chart(series, **kwargs)
