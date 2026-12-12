"""Numeric value changed with big − and + buttons."""
from __future__ import annotations

import asyncio

import flet as ft

from .base import InputField, safe_update
from .i18n import format_number, tr


class Stepper(InputField):
    """
    Args:
        min, max, step: allowed values (``max=None`` means no upper limit).
        start: value used on the first press when not answered yet.
        unit: shown after the value.
        repeat_delay: seconds between steps while a button is held (it speeds up after 8 steps).
    """

    def __init__(self, key: str, *, min: float = 0, max: float | None = None, step: float = 1,
                 start: float | None = None, unit: str = "", repeat_delay: float = 0.15, **kw):
        if step <= 0 or (max is not None and max <= min):
            raise ValueError("Stepper needs max > min and step > 0")
        self.min, self.max, self.step, self.unit = min, max, step, unit
        self.start = min if start is None else start
        self.repeat_delay = repeat_delay
        self._holding = 0   # id of the active hold, 0 if none
        self._holds = 0
        super().__init__(key, **kw)
        self._sync()

    def _normalize(self, value):
        if value is None:
            return None
        value = value if self.max is None else min(self.max, value)
        value = round(max(self.min, value), 6)
        return int(value) if value == int(value) else value

    def _format(self, value) -> str:
        return f"{format_number(value)} {self.unit}".strip()

    def _next_value(self, direction: int):
        return self.start if self._value is None else self._normalize(self._value + direction * self.step)

    def _press(self, direction: int) -> None:
        self._user_change(self._next_value(direction))

    async def _hold(self, direction: int) -> None:
        self._holds += 1
        hold = self._holding = self._holds
        for count in range(500):   # safety limit in case the release event is lost
            new = self._next_value(direction)
            if self._holding != hold or self.disabled or new == self._value:
                break
            # update in place: rebuilding the buttons would lose the release event
            self._user_change(new, commit=False, redraw=False)
            self._value_text.value = self.display_value
            safe_update(self._value_text)
            await asyncio.sleep(self.repeat_delay if count < 8 else self.repeat_delay / 3)

    def _release(self) -> None:
        if not self._holding:
            return
        self._holding = 0
        self._commit()
        self.refresh()

    def _build(self) -> ft.Control:
        t = self.theme
        size = t.icon_size + 30   # big touch target

        def button(icon, tip, direction, limit):
            off = self._value is not None and self._value == limit

            async def hold(e):
                await self._hold(direction)

            return ft.GestureDetector(
                on_tap=lambda e: self._press(direction),
                on_long_press_start=hold,
                on_long_press_end=lambda e: self._release(),
                on_long_press_cancel=lambda e: self._release(),
                content=ft.Container(
                    ft.Icon(icon, size=t.icon_size + 6, color=t.muted_color if off else t.accent_color,
                            semantics_label=tr(tip)),
                    width=size, height=size, border_radius=size / 2, alignment=ft.Alignment.CENTER,
                    bgcolor=t.option_bgcolor or ft.Colors.SURFACE_CONTAINER_HIGHEST))

        self._value_text = self._text(self.display_value, size=t.value_size + 6, weight=ft.FontWeight.BOLD,
                                      text_align=ft.TextAlign.CENTER)
        return ft.Row([
            button(ft.Icons.REMOVE, "decrease", -1, self.min),
            ft.Container(self._value_text, width=t.value_size * 6),
            button(ft.Icons.ADD, "increase", 1, self.max),
        ], alignment=ft.MainAxisAlignment.CENTER)
