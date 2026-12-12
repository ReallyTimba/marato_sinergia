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

from app.charts import (Event, Series, Slice, Threshold, area_chart, bar_chart, calendar_heatmap,
                        event_timeline, formatters as fmt, line_chart, pie_chart, scatter_chart)
from app.charts import ChartTheme, Style, set_default_theme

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

        # --- tanda 2 ---------------------------------------------------------
        area_chart(Series("Visites", [12, 18, 15, 25, 22, 30, 28], x=[start + timedelta(days=i) for i in range(7)]),
                   title="Gràfic d'àrees", curved=True, card=True),

        scatter_chart([Series("Grup A", [3, 5, 6, 8, 9, 12], x=[1, 2, 3, 4, 5, 6]),
                       Series("Grup B", [9, 7, 8, 4, 3, 2], x=[1.5, 2.5, 3, 4.5, 5, 6])],
                      title="Dispersió", x_title="Variable X", y_title="Variable Y", card=True),

        calendar_heatmap({start + timedelta(days=i): (i * 7) % 10 for i in range(0, 120) if i % 9 != 0},
                         title="Mapa de calor tipus calendari", subtitle="Un color per dia", card=True,
                         on_select=lambda d, v: print(f"Dia tocat: {d} = {v}")),

        event_timeline([Event("Esdeveniment A", date(2026, 1, 10), date(2026, 3, 1)),
                        Event("Punt clau", date(2026, 2, 5)),
                        Event("Esdeveniment B", date(2026, 3, 15), date(2026, 5, 20)),
                        Event("Final", date(2026, 6, 10))],
                       title="Línia de temps", card=True,
                       on_select=lambda ev: print(f"Tocat: {ev.label}")),

        # --- personalització per gràfic ---------------------------------------
        line_chart([Series("Real", temp, x=days, line_width=5),
                    Series("Objectiu", [24] * 30, x=days, dash=True, show_points=False, color="#D55E00")],
                   title="style= + opcions per sèrie", subtitle="Llegenda a dalt, sense graella, vora més gruixuda",
                   style=Style(legend_position="top", legend_align="start", show_grid=False, point_radius=5),
                   card=True),

        bar_chart(MONTHS[:6], {"Cost": [3, 5, 2, 6, 4, 7]}, title="customize= (accés directe a Flet)",
                  subtitle="Aquí el gràfic de Flet rep un bgcolor propi", card=True,
                  customize=lambda chart: setattr(chart, "bgcolor", "#14808022")),

        pie_chart({"A": 40, "B": 30, "C": 20, "D": 10}, donut=True, center="100",
                  title="Llegenda a la dreta", style=Style(legend_position="right", donut_ratio=0.7, pie_gap=4),
                  card=True),

        # --- estat buit ------------------------------------------------------
        bar_chart([], [], title="Sense dades", card=True),
    ]


GLASS_BG = ft.LinearGradient(begin=ft.Alignment.TOP_LEFT, end=ft.Alignment.BOTTOM_RIGHT,
                             colors=["#4A00E0", "#8E2DE2", "#FF6A88"])

# nom -> (tema, fons de la pàgina: degradat, color o None)
THEMES = {
    "Per defecte": (ChartTheme(), None),
    "Suau (arrodonit)": (ChartTheme.soft(), None),
    "Minimal": (ChartTheme.minimal(card=True), None),
    "Compacte": (ChartTheme.compact(card=True), None),
    "Alt contrast": (ChartTheme.high_contrast(card=True), None),
    "Color de marca": (ChartTheme.from_color("#6C4AB6", card=True), None),
    "Vidre sobre degradat": (ChartTheme.glass(), GLASS_BG),
    "Fons fosc propi": (ChartTheme.on_dark(card=True, card_bgcolor="#1E1E2E", card_radius=20), "#12121C"),
}


def main(page: ft.Page) -> None:
    page.title = "Demo de gràfics"
    page.padding = 0
    user_mode = {"m": ft.ThemeMode.LIGHT}
    charts = ft.Column()

    def apply(name: str) -> None:
        theme, bg = THEMES[name]
        set_default_theme(theme)                      # ← una sola línia canvia l'estil de tots els gràfics
        root.gradient = bg if isinstance(bg, ft.Gradient) else None
        root.bgcolor = bg if isinstance(bg, str) else None
        page.theme_mode = ft.ThemeMode.DARK if bg else user_mode["m"]
        charts.controls = [ft.ResponsiveRow(
            [ft.Container(c, col={"xs": 12, "lg": 6}) for c in build_charts()], run_spacing=16, spacing=16)]
        page.update()

    def toggle_mode(e) -> None:
        dark = user_mode["m"] == ft.ThemeMode.DARK
        user_mode["m"] = ft.ThemeMode.LIGHT if dark else ft.ThemeMode.DARK
        if THEMES[picker.value][1] is None:
            page.theme_mode = user_mode["m"]
            page.update()

    picker = ft.Dropdown(
        value="Per defecte", width=260, label="Estil",
        options=[ft.DropdownOption(key=n, text=n) for n in THEMES],
        on_select=lambda e: apply(picker.value))
    root = ft.Container(
        expand=True, padding=16,
        content=ft.Column([
            ft.Row([ft.Text("Demo de gràfics", size=22, weight=ft.FontWeight.W_700), picker,
                    ft.IconButton(icon=ft.Icons.BRIGHTNESS_6, tooltip="Mode clar/fosc", on_click=toggle_mode)],
                   alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True),
            charts], scroll=ft.ScrollMode.AUTO, expand=True))
    page.add(root)
    apply("Per defecte")


if __name__ == "__main__":
    view = ft.AppView.WEB_BROWSER if "--web" in sys.argv else ft.AppView.FLET_APP
    ft.run(main, view=view)
