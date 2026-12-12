"""Llibreria de gràfics reutilitzables per a Flet.

Aquest paquet és genèric: no depèn de la resta de l'app (no coneix pacients,
meteorologia ni costos). Qualsevol pantalla el fa servir així::

    from app.charts import bar_chart, line_chart, pie_chart, Series

    grafic = bar_chart(["Gen", "Feb", "Mar"], [Series("Cost", [120, 80, 150])],
                       title="Cost mensual", card=True)
    page.add(grafic)

Cada funció retorna un control de Flet llest per afegir a una pàgina.
Les dades entren com a ``Series`` / ``Slice`` (o llistes, diccionaris i
DataFrames) i el look ve del ``ChartTheme`` (canviable amb ``set_default_theme``).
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
