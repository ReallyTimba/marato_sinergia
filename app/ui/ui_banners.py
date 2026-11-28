import flet as ft

from app.translations import t


class ErrorBanner:
    """Yellow banner from UVify. Use it for any error: banner.show('text')."""

    def __init__(self, app, lang='en'):
        self.app = app
        self.lang = lang

        self.banner = ft.Banner(
            bgcolor=ft.Colors.AMBER_100,
            leading=ft.Icon(icon=ft.Icons.WARNING_AMBER_ROUNDED, color=ft.Colors.AMBER, size=40),
            content=ft.Text('', color=ft.Colors.BLACK),
            actions=[
                ft.TextButton(
                    content=t('understood', lang), style=ft.ButtonStyle(color=ft.Colors.BLUE),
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
