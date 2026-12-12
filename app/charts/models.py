"""Estructures de dades d'entrada dels gràfics.

Els gràfics accepten també formes més còmodes (llistes, diccionaris,
DataFrames de pandas) i les converteixen amb ``to_series`` / ``to_slices``.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence


@dataclass
class Series:
    """Una sèrie de dades.

    ``values`` pot contenir ``None`` (forat: la línia s'interromp).
    ``x`` és opcional; si no hi és, s'usen 0, 1, 2... Pot ser numèric,
    ``date``/``datetime`` o text (categories).
    """
    name: str
    values: Sequence[float | None]
    x: Sequence[Any] | None = None
    color: str | None = None
    # Opcions per sèrie (només gràfics de línies/àrees); None = segueix el gràfic/tema
    line_width: float | None = None
    dash: bool | Sequence[int] | None = None     # True = [6, 4]
    curved: bool | None = None
    fill: bool | None = None
    show_points: bool | None = None


@dataclass
class Slice:
    """Una porció d'un gràfic circular."""
    label: str
    value: float
    color: str | None = None


@dataclass
class Threshold:
    """Línia horitzontal de referència (llindar) en un gràfic de línies."""
    value: float
    label: str | None = None
    color: str | None = None


@dataclass
class Event:
    """Esdeveniment d'una línia de temps: puntual (sense ``end``) o amb durada."""
    label: str
    start: Any            # date o datetime
    end: Any = None
    color: str | None = None


def to_series(data: Any) -> list[Series]:
    """Accepta: ``Series``, llista de ``Series``, ``{"nom": [valors]}`` o una llista de números."""
    if data is None:
        return []
    if isinstance(data, Series):
        return [data]
    if isinstance(data, Mapping):
        return [Series(str(k), list(v)) for k, v in data.items()]
    data = list(data)
    if not data:
        return []
    if all(isinstance(s, Series) for s in data):
        return data
    if all(isinstance(v, (int, float)) or v is None for v in data):
        return [Series("", data)]
    raise TypeError("Format de dades no reconegut: usa Series, dict o llista de números.")


def to_slices(data: Any) -> list[Slice]:
    """Accepta: ``{"etiqueta": valor}``, llista de ``Slice`` o de tuples ``(etiqueta, valor[, color])``."""
    if data is None:
        return []
    if isinstance(data, Mapping):
        return [Slice(str(k), float(v)) for k, v in data.items()]
    out: list[Slice] = []
    for item in data:
        out.append(item if isinstance(item, Slice) else Slice(*item))
    return out


def series_from_dataframe(df, x: str | None = None, columns: Sequence[str] | None = None) -> list[Series]:
    """Converteix un DataFrame de pandas en sèries (pandas és opcional: no s'importa).

    ``x`` és la columna de l'eix X; ``columns`` les columnes a dibuixar
    (per defecte totes les numèriques restants)."""
    xs = list(df[x]) if x else None
    if columns is None:
        columns = [c for c in df.columns if c != x and str(df[c].dtype)[:1] in "if"]
    return [
        Series(str(c), [None if v != v else v for v in df[c]], x=xs)  # v != v detecta NaN
        for c in columns
    ]
