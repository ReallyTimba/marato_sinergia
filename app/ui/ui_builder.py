import flet as ft

from app.config import (
    ACCENT, APP_VERSION, BORDER_COLOR, BUTTON_BG,
    CONSENT_PURPOSES, CONTAINER_RADIUS, DIVIDER_COLOR,
    ICON_COLOR, NAV_INDICATOR_COLOR, SUN_ICON_COLOR, SURFACE_COLOR,
    SWITCH_ACTIVE, SWITCH_INACTIVE, WIDGET_RADIUS,
)
from app.db_manager import Database
from app.translations import t
from app.ui.city_search import CitySearch
from app.ui.prediction_card import PredictionCard
from app.ui.ui_dailylogger import NAV_LABEL, DailyLogger
from app.ui.ui_dropdowns import LanguageSelector
from app.ui.ui_theme import make_card, make_card_border, make_card_gradient, make_card_shadow

lang = Database.get_lang()

TILE_HEIGHT = 130   # same height for every small tile
CONTROL_WIDTH = 260 # same width for inputs in Settings / Welcome
GAP = 10            # space between tiles


class UIBuilder:
    def __init__(self, app, current_lang=None):
        global lang
        lang = current_lang or Database.get_lang()
        self.app = app

        self._build_widgets()
        self._build_pages()
        self._setup_navigation()

    # ---------------------------------------------------------------- helpers

    def widget(self, content, **kwargs):
        """Gradient card used for every widget."""
        kwargs.setdefault('expand', True)
        return make_card(content, gradient=self.widget_color, **kwargs)

    def small_widget(self, icon, title, value, icon_color=ICON_COLOR):
        """Tile: icon badge, title and value under each other, all centred (Humidity, Wind...).
        `value` is any control: usually a ft.Text you update later."""
        icon_badge = ft.Container(
            ft.Icon(icon=icon, size=24, color=icon_color),
            width=40,
            height=40,
            border_radius=20,
            bgcolor='#1FFFFFFF',
            border=ft.Border.all(1, '#33FFFFFF'),
            alignment=ft.Alignment.CENTER,
        )
        return self.widget(
            ft.Column(
                [
                    icon_badge,
                    ft.Text(title, size=14, color=ft.Colors.WHITE_70, text_align=ft.TextAlign.CENTER),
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

        self.widget_color = make_card_gradient()
        self.icon_color = ICON_COLOR

        self.city_search = CitySearch(self.app, on_select=self.app.set_city, lang=lang)

        # General

        self.weather_descr = ft.Text('', size=13, color=ft.Colors.WHITE_70, text_align=ft.TextAlign.CENTER, max_lines=2)
        self.weather_icon = ft.Icon(ft.Icons.WB_SUNNY, size=28, color=ICON_COLOR)
        self.act_temp = ft.Text('', size=21, weight=ft.FontWeight.W_700, color=ft.Colors.WHITE)

        self.general_data = self.widget(
            ft.Column(
                [
                    ft.Row([self.weather_icon, self.act_temp], spacing=8, tight=True,
                           vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    self.weather_descr,
                ],
                spacing=3,
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            height=90,
            padding=8,
        )

        self.localtime = ft.Text('', size=21, weight=ft.FontWeight.W_700, color=ft.Colors.WHITE, text_align=ft.TextAlign.CENTER)
        self.time_widget = self.widget(
            ft.Column(
                [ft.Text(t('current_time', lang), size=14, color=ft.Colors.WHITE_70, text_align=ft.TextAlign.CENTER), self.localtime],
                spacing=2, alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER
            ),
            height=90,
        )

        # Humidity, pressure, wind

        self.humidity = ft.Text('', size=19, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)
        self.pressure = ft.Text('', size=19, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)
        self.wind_vel = ft.Text('', size=19, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)

        self.humidity_info = self.small_widget(ft.Icons.WATER_DROP, t('humidity', lang), self.humidity)
        self.pressure_info = self.small_widget(ft.Icons.COMPRESS, t('pressure', lang), self.pressure)
        self.wind_info = self.small_widget(ft.Icons.AIR, t('wind', lang), self.wind_vel)

        # Sun

        self.sunrise_time = ft.Text('', size=18, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)
        self.sunset_time = ft.Text('', size=18, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)

        self.sun_info = self.small_widget(
            ft.Icons.WB_TWIGHLIGHT, t('sun', lang),
            ft.Row(
                [
                    ft.Row([ft.Icon(ft.Icons.ARROW_UPWARD, size=16, color=SUN_ICON_COLOR), self.sunrise_time], spacing=2, tight=True,
                           tooltip=t('sunrise', lang)),
                    ft.Row([ft.Icon(ft.Icons.ARROW_DOWNWARD, size=16, color=ICON_COLOR), self.sunset_time], spacing=2, tight=True,
                           tooltip=t('sunset', lang)),
                ],
                spacing=8,
                alignment=ft.MainAxisAlignment.CENTER,
            ),
            icon_color=SUN_ICON_COLOR,
        )

        # Hourly forecast (was the UV forecast). Panels are created in App.process_weather_data()

        self.forecast = ft.ExpansionPanelList(
            expand_icon_color=ICON_COLOR,
            divider_color=DIVIDER_COLOR,
            elevation=0,
            expanded_header_padding=0,
            controls=[],
        )

        # City title

        self.user_city = ft.Text('', color=ACCENT, size=19, weight=ft.FontWeight.W_600)
        self.title_row_weather = ft.Container(
            ft.Column(
                [
                    ft.Text(t('your_city', lang), size=13, color=ft.Colors.WHITE_70),
                    ft.Row([self.user_city, ft.Icon(ft.Icons.EDIT_LOCATION_ALT, size=18, color=ACCENT)], spacing=6),
                ],
                spacing=2,
            ),
            on_click=lambda e: self.app.reset_city(e),
        )

        # Fatigue prediction (filled by App.refresh_prediction(), hidden until then)

        self.prediction_card = PredictionCard(lang, Database.get_units(), on_log=self.app.open_log)

        # Units switch

        self.units_text = ft.Text('', size=16, color=ft.Colors.WHITE)
        self.switches = ft.Column([
            ft.Row(
                [
                    self.units_text,
                    ft.CupertinoSwitch(
                        value=Database.get_units() == 'metric',
                        inactive_track_color=SWITCH_INACTIVE,
                        active_track_color=SWITCH_ACTIVE,
                        on_change=lambda e: self.app.change_system(e)
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                width=CONTROL_WIDTH
            ),
        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER)

        self.main_col = ft.Column(  # PREDICTION + ALL THE WEATHER INFO IS HERE
            [
                self.prediction_card.control,
                ft.Row([self.time_widget, self.general_data], spacing=GAP),
                ft.Row([self.humidity_info, self.pressure_info], spacing=GAP),
                ft.Container(
                    self.forecast,
                    border_radius=WIDGET_RADIUS,
                    border=make_card_border(),
                    shadow=make_card_shadow(),
                    clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                ),
                ft.Row([self.wind_info, self.sun_info], spacing=GAP),
            ],
            spacing=GAP,
            alignment=ft.MainAxisAlignment.START,
            horizontal_alignment=ft.CrossAxisAlignment.START,
        )

    # ---------------------------------------------------------------- pages

    def _build_pages(self):

        self.start_button = ft.Button(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.LANGUAGE, color=ft.Colors.WHITE, size=20),
                    ft.Text(t('start_following', lang), size=16, weight=ft.FontWeight.W_600),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=8,
                tight=True,
            ),
            height=50,
            color=ft.Colors.WHITE,
            bgcolor=BUTTON_BG,
            style=ft.ButtonStyle(
                padding=ft.Padding.symmetric(horizontal=22, vertical=12),
                shape=ft.RoundedRectangleBorder(radius=15),
                side=ft.BorderSide(1, BORDER_COLOR),
            ),
            on_click=self.app.get_started,
        )

        welcome_icon = ft.Container(
            ft.Icon(icon=ft.Icons.WB_SUNNY_ROUNDED, color=ICON_COLOR, size=82),
            width=150,
            height=150,
            border_radius=75,
            gradient=self.widget_color,
            border=ft.Border.all(1.5, BORDER_COLOR),
            shadow=make_card_shadow(),
            alignment=ft.Alignment.CENTER,
            margin=ft.Margin(top=30, bottom=55),
        )

        self.welcome_page = ft.Container(
            expand=True,
            padding=ft.Padding(top=50),
            alignment=ft.Alignment.TOP_CENTER,
            content=ft.Column(
                [
                    ft.Text(t('welcome', lang), size=30, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE,
                            text_align=ft.TextAlign.CENTER),
                    welcome_icon,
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

        self.daily_logger = DailyLogger(self.app, lang)
        self.log_page = self.daily_logger.control

        ls = LanguageSelector(self.app)
        self.consent_switches = {}
        current_consents = Database.get_consents()

        consent_controls = []
        for purpose, required in CONSENT_PURPOSES.items():
            switch = ft.CupertinoSwitch(
                value=current_consents.get(purpose, False),
                active_track_color=SWITCH_ACTIVE,
                inactive_track_color=SWITCH_INACTIVE,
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
                    ft.Container(ft.Text(t('language', lang), size=16, weight=ft.FontWeight.W_500, color=ft.Colors.WHITE),
                                 width=CONTROL_WIDTH),
                    ls.dropdown(width=CONTROL_WIDTH),
                    ft.Divider(height=30, color=DIVIDER_COLOR),
                    self.switches,
                    ft.Container(height=10),
                    ft.OutlinedButton(t('change_city', lang), icon=ft.Icons.EDIT_LOCATION_ALT, width=CONTROL_WIDTH,
                                      style=ft.ButtonStyle(
                                          color=ft.Colors.WHITE,
                                          bgcolor='#1AFFFFFF',
                                          side=ft.BorderSide(1, BORDER_COLOR),
                                          shape=ft.RoundedRectangleBorder(radius=12),
                                      ),
                                      on_click=lambda e: self.app.reset_city(e)),
                    ft.Divider(height=30, color=DIVIDER_COLOR),
                    ft.Container(ft.Text(t('privacy_settings', lang), size=16, weight=ft.FontWeight.W_500, color=ft.Colors.WHITE),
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
                            shape=ft.RoundedRectangleBorder(radius=12),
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
            border_radius=CONTAINER_RADIUS,
            border=make_card_border(),
            shadow=make_card_shadow(),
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
            ('log_nav', ft.Icons.EDIT_NOTE_OUTLINED, ft.Icons.EDIT_NOTE, self.log_page),
            ('settings', ft.Icons.SETTINGS_OUTLINED, ft.Icons.SETTINGS_SHARP, self.settings_page),
        ]

        self.app.page.navigation_bar = ft.NavigationBar(
            destinations=[
                ft.NavigationBarDestination(icon=icon, selected_icon=selected, label=NAV_LABEL.get(lang, NAV_LABEL['en']) if label == 'log_nav' else t(label, lang))
                for label, icon, selected, _ in self.nav_pages
            ],
            on_change=lambda e: self.app.navigate(e),
            bgcolor=SURFACE_COLOR,
            indicator_color=NAV_INDICATOR_COLOR,
            border=ft.Border(top=ft.BorderSide(1, DIVIDER_COLOR)),
            visible=False,   # hidden on the welcome page
        )
