import asyncio
import logging

import flet as ft
import requests

from app.db_manager import Database

Database.initialize()   # must run before the UI imports (ui_builder reads the language from the DB)

from app.config import (
    ACCENT, APP_NAME, BG_COLOR, BUTTON_BG, PAGE_GRADIENT_COLORS, SURFACE_COLOR, WEATHER_PAST_DAYS,
    WIDGET_RADIUS,
)
from app.translations import t
from app.ui.ui_banners import ErrorBanner
from app.ui import ui_builder
from app.ui.ui_builder import UIBuilder
from app.ui.ui_screens import ConsentScreen, LanguageScreen
from app import demo_mode, encryption, palette, weather, window_presets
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

        self.lang = Database.get_lang()
        self._prediction_lock = asyncio.Lock()   # one prediction refresh at a time
        self._prediction_request = 0             # latest refresh request (debounce)
        self._prediction_day = None              # patient's day of the last refresh
        self.page.on_app_lifecycle_state_change = self._on_lifecycle_change

        self.language_screen = LanguageScreen(self, on_complete=self._on_language_complete, lang=self.lang)
        palette.use_setting(Database.get('colorblind'))   # before any screen is built
        if not Database.lang_needed():
            self._build_ui()

        self.load_data()

    def _build_ui(self):
        ui_builder.lang = self.lang
        self.ui = UIBuilder(self, self.lang)
        self.consent_screen = ConsentScreen(self, on_complete=self._on_consent_complete, lang=self.lang)
        self.error_banner = ErrorBanner(self, self.lang)

    # ------------------------------------------------------------------ home

    def show_home(self):
        """The home tab (the prediction) opens at once from the local data: nothing waits for the Internet."""
        self.page.navigation_bar.visible = True
        self.page.navigation_bar.selected_index = 0
        self.ui.refresh_home_gamification()
        self._show(self.ui.home_page)
        self.refresh_prediction()
        self.update_weather()

    def _show(self, content):
        """Put one tab on screen; while the example patient is shown, its ribbon is the page's app bar."""
        self.page.appbar = self.ui.demo_ribbon if demo_mode.active() else None
        self.page.clean()
        self.page.add(content)
        self.page.update()

    # ------------------------------------------------------------------ weather (model input, never shown)

    def update_weather(self):
        """Download the daily weather of the user's city in the background, then refresh the prediction.
        Weather is only an input of the model (CLAUDE.md: no screen of its own), so nothing waits for it
        and nothing is shown if it fails: the prediction works with what is already stored."""
        coords = Database.get_coords()
        if coords and Database.get_consent('weather_location') and not demo_mode.active():
            self.page.run_task(self._update_weather, coords)

    async def _update_weather(self, coords):
        if await self._save_daily_weather(coords):
            await self._refresh_prediction()             # with today's forecast (heat factor, alerts)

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

    # ------------------------------------------------------------------ city

    def set_city(self, city):
        """Called by the city search with {'name', 'region', 'country', 'lat', 'lon'}."""
        Database.set(city_set=city['name'], country_set=city['country'], lat=city['lat'], lon=city['lon'])
        self.show_home()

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

    def change_consent(self, purpose, granted):
        Database.set_consent(purpose, granted)
        if purpose == 'weather_location' and granted:
            self.update_weather()
        self.page.update()

    def change_colorblind(self, e):
        """Settings switch: colour-blind friendly colours. Colours are read when a screen is built,
        so the screens are rebuilt and Settings shown again."""
        Database.set(colorblind=int(bool(e.control.value)))
        demo_mode.set_on_real(colorblind=int(bool(e.control.value)))   # kept after the example patient
        palette.use_setting(e.control.value)
        self._rebuild_ui()

    def _rebuild_ui(self):
        """New screens with the current colours, back on the Settings tab."""
        self._build_ui()
        self.ui.demo_switch.value = demo_mode.active()
        self.page.navigation_bar.visible = True
        self.page.navigation_bar.selected_index = next(
            i for i, p in enumerate(self.ui.nav_pages) if p[3] is self.ui.settings_page)
        self.ui.refresh_consents()
        self._show(self.ui.settings_page)
        self.refresh_prediction()            # fills the new home card

    def change_gamification(self, e):
        Database.set_gamification_enabled(e.control.value)
        self.ui.refresh_home_gamification()
        self.page.update()

    def confirm_delete_personal_data(self, e=None):
        def do_delete(ev):
            self.page.pop_dialog()
            Database.delete_personal_data()
            self.ui.refresh_home_gamification()
            self.refresh_prediction()
            if hasattr(self.ui, 'costs_page_obj'):
                self.ui.costs_page_obj.refresh(update_page=False)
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
        elif self.ui.nav_pages[i][3] is self.ui.evolution_page:
            self.ui.evolution.refresh()
        elif self.ui.nav_pages[i][3] is self.ui.log_page:
            self.ui.daily_logger.refresh()
        elif self.ui.nav_pages[i][3] is self.ui.home_page:
            self.ui.refresh_home_gamification()
            self.refresh_prediction()      # back home: the card shows the latest log at once
        elif self.ui.nav_pages[i][3] is getattr(self.ui, 'costs_page', None):
            self.ui.costs_page_obj.refresh(update_page=False)
        self._show(self.ui.nav_pages[i][3])

    # ------------------------------------------------------------------ window size (presentations)

    def change_window(self, e):
        """Settings list: a phone-sized window, or back to a free one."""
        if window_presets.apply(self.page, e.control.value):
            self.page.update()
            if e.control.value != window_presets.FREE:
                self.page.run_task(self.page.window.center)

    # ------------------------------------------------------------------ example patient (presentations)

    def toggle_demo(self, e):
        """Settings switch: show the fictitious example patient, or go back to the real data."""
        self.page.run_task(self._set_demo, bool(e.control.value))

    async def _set_demo(self, on):
        async with self._prediction_lock:            # no prediction refresh while the database changes
            try:
                await asyncio.to_thread(demo_mode.start if on else demo_mode.stop)
            except Exception:
                logging.exception('example patient could not be loaded')
                self.error_banner.show(t('demo_failed', self.lang))
        if bool(Database.get('colorblind')) != palette.colorblind():   # changed inside the example patient
            palette.use_setting(Database.get('colorblind'))
            self._build_ui()
        self.ui.demo_switch.value = demo_mode.active()
        self.show_home()

    def load_data(self):
        if Database.lang_needed():
            self.language_screen.show_screen()
            return

        if Database.consent_needed():
            self.consent_screen.show_screen()
            return

        if Database.get_coords():
            self.show_home()
        else:
            self.page.clean()
            self.page.add(self.ui.welcome_page)
            self.page.update()


WINDOW = (window_presets.FREE, False)    # --device / --size / --fixed, read in __main__


async def main(page: ft.Page):
    # Presentations: a phone-sized window on a computer (does nothing on phones and on the web)
    if WINDOW[0] != window_presets.FREE and window_presets.apply(page, *WINDOW):
        page.update()
        await page.window.center()
    # The health data is encrypted: its key comes from the secure storage, before anything reads it.
    try:
        status = await encryption.load_key()
    except encryption.KeyUnavailableError:
        lang = Database.get_lang()
        page.bgcolor = BG_COLOR
        page.add(ft.SafeArea(ft.Container(
            ft.Text(t('db_key_unavailable', lang), size=16, color=ft.Colors.WHITE, text_align=ft.TextAlign.CENTER),
            padding=30, alignment=ft.Alignment.CENTER, expand=True), expand=True))
        return
    app = App(page)
    if status == 'reset' and hasattr(app, 'error_banner'):
        app.error_banner.show(t('db_locked', app.lang))


if __name__ == '__main__':
    WINDOW = window_presets.from_command_line()     # python main.py --list-devices for the presets
    ft.run(main, assets_dir='assets')  # run app
