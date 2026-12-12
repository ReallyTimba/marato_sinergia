"""Run with:  python -m app.data_input.demo   (add --web for the browser)"""
import sys

import flet as ft

from . import (Form, InputTheme, MultiChoice, Option, SingleChoice, Slider, StepFlow, Stepper,
               Toggle, set_locale)

THEMES = {name: getattr(InputTheme, name) for name in (
    "default", "soft", "large", "compact", "minimal", "high_contrast", "glass", "on_dark", "on_light",
    "forest", "sunset", "lavender", "ocean")}
QUICK_KEYS = ("mood", "fatigue", "sleep_hours", "stress", "symptoms")
YESTERDAY = {"mood": 3, "fatigue": 5, "sleep_hours": 6.5, "stress": "medium", "symptoms": ["numbness"]}


def t(ca: str, es: str, en: str) -> dict:
    return {"ca": ca, "es": es, "en": en}


def daily_log(theme: InputTheme) -> list:
    symptoms = [Option("numbness", t("Formigueig", "Hormigueo", "Numbness")),
                Option("vision", t("Visió borrosa", "Visión borrosa", "Blurred vision")),
                Option("balance", t("Equilibri", "Equilibrio", "Balance")),
                Option("spasticity", t("Rigidesa", "Rigidez", "Stiffness")),
                Option("none", t("Cap", "Ninguno", "None"))]
    moods = [Option(1, t("Molt malament", "Muy mal", "Very bad"), ft.Icons.SENTIMENT_VERY_DISSATISFIED),
             Option(2, t("Malament", "Mal", "Bad"), ft.Icons.SENTIMENT_DISSATISFIED), Option(3, t("Normal", "Normal", "Okay"), ft.Icons.SENTIMENT_NEUTRAL),
             Option(4, t("Bé", "Bien", "Good"), ft.Icons.SENTIMENT_SATISFIED), Option(5, t("Molt bé", "Muy bien", "Great"), ft.Icons.SENTIMENT_VERY_SATISFIED)]
    levels = [("low", t("Baixa", "Baja", "Low")), ("medium", t("Mitjana", "Media", "Medium")),
              ("high", t("Alta", "Alta", "High"))]
    return [
        SingleChoice("mood", moods, variant="cards", theme=theme,
                     label=t("Com et trobes?", "¿Cómo te encuentras?", "How do you feel?")),
        Slider("fatigue", label=t("Fatiga", "Fatiga", "Fatigue"), required=True, clearable=True, theme=theme,
               min_label=t("Gens", "Nada", "None"), max_label=t("Extrema", "Extrema", "Extreme"),
               zones=[(3, ft.Colors.GREEN), (6, ft.Colors.AMBER), (10, ft.Colors.RED)]),
        Stepper("sleep_hours", label=t("Hores de son", "Horas de sueño", "Hours of sleep"),
                max=24, step=0.5, start=7, unit="h", theme=theme,
                validator=lambda v: t("Segur?", "¿Seguro?", "Are you sure?") if v > 16 else None),
        SingleChoice("stress", levels, variant="segmented", theme=theme,
                     label=t("Estrès", "Estrés", "Stress")),
        SingleChoice("activity", levels, variant="radio", theme=theme,
                     label=t("Activitat física", "Actividad física", "Physical activity")),
        SingleChoice("sleep_quality", levels, variant="dropdown", theme=theme,
                     label=t("Qualitat del son", "Calidad del sueño", "Sleep quality")),
        MultiChoice("symptoms", symptoms, exclusive=["none"], allow_custom=True, theme=theme,
                    label=t("Símptomes", "Síntomas", "Symptoms")),
        MultiChoice("triggers", [("heat", t("Calor", "Calor", "Heat")), ("cold", t("Fred", "Frío", "Cold")),
                                 ("effort", t("Esforç", "Esfuerzo", "Effort"))],
                    variant="checkbox", max_selected=2, theme=theme,
                    label=t("Possibles causes (màx. 2)", "Posibles causas (máx. 2)", "Possible causes (max 2)")),
        Toggle("fever", theme=theme, label=t("Tens febre?", "¿Tienes fiebre?", "Do you have a fever?")),
        Toggle("research_consent", variant="switch", theme=theme,
               label=t("Ús per a recerca", "Uso para investigación", "Research use"),
               help=t("Pots canviar-ho quan vulguis.", "Puedes cambiarlo cuando quieras.",
                      "You can change it any time.")),
    ]


