import flet as ft

from app.config import ACCENT, APP_VERSION, CONSENT_PURPOSES, GRADIENT_COLORS, ICON_COLOR
from app.db_manager import Database
from app.translations import t
from app.ui.city_search import CitySearch
from app.ui.ui_dropdowns import LanguageSelector

lang = Database.get_lang()

TILE_HEIGHT = 130   # same height for every small tile
CONTROL_WIDTH = 260 # same width for inputs in Settings / Welcome
GAP = 10            # space between tiles


class UIBuilder:
    def __init__(self, app):
        self.app = app

        self._build_widgets()
        self._build_pages()
        self._setup_navigation()

    # ---------------------------------------------------------------- helpers

    def widget(self, content, **kwargs):
        """Gradient card used for every widget (same look as UVify)."""
        kwargs.setdefault('border_radius', 15)
        kwargs.setdefault('expand', True)
        kwargs.setdefault('alignment', ft.Alignment.CENTER)
        return ft.Container(content, gradient=self.widget_color, **kwargs)

    def small_widget(self, icon, title, value, icon_color=ft.Colors.WHITE):
        """Tile: icon, title and value under each other, all centred (Humidity, Wind...).
        `value` is any control: usually a ft.Text you update later."""
        return self.widget(
            ft.Column(
                [
                    ft.Icon(icon=icon, size=30, color=icon_color),
                    ft.Text(title, size=15, text_align=ft.TextAlign.CENTER),
                    value,
                ],
                spacing=4,
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            height=TILE_HEIGHT,
            padding=10,
        )

    # ---------------------------------------------------------------- widgets

    def _build_widgets(self):

        self.widget_color = ft.LinearGradient(
            begin=ft.Alignment.TOP_LEFT,
            end=ft.Alignment.BOTTOM_RIGHT,
            colors=GRADIENT_COLORS,
        )
        self.icon_color = ICON_COLOR

        self.city_search = CitySearch(self.app, on_select=self.app.set_city, lang=lang)

        # General

        self.weather_descr = ft.Text('', size=14, text_align=ft.TextAlign.CENTER, max_lines=2)
        self.weather_icon = ft.Icon(ft.Icons.WB_SUNNY, size=30, color=ft.Colors.WHITE)
        self.act_temp = ft.Text('', size=20, weight=ft.FontWeight.W_700)

        self.general_data = self.widget(
            ft.Column(
                [
                    ft.Row([self.weather_icon, self.act_temp], spacing=8, tight=True,
                           vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    self.weather_descr,
                ],
                spacing=2,
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            height=90,
            padding=8,
        )

        self.localtime = ft.Text('', size=20, weight=ft.FontWeight.W_700, text_align=ft.TextAlign.CENTER)
        self.time_widget = self.widget(
            ft.Column(
                [ft.Text(t('current_time', lang), size=15, text_align=ft.TextAlign.CENTER), self.localtime],
                spacing=0, alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER
            ),
            height=90,
        )

        # Humidity, pressure, wind

        self.humidity = ft.Text('', size=20, weight=ft.FontWeight.BOLD)
        self.pressure = ft.Text('', size=20, weight=ft.FontWeight.BOLD)
        self.wind_vel = ft.Text('', size=20, weight=ft.FontWeight.BOLD)

        self.humidity_info = self.small_widget(ft.Icons.WATER_DROP, t('humidity', lang), self.humidity)
        self.pressure_info = self.small_widget(ft.Icons.COMPRESS, t('pressure', lang), self.pressure)
        self.wind_info = self.small_widget(ft.Icons.AIR, t('wind', lang), self.wind_vel)

        # Sun

        self.sunrise_time = ft.Text('', size=20, weight=ft.FontWeight.BOLD)
        self.sunset_time = ft.Text('', size=20, weight=ft.FontWeight.BOLD)

        self.sun_info = self.small_widget(
            ft.Icons.WB_TWIGHLIGHT, t('sun', lang),
            ft.Row(
                [
                    ft.Row([ft.Icon(ft.Icons.ARROW_UPWARD, size=18), self.sunrise_time], spacing=2, tight=True,
                           tooltip=t('sunrise', lang)),
                    ft.Row([ft.Icon(ft.Icons.ARROW_DOWNWARD, size=18), self.sunset_time], spacing=2, tight=True,
                           tooltip=t('sunset', lang)),
                ],
                spacing=8,
                alignment=ft.MainAxisAlignment.CENTER,
            ),
            icon_color='#f9d623',
        )

        # Hourly forecast (was the UV forecast). Panels are created in App.process_weather_data()

        self.forecast = ft.ExpansionPanelList(
            expand_icon_color=ft.Colors.WHITE,
            divider_color=ft.Colors.WHITE,
            expanded_header_padding=0,
            controls=[],
        )

        # City title

        self.user_city = ft.Text('', color=ACCENT, size=18, weight=ft.FontWeight.W_600)
        self.title_row_weather = ft.Container(
            ft.Column(
                [
                    ft.Text(t('your_city', lang), size=15),
                    ft.Row([self.user_city, ft.Icon(ft.Icons.EDIT_LOCATION_ALT, size=18, color=ACCENT)], spacing=6),
                ],
                spacing=2,
            ),
            on_click=lambda e: self.app.reset_city(e),
        )

        # Units switch

        self.units_text = ft.Text('', size=16, color=ft.Colors.WHITE)
        self.switches = ft.Column([
            ft.Row(
                [
                    self.units_text,
                    ft.CupertinoSwitch(
                        value=Database.get_units() == 'metric',
                        inactive_track_color=ft.Colors.RED,
                        active_track_color=ft.Colors.BLUE,
                        on_change=lambda e: self.app.change_system(e)
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                width=CONTROL_WIDTH
            ),
        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER)

        self.main_col = ft.Column(  # ALL THE WEATHER INFO IS HERE
            [
                ft.Row([self.time_widget, self.general_data], spacing=GAP),
                ft.Row([self.humidity_info, self.pressure_info], spacing=GAP),
                ft.Container(self.forecast, border_radius=15),
                ft.Row([self.wind_info, self.sun_info], spacing=GAP),
            ],
            spacing=GAP,
            alignment=ft.MainAxisAlignment.START,
            horizontal_alignment=ft.CrossAxisAlignment.START,
        )

    # ---------------------------------------------------------------- pages

    def _build_pages(self):

        self.start_button = ft.Button(
            content=ft.Row([ft.Icon(ft.Icons.LANGUAGE, color=ft.Colors.WHITE),
                            ft.Text(t('start_following', lang), size=18, weight=ft.FontWeight.W_600)],
                           alignment=ft.MainAxisAlignment.CENTER),
            width=290, height=48, color=ft.Colors.WHITE, bgcolor=ACCENT,
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=15)),
            on_click=self.app.get_started
        )

        self.welcome_page = ft.Container(
            expand=True,
            padding=ft.Padding(top=50),
            alignment=ft.Alignment.TOP_CENTER,
            content=ft.Column(
                [
                    ft.Text(t('welcome', lang), size=30, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE,
                            text_align=ft.TextAlign.CENTER),
                    ft.Container(ft.Icon(icon=ft.Icons.SUNNY, color=ACCENT, size=160), padding=ft.Padding(top=30, bottom=60)),
                    ft.Container(self.start_button),   # replaced by the city search after the click
                ],
                alignment=ft.MainAxisAlignment.START,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                scroll=ft.ScrollMode.AUTO,
            )
        )

        self.weather_page = ft.Container(
            ft.Column(
                [ft.Container(self.title_row_weather, padding=ft.Padding(left=4, bottom=20, top=30)), self.main_col],
                expand=True,
                scroll=ft.ScrollMode.AUTO
            ),
            padding=20,
            expand=True,
        )

        ls = LanguageSelector(self.app)
        self.consent_switches = {}
        current_consents = Database.get_consents()

        consent_controls = []
        for purpose, required in CONSENT_PURPOSES.items():
            switch = ft.CupertinoSwitch(
                value=current_consents.get(purpose, False),
                active_track_color=ft.Colors.GREEN_600,
                disabled=required,
                on_change=None if required else (lambda e, p=purpose: self.app.change_consent(p, e.control.value)),
            )
            self.consent_switches[purpose] = switch
            label = t(f'consent_{purpose}', lang)
            if required:
                label = f"{label} ({t('consent_required', lang)})"
            consent_controls.append(
                ft.Container(
                    ft.Column(
                        [
                            ft.Row(
                                [
                                    ft.Text(label, size=14, weight=ft.FontWeight.W_500,
                                            color=ft.Colors.WHITE, expand=True),
                                    switch,
                                ],
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                            ft.Text(t(f'consent_{purpose}_info', lang), size=12, color=ft.Colors.WHITE_70),
                        ],
                        spacing=2,
                    ),
                    width=CONTROL_WIDTH,
                )
            )

        self.settings_page = ft.Container(
            content=ft.Column(
                [
                    ft.Text(t('settings', lang), size=30, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
                    ft.Container(height=10),
                    ft.Container(ft.Text(t('language', lang), size=16, weight=ft.FontWeight.W_500),
                                 width=CONTROL_WIDTH),
                    ls.dropdown(width=CONTROL_WIDTH),
                    ft.Divider(height=30, color=ft.Colors.WHITE_54),
                    self.switches,
                    ft.Container(height=10),
                    ft.OutlinedButton(t('change_city', lang), icon=ft.Icons.EDIT_LOCATION_ALT, width=CONTROL_WIDTH,
                                      style=ft.ButtonStyle(color=ft.Colors.WHITE, side=ft.BorderSide(1, ft.Colors.WHITE_54),
                                                           shape=ft.RoundedRectangleBorder(radius=10)),
                                      on_click=lambda e: self.app.reset_city(e)),
                    ft.Divider(height=30, color=ft.Colors.WHITE_54),
                    ft.Container(ft.Text(t('privacy_settings', lang), size=16, weight=ft.FontWeight.W_500),
                                 width=CONTROL_WIDTH),
                    ft.Column(consent_controls, spacing=12, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                    ft.Container(height=10),
                    ft.OutlinedButton(
                        t('delete_personal_data', lang),
                        icon=ft.Icons.DELETE_OUTLINE,
                        width=CONTROL_WIDTH,
                        style=ft.ButtonStyle(
                            color=ft.Colors.RED_200,
                            side=ft.BorderSide(1, ft.Colors.RED_200),
                            shape=ft.RoundedRectangleBorder(radius=10),
                        ),
                        on_click=lambda e: self.app.confirm_delete_personal_data(e),
                    ),
                    ft.Divider(height=30, color=ft.Colors.TRANSPARENT),
                    ft.Text(f'version: {APP_VERSION}', size=12, color=ft.Colors.WHITE_60),
                    # Open-Meteo data is CC BY 4.0: the source must be cited in the app
                    ft.Text(t('weather_source', lang), size=12, color=ft.Colors.WHITE_60,
                            text_align=ft.TextAlign.CENTER),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                scroll=ft.ScrollMode.AUTO,
            ),
            margin=ft.Margin(left=20, right=20, top=40, bottom=20),
            border_radius=20,
            padding=20,
            gradient=self.widget_color,
            expand=True,
        )

    def refresh_consents(self):
        consents = Database.get_consents()
        for purpose, switch in self.consent_switches.items():
            switch.value = consents.get(purpose, False)

    # ---------------------------------------------------------------- navigation

    def _setup_navigation(self):
        # To add a tab: build the page in _build_pages() and add one line here
        # (label key, icon, selected icon, page). The order here = order in the bar.
        self.nav_pages = [
            ('weather_nav', ft.Icons.WB_SUNNY_OUTLINED, ft.Icons.SUNNY, self.weather_page),
            ('settings', ft.Icons.SETTINGS_OUTLINED, ft.Icons.SETTINGS_SHARP, self.settings_page),
        ]

        self.app.page.navigation_bar = ft.NavigationBar(
            destinations=[
                ft.NavigationBarDestination(icon=icon, selected_icon=selected, label=t(label, lang))
                for label, icon, selected, _ in self.nav_pages
            ],
            on_change=lambda e: self.app.navigate(e),
            bgcolor=self.app.page.bgcolor,
            visible=False,   # hidden on the welcome page
        )
