"""Common behaviour of every input field."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import flet as ft

from .i18n import Text, resolve, tr
from .theme import InputTheme, get_theme


@dataclass
class InputEvent:
    field: "InputField"
    key: str
    value: Any
    previous: Any


def safe_update(control: ft.Control) -> None:
    try:
        control.update()
    except RuntimeError:  # not added to a page yet
        pass


class InputField:
    """Base class. Add ``field.control`` to the page and read ``field.value``.

    ``value is None`` always means "not answered" (which is different from 0 or False).

    To create a new component, override ``_build`` and, if needed,
    ``_normalize``, ``_sync`` and ``_format``.
    """

    def __init__(
        self,
        key: str,
        *,
        label: Text = None,
        help: Text = None,
        default: Any = None,
        required: bool = False,
        validator: Callable[[Any], Text] | None = None,
        clearable: bool = False,
        disabled: bool = False,
        visible: bool = True,
        on_change: Callable[[InputEvent], None] | None = None,
        on_commit: Callable[[InputEvent], None] | None = None,
        theme: InputTheme | None = None,
        style: dict | None = None,
    ):
        self.key = key
        self.label = label
        self.help = help
        self.required = required
        self.validator = validator
        self.clearable = clearable
        self.on_change = on_change
        self.on_commit = on_commit
        self.theme = get_theme(theme, style)
        self.error: str | None = None
        self._listeners: list[Callable[[], None]] = []
        self._default = self._normalize(default)
        self._value = self._copy(self._default)
        self._committed = self._copy(self._default)
        self._disabled = disabled
        self.control = ft.Container(visible=visible)

    # ---- public API -------------------------------------------------------
    @property
    def value(self) -> Any:
        return self._copy(self._value)

    @value.setter
    def value(self, new: Any) -> None:
        self.set(new)

    def set(self, new: Any, *, notify: bool = False) -> None:
        """Set the value from code. ``notify=True`` also fires the callbacks."""
        previous = self._value
        self._value = self._normalize(new)
        self.error = None
        self.refresh()
        if notify:
            self._emit(previous, commit=True)
        else:
            self._committed = self._copy(self._value)
            self._notify_listeners()

    def reset(self) -> None:
        self.set(self._default)

    @property
    def is_answered(self) -> bool:
        return self._value is not None

    @property
    def display_value(self) -> str:
        """Value as readable text, for summaries and history views."""
        return "—" if self._value is None else self._format(self._value)

    @property
    def disabled(self) -> bool:
        return self._disabled

    @disabled.setter
    def disabled(self, state: bool) -> None:
        self._disabled = state
        self.refresh()

    @property
    def visible(self) -> bool:
        return self.control.visible

    @visible.setter
    def visible(self, state: bool) -> None:
        self.control.visible = state
        safe_update(self.control)

    def validate(self) -> bool:
        error = None
        if self._value is None:
            if self.required:
                error = tr("required")
        elif self.validator:
            error = resolve(self.validator(self.value)) or None
        self.error = error
        self.refresh()
        return error is None

    def refresh(self) -> None:
        """Redraw the field (after changing the value, language or theme)."""
        self._sync()
        safe_update(self.control)

    # ---- for subclasses ---------------------------------------------------
    def _normalize(self, value: Any) -> Any:
        return value

    def _format(self, value: Any) -> str:
        return str(value)

    def _build(self) -> ft.Control:
        raise NotImplementedError

    def _sync(self) -> None:
        self.control.content = self._frame(self._build())

    def _user_change(self, new: Any, *, commit: bool = True, redraw: bool = True) -> None:
        """Call this from UI events."""
        if self._disabled:
            return
        previous = self._value
        self._value = self._normalize(new)
        self.error = None
        if redraw:
            self.refresh()
        self._emit(previous, commit=commit)

    def _emit(self, previous: Any, *, commit: bool) -> None:
        if previous != self._value:
            self._notify_listeners()
            if self.on_change:
                self.on_change(InputEvent(self, self.key, self.value, previous))
        if commit:
            self._commit()

    def _commit(self) -> None:
        if self._committed == self._value:
            return
        before, self._committed = self._committed, self._copy(self._value)
        if self.on_commit:
            self.on_commit(InputEvent(self, self.key, self.value, before))

    def _notify_listeners(self) -> None:
        for listener in self._listeners:
            listener()

    @staticmethod
    def _copy(value: Any) -> Any:
        return list(value) if isinstance(value, list) else value

    def _text(self, content: str, *, size: int | None = None, color: str | None = None, **kw) -> ft.Text:
        t = self.theme
        return ft.Text(content, size=size or t.option_size, color=color or t.text_color,
                       font_family=t.font_family, **kw)

    def _header_extra(self) -> list[ft.Control]:
        """Controls shown at the right of the label."""
        return []

    def _frame(self, body: ft.Control) -> ft.Control:
        t = self.theme
        head: list[ft.Control] = []
        label = resolve(self.label) + (" *" if self.required and self.label else "")
        extra = self._header_extra()
        if self.clearable and self._value is not None and not self._disabled:
            extra.append(ft.IconButton(ft.Icons.CLOSE, icon_size=18, tooltip=tr("clear"),
                                       on_click=lambda e: self._user_change(None)))
        if label or extra:
            head.append(ft.Row([ft.Container(self._text(label, size=t.label_size, weight=ft.FontWeight.W_600),
                                             expand=True), *extra]))
        if self.help:
            head.append(self._text(resolve(self.help), size=t.help_size, color=t.muted_color))
        tail = [self._text(self.error, size=t.help_size, color=t.error_color)] if self.error else []
        column = ft.Column(head + [body] + tail, spacing=t.spacing, tight=True,
                           horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                           disabled=self._disabled)
        if not t.card:
            return column
        border_color = t.error_color if self.error else t.card_border_color
        return ft.Container(column, bgcolor=t.card_bgcolor, border_radius=t.card_radius, padding=t.card_padding, blur=t.card_blur,
                            border=ft.Border.all(1, border_color) if border_color else None)