def main(page: ft.Page):
    page.title = "data_input demo"
    page.padding = ft.Padding.only(left=16, right=16, top=28, bottom=16)
    state = {"theme": "soft", "view": "quick", "form": None}
    output = ft.Text(selectable=True, size=13)
    log = ft.Text(size=12, color=ft.Colors.ON_SURFACE_VARIANT)
    holder = ft.Container()

    def show_state():
        output.value = "\n".join(f"{k} = {v!r}" for k, v in state["form"].values.items())

    def changed(form, event):
        log.value = f"on_change: {event.key}: {event.previous!r} -> {event.value!r}"
        show_state()
        page.update()

    def submitted(values):
        page.show_dialog(ft.SnackBar(ft.Text(str(values))))

    def rebuild():
        previous = state["form"].values if state["form"] else {}
        theme = THEMES[state["theme"]]()
        options = dict(title=t("Registre diari", "Registro diario", "Daily log"), on_change=changed,
                       on_submit=submitted, theme=theme, previous=YESTERDAY)
        if state["view"] == "quick":
            fields = {f.key: f for f in daily_log(theme)}
            state["form"] = StepFlow([fields[k] for k in QUICK_KEYS], **options)
        else:
            state["form"] = Form(daily_log(theme), show_progress=True, **options)
        state["form"].set_values(previous)   # keeps answers when switching theme
        holder.content = state["form"].control
        show_state()

    def select(label, options, value, apply):
        def on_select(e):
            apply(e.control.value)
            page.update()

        return ft.Dropdown(label=label, value=value, width=150, on_select=on_select,
                           options=[ft.DropdownOption(key=o, text=o) for o in options])

    def change_theme(name):
        state["theme"] = name
        rebuild()

    def change_view(name):
        state["view"] = name
        rebuild()

    def change_language(code):
        set_locale(code)
        state["form"].refresh()

    def toggle_dark(e):
        page.theme_mode = ft.ThemeMode.DARK if e.control.value else ft.ThemeMode.LIGHT

    def load_example(e):
        state["form"].set_values({"mood": 4, "fatigue": 3, "sleep_hours": 7.5, "stress": "low",
                                  "symptoms": ["numbness", "Headache"], "fever": False})
        show_state()

    def reset(e):
        state["form"].reset()
        show_state()

    def toggle_disabled(e):
        for field in state["form"].fields.values():
            field.disabled = e.control.value

    rebuild()
    page.add(ft.Column([
        ft.Row([select("View", ["quick", "all"], "quick", change_view),
                select("Theme", list(THEMES), state["theme"], change_theme),
                select("Language", ["ca", "es", "en"], "en", change_language),
                ft.Switch(label="Dark", on_change=toggle_dark),
                ft.Switch(label="Disabled", on_change=toggle_disabled),
                ft.OutlinedButton("Load example", on_click=load_example),
                ft.OutlinedButton("Reset", on_click=reset)], wrap=True),
        holder, ft.Divider(), ft.Text("Current state", weight=ft.FontWeight.BOLD), log, output,
    ], width=560, horizontal_alignment=ft.CrossAxisAlignment.STRETCH))
    page.scroll = ft.ScrollMode.AUTO


if __name__ == "__main__":
    ft.run(main, view=ft.AppView.WEB_BROWSER if "--web" in sys.argv else ft.AppView.FLET_APP)
