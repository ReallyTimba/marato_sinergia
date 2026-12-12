import flet as ft

from app.config import (
    ACCENT, BORDER_COLOR, BUTTON_BG, CONSENT_PURPOSES, DIVIDER_COLOR,
    ICON_COLOR, SURFACE_COLOR, SWITCH_ACTIVE, SWITCH_INACTIVE,
)
from app.db_manager import Database
from app.translations import t
from app.ui.ui_dropdowns import LANGS, LanguageSelector
from app.ui.ui_theme import make_card, make_card_gradient


class LoadingScreen:
    def __init__(self, app, lang='ca'):
        self.app = app
        self.loading_page = ft.Container(
            content=ft.Column(
                [
                    ft.Text(t('loading', lang), color=ft.Colors.WHITE_70),
                    ft.ProgressRing(color=ACCENT)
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
    def __init__(self, app, button, lang='ca'):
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


class ConsentScreen:
    """GDPR privacy & consent screen with a clear benefits list and a single consent switch."""

    BENEFIT_ICONS = {
        'health_data': ft.Icons.FAVORITE_BORDER,
        'weather_location': ft.Icons.WB_SUNNY_OUTLINED,
        'share_professional': ft.Icons.MEDICAL_SERVICES_OUTLINED,
        'research': ft.Icons.SCIENCE_OUTLINED,
    }

    def __init__(self, app, on_complete, lang='ca'):
        self.app = app
        self.on_complete = on_complete
        self.lang = lang

        card_gradient = make_card_gradient()

        benefit_rows = [
            ft.Row(
                [
                    ft.Icon(self.BENEFIT_ICONS.get(purpose, ft.Icons.CHECK_CIRCLE_OUTLINE),
                            size=24, color=ICON_COLOR),
                    ft.Column(
                        [
                            ft.Text(t(f'consent_{purpose}', lang), size=15, weight=ft.FontWeight.W_600,
                                    color=ft.Colors.WHITE),
                            ft.Text(t(f'consent_{purpose}_info', lang), size=13, color=ft.Colors.WHITE_70),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                ],
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.START,
            )
            for purpose in CONSENT_PURPOSES
        ]

        benefits_card = make_card(
            ft.Column(
                [
                    ft.Text(t('consent_benefits_title', lang), size=16, weight=ft.FontWeight.BOLD,
                            color=ft.Colors.WHITE),
                    ft.Divider(height=10, color=DIVIDER_COLOR),
                    *benefit_rows,
                ],
                spacing=12,
            ),
            gradient=card_gradient,
            padding=16,
        )

        self.consent_switch = ft.CupertinoSwitch(
            value=False,
            active_track_color=SWITCH_ACTIVE,
            inactive_track_color=SWITCH_INACTIVE,
            on_change=self._on_toggle,
        )

        consent_card = make_card(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(t('consent_accept_label', lang), size=15, weight=ft.FontWeight.W_600,
                                    color=ft.Colors.WHITE, expand=True),
                            self.consent_switch,
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Text(t('consent_accept_sub', lang), size=12, color=ft.Colors.WHITE_70),
                ],
                spacing=6,
            ),
            gradient=card_gradient,
            padding=16,
        )

        self.required_hint = ft.Text(
            t('consent_required_hint', lang),
            size=12,
            color=ICON_COLOR,
            text_align=ft.TextAlign.CENTER,
        )

        self.continue_btn = ft.Button(
            content=ft.Text(t('consent_continue', lang), size=16, weight=ft.FontWeight.W_600, color=ft.Colors.WHITE),
            width=280,
            height=48,
            bgcolor=BUTTON_BG,
            disabled=True,
            style=ft.ButtonStyle(
                shape=ft.RoundedRectangleBorder(radius=15),
                side=ft.BorderSide(1, BORDER_COLOR),
            ),
            on_click=self._save_and_continue,
        )

        consent_badge = ft.Container(
            ft.Icon(ft.Icons.PRIVACY_TIP_OUTLINED, size=44, color=ACCENT),
            width=84,
            height=84,
            border_radius=42,
            bgcolor=SURFACE_COLOR,
            border=ft.Border.all(1.5, BORDER_COLOR),
            alignment=ft.Alignment.CENTER,
        )

        self.consent_page = ft.Container(
            content=ft.Column(
                [
                    consent_badge,
                    ft.Text(t('consent_title', lang), size=26, weight=ft.FontWeight.BOLD,
                            color=ft.Colors.WHITE, text_align=ft.TextAlign.CENTER),
                    ft.Text(t('consent_intro', lang), size=14, color=ft.Colors.WHITE_70,
                            text_align=ft.TextAlign.CENTER),
                    ft.Container(height=4),
                    benefits_card,
                    consent_card,
                    ft.Container(height=4),
                    self.required_hint,
                    self.continue_btn,
                ],
                spacing=12,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                scroll=ft.ScrollMode.AUTO,
            ),
            padding=ft.Padding(left=20, right=20, top=40, bottom=24),
            expand=True,
        )

    def _sync_button_state(self):
        accepted = bool(self.consent_switch.value)
        self.continue_btn.disabled = not accepted
        self.required_hint.visible = not accepted

    def _on_toggle(self, e):
        self._sync_button_state()
        self.app.page.update()

    def _save_and_continue(self, e):
        if not self.consent_switch.value:
            return
        for purpose in CONSENT_PURPOSES:
            Database.set_consent(purpose, True)
        self.on_complete()

    def show_screen(self):
        self.consent_switch.value = False
        self._sync_button_state()
        self.app.page.clean()
        if self.app.page.navigation_bar:
            self.app.page.navigation_bar.visible = False
        self.app.page.add(self.consent_page)
        self.app.page.update()


class LanguageScreen:
    """First-launch language selection screen using the same dropdown selector as Settings."""

    def __init__(self, app, on_complete, lang='ca'):
        self.app = app
        self.on_complete = on_complete
        self.selected_lang = lang if lang in LANGS else 'ca'

        self.title_text = ft.Text(
            t('lang_screen_title', self.selected_lang),
            size=26,
            weight=ft.FontWeight.BOLD,
            color=ft.Colors.WHITE,
            text_align=ft.TextAlign.CENTER,
        )
        self.intro_text = ft.Text(
            t('lang_screen_intro', self.selected_lang),
            size=14,
            color=ft.Colors.WHITE_70,
            text_align=ft.TextAlign.CENTER,
        )
        self.label_text = ft.Text(
            t('language', self.selected_lang),
            size=15,
            weight=ft.FontWeight.W_600,
            color=ft.Colors.WHITE,
        )
        self.dropdown = LanguageSelector(app).dropdown(
            width=260,
            value=self.selected_lang,
            on_select=self._on_lang_change,
        )

        lang_card = make_card(
            ft.Column(
                [self.label_text, self.dropdown],
                spacing=10,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            gradient=make_card_gradient(),
            padding=16,
        )

        self.continue_btn_text = ft.Text(
            t('lang_continue', self.selected_lang),
            size=16,
            weight=ft.FontWeight.W_600,
            color=ft.Colors.WHITE,
        )
        self.continue_btn = ft.Button(
            content=self.continue_btn_text,
            width=280,
            height=48,
            bgcolor=BUTTON_BG,
            style=ft.ButtonStyle(
                shape=ft.RoundedRectangleBorder(radius=15),
                side=ft.BorderSide(1, BORDER_COLOR),
            ),
            on_click=self._save_and_continue,
        )

        lang_badge = ft.Container(
            ft.Icon(ft.Icons.LANGUAGE, size=44, color=ACCENT),
            width=84,
            height=84,
            border_radius=42,
            bgcolor=SURFACE_COLOR,
            border=ft.Border.all(1.5, BORDER_COLOR),
            alignment=ft.Alignment.CENTER,
        )

        self.language_page = ft.Container(
            content=ft.Column(
                [
                    lang_badge,
                    self.title_text,
                    self.intro_text,
                    ft.Container(height=8),
                    lang_card,
                    ft.Container(height=8),
                    self.continue_btn,
                ],
                spacing=12,
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                scroll=ft.ScrollMode.AUTO,
            ),
            padding=ft.Padding(left=20, right=20, top=40, bottom=24),
            alignment=ft.Alignment.CENTER,
            expand=True,
        )

    def _on_lang_change(self, e):
        if e.control.value not in LANGS:
            return
        self.selected_lang = e.control.value
        self.title_text.value = t('lang_screen_title', self.selected_lang)
        self.intro_text.value = t('lang_screen_intro', self.selected_lang)
        self.label_text.value = t('language', self.selected_lang)
        self.continue_btn_text.value = t('lang_continue', self.selected_lang)
        self.app.page.update()

    def _save_and_continue(self, e):
        Database.set(lang=self.selected_lang, lang_selected=1)
        self.on_complete(self.selected_lang)

    def show_screen(self):
        self.app.page.clean()
        if self.app.page.navigation_bar:
            self.app.page.navigation_bar.visible = False
        self.app.page.add(self.language_page)
        self.app.page.update()
