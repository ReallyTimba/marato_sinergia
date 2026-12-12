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
from .bar import bar_chart
from .line import line_chart
from .models import Series, Slice, Threshold, series_from_dataframe
from .pie import pie_chart
from .theme import ChartTheme, get_default_theme, set_default_theme

__all__ = [
    "bar_chart", "line_chart", "pie_chart",
    "Series", "Slice", "Threshold", "series_from_dataframe",
    "ChartTheme", "get_default_theme", "set_default_theme",
    "formatters",
]
