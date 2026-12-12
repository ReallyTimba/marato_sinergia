"""Demo de la llibreria de gràfics.

Executa des de l'arrel del projecte:

    python -m app.charts.demo

Tria el mode (escriptori o web) amb ``python -m app.charts.demo --web``.
"""
from __future__ import annotations

import math
import sys
from datetime import date, timedelta

import flet as ft

from app.charts import Series, Slice, Threshold, bar_chart, formatters as fmt, line_chart, pie_chart

MONTHS = ["Gen", "Feb", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Oct", "Nov", "Des"]


def build_charts() -> list[ft.Control]:
    """Cada gràfic és una crida d'una o dues línies: només cal passar-hi les dades."""
    start = date(2026, 6, 1)
    days = [start + timedelta(days=i) for i in range(30)]
    temp = [22 + 6 * math.sin(i / 4) + (i % 5) * 0.4 for i in range(30)]
    humidity = [55 + 15 * math.cos(i / 5) for i in range(30)]
    gappy = [v if i not in (9, 10, 11, 20) else None for i, v in enumerate(temp)]

    return [
        # --- barres ----------------------------------------------------------
        bar_chart(MONTHS, [Series("Cost", [120, 80, 150, 90, 200, 170, 60, 40, 110, 130, 95, 180])],
                  title="Barres simples", subtitle="Una sèrie, format moneda",
                  value_format=fmt.currency("€"), card=True,
                  on_select=lambda c, s, v: print(f"Barra tocada: {c} = {v}")),

        bar_chart(["T1", "T2", "T3", "T4"],
                  {"Producte A": [30, 45, 28, 60], "Producte B": [20, 35, 50, 42], "Producte C": [10, 15, 12, 25]},
                  title="Barres agrupades", subtitle="Toca la llegenda per amagar una sèrie",
                  y_title="Unitats", card=True),

        bar_chart(["Dl", "Dt", "Dc", "Dj", "Dv"],
                  {"Matí": [3, 4, 2, 5, 3], "Tarda": [2, 3, 4, 1, 2], "Nit": [1, 1, 0, 2, 1]},
                  stacked=True, title="Barres apilades", card=True),

        bar_chart(["Gen", "Feb", "Mar", "Abr", "Mai"],
                  Series("Balanç", [40, -25, 15, -10, 30]),
                  title="Valors negatius", card=True),

        # --- línies ----------------------------------------------------------
        line_chart(Series("Temperatura", temp, x=days),
                   title="Línia amb dates i llindar", subtitle="Eix X de dates, línia suavitzada",
                   curved=True, fill=True, value_format=fmt.number(0, " °C"),
                   thresholds=[Threshold(28, "Calor", "#D55E00")], card=True),

        line_chart([Series("Temperatura", temp, x=days), Series("Humitat", humidity, x=days)],
                   title="Diverses sèries", show_points=False, card=True),

        line_chart(Series("Mesura", gappy, x=days), title="Amb forats (valors None)", card=True),

        line_chart({"2025": [3, 5, 4, 7, 6, 9], "2026": [4, 6, 7, 8, 10, 12]},
                   categories=["Gen", "Feb", "Mar", "Abr", "Mai", "Jun"],
                   title="Categories a l'eix X", include_zero=True, card=True),

        # --- circulars -------------------------------------------------------
        pie_chart({"Teràpies": 420, "Desplaçaments": 180, "Material": 260, "Altres": 90},
                  title="Gràfic circular", value_format=fmt.currency("€"), card=True,
                  on_select=lambda label, v: print(f"Porció tocada: {label} = {v}")),

        pie_chart([Slice("Fet", 18, "#009E73"), Slice("Pendent", 12, "#E69F00")],
                  donut=True, center="60 %", title="Donut amb text central", card=True),

        # --- estat buit ------------------------------------------------------
        bar_chart([], [], title="Sense dades", card=True),
    ]


def main(page: ft.Page) -> None:
    page.title = "Demo de gràfics"
    page.scroll = ft.ScrollMode.AUTO
    page.padding = 16

    def toggle_theme(e) -> None:
        dark = page.theme_mode == ft.ThemeMode.DARK
        page.theme_mode = ft.ThemeMode.LIGHT if dark else ft.ThemeMode.DARK
        page.update()

    page.add(
        ft.Row([
            ft.Text("Demo de gràfics", size=22, weight=ft.FontWeight.W_700),
            ft.IconButton(icon=ft.Icons.BRIGHTNESS_6, tooltip="Mode clar/fosc", on_click=toggle_theme),
        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        ft.ResponsiveRow(
            [ft.Container(chart, col={"xs": 12, "lg": 6}) for chart in build_charts()],
            run_spacing=16, spacing=16),
    )


if __name__ == "__main__":
    view = ft.AppView.WEB_BROWSER if "--web" in sys.argv else ft.AppView.FLET_APP
    ft.run(main, view=view)
