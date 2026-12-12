"""Area chart: a line chart with the space under the line filled."""
from __future__ import annotations

from typing import Any

import flet as ft

from .line import line_chart


def area_chart(series: Any, **kwargs) -> ft.Control:
    """Takes exactly the same parameters as ``line_chart`` (``fill`` is already on)."""
    kwargs.setdefault("fill", True)
    return line_chart(series, **kwargs)
