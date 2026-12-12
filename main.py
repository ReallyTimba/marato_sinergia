import asyncio
import datetime
import logging

import flet as ft
import requests

from app.db_manager import Database

Database.initialize()   # must run before the UI imports (ui_builder reads the language from the DB)

from app.config import (
    ACCENT, APP_NAME, BG_COLOR, BORDER_COLOR, BUTTON_BG, DIVIDER_COLOR,
    NAV_INDICATOR_COLOR, PAGE_GRADIENT_COLORS, PANEL_BG_COLOR, SURFACE_COLOR,
    TEMP_PILL_BG, TEMP_PILL_TEXT, WEATHER_PAST_DAYS, WIDGET_RADIUS,
)
from app.translations import t
from app.ui.ui_banners import ErrorBanner
from app.ui import ui_builder
from app.ui.ui_builder import UIBuilder
from app.ui.ui_screens import ConsentScreen, LanguageScreen, LoadingScreen, NoConnectionScreen
from app import weather
from app.prediction import service as prediction


class App:
    def __init__(self, page):

        self.page = page
        self.page.title = APP_NAME
        self.page.theme_mode = 'dark'
        self.page.theme = ft.Theme(color_scheme_seed=BUTTON_BG)
        self.page.dark_theme = ft.Theme(color_scheme_seed=BUTTON_BG)
        self.page.bgcolor = BG_COLOR
        self.page.padding = 0
        self.page.spacing = 0
        self.page.adaptive = True

        self.page.decoration = ft.BoxDecoration(
            gradient=ft.LinearGradient(
                begin=ft.Alignment(-0.5, -1.0),
                end=ft.Alignment(0.5, 1.0),
                colors=PAGE_GRADIENT_COLORS,
            ),
        )

        self.measure = Database.get_units()
        self.lang = Database.get_lang()
        self.weather_data = None
        self._prediction_lock = asyncio.Lock()   # one prediction refresh at a time
        self._prediction_request = 0             # latest refresh request (debounce)
        self._prediction_day = None              # patient's day of the last refresh
        self.page.on_app_lifecycle_state_change = self._on_lifecycle_change

        self.language_screen = LanguageScreen(self, on_complete=self._on_language_complete, lang=self.lang)
        if not Database.lang_needed():
            self._build_ui()

        self.load_data()

    def _build_ui(self):
        ui_builder.lang = self.lang
        self.ui = UIBuilder(self, self.lang)
        self.retry_button = ft.IconButton(ft.Icons.REFRESH, icon_size=35, icon_color=ACCENT,
                                          on_click=lambda e: self.get_weather())
        self.loading_screen = LoadingScreen(self, self.lang)
        self.noconnection = NoConnectionScreen(self, self.retry_button, self.lang)
        self.consent_screen = ConsentScreen(self, on_complete=self._on_consent_complete, lang=self.lang)
        self.error_banner = ErrorBanner(self, self.lang)

    # ------------------------------------------------------------------ weather

    def get_weather(self, show_page=True):
        coords = Database.get_coords()
        if not coords:
            self.reset_city()
            return
        # see CitySearch.search(): UI updates must happen in Flet's event loop
        self.page.run_task(self._load_weather, coords, show_page)

    async def _load_weather(self, coords, show_page):
        if show_page:
            self.loading_screen.show_loading()
        try:
            self.weather_data = await asyncio.to_thread(weather.get_weather, *coords, units=self.measure)
        except requests.exceptions.RequestException:
            self.noconnection.show_screen()
            return
        self.process_weather_data(self.weather_data, show_page)
        await self._refresh_prediction()                 # with the weather already stored (offline-safe)
        if await self._save_daily_weather(coords):
            await self._refresh_prediction()             # again with today's forecast (heat factor, alerts)

    async def _save_daily_weather(self, coords):
        """Store recent daily weather + tomorrow's forecast for the model. Returns True if saved.
        Only with the 'weather_location' consent; errors are ignored (we try again next time)."""
        if not Database.get_consent('weather_location'):
            return False
        try:
            days = await asyncio.to_thread(weather.get_daily_weather, *coords, past_days=WEATHER_PAST_DAYS)
        except (requests.exceptions.RequestException, KeyError, ValueError):
            return False
        await asyncio.to_thread(Database.save_days, 'daily_weather', days, lat=coords[0], lon=coords[1])
        return True

    # ------------------------------------------------------------------ prediction

    def refresh_prediction(self, delay=0.0):
        """Recompute the fatigue prediction card from the local data. Cheap (a few ms, off the UI thread),
        safe to call from any thread. With `delay`, it waits that many seconds and runs only if no newer
        request came meanwhile: the daily log saves at every tap, but the card is computed once."""
        self._prediction_request += 1
        self.page.run_task(self._refresh_prediction, self._prediction_request, delay)

    async def _refresh_prediction(self, request=None, delay=0.0):
        if delay:
            await asyncio.sleep(delay)
        if not hasattr(self, 'ui') or (request is not None and request != self._prediction_request):
            return      # not built yet, or a newer request will do it
        async with self._prediction_lock:
            try:
                view = await asyncio.to_thread(prediction.refresh)
            except Exception:   # the prediction is an extra: it must never break the rest of the app
                logging.exception('fatigue prediction failed')
                self.ui.prediction_card.show_unavailable()
            else:
                self.ui.prediction_card.show(view)
            self._prediction_day = prediction.today()
            self.page.update()

    def _on_lifecycle_change(self, e):
        # back to the app on another day (e.g. opened yesterday evening): the card must move on
        if e.state == ft.AppLifecycleState.RESUME and self._prediction_day not in (None, prediction.today()):
            self.refresh_prediction()

    def open_log(self, e=None):
        """Go to the daily log tab (button of the prediction card)."""
        pages = [p for *_, p in self.ui.nav_pages]
        self.page.navigation_bar.selected_index = pages.index(self.ui.log_page)
        self.navigate(e)

    def process_weather_data(self, data, show_page=True):
        degrees = ' °C' if self.measure == 'metric' else ' °F'
        velocity = ' km/h' if self.measure == 'metric' else ' mph'

        # General
        icon_name, descr_key = weather.describe(data['code'])
        self.ui.weather_icon.icon = getattr(ft.Icons, icon_name)
        self.ui.weather_descr.value = t(descr_key, self.lang)
        self.ui.act_temp.value = f"{round(data['temp'])}{degrees}"
        self.ui.localtime.value = data['local_time']

        self.ui.humidity.value = f"{round(data['humidity'])} %"
        self.ui.pressure.value = f"{round(data['pressure'])} hPa"
        self.ui.wind_vel.value = f"{data['wind']}{velocity}"

        self.ui.sunrise_time.value = data['sunrise']
        self.ui.sunset_time.value = data['sunset']

        self.ui.user_city.value = Database.get_city()

        # Hourly forecast panels (one per day)
        self.ui.forecast.controls = [self._forecast_panel(day, degrees) for day in data['days']]

        if show_page:
            self.page.clean()
            self.page.navigation_bar.visible = True
            self.page.navigation_bar.selected_index = 0
            self.page.add(self.ui.weather_page)
        self.page.update()

    def _forecast_panel(self, day, degrees):
        date = datetime.date.fromisoformat(day['date'])
        title = t('today', self.lang) if date == datetime.date.today() else t(date.strftime('%A').lower(), self.lang)

        hours = [
            ft.Column(
                [
                    ft.Text(h['time'], size=16, weight=ft.FontWeight.W_500, color=ft.Colors.WHITE_70),
                    ft.Icon(getattr(ft.Icons, weather.describe(h['code'])[0]), size=36, color=ft.Colors.WHITE),
                    ft.Container(
                        ft.Text(f"{round(h['temp'])}°", size=17, color=TEMP_PILL_TEXT, weight=ft.FontWeight.W_700),
                        bgcolor=TEMP_PILL_BG,
                        border=ft.Border.all(1, BORDER_COLOR),
                        border_radius=12,
                        padding=ft.Padding(top=3, bottom=3, left=12, right=12),
                    ),
                ],
                spacing=6,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            )
            for h in day['hours']
        ]

        return ft.ExpansionPanel(
            header=ft.Container(
                ft.ListTile(
                    title=ft.Text(title, size=16, weight=ft.FontWeight.W_600, color=ft.Colors.WHITE),
                    trailing=ft.Text(
                        f"{round(day['t_min'])}° / {round(day['t_max'])}°",
                        size=16, weight=ft.FontWeight.W_600, color=self.ui.icon_color,
                    ),
                ),
                gradient=self.ui.widget_color,
            ),
            content=ft.Container(
                ft.Row(hours, scroll=ft.ScrollMode.ADAPTIVE, spacing=20),
                gradient=self.ui.widget_color,
                border=ft.Border(top=ft.BorderSide(1, DIVIDER_COLOR)),
                padding=15,
            ),
            bgcolor=PANEL_BG_COLOR,
            splash_color=NAV_INDICATOR_COLOR,
            highlight_color=NAV_INDICATOR_COLOR,
            can_tap_header=True,
        )

    # ------------------------------------------------------------------ city

    def set_city(self, city):
        """Called by the city search with {'name', 'region', 'country', 'lat', 'lon'}."""
        Database.set(city_set=city['name'], country_set=city['country'], lat=city['lat'], lon=city['lon'])
        self.get_weather()

    def get_started(self, e=None):
        # swap the "Start following" button for the city search
        self.ui.welcome_page.content.controls[2].content = self.ui.city_search.control
        self.page.update()

    def reset_city(self, e=None):
        self.page.clean()
        self.page.navigation_bar.visible = False
        self.ui.welcome_page.content.controls[2].content = self.ui.city_search.control
        self.page.add(self.ui.welcome_page)
        self.page.update()

    # ------------------------------------------------------------------ settings

    def change_system(self, e):
        self.measure = 'imperial' if self.measure != 'imperial' else 'metric'
        Database.set(units=self.measure)
        self.ui.prediction_card.units = self.measure
        self.ui.units_text.value = f"{t('units', self.lang)}: {t(f'{self.measure}_units', self.lang)}"
        self.get_weather(show_page=False)   # re-download with the new units, stay on Settings
        self.page.update()

    def change_consent(self, purpose, granted):
        Database.set_consent(purpose, granted)
        self.page.update()

    def confirm_delete_personal_data(self, e=None):
        def do_delete(ev):
            self.page.pop_dialog()
            Database.delete_personal_data()
            self.refresh_prediction()
            done_dialog = ft.AlertDialog(
                content=ft.Text(t('delete_data_done', self.lang)),
                actions=[ft.TextButton(content=ft.Text('OK', color=ACCENT), on_click=lambda ev2: self.page.pop_dialog())],
                bgcolor=SURFACE_COLOR,
                shape=ft.RoundedRectangleBorder(radius=WIDGET_RADIUS),
            )
            self.page.show_dialog(done_dialog)

        confirm_dialog = ft.AlertDialog(
            title=ft.Text(t('delete_data_confirm_title', self.lang)),
            content=ft.Text(t('delete_data_confirm_body', self.lang)),
            actions=[
                ft.TextButton(content=ft.Text(t('cancel', self.lang), color=ACCENT), on_click=lambda ev: self.page.pop_dialog()),
                ft.TextButton(
                    content=ft.Text(t('delete_confirm_btn', self.lang), color=ft.Colors.RED_300),
                    on_click=do_delete,
                ),
            ],
            bgcolor=SURFACE_COLOR,
            shape=ft.RoundedRectangleBorder(radius=WIDGET_RADIUS),
        )
        self.page.show_dialog(confirm_dialog)

    # ------------------------------------------------------------------ navigation

    def _on_language_complete(self, selected_lang):
        self.lang = selected_lang
        self._build_ui()
        self.load_data()

    def _on_consent_complete(self):
        self.ui.refresh_consents()
        self.load_data()

    def navigate(self, e):
        i = self.page.navigation_bar.selected_index
        if self.ui.nav_pages[i][3] is self.ui.settings_page:
            self.ui.refresh_consents()
        elif self.ui.nav_pages[i][3] is self.ui.log_page:
            self.ui.daily_logger.refresh()
        elif self.ui.nav_pages[i][3] is self.ui.weather_page:
            self.refresh_prediction()      # back home: the card shows the latest log at once
        self.page.clean()
        self.page.add(self.ui.nav_pages[i][3])
        self.page.update()

    def load_data(self):
        if Database.lang_needed():
            self.language_screen.show_screen()
            return

        if Database.consent_needed():
            self.consent_screen.show_screen()
            return

        self.ui.units_text.value = f"{t('units', self.lang)}: {t(f'{self.measure}_units', self.lang)}"

        if Database.get_coords():
            self.get_weather()
        else:
            self.page.clean()
            self.page.add(self.ui.welcome_page)
            self.page.update()


def main(page: ft.Page):
    App(page)


if __name__ == '__main__':
    ft.run(main, assets_dir='assets')  # run app
