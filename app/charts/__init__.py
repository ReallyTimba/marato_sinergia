"""Reusable charting library for Flet.

This package is generic: it doesn't depend on the rest of the app (it knows nothing
about patients, weather or costs). Any screen uses it like this::

    from app.charts import bar_chart, line_chart, pie_chart, Series

    chart = bar_chart(["Jan", "Feb", "Mar"], [Series("Cost", [120, 80, 150])],
                      title="Monthly cost", card=True)
    page.add(chart)

Each function returns a Flet control ready to be added to a page.
Data goes in as ``Series`` / ``Slice`` (or lists, dictionaries and
DataFrames) and the look comes from ``ChartTheme`` (changeable with ``set_default_theme``).
"""
from . import formatters
from .area import area_chart
from .bar import bar_chart
from .calendar_heatmap import calendar_heatmap
from .line import line_chart
from .models import Event, Series, Slice, Threshold, series_from_dataframe
from .pie import pie_chart
from .scatter import scatter_chart
from .timeline import event_timeline
from .theme import ChartTheme, Style, get_default_theme, set_default_theme

__all__ = [
    "bar_chart", "line_chart", "area_chart", "pie_chart", "scatter_chart",
    "calendar_heatmap", "event_timeline",
    "Series", "Slice", "Threshold", "Event", "series_from_dataframe",
    "ChartTheme", "Style", "get_default_theme", "set_default_theme",
    "formatters",
]
