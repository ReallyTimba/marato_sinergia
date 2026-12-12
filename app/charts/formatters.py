"""Formatadors de valors per a etiquetes d'eixos, tooltips i llegendes.

Cada funció retorna un *formatador*: una funció ``valor -> text`` que es pot
passar als gràfics (``value_format=fmt.currency("€")``). També es pot passar
qualsevol funció pròpia amb aquesta mateixa signatura.
"""
from __future__ import annotations

from datetime import date
from typing import Callable

Formatter = Callable[[float], str]

# (separador de milers, separador decimal)
_SEPARATORS = {"en": (",", "."), "ca": (".", ","), "es": (".", ",")}
_locale = "ca"


def set_locale(locale: str) -> None:
    """Idioma per defecte dels números ('ca', 'es' o 'en')."""
    global _locale
    _locale = locale


def _fmt(value: float, decimals: int | None, locale: str | None) -> str:
    thousands, decimal = _SEPARATORS.get(locale or _locale, _SEPARATORS["en"])
    if decimals is None:  # automàtic: sense decimals si és enter, si no fins a 2
        decimals = 0 if abs(value - round(value)) < 1e-9 else 2
        text = f"{value:,.{decimals}f}"
        if decimals:
            text = text.rstrip("0").rstrip(".")
    else:
        text = f"{value:,.{decimals}f}"
    return text.replace(",", "\0").replace(".", decimal).replace("\0", thousands)


def number(decimals: int | None = None, unit: str = "", locale: str | None = None) -> Formatter:
    """Número amb separadors. ``number(1, " °C")`` -> '21,5 °C'."""
    return lambda v: _fmt(v, decimals, locale) + unit


def currency(symbol: str = "€", decimals: int = 0, locale: str | None = None) -> Formatter:
    """Moneda. En ca/es el símbol va al darrere ('1.250 €'); en en, al davant."""
    def f(v: float) -> str:
        text = _fmt(v, decimals, locale)
        return f"{symbol}{text}" if (locale or _locale) == "en" else f"{text} {symbol}"
    return f


def percent(decimals: int = 0, ratio: bool = False, locale: str | None = None) -> Formatter:
    """Percentatge. Per defecte el valor ja és en % (45 -> '45 %');
    amb ``ratio=True`` és una fracció (0.45 -> '45 %')."""
    k = 100 if ratio else 1
    return lambda v: _fmt(v * k, decimals, locale) + " %"


def date_label(pattern: str = "%d/%m") -> Formatter:
    """Data a partir d'un ordinal (és com els gràfics guarden les dates)."""
    return lambda v: date.fromordinal(int(v)).strftime(pattern)
