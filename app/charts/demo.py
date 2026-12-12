"""Charting library demo.

Run from the project root:

    python -m app.charts.demo

Choose the mode (desktop or web) with ``python -m app.charts.demo --web``.
"""
from __future__ import annotations

import math
import sys
from datetime import date, timedelta

import flet as ft

from app.charts import (Event, Series, Slice, Threshold, area_chart, bar_chart, calendar_heatmap,
                        event_timeline, formatters as fmt, line_chart, pie_chart, scatter_chart)
from app.charts import ChartTheme, Style, set_default_theme

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def build_charts() -> list[ft.Control]:
    """Each chart is a one or two line call: you only need to pass in the data."""
    start = date(2026, 6, 1)
    days = [start + timedelta(days=i) for i in range(30)]
    temp = [22 + 6 * math.sin(i / 4) + (i % 5) * 0.4 for i in range(30)]
    humidity = [55 + 15 * math.cos(i / 5) for i in range(30)]
    gappy = [v if i not in (9, 10, 11, 20) else None for i, v in enumerate(temp)]

    return [
        # --- bars ------------------------------------------------------------
        bar_chart(MONTHS, [Series("Cost", [120, 80, 150, 90, 200, 170, 60, 40, 110, 130, 95, 180])],
                  title="Simple bars", subtitle="One series, currency format",
                  value_format=fmt.currency("€"), card=True,
                  on_select=lambda c, s, v: print(f"Tapped bar: {c} = {v}")),

        bar_chart(["T1", "T2", "T3", "T4"],
                  {"Product A": [30, 45, 28, 60], "Product B": [20, 35, 50, 42], "Product C": [10, 15, 12, 25]},
                  title="Grouped bars", subtitle="Tap the legend to hide a series",
                  y_title="Units", card=True),

        bar_chart(["Mon", "Tue", "Wed", "Thu", "Fri"],
                  {"Morning": [3, 4, 2, 5, 3], "Afternoon": [2, 3, 4, 1, 2], "Night": [1, 1, 0, 2, 1]},
                  stacked=True, title="Stacked bars", card=True),

        bar_chart(["Jan", "Feb", "Mar", "Apr", "May"],
                  Series("Balance", [40, -25, 15, -10, 30]),
                  title="Negative values", card=True),

        # --- lines -----------------------------------------------------------
        line_chart(Series("Temperature", temp, x=days),
                   title="Line with dates and threshold", subtitle="Date X axis, smoothed line",
                   curved=True, fill=True, value_format=fmt.number(0, " °C"),
                   thresholds=[Threshold(28, "Hot", "#D55E00")], card=True),

        line_chart([Series("Temperature", temp, x=days), Series("Humidity", humidity, x=days)],
                   title="Several series", show_points=False, card=True),

        line_chart(Series("Measurement", gappy, x=days), title="With gaps (None values)", card=True),

        line_chart({"2025": [3, 5, 4, 7, 6, 9], "2026": [4, 6, 7, 8, 10, 12]},
                   categories=["Jan", "Feb", "Mar", "Apr", "May", "Jun"],
                   title="Categories on the X axis", include_zero=True, card=True),

        # --- pies ------------------------------------------------------------
        pie_chart({"Therapies": 420, "Travel": 180, "Equipment": 260, "Other": 90},
                  title="Pie chart", value_format=fmt.currency("€"), card=True,
                  on_select=lambda label, v: print(f"Tapped slice: {label} = {v}")),

        pie_chart([Slice("Done", 18, "#009E73"), Slice("Pending", 12, "#E69F00")],
                  donut=True, center="60 %", title="Donut with center text", card=True),

        # --- batch 2 ---------------------------------------------------------
        area_chart(Series("Visits", [12, 18, 15, 25, 22, 30, 28], x=[start + timedelta(days=i) for i in range(7)]),
                   title="Area chart", curved=True, card=True),

        scatter_chart([Series("Group A", [3, 5, 6, 8, 9, 12], x=[1, 2, 3, 4, 5, 6]),
                       Series("Group B", [9, 7, 8, 4, 3, 2], x=[1.5, 2.5, 3, 4.5, 5, 6])],
                      title="Scatter", x_title="Variable X", y_title="Variable Y", card=True),

        calendar_heatmap({start + timedelta(days=i): (i * 7) % 10 for i in range(0, 120) if i % 9 != 0},
                         title="Calendar heatmap", subtitle="One color per day", card=True,
                         on_select=lambda d, v: print(f"Tapped day: {d} = {v}")),

        event_timeline([Event("Event A", date(2026, 1, 10), date(2026, 3, 1)),
                        Event("Key point", date(2026, 2, 5)),
                        Event("Event B", date(2026, 3, 15), date(2026, 5, 20)),
                        Event("End", date(2026, 6, 10))],
                       title="Timeline", card=True,
                       on_select=lambda ev: print(f"Tapped: {ev.label}")),

        # --- per-chart customization ------------------------------------------
        line_chart([Series("Actual", temp, x=days, line_width=5),
                    Series("Target", [24] * 30, x=days, dash=True, show_points=False, color="#D55E00")],
                   title="style= + per-series options", subtitle="Legend on top, no grid, thicker line",
                   style=Style(legend_position="top", legend_align="start", show_grid=False, point_radius=5),
                   card=True),

        bar_chart(MONTHS[:6], {"Cost": [3, 5, 2, 6, 4, 7]}, title="customize= (direct access to Flet)",
                  subtitle="Here the Flet chart gets its own bgcolor", card=True,
                  customize=lambda chart: setattr(chart, "bgcolor", "#14808022")),

        pie_chart({"A": 40, "B": 30, "C": 20, "D": 10}, donut=True, center="100",
                  title="Legend on the right", style=Style(legend_position="right", donut_ratio=0.7, pie_gap=4),
                  card=True),

        # --- empty state -----------------------------------------------------
        bar_chart([], [], title="No data", card=True),
    ]


