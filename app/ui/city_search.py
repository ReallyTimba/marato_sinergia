import asyncio

import flet as ft
import requests

from app.config import ACCENT, ICON_COLOR, INPUT_FILL_COLOR
from app.translations import t
from app.ui.ui_theme import make_input_border
from app.weather import search_city


class CitySearch:
    """Text field + list of found cities under it.

    Searches in any language ('Barcelona', 'Барселона'...) and shows region and country,
    so towns with the same name don't get mixed up. When the user taps a result,
    on_select(city) is called with {'name', 'region', 'country', 'lat', 'lon'}.
    """

    def __init__(self, app, on_select, lang='en'):
        self.app = app
        self.on_select = on_select
        self.lang = lang

        self.field = ft.TextField(
            label=t('search_city', lang), hint_text=t('search_example', lang),
            color=ft.Colors.WHITE, cursor_color=ACCENT, width=300,
            border=make_input_border(radius=14),
            filled=True, fill_color=INPUT_FILL_COLOR,
            label_style=ft.TextStyle(color=ft.Colors.WHITE_70),
            hint_style=ft.TextStyle(color=ft.Colors.WHITE_54),
            on_submit=self.search,
            suffix=ft.IconButton(ft.Icons.SEARCH, icon_color=ICON_COLOR, on_click=self.search),
        )
        self.results = ft.Column(spacing=0, width=300)
        self.control = ft.Column([self.field, self.results], horizontal_alignment=ft.CrossAxisAlignment.CENTER)

    def search(self, e=None):
        name = (self.field.value or '').strip()
        if len(name) < 2:
            return
        # The request runs in a background thread, but the screen is updated
        # in Flet's event loop (run_task). Calling page.update() from a plain
        # thread doesn't get sent to the window in Flet 1.x until some other
        # event happens — that was the "endless loading" bug.
        self.app.page.run_task(self._search, name)

    async def _search(self, name):
        self.results.controls = [ft.Container(ft.ProgressRing(width=20, height=20, color=ACCENT), padding=10)]
        self.app.page.update()

        try:
            cities = await asyncio.to_thread(search_city, name, self.lang)
        except requests.exceptions.RequestException:
            self.results.controls = [ft.Text(t('no_connection', self.lang))]
        else:
            if (self.field.value or '').strip() != name:
                return   # the user typed something else meanwhile: ignore the old answer
            if not cities:
                self.results.controls = [ft.Text(t('city_not_found', self.lang, city_name=name))]
            else:
                self.results.controls = [
                    ft.ListTile(
                        leading=ft.Icon(ft.Icons.LOCATION_ON, color=ACCENT),
                        title=ft.Text(c['name'], color=ft.Colors.WHITE),
                        subtitle=ft.Text(', '.join(x for x in (c['region'], c['country']) if x), color=ft.Colors.WHITE_70),
                        on_click=lambda e, c=c: self.select(c),
                    )
                    for c in cities
                ]
        self.app.page.update()

    def select(self, city):
        self.results.controls.clear()
        self.field.value = ''
        self.on_select(city)
