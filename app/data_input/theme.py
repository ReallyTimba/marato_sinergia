"""Visual options. Order of priority: field ``style`` > field ``theme`` > default theme."""
from __future__ import annotations

from dataclasses import dataclass, fields, replace

import flet as ft


@dataclass
class InputTheme:
    accent_color: str = ft.Colors.PRIMARY
    on_accent_color: str = ft.Colors.ON_PRIMARY
    text_color: str | None = None
    muted_color: str = ft.Colors.ON_SURFACE_VARIANT
    error_color: str = ft.Colors.ERROR
    font_family: str | None = None
    label_size: int = 16
    help_size: int = 13
    value_size: int = 18
    option_size: int = 14
    icon_size: int = 26
    spacing: int = 8
    card: bool = False
    card_bgcolor: str = ft.Colors.SURFACE_CONTAINER_LOW
    card_radius: int = 14
    card_padding: int = 14
    card_border_color: str | None = None
    card_blur: int | None = None
    option_bgcolor: str | None = None      # unselected chips, cards and segments

    def copy(self, **changes) -> "InputTheme":
        unknown = set(changes) - {f.name for f in fields(self)}
        if unknown:
            raise ValueError(f"Unknown style option(s): {', '.join(sorted(unknown))}")
        return replace(self, **changes)

    @classmethod
    def default(cls, **kw):
        return cls().copy(**kw)

    @classmethod
    def soft(cls, **kw):
        return cls(card=True, card_radius=22, card_padding=18).copy(**kw)

    @classmethod
    def large(cls, **kw):
        """Accessibility: bigger text and touch targets."""
        return cls(label_size=21, help_size=17, value_size=26, option_size=19, icon_size=38,
                   spacing=12, card=True).copy(**kw)

    @classmethod
    def compact(cls, **kw):
        return cls(label_size=14, help_size=12, value_size=15, option_size=12, icon_size=20,
                   spacing=4).copy(**kw)

    @classmethod
    def minimal(cls, **kw):
        return cls(label_size=15, spacing=6).copy(**kw)

    @classmethod
    def high_contrast(cls, **kw):
        return cls(accent_color=ft.Colors.ON_SURFACE, on_accent_color=ft.Colors.SURFACE,
                   text_color=ft.Colors.ON_SURFACE, muted_color=ft.Colors.ON_SURFACE, card=True, card_bgcolor=ft.Colors.SURFACE,
                   card_border_color=ft.Colors.ON_SURFACE, label_size=20, help_size=16, value_size=28,
                   option_size=18, icon_size=36).copy(**kw)

    @classmethod
    def glass(cls, **kw):
        """Translucent card, meant to sit on top of gradients or images."""
        return cls(card=True, card_bgcolor=ft.Colors.with_opacity(0.45, "#FFFFFF"), card_blur=12,
                   card_radius=24, card_border_color=ft.Colors.with_opacity(0.6, "#FFFFFF"),
                   text_color="#14141F", muted_color="#44445A", accent_color="#4B3FA7",
                   on_accent_color="#FFFFFF", option_bgcolor=ft.Colors.with_opacity(0.55, "#FFFFFF")).copy(**kw)

    @classmethod
    def on_dark(cls, **kw):
        return cls(card=True, card_bgcolor="#1E1E2E", option_bgcolor="#313147", text_color="#FFFFFF",
                   muted_color="#C3C3D5", accent_color="#8FB8FF", on_accent_color="#10131C",
                   error_color="#FF8A80").copy(**kw)

    @classmethod
    def on_light(cls, **kw):
        return cls(card=True, card_bgcolor="#FFFFFF", option_bgcolor="#EEF0F5", text_color="#14141F",
                   muted_color="#55556A", accent_color="#2F5FD0", on_accent_color="#FFFFFF",
                   error_color="#B3261E", card_border_color="#DADCE5").copy(**kw)

    @classmethod
    def from_color(cls, color: str, **kw):
        """Whole theme derived from a brand colour ("#RRGGBB"). Works in light and dark mode."""
        r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
        on_accent = "#000000" if 0.299 * r + 0.587 * g + 0.114 * b > 160 else "#FFFFFF"
        return cls(accent_color=color, on_accent_color=on_accent, card=True, card_radius=20,
                   text_color=ft.Colors.ON_SURFACE,
                   card_bgcolor=ft.Colors.with_opacity(0.08, color),
                   option_bgcolor=ft.Colors.with_opacity(0.10, color)).copy(**kw)

    @classmethod
    def forest(cls, **kw):
        return cls.from_color("#2E7D5B", **kw)

    @classmethod
    def sunset(cls, **kw):
        return cls.from_color("#C2562D", **kw)

    @classmethod
    def lavender(cls, **kw):
        return cls.from_color("#6C4AB6", **kw)

    @classmethod
    def ocean(cls, **kw):
        return cls.from_color("#0B6E99", **kw)


_default = InputTheme()


def set_default_theme(theme: InputTheme) -> None:
    global _default
    _default = theme


def get_theme(theme: InputTheme | None, style: dict | None) -> InputTheme:
    base = theme or _default
    return base.copy(**style) if style else base
