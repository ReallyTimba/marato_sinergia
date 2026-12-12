"""Group of fields treated as one."""
from __future__ import annotations

from typing import Any, Callable

import flet as ft

from .base import InputEvent, InputField, safe_update
from .i18n import Text, resolve, tr
from .theme import get_theme


class Form:
    """
    Args:
        previous: last saved values; adds a "same as yesterday" button.
        fields: InputField objects with unique keys.
        on_change: called with (form, event) when the user changes any field.
        on_submit: if given, a save button is shown; called with the values only if all are valid.
        show_progress: bar with the number of answered fields.
        scroll: the form scrolls by itself (needs a parent with a fixed or expanded height).

    Extra controls (titles, dividers...) can be mixed with the fields.
    """

    def __init__(self, fields: list, *, title: Text = None,
                 on_change: Callable[["Form", InputEvent], None] | None = None,
                 on_submit: Callable[[dict], None] | None = None, submit_label: Text = None,
                 show_progress: bool = False, scroll: bool = False, spacing: int = 16, theme=None,
                 previous: dict | None = None):
        self.fields: dict[str, InputField] = {}
        for item in fields:
            if isinstance(item, InputField):
                if item.key in self.fields:
                    raise ValueError(f"Duplicated key: {item.key}")
                self.fields[item.key] = item
        self._items = fields
        self.title, self.submit_label = title, submit_label
        self.on_change, self.on_submit = on_change, on_submit
        self.show_progress = show_progress
        self.previous = previous
        self.theme = get_theme(theme, None)
        for field in self.fields.values():
            self._hook(field)
        self.control = ft.Column(spacing=spacing, tight=not scroll, expand=scroll,
                                 scroll=ft.ScrollMode.AUTO if scroll else None,
                                 horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        self._progress_text = ft.Text(color=self.theme.muted_color, size=self.theme.help_size)
        self._progress_bar = ft.ProgressBar(color=self.theme.accent_color)
        self._build()

    def _hook(self, field: InputField) -> None:
        previous_callback = field.on_change

        def on_change(event: InputEvent) -> None:
            if previous_callback:
                previous_callback(event)
            if self.on_change:
                self.on_change(self, event)

        field.on_change = on_change
        field._listeners.append(self._update_progress)

    def __getitem__(self, key: str) -> InputField:
        return self.fields[key]

    @property
    def values(self) -> dict[str, Any]:
        return {k: f.value for k, f in self.fields.items()}

    def set_values(self, values: dict[str, Any]) -> None:
        """Load saved data (unknown keys are ignored)."""
        for key, value in values.items():
            if key in self.fields:
                self.fields[key].set(value)

    def display_values(self) -> list[tuple[str, str]]:
        """(label, readable value) pairs, for summaries."""
        return [(resolve(f.label) or k, f.display_value) for k, f in self.fields.items()]

    @property
    def progress(self) -> tuple[int, int]:
        shown = [f for f in self.fields.values() if f.visible]
        return sum(f.is_answered for f in shown), len(shown)

    def validate(self) -> bool:
        results = [f.validate() for f in self.fields.values() if f.visible]
        return all(results)

    def reset(self) -> None:
        for field in self.fields.values():
            field.reset()

    def submit(self) -> bool:
        if not self.validate():
            return False
        if self.on_submit:
            self.on_submit(self.values)
        return True

    def refresh(self) -> None:
        """Redraw everything, e.g. after ``set_locale``."""
        for field in self.fields.values():
            field.refresh()
        self._build()
        safe_update(self.control)

    def _previous_button(self) -> ft.Control:
        return ft.OutlinedButton(tr("same"), icon=ft.Icons.HISTORY, height=48,
                                 on_click=lambda e: self.apply_previous())

    def apply_previous(self) -> None:
        """Copy the previous answers; the user can still change them before saving."""
        self.set_values(self.previous or {})

    def _update_progress(self) -> None:
        if not self.show_progress:
            return
        done, total = self.progress
        self._progress_text.value = tr("progress", done=done, total=total)
        self._progress_bar.value = done / total if total else 0
        safe_update(self._progress_text)
        safe_update(self._progress_bar)

    def _build(self) -> None:
        t = self.theme
        parts: list[ft.Control] = []
        if self.title:
            parts.append(ft.Text(resolve(self.title), size=t.label_size + 6, color=t.text_color,
                                 weight=ft.FontWeight.BOLD))
        if self.show_progress:
            parts += [self._progress_text, self._progress_bar]
        if self.previous:
            parts.append(self._previous_button())
        parts += [i.control if isinstance(i, InputField) else i for i in self._items]
        if self.on_submit:
            parts.append(ft.FilledButton(resolve(self.submit_label) or tr("submit"), height=48,
                                         on_click=lambda e: self.submit()))
        self.control.controls = parts
        self._update_progress()
