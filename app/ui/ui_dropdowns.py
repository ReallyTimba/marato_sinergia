import flet as ft

from app.db_manager import Database
from app.translations import t

# code -> (name, flag code on flagcdn.com)
LANGS = {
    'en': ('English', 'gb'),
    'es': ('Español', 'es'),
    'ca': ('Català', 'es-ct'),
}


class LanguageSelector:

    def __init__(self, app):
        self.app = app
        self.options = [
            ft.DropdownOption(
                key=code, text=name,
                leading_icon=ft.Image(src=f'https://flagcdn.com/w80/{flag}.png', width=24, height=24,
                                      border_radius=15, fit=ft.BoxFit.COVER),
            )
            for code, (name, flag) in LANGS.items()
        ]

    def dropdown(self, width=200):

        def on_change(e):
            from app.ui.ui_builder import lang
            Database.set(lang=e.control.value)

            restart_dialog = ft.AlertDialog(
                title=ft.Text(t('change_lang', lang)),
                content=ft.Text(t('restart_app', lang)),
                actions=[ft.TextButton(content='OK', on_click=lambda e: self.app.page.pop_dialog())],
                bgcolor=self.app.page.bgcolor,
            )
            self.app.page.show_dialog(restart_dialog)

        return ft.Dropdown(
            options=self.options,
            width=width,
            value=Database.get_lang() if Database.get_lang() in LANGS else 'en',
            on_select=on_change,
            border_color=ft.Colors.WHITE_70,
        )
