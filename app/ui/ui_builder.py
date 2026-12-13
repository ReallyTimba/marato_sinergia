import flet as ft

from app.config import (
    APP_VERSION, BORDER_COLOR, BUTTON_BG,
    CONSENT_PURPOSES, CONTAINER_RADIUS, DIVIDER_COLOR,
    ICON_COLOR, INPUT_FILL_COLOR, NAV_INDICATOR_COLOR, SUN_ICON_COLOR, SURFACE_COLOR,
    SWITCH_ACTIVE, SWITCH_INACTIVE,
)
from app import gamification, palette, window_presets
from app.costs.page import CostsPage
from app.db_manager import Database
from app.translations import t
from app.ui.city_search import CitySearch
from app.ui.prediction_card import PredictionCard
from app.ui.ui_dailylogger import NAV_LABEL, DailyLogger
from app.ui.ui_dropdowns import LanguageSelector
from app.ui.ui_gamification import build_gamification_card, build_heatmap_card
from app.ui.ui_theme import make_card, make_card_border, make_card_gradient, make_card_shadow, make_input_border
from app.ui.ui_evolution import EvolutionPage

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

        self.city_search = CitySearch(self.app, on_select=self.app.set_city, lang=lang)

        # Fatigue prediction: the whole home screen (filled by App.refresh_prediction()).
        # Weather is an internal input of the model (CLAUDE.md: no screen of its own), so it is not shown.

        self.prediction_card = PredictionCard(lang, on_log=self.app.open_log)

        # Gamification switch
        self.gamification_switch = ft.CupertinoSwitch(
            value=Database.is_gamification_enabled(),
            inactive_track_color=SWITCH_INACTIVE,
            active_track_color=SWITCH_ACTIVE,
            on_change=lambda e: self.app.change_gamification(e),
        )
        # Colour-blind friendly colours (app/palette.py): applied at once, the screens are rebuilt
        self.colorblind_switch = ft.CupertinoSwitch(
            value=palette.colorblind(),
            inactive_track_color=SWITCH_INACTIVE,
            active_track_color=SWITCH_ACTIVE,
            on_change=lambda e: self.app.change_colorblind(e),
        )
        # Example patient for presentations (app/demo_mode.py): session only, the real data is never touched
        self.demo_switch = ft.CupertinoSwitch(
            value=False,
            inactive_track_color=SWITCH_INACTIVE,
            active_track_color=SWITCH_ACTIVE,
            on_change=lambda e: self.app.toggle_demo(e),
        )
        # Phone-sized window for presentations (app/window_presets.py): only where a window can be resized
        self.window_setting = self._window_setting(lang)
        # shown as the page's app bar (outside the page content, so the tabs' layout and scroll stay as they are)
        self.demo_ribbon = ft.AppBar(
            leading=ft.Icon(ft.Icons.SLIDESHOW_ROUNDED, size=20, color='#0A2E3D'),
            leading_width=44,
            title=ft.Text(t('demo_ribbon', lang), size=14, weight=ft.FontWeight.W_700, color='#0A2E3D'),
            title_spacing=0,
            automatically_imply_leading=False,
            toolbar_height=38,
            bgcolor=SUN_ICON_COLOR,
            elevation=0,
        )
        self.switches = ft.Column([
            ft.Container(
                ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text(t('gamification_setting_label', lang), size=15,
                                        weight=ft.FontWeight.W_500, color=ft.Colors.WHITE, expand=True),
                                self.gamification_switch,
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        ft.Text(t('gamification_setting_info', lang), size=12, color=ft.Colors.WHITE_70),
                    ],
                    spacing=2,
                ),
                width=CONTROL_WIDTH,
            ),
            ft.Container(
                ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text(t('colorblind_setting_label', lang), size=15,
                                        weight=ft.FontWeight.W_500, color=ft.Colors.WHITE, expand=True),
                                self.colorblind_switch,
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        ft.Text(t('colorblind_setting_info', lang), size=12, color=ft.Colors.WHITE_70),
                    ],
                    spacing=2,
                ),
                width=CONTROL_WIDTH,
                padding=ft.Padding(top=12),
            ),
        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER)

    def _window_setting(self, lang):
        """Window size list (free / phone presets). Hidden on phones and on the web."""
        if not window_presets.available(self.app.page):
            return ft.Container(visible=False)
        options = [ft.DropdownOption(key=window_presets.FREE, text=t('window_free', lang))]
        options += [ft.DropdownOption(key=k, text=name) for k, (name, _, _) in window_presets.PRESETS.items()]
        if window_presets.current not in (window_presets.FREE, *window_presets.PRESETS):   # --size 400x850
            options.append(ft.DropdownOption(key=window_presets.current, text=window_presets.label(window_presets.current)))
        return ft.Container(
            ft.Column(
                [
                    ft.Text(t('window_setting_label', lang), size=15, weight=ft.FontWeight.W_500,
                            color=ft.Colors.WHITE),
                    ft.Dropdown(options=options, value=window_presets.current, width=CONTROL_WIDTH,
                                on_select=self.app.change_window, border=make_input_border(radius=12),
                                filled=True, fill_color=INPUT_FILL_COLOR, color=ft.Colors.WHITE),
                    ft.Text(t('window_setting_info', lang), size=12, color=ft.Colors.WHITE_70),
                ],
                spacing=6,
            ),
            width=CONTROL_WIDTH,
            padding=ft.Padding(top=16),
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
                    ft.Container(ft.Text(t('city_why', lang), size=14, color=ft.Colors.WHITE_70,
                                         text_align=ft.TextAlign.CENTER),
                                 width=CONTROL_WIDTH, padding=ft.Padding(top=16)),
                ],
                alignment=ft.MainAxisAlignment.START,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                scroll=ft.ScrollMode.AUTO,
            )
        )

        self.home_gamification_box = ft.Container()
        self.home_heatmap_box = ft.Container()
        self.home_page = ft.Container(
            ft.Column(
                [self.prediction_card.control, self.home_gamification_box, self.home_heatmap_box],
                spacing=GAP,
                expand=True,
                scroll=ft.ScrollMode.AUTO,
            ),
            padding=ft.Padding(left=20, right=20, top=40, bottom=10),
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
        self.evolution = EvolutionPage(self, lang)
        self.evolution_page = self.evolution.page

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
                    ft.Divider(height=30, color=DIVIDER_COLOR),
                    ft.Container(
                        ft.Column(
                            [
                                ft.Row(
                                    [ft.Text(t('demo_setting_label', lang), size=15, weight=ft.FontWeight.W_500,
                                             color=ft.Colors.WHITE, expand=True),
                                     self.demo_switch],
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                ),
                                ft.Text(t('demo_setting_info', lang), size=12, color=ft.Colors.WHITE_70),
                            ],
                            spacing=2,
                        ),
                        width=CONTROL_WIDTH,
                    ),
                    self.window_setting,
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

        self.costs_page_obj = CostsPage(self.app, lang)
        self.costs_page = self.costs_page_obj.control

    def refresh_consents(self):
        consents = Database.get_consents()
        for purpose, switch in self.consent_switches.items():
            switch.value = consents.get(purpose, False)
        if hasattr(self, 'costs_page_obj'):
            self.costs_page_obj.refresh(update_page=False)

    def refresh_home_gamification(self):
        logged = gamification.logged_dates()
        if Database.is_gamification_enabled():
            summary = gamification.progress_summary(len(logged))
            self.home_gamification_box.content = build_gamification_card(self, summary, lang)
            self.home_gamification_box.visible = True
        else:
            self.home_gamification_box.content = None
            self.home_gamification_box.visible = False
        self.home_heatmap_box.content = build_heatmap_card(self, logged, lang)

    # ---------------------------------------------------------------- navigation

    def _setup_navigation(self):
        # To add a tab: build the page in _build_pages() and add one line here
        # (label key, icon, selected icon, page). The order here = order in the bar.
        self.nav_pages = [
            ('home_nav', ft.Icons.HOME_OUTLINED, ft.Icons.HOME, self.home_page),       # first: App.show_home()
            ('log_nav', ft.Icons.EDIT_NOTE_OUTLINED, ft.Icons.EDIT_NOTE, self.log_page),
            ('evolution_nav', ft.Icons.INSIGHTS_OUTLINED, ft.Icons.INSIGHTS, self.evolution_page),
            ('costs_nav', ft.Icons.VOLUNTEER_ACTIVISM_OUTLINED, ft.Icons.VOLUNTEER_ACTIVISM, self.costs_page),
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
