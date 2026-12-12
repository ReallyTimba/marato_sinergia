import flet as ft

from app.config import ACCENT, SUN_ICON_COLOR, SURFACE_COLOR
from app.translations import t


class ErrorBanner:
    """Error banner styled to match the calm blue-green theme. Use it for any error: banner.show('text')."""

    def __init__(self, app, lang='en'):
        self.app = app
        self.lang = lang

        self.banner = ft.Banner(
            bgcolor=SURFACE_COLOR,
            leading=ft.Icon(icon=ft.Icons.WARNING_AMBER_ROUNDED, color=SUN_ICON_COLOR, size=36),
            content=ft.Text('', color=ft.Colors.WHITE),
            actions=[
                ft.TextButton(
                    content=t('understood', lang), style=ft.ButtonStyle(color=ACCENT),
                    on_click=self.close_banner
                )
            ],
            force_actions_below=True,
        )

    def show(self, text):
        self.banner.content.value = text
        self.app.page.show_dialog(self.banner)

    def close_banner(self, e=None):
        self.app.page.pop_dialog()
        self.app.page.update()
