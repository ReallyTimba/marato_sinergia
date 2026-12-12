"""Input data structures of the charts.

The charts also accept more convenient forms (lists, dictionaries,
pandas DataFrames) and convert them with ``to_series`` / ``to_slices``.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence


@dataclass
class Series:
    """A data series.

    ``values`` may contain ``None`` (gap: the line is interrupted).
    ``x`` is optional; if missing, 0, 1, 2... are used. It can be numeric,
    ``date``/``datetime`` or text (categories).
    """
    name: str
    values: Sequence[float | None]
    x: Sequence[Any] | None = None
    color: str | None = None
    # Per-series options (line/area charts only); None = follow the chart/theme
    line_width: float | None = None
    dash: bool | Sequence[int] | None = None     # True = [6, 4]
    curved: bool | None = None
    fill: bool | None = None
    show_points: bool | None = None


@dataclass
class Slice:
    """A slice of a pie chart."""
    label: str
    value: float
    color: str | None = None


@dataclass
class Threshold:
    """Horizontal reference line (threshold) in a line chart."""
    value: float
    label: str | None = None
    color: str | None = None


@dataclass
class Event:
    """Timeline event: one-off (without ``end``) or with a duration."""
    label: str
    start: Any            # date or datetime
    end: Any = None
    color: str | None = None


def to_series(data: Any) -> list[Series]:
    """Accepts: ``Series``, list of ``Series``, ``{"name": [values]}`` or a list of numbers."""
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
    raise TypeError("Unrecognized data format: use Series, dict or list of numbers.")


def to_slices(data: Any) -> list[Slice]:
    """Accepts: ``{"label": value}``, list of ``Slice`` or of ``(label, value[, color])`` tuples."""
    if data is None:
        return []
    if isinstance(data, Mapping):
        return [Slice(str(k), float(v)) for k, v in data.items()]
    out: list[Slice] = []
    for item in data:
        out.append(item if isinstance(item, Slice) else Slice(*item))
    return out


def series_from_dataframe(df, x: str | None = None, columns: Sequence[str] | None = None) -> list[Series]:
    """Convert a pandas DataFrame into series (pandas is optional: it is not imported).

    ``x`` is the X axis column; ``columns`` the columns to plot
    (by default all the remaining numeric ones)."""
    xs = list(df[x]) if x else None
    if columns is None:
        columns = [c for c in df.columns if c != x and str(df[c].dtype)[:1] in "if"]
    return [
        Series(str(c), [None if v != v else v for v in df[c]], x=xs)  # v != v detects NaN
        for c in columns
    ]
