import flet as ft

from app.config import ICON_COLOR
from app.translations import t


class LoadingScreen:
    def __init__(self, app, lang='en'):
        self.app = app
        self.loading_page = ft.Container(
            content=ft.Column(
                [
                    ft.Text(t('loading', lang)),
                    ft.ProgressRing(color=ICON_COLOR)
                ],
                alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            expand=True,
            alignment=ft.Alignment.CENTER
        )

    def show_loading(self):
        self.app.page.clean()
        self.app.page.add(self.loading_page)
        if self.app.page.navigation_bar:
            self.app.page.navigation_bar.visible = False
        self.app.page.update()


class NoConnectionScreen:
    def __init__(self, app, button, lang='en'):
        self.app = app
        self.button = button

        self.noconnection_screen = ft.Row(
            [
                ft.Column(
                    [
                        ft.Text(t('no_connection', lang)),
                        self.button
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER
                )
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            expand=True
        )

    def show_screen(self):
        self.app.page.clean()
        if self.app.page.navigation_bar:
            self.app.page.navigation_bar.visible = False
        self.app.page.add(self.noconnection_screen)
        self.app.page.update()
