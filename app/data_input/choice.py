"""Pick one option, several options, or yes/no."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import flet as ft

from .base import InputField
from .i18n import Text, resolve, tr


@dataclass
class Option:
    value: Any
    label: Text = None
    icon: str | None = None   # an ft.Icons value or an emoji


def to_options(options) -> list[Option]:
    """Accepts Option objects, (value, label[, icon]) tuples, {value: label} or plain values."""
    if isinstance(options, dict):
        return [Option(v, label) for v, label in options.items()]
    out = []
    for o in options:
        if isinstance(o, Option):
            out.append(o)
        elif isinstance(o, tuple):
            out.append(Option(*o))
        else:
            out.append(Option(o, str(o)))
    return out


class _ChoiceField(InputField):
    VARIANTS: tuple[str, ...] = ()

    def __init__(self, key: str, options, *, variant: str = "chips", **kw):
        if variant not in self.VARIANTS:
            raise ValueError(f"variant must be one of {self.VARIANTS}")
        self.options = to_options(options)
        self.variant = variant
        super().__init__(key, **kw)
        self._sync()

    def _option_label(self, value: Any) -> str:
        for o in self.options:
            if o.value == value:
                return resolve(o.label) or str(o.value)
        return str(value)

    def _selected(self, value: Any) -> bool:
        raise NotImplementedError

    def _pick(self, value: Any) -> None:
        raise NotImplementedError

    def _icon(self, icon, size: int, color: str | None = None) -> ft.Control:
        if isinstance(icon, str):   # emoji
            return ft.Text(icon, size=size)
        return ft.Icon(icon, size=size, color=color)

    def _chips(self) -> ft.Control:
        t = self.theme

        def chip(o: Option):
            on = self._selected(o.value)
            return ft.Chip(
                label=self._text(resolve(o.label) or str(o.value), color=t.on_accent_color if on else None),
                leading=self._icon(o.icon, t.option_size + 2) if o.icon else None,
                selected=on, selected_color=t.accent_color, bgcolor=t.option_bgcolor, show_checkmark=False,
                on_select=lambda e, v=o.value: self._pick(v))

        return ft.Row([chip(o) for o in self.options], wrap=True, spacing=t.spacing, run_spacing=t.spacing)

    def _cards(self) -> ft.Control:
        """Big tiles with an icon or emoji on top."""
        t = self.theme

        def tile(o: Option):
            on = self._selected(o.value)
            color = t.on_accent_color if on else t.text_color
            parts = [self._icon(o.icon, t.icon_size, color)] if o.icon else []
            parts.append(self._text(resolve(o.label) or str(o.value), color=color, text_align=ft.TextAlign.CENTER))
            return ft.Container(
                ft.Column(parts, tight=True, spacing=4, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                padding=10, border_radius=t.card_radius, ink=True, width=t.icon_size * 3.4,
                bgcolor=t.accent_color if on else t.option_bgcolor or ft.Colors.SURFACE_CONTAINER_HIGHEST,
                on_click=lambda e, v=o.value: self._pick(v))

        return ft.Row([tile(o) for o in self.options], wrap=True, spacing=t.spacing, run_spacing=t.spacing,
                      alignment=ft.MainAxisAlignment.CENTER)


class SingleChoice(_ChoiceField):
    """One option. ``value`` is the option's value.

    variant: "chips", "cards", "segmented" (2-5 options), "radio" or "dropdown".
    ``deselectable``: tapping the selected chip/card again leaves it unanswered.
    """

    VARIANTS = ("chips", "cards", "segmented", "radio", "dropdown")

    def __init__(self, key: str, options, *, deselectable: bool = True, **kw):
        self.deselectable = deselectable
        super().__init__(key, options, **kw)

    def _format(self, value) -> str:
        return self._option_label(value)

    def _selected(self, value) -> bool:
        return self._value is not None and self._value == value

    def _pick(self, value) -> None:
        self._user_change(None if self._selected(value) and self.deselectable else value)

    def _index(self) -> str | None:
        return next((str(i) for i, o in enumerate(self.options) if self._selected(o.value)), None)

    def _from_index(self, index: str | None) -> None:
        self._user_change(None if index is None else self.options[int(index)].value)

    def _build(self) -> ft.Control:
        # Flet controls only handle strings, so options are identified by their position.
        t = self.theme
        items = list(enumerate(self.options))
        if self.variant == "chips":
            return self._chips()
        if self.variant == "cards":
            return self._cards()
        if self.variant == "segmented":
            index = self._index()
            return ft.SegmentedButton(
                style=ft.ButtonStyle(bgcolor={ft.ControlState.SELECTED: t.accent_color,
                                              # a None entry would break the rendering
                                              ft.ControlState.DEFAULT: t.option_bgcolor or ft.Colors.TRANSPARENT}),
                segments=[ft.Segment(value=str(i), label=self._text(
                    resolve(o.label) or str(o.value),
                    color=t.on_accent_color if self._selected(o.value) else None))
                          for i, o in items],
                selected=[index] if index else [], allow_empty_selection=True, show_selected_icon=False,
                on_change=lambda e: self._from_index(next(iter(e.control.selected), None)))
        if self.variant == "radio":
            return ft.RadioGroup(
                value=self._index(), on_change=lambda e: self._from_index(e.control.value),
                content=ft.Column([ft.Radio(value=str(i), label=resolve(o.label) or str(o.value),
                                            active_color=t.accent_color,
                                            label_style=ft.TextStyle(size=t.option_size, color=t.text_color)) for i, o in items],
                                  spacing=0, tight=True))
        return ft.Dropdown(
            value=self._index(),
            options=[ft.DropdownOption(key=str(i), text=resolve(o.label) or str(o.value)) for i, o in items],
            on_select=lambda e: self._from_index(e.control.value))


class MultiChoice(_ChoiceField):
    """Several options. ``value`` is a list (in option order) or None if nothing is selected.

    Args:
        variant: "chips", "cards" or "checkbox".
        max_selected: maximum number of options.
        exclusive: values that cannot be combined with others (e.g. "none").
        allow_custom: the user can type new options; their value is the typed text.
    """

    VARIANTS = ("chips", "cards", "checkbox")

    def __init__(self, key: str, options, *, max_selected: int | None = None, exclusive=(),
                 allow_custom: bool = False, **kw):
        self.max_selected = max_selected
        self.exclusive = set(exclusive)
        self.allow_custom = allow_custom
        super().__init__(key, options, **kw)

    def _normalize(self, value):
        if not value:
            return None
        known = [o.value for o in self.options]
        for v in value:           # custom answers loaded from storage
            if v not in known:
                if not self.allow_custom:
                    raise ValueError(f"'{v}' is not an option of '{self.key}'")
                self.options.append(Option(v, str(v)))
                known.append(v)
        return [v for v in known if v in value]

    def _format(self, value) -> str:
        return ", ".join(self._option_label(v) for v in value)

    def _selected(self, value) -> bool:
        return value in (self._value or [])

    def _pick(self, value) -> None:
        current = list(self._value or [])
        if value in current:
            current.remove(value)
        elif value in self.exclusive:
            current = [value]
        else:
            current = [v for v in current if v not in self.exclusive]
            if self.max_selected and len(current) >= self.max_selected:
                self.error = tr("max", n=self.max_selected)
                self.refresh()
                return
            current.append(value)
        self._user_change(current)

    def _add_custom(self, text: str) -> None:
        text = (text or "").strip()
        if not text or self.disabled:
            return
        match = next((o.value for o in self.options
                      if text.casefold() in (str(o.value).casefold(), resolve(o.label).casefold())), None)
        if match is None:
            self.options.append(Option(text, text))
            match = text
        if not self._selected(match):
            self._pick(match)
        self.refresh()

    def _build(self) -> ft.Control:
        if self.variant == "checkbox":
            body = ft.Column([
                ft.Checkbox(label=resolve(o.label) or str(o.value), value=self._selected(o.value),
                            active_color=self.theme.accent_color,
                            label_style=ft.TextStyle(size=self.theme.option_size, color=self.theme.text_color),
                            on_change=lambda e, v=o.value: self._pick(v))
                for o in self.options], spacing=0, tight=True)
        else:
            body = self._chips() if self.variant == "chips" else self._cards()
        if not self.allow_custom:
            return body
        entry = ft.TextField(label=tr("other"), dense=True, expand=True,
                             on_submit=lambda e: self._add_custom(e.control.value))
        add = ft.IconButton(ft.Icons.ADD, tooltip=tr("add"), on_click=lambda e: self._add_custom(entry.value))
        return ft.Column([body, ft.Row([entry, add])], tight=True, spacing=self.theme.spacing)


class Toggle(_ChoiceField):
    """Yes / no question. ``value`` is True, False or None.

    variant: "buttons" (starts unanswered) or "switch" (also shows "—" until touched).
    """

    VARIANTS = ("buttons", "switch")

    def __init__(self, key: str, *, variant: str = "buttons", yes_label: Text = None,
                 no_label: Text = None, **kw):
        options = [Option(True, yes_label or (lambda: tr("yes"))), Option(False, no_label or (lambda: tr("no")))]
        super().__init__(key, options, variant=variant, **kw)

    def _format(self, value) -> str:
        return self._option_label(value)

    def _selected(self, value) -> bool:
        return self._value is value

    def _pick(self, value) -> None:
        self._user_change(None if self._value is value else value)

    def _build(self) -> ft.Control:
        if self.variant == "buttons":
            return self._chips()
        switch = ft.Switch(value=bool(self._value), active_color=self.theme.accent_color,
                           on_change=lambda e: self._user_change(bool(e.control.value)))
        return ft.Row([switch, self._text(self.display_value)])