GLASS_BG = ft.LinearGradient(begin=ft.Alignment.TOP_LEFT, end=ft.Alignment.BOTTOM_RIGHT,
                             colors=["#4A00E0", "#8E2DE2", "#FF6A88"])

# name -> (theme, page background: gradient, color or None)
THEMES = {
    "Default": (ChartTheme(), None),
    "Soft (rounded)": (ChartTheme.soft(), None),
    "Minimal": (ChartTheme.minimal(card=True), None),
    "Compact": (ChartTheme.compact(card=True), None),
    "High contrast": (ChartTheme.high_contrast(card=True), None),
    "Brand color": (ChartTheme.from_color("#6C4AB6", card=True), None),
    "Glass over gradient": (ChartTheme.glass(), GLASS_BG),
    "Custom dark background": (ChartTheme.on_dark(card=True, card_bgcolor="#1E1E2E", card_radius=20), "#12121C"),
}


def main(page: ft.Page) -> None:
    page.title = "Charts demo"
    page.padding = 0
    user_mode = {"m": ft.ThemeMode.LIGHT}
    charts = ft.Column()

    def apply(name: str) -> None:
        theme, bg = THEMES[name]
        set_default_theme(theme)                      # ← a single line changes the style of all charts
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
        value="Default", width=260, label="Style",
        options=[ft.DropdownOption(key=n, text=n) for n in THEMES],
        on_select=lambda e: apply(picker.value))
    root = ft.Container(
        expand=True, padding=16,
        content=ft.Column([
            ft.Row([ft.Text("Charts demo", size=22, weight=ft.FontWeight.W_700), picker,
                    ft.IconButton(icon=ft.Icons.BRIGHTNESS_6, tooltip="Light/dark mode", on_click=toggle_mode)],
                   alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True),
            charts], scroll=ft.ScrollMode.AUTO, expand=True))
    page.add(root)
    apply("Default")


if __name__ == "__main__":
    view = ft.AppView.WEB_BROWSER if "--web" in sys.argv else ft.AppView.FLET_APP
    ft.run(main, view=view)
