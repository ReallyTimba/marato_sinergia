"""Value formatters for axis labels, tooltips and legends.

Each function returns a *formatter*: a ``value -> text`` function that can be
passed to the charts (``value_format=fmt.currency("€")``). You can also pass
any function of your own with the same signature.
"""
from __future__ import annotations

from datetime import date
from typing import Callable

Formatter = Callable[[float], str]

# (thousands separator, decimal separator)
_SEPARATORS = {"en": (",", "."), "ca": (".", ","), "es": (".", ",")}
_locale = "en"


def set_locale(locale: str) -> None:
    """Default language for numbers ('ca', 'es' or 'en')."""
    global _locale
    _locale = locale


def _fmt(value: float, decimals: int | None, locale: str | None) -> str:
    thousands, decimal = _SEPARATORS.get(locale or _locale, _SEPARATORS["en"])
    if decimals is None:  # automatic: no decimals if integer, otherwise up to 2
        decimals = 0 if abs(value - round(value)) < 1e-9 else 2
        text = f"{value:,.{decimals}f}"
        if decimals:
            text = text.rstrip("0").rstrip(".")
    else:
        text = f"{value:,.{decimals}f}"
    return text.replace(",", "\0").replace(".", decimal).replace("\0", thousands)


def number(decimals: int | None = None, unit: str = "", locale: str | None = None) -> Formatter:
    """Number with separators. ``number(1, " °C")`` -> '21.5 °C'."""
    return lambda v: _fmt(v, decimals, locale) + unit


def currency(symbol: str = "€", decimals: int = 0, locale: str | None = None) -> Formatter:
    """Currency. In ca/es the symbol goes after ('1.250 €'); in en, before ('€1,250')."""
    def f(v: float) -> str:
        text = _fmt(v, decimals, locale)
        return f"{symbol}{text}" if (locale or _locale) == "en" else f"{text} {symbol}"
    return f


def percent(decimals: int = 0, ratio: bool = False, locale: str | None = None) -> Formatter:
    """Percentage. By default the value is already in % (45 -> '45%');
    with ``ratio=True`` it is a fraction (0.45 -> '45%')."""
    k = 100 if ratio else 1
    return lambda v: _fmt(v * k, decimals, locale) + ("%" if (locale or _locale) == "en" else " %")


def date_label(pattern: str = "%d/%m") -> Formatter:
    """Date from an ordinal (this is how the charts store dates)."""
    return lambda v: date.fromordinal(int(v)).strftime(pattern)
