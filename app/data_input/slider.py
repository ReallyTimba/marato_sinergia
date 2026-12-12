"""Numeric value picked by dragging."""
from __future__ import annotations

from typing import Callable

import flet as ft

from .base import InputField, safe_update
from .i18n import Text, format_number, resolve


class Slider(InputField):
    """
    Args:
        min, max, step: allowed values.
        unit: shown after the value ("h", "°C"...).
        min_label, max_label: texts under both ends.
        zones: [(upper_limit, color), ...] to colour the slider by value.
        value_format: custom ``value -> text``.
    """

    def __init__(self, key: str, *, min: float = 0, max: float = 10, step: float = 1, unit: str = "",
                 min_label: Text = None, max_label: Text = None,
                 zones: list[tuple[float, str]] | None = None,
                 value_format: Callable[[float], str] | None = None, show_value: bool = True, **kw):
        if max <= min or step <= 0:
            raise ValueError("Slider needs max > min and step > 0")
        self.min, self.max, self.step = min, max, step
        self.unit, self.min_label, self.max_label = unit, min_label, max_label
        self.zones = sorted(zones or [])
        self.value_format, self.show_value = value_format, show_value
        self._slider: ft.Slider | None = None
        super().__init__(key, **kw)
        self._sync()

    def _normalize(self, value):
        if value is None:
            return None
        value = self.min + round((value - self.min) / self.step) * self.step
        value = round(max(self.min, min(self.max, value)), 6)
        return int(value) if value == int(value) else value

    def _format(self, value) -> str:
        if self.value_format:
            return self.value_format(value)
        return f"{format_number(value)} {self.unit}".strip()

    def _color(self) -> str:
        if self._value is None:
            return self.theme.muted_color
        for limit, color in self.zones:
            if self._value <= limit:
                return color
        return self.theme.accent_color

    def _build(self) -> ft.Control:
        t = self.theme
        self._slider = ft.Slider(
            min=self.min, max=self.max, divisions=max(1, round((self.max - self.min) / self.step)),
            value=self.min if self._value is None else self._value, active_color=self._color(),
            # on_change_start makes a single tap on the minimum count as an answer
            on_change_start=lambda e: self._drag(e.control.value),
            on_change=lambda e: self._drag(e.control.value),
            on_change_end=lambda e: self._release(e.control.value))
        self._value_text = self._text(self.display_value, size=t.value_size, color=self._color(),
                                      weight=ft.FontWeight.BOLD, text_align=ft.TextAlign.CENTER)
        parts: list[ft.Control] = [self._value_text] if self.show_value else []
        parts.append(self._slider)
        if self.min_label or self.max_label:
            parts.append(ft.Row([self._text(resolve(x), size=t.help_size, color=t.muted_color)
                                 for x in (self.min_label, self.max_label)],
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN))
        return ft.Column(parts, spacing=0, tight=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)

    def _release(self, raw: float) -> None:
        self._user_change(raw, redraw=False)
        if self.clearable:   # the clear button appears only once there is a value
            self.refresh()

    def _drag(self, raw: float) -> None:
        # Update in place: rebuilding the control would interrupt the drag.
        self._user_change(raw, commit=False, redraw=False)
        self._value_text.value = self.display_value
        self._value_text.color = self._slider.active_color = self._color()
        safe_update(self.control)
