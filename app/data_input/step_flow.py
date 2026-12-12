"""One question per screen: the fastest and clearest way to fill the daily log."""
from __future__ import annotations

import flet as ft

from .base import InputEvent, InputField, safe_update
from .choice import SingleChoice, Toggle
from .form import Form
from .i18n import resolve, tr


class StepFlow(Form):
    """Same API as ``Form`` (``values``, ``set_values``, ``on_change``, ``on_submit``...).

    Args:
        auto_advance: jump to the next question after picking a single option.
        review: show all the answers before saving.
    """

    def __init__(self, fields: list, *, auto_advance: bool = True, review: bool = True, **kw):
        self.index = 0
        self.auto_advance = auto_advance
        self.review = review
        super().__init__([f for f in fields if isinstance(f, InputField)], **kw)
        for field in self.fields.values():
            if isinstance(field, (SingleChoice, Toggle)):
                self._hook_advance(field)

    def _hook_advance(self, field: InputField) -> None:
        previous_callback = field.on_commit

        def on_commit(event: InputEvent) -> None:
            if previous_callback:
                previous_callback(event)
            if self.auto_advance and event.value is not None and self._current() is field:
                self.go(self.index + 1)

        field.on_commit = on_commit

    @property
    def _shown(self) -> list[InputField]:
        return [f for f in self.fields.values() if f.visible]

    @property
    def _last(self) -> int:
        return len(self._shown) - (0 if self.review else 1)

    def _current(self) -> InputField | None:
        shown = self._shown
        return shown[self.index] if self.index < len(shown) else None

    def go(self, index: int) -> None:
        self.index = max(0, min(index, self._last))
        self._build()
        safe_update(self.control)

    def apply_previous(self) -> None:
        super().apply_previous()
        self.go(self._last)

    def reset(self) -> None:
        super().reset()
        self.go(0)

    def submit(self) -> bool:
        if not self.validate():
            self.go(next(i for i, f in enumerate(self._shown) if f.error))
            return False
        if self.on_submit:
            self.on_submit(self.values)
        return True

    def _next(self) -> None:
        field = self._current()
        # block only on a wrong or missing required answer
        if field is None or (self.index == self._last and not self.review):
            self.submit()
        elif field.validate():
            self.go(self.index + 1)

    def _update_progress(self) -> None:
        pass   # the progress bar shows the current step instead

    def _build(self) -> None:
        t = self.theme
        field = self._current()
        total = len(self._shown)
        parts: list[ft.Control] = []
        if self.title:
            parts.append(ft.Text(resolve(self.title), size=t.label_size + 6, color=t.text_color,
                                 weight=ft.FontWeight.BOLD))
        parts.append(ft.ProgressBar(value=self.index / total if total else 0, color=t.accent_color,
                                    bar_height=8, border_radius=4))
        if self.index == 0 and self.previous:
            parts.append(self._previous_button())
        if field:
            parts.append(ft.Text(tr("progress", done=self.index + 1, total=total), color=t.muted_color))
            parts.append(field.control)
        else:
            parts.append(ft.Text(tr("review"), size=t.label_size, color=t.text_color))
            # tapping an answer goes back to its question
            parts += [ft.ListTile(title=ft.Text(resolve(f.label) or f.key, color=t.muted_color, size=t.help_size),
                                  subtitle=ft.Text(f.display_value, color=t.text_color, size=t.value_size),
                                  trailing=ft.Icon(ft.Icons.EDIT, color=t.accent_color),
                                  on_click=lambda e, i=i: self.go(i))
                      for i, f in enumerate(self._shown)]
        final = self.index == self._last
        main_label = (resolve(self.submit_label) or tr("submit")) if final else tr("next")
        style = ft.ButtonStyle(bgcolor=t.accent_color, color=t.on_accent_color)
        buttons: list[ft.Control] = []
        if self.index > 0:
            buttons.append(ft.TextButton(tr("back"), height=56, on_click=lambda e: self.go(self.index - 1)))
        if field and not final and not field.required:
            buttons.append(ft.TextButton(tr("skip"), height=56, on_click=lambda e: self.go(self.index + 1)))
        buttons.append(ft.FilledButton(main_label, height=56, expand=True, style=style,
                                       on_click=lambda e: self._next()))
        parts.append(ft.Row(buttons))
        self.control.controls = parts
