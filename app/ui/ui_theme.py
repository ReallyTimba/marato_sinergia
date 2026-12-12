import flet as ft

from app.config import (
    ACCENT, BORDER_COLOR, CARD_SHADOW_COLOR, GRADIENT_COLORS, WIDGET_RADIUS,
)


def make_card_gradient():
    """Blue-to-green diagonal gradient flowing softly from bottom-left to upper-right."""
    return ft.LinearGradient(
        begin=ft.Alignment(-1.0, 0.4),
        end=ft.Alignment(1.0, -0.4),
        colors=GRADIENT_COLORS,
    )


def make_card_border():
    return ft.Border.all(1, BORDER_COLOR)


def make_card_shadow():
    return ft.BoxShadow(
        spread_radius=0,
        blur_radius=12,
        color=CARD_SHADOW_COLOR,
        offset=ft.Offset(0, 4),
    )


def make_card(content, **kwargs):
    """Consistent blue-green gradient card with subtle border and depth."""
    kwargs.setdefault('border_radius', WIDGET_RADIUS)
    kwargs.setdefault('border', make_card_border())
    kwargs.setdefault('shadow', make_card_shadow())
    kwargs.setdefault('gradient', make_card_gradient())
    kwargs.setdefault('alignment', ft.Alignment.CENTER)
    return ft.Container(content, **kwargs)


def make_input_border(radius=12):
    """State-mapped OutlineInputBorder for FormFieldControl inputs (Flet 1.x)."""
    return {
        ft.ControlState.DEFAULT: ft.OutlineInputBorder(
            border_radius=radius,
            side=ft.BorderSide(1, BORDER_COLOR),
        ),
        ft.ControlState.FOCUSED: ft.OutlineInputBorder(
            border_radius=radius,
            side=ft.BorderSide(2, ACCENT),
        ),
    }
