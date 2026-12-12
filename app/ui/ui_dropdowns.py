import flet as ft

from app.config import ACCENT, INPUT_FILL_COLOR, SURFACE_COLOR, WIDGET_RADIUS
from app.db_manager import Database
from app.translations import t
from app.ui.ui_theme import make_input_border

# code -> (name, flag image source)
LANGS = {
    'en': ('English', 'https://flagcdn.com/w80/gb.png'),
    'es': ('Español', 'https://flagcdn.com/w80/es.png'),
    'ca': ('Català', 'icons/flag_ca.png'),
}


class LanguageSelector:

    def __init__(self, app):
        self.app = app
        self.options = [
            ft.DropdownOption(
                key=code, text=name,
                leading_icon=ft.Image(src=flag_src, width=24, height=24,
                                      border_radius=15, fit=ft.BoxFit.COVER),
            )
            for code, (name, flag_src) in LANGS.items()
        ]

    def dropdown(self, width=200):

        def on_change(e):
            from app.ui.ui_builder import lang
            Database.set(lang=e.control.value)

            restart_dialog = ft.AlertDialog(
                title=ft.Text(t('change_lang', lang)),
                content=ft.Text(t('restart_app', lang)),
                actions=[ft.TextButton(content=ft.Text('OK', color=ACCENT), on_click=lambda e: self.app.page.pop_dialog())],
                bgcolor=SURFACE_COLOR,
                shape=ft.RoundedRectangleBorder(radius=WIDGET_RADIUS),
            )
            self.app.page.show_dialog(restart_dialog)

        return ft.Dropdown(
            options=self.options,
            width=width,
            value=Database.get_lang() if Database.get_lang() in LANGS else 'en',
            on_select=on_change,
            border=make_input_border(radius=12),
            filled=True,
            fill_color=INPUT_FILL_COLOR,
            color=ft.Colors.WHITE,
        )
