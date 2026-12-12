# app/costs/page.py
"""
Costs & Aid Guidance UI Page (Flet 1.1.4).
Matches the calm blue-green visual style of UIBuilder / ui_theme.py with low-stress,
supportive phrasing and a collapsible bottom report for hidden-cost figures.
"""
from __future__ import annotations

import datetime
import flet as ft

from app.charts import ChartTheme, formatters as fmt, pie_chart
from app.config import (
    ACCENT,
    BORDER_COLOR,
    BUTTON_BG,
    DIVIDER_COLOR,
    ICON_COLOR,
    INPUT_FILL_COLOR,
    SUN_ICON_COLOR,
    SURFACE_COLOR,
    SWITCH_ACTIVE,
    SWITCH_INACTIVE,
    WIDGET_RADIUS,
)
from app.costs.aids import (
    CATALONIA_AVG_WAIT_DAYS,
    LEGAL_MAX_WAIT_DAYS,
    PLA_CURA_TARGET_DAYS,
)
from app.costs.calculator import EXPENSE_CATEGORIES, LEGAL_CARE_HOURLY_EUR
from app.costs.db_helper import (
    add_aid,
    add_expense,
    delete_aid,
    delete_expense,
    ensure_schema,
    get_costs_snapshot,
    get_expenses,
    save_eq5d,
    set_disease_type,
    set_privacy_consent,
    update_aid,
)
from app.costs.eq5d import DIMENSIONS
from app.costs.texts import ct, format_social_worker_report
from app.db_manager import Database
from app.ui.ui_theme import (
    make_card,
    make_card_border,
    make_card_shadow,
    make_input_border,
)

# Soft severity colors to avoid harsh alarmist reds
LEVEL_STYLE = {
    'info':   ('#2ED1BA', '#1A2ED1BA', ft.Icons.TIPS_AND_UPDATES_OUTLINED),
    'medium': ('#F4C56A', '#1FF4C56A', ft.Icons.SCHEDULE_ROUNDED),
    'high':   ('#F28B82', '#22F28B82', ft.Icons.PRIORITY_HIGH_ROUNDED),
}


class CostsPage:
    """Self-contained aid guidance and care planning screen mounted via `.control` in UIBuilder."""

    def __init__(self, app, lang: str | None = None):
        ensure_schema()
        self.app = app
        self.lang = lang or Database.get_lang()

        # Interactive UI expansion & draft states
        self._eq5d_active = False
        self._eq5d_step = 0
        self._eq5d_draft: dict[str, int] = {}

        self._show_aid_form = False
        self._selected_aid_type = 'dependency'
        self._aid_draft: dict[str, str] = {}

        self._show_exp_form = False
        self._selected_exp_cat = 'therapy'
        self._exp_draft: dict[str, str] = {'hours': '5', 'amount': '45', 'date': '', 'desc': ''}

        # Secondary full-history subview state (SQLite date range & category filter)
        self._show_exp_history = False
        self._hist_start: str = ''
        self._hist_end: str = ''
        self._hist_cat: str = 'all'

        self._plan_info_open = False
        self._report_expanded = False

        self._body = ft.Column(spacing=12, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        self.control = ft.Container(
            content=ft.Column(
                [self._body],
                expand=True,
                scroll=ft.ScrollMode.AUTO,
            ),
            padding=20,
            expand=True,
        )
        self.refresh(update_page=False)

    # ------------------------------------------------------------------ refresh controller

    def refresh(self, lang: str | None = None, update_page: bool = True) -> None:
        ensure_schema()
        self.lang = lang or self.lang or Database.get_lang()

        if self._show_exp_history:
            self._body.controls = [
                self._build_expense_history_view(),
                ft.Container(height=20),
            ]
        else:
            snap = get_costs_snapshot()
            self._body.controls = [
                self._build_header(snap),
                self._build_eq5d_section(snap),
                self._build_advisor_section(snap),
                self._build_benchmark_tiles(snap),
                self._build_aids_tracker_section(snap),
                self._build_expenses_section(snap),
                self._build_hidden_cost_report_section(snap),
                ft.Container(height=20),
            ]
        if update_page and getattr(self.app, 'page', None):
            self.app.page.update()

    # ------------------------------------------------------------------ shared UI helpers

    @staticmethod
    def _normalize_date(raw: str) -> str:
        """Normalize flexible date input (e.g. '2026-4-5' or '2026/04/05') to ISO 'YYYY-MM-DD'."""
        cleaned = raw.strip().replace('/', '-').replace('.', '-')
        parts = cleaned.split('-')
        if len(parts) == 3 and all(p.isdigit() for p in parts):
            return datetime.date(int(parts[0]), int(parts[1]), int(parts[2])).isoformat()
        return datetime.date.fromisoformat(cleaned).isoformat()

    def _pill_button(self, label: str, icon, on_click, primary: bool = True):
        return ft.Button(
            content=ft.Row(
                [
                    ft.Icon(icon, size=18, color=ft.Colors.WHITE),
                    ft.Text(label, size=13, weight=ft.FontWeight.W_600, color=ft.Colors.WHITE),
                ],
                spacing=6,
                tight=True,
                alignment=ft.MainAxisAlignment.CENTER,
            ),
            bgcolor=BUTTON_BG if primary else '#1FFFFFFF',
            color=ft.Colors.WHITE,
            style=ft.ButtonStyle(
                padding=ft.Padding.symmetric(horizontal=14, vertical=8),
                shape=ft.RoundedRectangleBorder(radius=12),
                side=ft.BorderSide(1, BORDER_COLOR),
            ),
            on_click=on_click,
        )

    def _chip_selector(self, options: list[tuple[str, str]], selected_key: str, on_pick):
        chips = []
        for key, text in options:
            active = key == selected_key
            chips.append(
                ft.Container(
                    content=ft.Text(
                        text,
                        size=12,
                        weight=ft.FontWeight.W_600 if active else ft.FontWeight.W_400,
                        color=SURFACE_COLOR if active else ft.Colors.WHITE,
                    ),
                    padding=ft.Padding.symmetric(horizontal=12, vertical=7),
                    border_radius=16,
                    bgcolor=ACCENT if active else '#1FFFFFFF',
                    border=ft.Border.all(1, ACCENT if active else BORDER_COLOR),
                    on_click=lambda e, k=key: on_pick(k),
                )
            )
        return ft.Row(chips, wrap=True, spacing=8, run_spacing=8)

    def _text_field(self, label: str, value: str = '', hint: str = '', width: int | None = None, on_submit=None):
        return ft.TextField(
            label=label,
            value=value,
            hint_text=hint,
            width=width,
            text_size=13,
            color=ft.Colors.WHITE,
            cursor_color=ACCENT,
            border=make_input_border(12),
            filled=True,
            fill_color=INPUT_FILL_COLOR,
            label_style=ft.TextStyle(color=ft.Colors.WHITE_70, size=12),
            hint_style=ft.TextStyle(color=ft.Colors.WHITE_54, size=12),
            content_padding=ft.Padding.symmetric(horizontal=12, vertical=10),
            on_submit=on_submit,
        )

    def _toast(self, message: str):
        page = getattr(self.app, 'page', None)
        if not page:
            return
        snack = ft.SnackBar(
            ft.Text(message, color=ft.Colors.WHITE),
            bgcolor=SURFACE_COLOR,
        )
        if hasattr(page, 'show_dialog'):
            page.show_dialog(snack)
        else:
            page.overlay.append(snack)
            snack.open = True
            page.update()

    # ------------------------------------------------------------------ 1. Header & condition selector

    def _build_header(self, snap: dict) -> ft.Control:
        lang = self.lang
        disease = snap['disease_type']

        def _switch_disease(new_type: str):
            set_disease_type(new_type)
            self.refresh()

        return ft.Container(
            padding=ft.Padding(left=4, right=4, top=24, bottom=6),
            content=ft.Column(
                [
                    ft.Text(
                        ct('page_title', lang),
                        size=24,
                        weight=ft.FontWeight.BOLD,
                        color=ft.Colors.WHITE,
                    ),
                    ft.Text(ct('page_subtitle', lang), size=13, color=ft.Colors.WHITE_70),
                    ft.Container(height=4),
                    ft.Row(
                        [
                            ft.Text(ct('disease_label', lang) + ':', size=12, color=ft.Colors.WHITE_70),
                            self._chip_selector(
                                [
                                    ('em', ct('disease_em', lang)),
                                    ('ela', ct('disease_ela', lang)),
                                ],
                                selected_key=disease,
                                on_pick=_switch_disease,
                            ),
                        ],
                        wrap=True,
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                ],
                spacing=4,
            ),
        )

    # ------------------------------------------------------------------ 2. EQ-5D-5L 15-second quick check-in

    def _build_eq5d_section(self, snap: dict) -> ft.Control:
        lang = self.lang
        eq = snap['eq5d']
        latest_row = snap['latest_eq5d_row']
        reassess = snap['reassess']

        if self._eq5d_active:
            return self._build_eq5d_wizard()

        def _start_wizard(_e):
            self._eq5d_active = True
            self._eq5d_step = 0
            # Pre-populate with previous scores for quick adjustment
            self._eq5d_draft = dict(eq['scores']) if eq else {d: 1 for d in DIMENSIONS}
            self.refresh()

        items: list[ft.Control] = [
            ft.Row(
                [
                    ft.Icon(ft.Icons.FAVORITE_BORDER_ROUNDED, color=ACCENT, size=22),
                    ft.Text(
                        ct('eq5d_card_title', lang),
                        size=16,
                        weight=ft.FontWeight.W_600,
                        color=ft.Colors.WHITE,
                        expand=True,
                    ),
                ],
                spacing=8,
            ),
            ft.Text(ct('eq5d_card_subtitle', lang), size=12, color=ft.Colors.WHITE_70),
        ]

        if eq and latest_row:
            sev_label = ct(f"severity_{eq['severity']}", lang)
            badge_text = ct('eq5d_saved_badge', lang, profile=eq['profile'], utility=f"{eq['utility']:.2f}")
            items.append(
                ft.Row(
                    [
                        ft.Container(
                            ft.Text(sev_label, size=12, weight=ft.FontWeight.W_600, color=SURFACE_COLOR),
                            bgcolor=ACCENT,
                            padding=ft.Padding.symmetric(horizontal=10, vertical=4),
                            border_radius=10,
                        ),
                        ft.Text(badge_text, size=12, color=ft.Colors.WHITE_70),
                    ],
                    wrap=True,
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                )
            )
            items.append(
                ft.Text(
                    ct('eq5d_last_date', lang, date=latest_row['date']),
                    size=11,
                    color=ft.Colors.WHITE_54,
                )
            )

        # Show gentle reassessment reasons when triggered (e.g. recent high fatigue or first check-in)
        if reassess['recommend']:
            reason_lines = [ct(f'reassess_{r}', lang) for r in reassess['because']]
            items.append(
                ft.Container(
                    padding=10,
                    border_radius=12,
                    bgcolor='#1A2ED1BA',
                    border=ft.Border.all(1, '#442ED1BA'),
                    content=ft.Column(
                        [
                            ft.Text(
                                ct('reassess_banner_title', lang),
                                size=12,
                                weight=ft.FontWeight.W_600,
                                color=ACCENT,
                            ),
                            *[ft.Text(f'• {line}', size=12, color=ft.Colors.WHITE_70) for line in reason_lines],
                        ],
                        spacing=2,
                    ),
                )
            )

        btn_label = ct('eq5d_btn_start', lang) if eq else ct('eq5d_btn_first', lang)
        items.append(
            ft.Row(
                [self._pill_button(btn_label, ft.Icons.PLAY_ARROW_ROUNDED, _start_wizard)],
                alignment=ft.MainAxisAlignment.END,
            )
        )

        return make_card(
            ft.Column(items, spacing=10, horizontal_alignment=ft.CrossAxisAlignment.START),
            padding=16,
            alignment=ft.Alignment.TOP_LEFT,
        )

    def _build_eq5d_wizard(self) -> ft.Control:
        """One-question-per-step card flow: tapping an option advances automatically and saves on step 5."""
        lang = self.lang
        dim = DIMENSIONS[self._eq5d_step]
        current_val = self._eq5d_draft.get(dim, 1)

        def _pick_level(lvl: int):
            self._eq5d_draft[dim] = lvl
            if self._eq5d_step < len(DIMENSIONS) - 1:
                self._eq5d_step += 1
                self.refresh()
            else:
                save_eq5d(self._eq5d_draft)
                self._eq5d_active = False
                self.refresh()

        def _prev(_e):
            if self._eq5d_step > 0:
                self._eq5d_step -= 1
                self.refresh()

        def _cancel(_e):
            self._eq5d_active = False
            self.refresh()

        option_tiles = []
        for lvl in range(1, 6):
            selected = lvl == current_val
            option_tiles.append(
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=14, vertical=10),
                    border_radius=12,
                    bgcolor='#332ED1BA' if selected else '#1AFFFFFF',
                    border=ft.Border.all(1.5 if selected else 1, ACCENT if selected else BORDER_COLOR),
                    on_click=lambda e, v=lvl: _pick_level(v),
                    content=ft.Row(
                        [
                            ft.Text(
                                ct(f'lvl_{lvl}', lang),
                                size=13,
                                weight=ft.FontWeight.W_600 if selected else ft.FontWeight.W_400,
                                color=ft.Colors.WHITE,
                                expand=True,
                            ),
                            ft.Icon(
                                ft.Icons.CHECK_CIRCLE_ROUNDED if selected else ft.Icons.CIRCLE_OUTLINED,
                                size=18,
                                color=ACCENT if selected else ft.Colors.WHITE_38,
                            ),
                        ]
                    ),
                )
            )

        progress = (self._eq5d_step + 1) / len(DIMENSIONS)
        return make_card(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(
                                f"{self._eq5d_step + 1} / {len(DIMENSIONS)} · {ct(f'dim_{dim}', lang)}",
                                size=15,
                                weight=ft.FontWeight.W_600,
                                color=ft.Colors.WHITE,
                                expand=True,
                            ),
                            ft.IconButton(
                                icon=ft.Icons.CLOSE_ROUNDED,
                                icon_color=ft.Colors.WHITE_70,
                                icon_size=18,
                                on_click=_cancel,
                            ),
                        ]
                    ),
                    ft.ProgressBar(value=progress, color=ACCENT, bgcolor='#22FFFFFF', bar_height=6, border_radius=3),
                    ft.Column(option_tiles, spacing=8),
                    ft.Row(
                        [
                            ft.TextButton(
                                '←',
                                visible=self._eq5d_step > 0,
                                style=ft.ButtonStyle(color=ft.Colors.WHITE_70),
                                on_click=_prev,
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.START,
                    ),
                ],
                spacing=10,
            ),
            padding=16,
            alignment=ft.Alignment.TOP_LEFT,
        )

    # ------------------------------------------------------------------ 3. Personalized aid advisor (interpretable reasons)

    def _build_advisor_section(self, snap: dict) -> ft.Control:
        lang = self.lang
        recs = snap['recommendations']

        cards: list[ft.Control] = []
        if not recs:
            cards.append(
                ft.Row(
                    [
                        ft.Icon(ft.Icons.VERIFIED_ROUNDED, color=ACCENT, size=20),
                        ft.Text(ct('advisor_all_good', lang), size=13, color=ft.Colors.WHITE_70, expand=True),
                    ],
                    spacing=8,
                )
            )
        else:
            for rec in recs:
                code = rec['code']
                accent_col, bg_col, icon_data = LEVEL_STYLE.get(rec['level'], LEVEL_STYLE['info'])
                reasons = [ct(f'reason_{r}', lang) for r in rec.get('because', [])]

                cards.append(
                    ft.Container(
                        padding=12,
                        border_radius=14,
                        bgcolor=bg_col,
                        border=ft.Border.all(1, accent_col),
                        content=ft.Column(
                            [
                                ft.Row(
                                    [
                                        ft.Icon(icon_data, color=accent_col, size=20),
                                        ft.Text(
                                            ct(f'rec_title_{code}', lang),
                                            size=14,
                                            weight=ft.FontWeight.W_600,
                                            color=ft.Colors.WHITE,
                                            expand=True,
                                        ),
                                    ],
                                    spacing=8,
                                ),
                                ft.Text(ct(f'rec_body_{code}', lang), size=12, color=ft.Colors.WHITE_70),
                                ft.Container(
                                    padding=ft.Padding(top=4),
                                    content=ft.Column(
                                        [
                                            ft.Text(
                                                ct('because_prefix', lang),
                                                size=11,
                                                weight=ft.FontWeight.W_600,
                                                color=accent_col,
                                            ),
                                            *[
                                                ft.Text(f'• {r_txt}', size=11, color=ft.Colors.WHITE_70)
                                                for r_txt in reasons
                                            ],
                                        ],
                                        spacing=2,
                                    ),
                                ),
                            ],
                            spacing=5,
                        ),
                    )
                )

        return make_card(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Icon(ft.Icons.COMPASS_CALIBRATION_ROUNDED, color=ICON_COLOR, size=20),
                            ft.Text(
                                ct('advisor_section_title', lang),
                                size=16,
                                weight=ft.FontWeight.W_600,
                                color=ft.Colors.WHITE,
                            ),
                        ],
                        spacing=8,
                    ),
                    *cards,
                ],
                spacing=10,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            padding=16,
            alignment=ft.Alignment.TOP_LEFT,
        )

    # ------------------------------------------------------------------ 4. Reference planning tiles (public aid highlighted first)

    def _build_benchmark_tiles(self, snap: dict) -> ft.Control:
        lang = self.lang
        bm = snap['benchmark']
        eq = snap.get('eq5d')
        tier_key = bm['suggested_aid_tier']
        tier_label = ct(f'tier_{tier_key}', lang)
        source_label = ct(f"source_{bm['source_code']}", lang)

        aid_min = int(bm['public_aid_min_monthly_eur'])
        aid_max = int(bm['public_aid_max_monthly_eur'])
        aid_range_str = f'{aid_min} – {aid_max} €/m' if aid_min > 0 else f'≤ {aid_max} €/m'
        bench_str = f"~ {int(bm['benchmark_monthly_eur'])} €/m"

        def _toggle_plan_info(_e):
            self._plan_info_open = not self._plan_info_open
            self.refresh()

        def _tile(icon, icon_col, title_txt, val_txt):
            return make_card(
                ft.Column(
                    [
                        ft.Icon(icon, color=icon_col, size=24),
                        ft.Text(
                            title_txt,
                            size=11,
                            color=ft.Colors.WHITE_70,
                            text_align=ft.TextAlign.CENTER,
                            max_lines=2,
                        ),
                        ft.Text(
                            val_txt,
                            size=16,
                            weight=ft.FontWeight.BOLD,
                            color=ft.Colors.WHITE,
                            text_align=ft.TextAlign.CENTER,
                        ),
                    ],
                    spacing=4,
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                expand=True,
                height=122,
                padding=10,
            )

        children: list[ft.Control] = [
            ft.Row(
                [
                    _tile(
                        ft.Icons.SHIELD_OUTLINED,
                        ACCENT,
                        ct('plan_public_aid_label', lang, tier=tier_label),
                        aid_range_str,
                    ),
                    _tile(
                        ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED,
                        SUN_ICON_COLOR,
                        ct('plan_benchmark_label', lang),
                        bench_str,
                    ),
                ],
                spacing=10,
            ),
            ft.Text(
                ct('plan_source_note', lang, source=source_label),
                size=11,
                color=ft.Colors.WHITE_54,
                text_align=ft.TextAlign.CENTER,
            ),
            ft.Container(
                on_click=_toggle_plan_info,
                padding=ft.Padding.symmetric(vertical=2),
                content=ft.Row(
                    [
                        ft.Icon(ft.Icons.INFO_OUTLINE_ROUNDED, size=14, color=ICON_COLOR),
                        ft.Text(
                            ct('plan_explain_toggle', lang),
                            size=11,
                            weight=ft.FontWeight.W_500,
                            color=ICON_COLOR,
                        ),
                        ft.Icon(
                            ft.Icons.EXPAND_LESS_ROUNDED if self._plan_info_open else ft.Icons.EXPAND_MORE_ROUNDED,
                            size=16,
                            color=ICON_COLOR,
                        ),
                    ],
                    spacing=4,
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
            ),
        ]

        if self._plan_info_open:
            if eq:
                tier_explain = ct(
                    'plan_explain_tier_eq5d',
                    lang,
                    severity=ct(f"severity_{eq['severity']}", lang),
                    utility=f"{eq['utility']:.2f}",
                    tier=tier_label,
                )
            else:
                tier_explain = ct('plan_explain_tier_default', lang, tier=tier_label)

            if tier_key == 'disability_33':
                aid_explain = ct('plan_explain_aid_33', lang)
            elif tier_key == 'grado_iii_plus':
                aid_explain = ct('plan_explain_aid_ela3', lang)
            else:
                aid_explain = ct('plan_explain_aid_saad', lang)

            bench_explain = ct(
                'plan_explain_bench',
                lang,
                monthly=int(bm['benchmark_monthly_eur']),
                annual=int(bm['benchmark_annual_eur']),
                source=source_label,
            )

            children.append(
                ft.Container(
                    padding=12,
                    border_radius=12,
                    bgcolor='#1A2ED1BA',
                    border=ft.Border.all(1, BORDER_COLOR),
                    content=ft.Column(
                        [
                            ft.Text(f'• {tier_explain}', size=11, color=ft.Colors.WHITE_70),
                            ft.Text(f'• {aid_explain}', size=11, color=ft.Colors.WHITE_70),
                            ft.Text(f'• {bench_explain}', size=11, color=ft.Colors.WHITE_70),
                        ],
                        spacing=4,
                    ),
                )
            )

        return ft.Column(
            children,
            spacing=4,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

    # ------------------------------------------------------------------ 5. Aid application waiting-time tracker

    def _build_aids_tracker_section(self, snap: dict) -> ft.Control:
        lang = self.lang
        aids_items = snap['aids']['items']

        def _toggle_form(_e):
            self._show_aid_form = not self._show_aid_form
            self.refresh()

        rows: list[ft.Control] = []
        if not aids_items:
            rows.append(ft.Text(ct('aids_empty', lang), size=12, color=ft.Colors.WHITE_60))
        else:
            for item in aids_items:
                aid_id = item['id']
                days = item['days_waited']
                status = item.get('status') or 'pending'
                milestone_txt = ct(f"milestone_{item['milestone']}", lang)
                type_txt = ct(f"aid_type_{item.get('type') or 'other'}", lang)
                if item.get('name'):
                    type_txt = f"{type_txt} · {item['name']}"

                # Progress bar scaled against Catalonia's 261-day average wait benchmark
                ratio = min(1.0, days / float(CATALONIA_AVG_WAIT_DAYS))
                bar_col = (
                    '#F28B82' if days > LEGAL_MAX_WAIT_DAYS and status == 'pending'
                    else ('#F4C56A' if days > PLA_CURA_TARGET_DAYS and status == 'pending' else ACCENT)
                )

                action_row = []
                if status == 'pending':
                    action_row.append(
                        ft.TextButton(
                            ct('aid_btn_mark_granted', lang),
                            style=ft.ButtonStyle(color=ACCENT),
                            on_click=lambda e, i=aid_id: (
                                update_aid(i, status='granted', resolved_on=datetime.date.today().isoformat()),
                                self.refresh(),
                            ),
                        )
                    )
                action_row.append(
                    ft.IconButton(
                        icon=ft.Icons.DELETE_OUTLINE,
                        icon_size=17,
                        icon_color=ft.Colors.WHITE_54,
                        on_click=lambda e, i=aid_id: (delete_aid(i), self.refresh()),
                    )
                )

                rows.append(
                    ft.Container(
                        padding=10,
                        border_radius=12,
                        bgcolor='#16FFFFFF',
                        border=ft.Border.all(1, BORDER_COLOR),
                        content=ft.Column(
                            [
                                ft.Row(
                                    [
                                        ft.Text(
                                            type_txt,
                                            size=13,
                                            weight=ft.FontWeight.W_600,
                                            color=ft.Colors.WHITE,
                                            expand=True,
                                        ),
                                        ft.Text(
                                            ct(f'status_{status}', lang),
                                            size=11,
                                            color=bar_col,
                                            weight=ft.FontWeight.W_600,
                                        ),
                                    ]
                                ),
                                ft.ProgressBar(value=ratio, color=bar_col, bgcolor='#22FFFFFF', bar_height=6, border_radius=3),
                                ft.Row(
                                    [
                                        ft.Text(
                                            f"{ct('days_waited_badge', lang, days=days)} · {milestone_txt}",
                                            size=11,
                                            color=ft.Colors.WHITE_70,
                                            expand=True,
                                        ),
                                        *action_row,
                                    ],
                                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                ),
                            ],
                            spacing=4,
                        ),
                    )
                )

        content_list: list[ft.Control] = [
            ft.Row(
                [
                    ft.Icon(ft.Icons.TIMELINE_ROUNDED, color=ICON_COLOR, size=20),
                    ft.Text(
                        ct('aids_section_title', lang),
                        size=16,
                        weight=ft.FontWeight.W_600,
                        color=ft.Colors.WHITE,
                        expand=True,
                    ),
                    self._pill_button(ct('aids_btn_add', lang), ft.Icons.ADD_ROUNDED, _toggle_form, primary=False),
                ]
            ),
        ]

        if self._show_aid_form:
            content_list.append(self._build_inline_aid_form())

        content_list.extend(rows)

        return make_card(
            ft.Column(content_list, spacing=10, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
            padding=16,
            alignment=ft.Alignment.TOP_LEFT,
        )

    def _build_inline_aid_form(self) -> ft.Control:
        lang = self.lang
        today_str = datetime.date.today().isoformat()
        name_tf = self._text_field(ct('aid_field_name', lang), value=self._aid_draft.get('name', ''))
        applied_tf = self._text_field(
            ct('aid_field_applied', lang),
            value=self._aid_draft.get('applied') or today_str,
        )
        resolved_tf = self._text_field(ct('aid_field_resolved', lang), value=self._aid_draft.get('resolved', ''))
        amount_tf = self._text_field(ct('aid_field_amount', lang), value=self._aid_draft.get('amount', ''))

        def _pick_type(k: str):
            self._aid_draft = {
                'name': name_tf.value or '',
                'applied': applied_tf.value or '',
                'resolved': resolved_tf.value or '',
                'amount': amount_tf.value or '',
            }
            self._selected_aid_type = k
            self.refresh()

        def _cancel(_e):
            self._aid_draft = {}
            self._show_aid_form = False
            self.refresh()

        def _save(_e):
            raw_applied = (applied_tf.value or '').strip() or today_str
            raw_resolved = (resolved_tf.value or '').strip()
            try:
                applied_val = self._normalize_date(raw_applied)
            except ValueError:
                applied_tf.border_color = '#F28B82'
                if getattr(self.app, 'page', None):
                    self.app.page.update()
                return
            resolved_val = None
            if raw_resolved:
                try:
                    resolved_val = self._normalize_date(raw_resolved)
                except ValueError:
                    resolved_tf.border_color = '#F28B82'
                    if getattr(self.app, 'page', None):
                        self.app.page.update()
                    return
            raw_amt = (amount_tf.value or '').strip().replace(',', '.')
            try:
                amt = float(raw_amt) if raw_amt else None
            except ValueError:
                return
            status = 'granted' if resolved_val else 'pending'
            add_aid(
                aid_type=self._selected_aid_type,
                applied_on=applied_val,
                name=(name_tf.value or '').strip(),
                status=status,
                resolved_on=resolved_val,
                amount=amt,
            )
            self._aid_draft = {}
            self._show_aid_form = False
            self.refresh()

        return ft.Container(
            padding=12,
            border_radius=12,
            bgcolor='#1F000000',
            border=ft.Border.all(1, ACCENT),
            content=ft.Column(
                [
                    self._chip_selector(
                        [
                            ('dependency', ct('aid_type_dependency', lang)),
                            ('disability', ct('aid_type_disability', lang)),
                            ('other', ct('aid_type_other', lang)),
                        ],
                        selected_key=self._selected_aid_type,
                        on_pick=_pick_type,
                    ),
                    name_tf,
                    applied_tf,
                    resolved_tf,
                    amount_tf,
                    ft.Row(
                        [
                            ft.TextButton(
                                ct('btn_cancel', lang),
                                style=ft.ButtonStyle(color=ft.Colors.WHITE_70),
                                on_click=_cancel,
                            ),
                            self._pill_button(ct('btn_save', lang), ft.Icons.CHECK_ROUNDED, _save),
                        ],
                        alignment=ft.MainAxisAlignment.END,
                    ),
                ],
                spacing=8,
            ),
        )

    # ------------------------------------------------------------------ 6. Care & health expense log (donut chart + top 3 + secondary history view)

    def _build_expense_row(self, r: dict) -> ft.Control:
        lang = self.lang
        rid = r['id']
        cat = r.get('category') or 'other'
        is_care = cat == 'care' and (r.get('hours') or 0) > 0 and not (r.get('amount') or 0)
        val_str = f"{r['hours']:.1f} h" if is_care else f"{float(r.get('amount') or 0):.2f} €"
        desc = f" · {r['description']}" if r.get('description') else ''

        return ft.Container(
            padding=ft.Padding.symmetric(horizontal=10, vertical=6),
            border_radius=10,
            bgcolor='#14FFFFFF',
            content=ft.Row(
                [
                    ft.Column(
                        [
                            ft.Text(
                                f"{ct(f'cat_{cat}', lang)}{desc}",
                                size=12,
                                weight=ft.FontWeight.W_500,
                                color=ft.Colors.WHITE,
                            ),
                            ft.Text(r['date'], size=11, color=ft.Colors.WHITE_54),
                        ],
                        spacing=1,
                        expand=True,
                    ),
                    ft.Text(val_str, size=13, weight=ft.FontWeight.W_600, color=ACCENT),
                    ft.IconButton(
                        icon=ft.Icons.DELETE_OUTLINE,
                        icon_size=16,
                        icon_color=ft.Colors.WHITE_54,
                        on_click=lambda e, i=rid: (delete_expense(i), self.refresh()),
                    ),
                ]
            ),
        )

    def _build_expenses_section(self, snap: dict) -> ft.Control:
        lang = self.lang
        exp_sum = snap['expenses_summary']
        all_rows = snap['expenses_rows']
        recent_rows = all_rows[:3]  # Keep main card compact by showing only the 3 most recent entries

        def _toggle_exp(_e):
            self._show_exp_form = not self._show_exp_form
            self.refresh()

        def _open_history(_e):
            self._show_exp_history = True
            self.refresh()

        blocks: list[ft.Control] = [
            ft.Row(
                [
                    ft.Icon(ft.Icons.RECEIPT_LONG_OUTLINED, color=ICON_COLOR, size=20),
                    ft.Text(
                        ct('exp_section_title', lang),
                        size=16,
                        weight=ft.FontWeight.W_600,
                        color=ft.Colors.WHITE,
                        expand=True,
                    ),
                    self._pill_button(ct('exp_btn_add', lang), ft.Icons.ADD_ROUNDED, _toggle_exp, primary=False),
                ]
            ),
            ft.Text(ct('exp_section_subtitle', lang), size=12, color=ft.Colors.WHITE_70),
        ]

        if self._show_exp_form:
            blocks.append(self._build_inline_expense_form())

        if not exp_sum['has_records']:
            blocks.append(ft.Text(ct('exp_empty', lang), size=12, color=ft.Colors.WHITE_60))
        else:
            # Donut chart showing category proportions only (euro totals stay in the bottom report)
            localized_cats = {
                ct(f'cat_{k}', lang): v for k, v in exp_sum['by_category'].items()
            }
            try:
                chart_ctrl = pie_chart(
                    localized_cats,
                    donut=True,
                    value_format=lambda _: '',
                    theme=ChartTheme.on_dark(),
                    card=False,
                )
                self._strip_pie_legend_amounts(chart_ctrl)
                blocks.append(ft.Container(chart_ctrl, padding=ft.Padding.symmetric(vertical=4)))
                blocks.append(
                    ft.Text(
                        ct('exp_chart_weight_note', lang, rate=f"{exp_sum['care_hourly_rate']:.2f}"),
                        size=11,
                        color=ft.Colors.WHITE_54,
                        text_align=ft.TextAlign.CENTER,
                    )
                )
            except Exception:
                pass

            for r in recent_rows:
                blocks.append(self._build_expense_row(r))

            blocks.append(
                ft.Row(
                    [
                        self._pill_button(
                            ct('exp_btn_view_all', lang, count=len(all_rows)),
                            ft.Icons.HISTORY_ROUNDED,
                            _open_history,
                            primary=False,
                        )
                    ],
                    alignment=ft.MainAxisAlignment.END,
                )
            )

        return make_card(
            ft.Column(blocks, spacing=10, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
            padding=16,
            alignment=ft.Alignment.TOP_LEFT,
        )

    def _build_expense_history_view(self) -> ft.Control:
        """Secondary subview querying SQLite expenses by date range and category."""
        lang = self.lang
        from_tf = self._text_field(
            ct('hist_from', lang),
            value=self._hist_start,
            width=210,
            on_submit=lambda e: _apply_filter(e),
        )
        to_tf = self._text_field(
            ct('hist_to', lang),
            value=self._hist_end,
            width=210,
            on_submit=lambda e: _apply_filter(e),
        )

        def _back(_e):
            self._show_exp_history = False
            self.refresh()

        def _apply_filter(_e=None):
            raw_from = (from_tf.value or '').strip()
            raw_to = (to_tf.value or '').strip()
            norm_from = ''
            norm_to = ''
            if raw_from:
                try:
                    norm_from = self._normalize_date(raw_from)
                except ValueError:
                    from_tf.border_color = '#F28B82'
                    if getattr(self.app, 'page', None):
                        self.app.page.update()
                    return
            if raw_to:
                try:
                    norm_to = self._normalize_date(raw_to)
                except ValueError:
                    to_tf.border_color = '#F28B82'
                    if getattr(self.app, 'page', None):
                        self.app.page.update()
                    return
            self._hist_start = norm_from
            self._hist_end = norm_to
            self.refresh()

        def _clear_filter(_e):
            self._hist_start = ''
            self._hist_end = ''
            self._hist_cat = 'all'
            self.refresh()

        def _pick_hist_cat(cat_key: str):
            self._hist_cat = cat_key
            _apply_filter()

        rows = get_expenses(
            start=self._hist_start or None,
            end=self._hist_end or None,
        )
        if self._hist_cat != 'all':
            rows = [r for r in rows if (r.get('category') or 'other') == self._hist_cat]

        cat_options = [
            ('all', ct('hist_cat_all', lang)),
            *[(c, ct(f'cat_{c}', lang)) for c in EXPENSE_CATEGORIES],
        ]

        header_bar = ft.Container(
            padding=ft.Padding(left=4, right=4, top=20, bottom=4),
            content=ft.Row(
                [
                    self._pill_button(ct('hist_back', lang), ft.Icons.ARROW_BACK_ROUNDED, _back, primary=False),
                    ft.Text(
                        ct('hist_title', lang),
                        size=20,
                        weight=ft.FontWeight.BOLD,
                        color=ft.Colors.WHITE,
                        expand=True,
                    ),
                ],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
        )

        filter_card = make_card(
            ft.Column(
                [
                    ft.Row([from_tf, to_tf], wrap=True, spacing=10, run_spacing=8),
                    self._chip_selector(cat_options, selected_key=self._hist_cat, on_pick=_pick_hist_cat),
                    ft.Row(
                        [
                            ft.Text(
                                ct('hist_count', lang, count=len(rows)),
                                size=12,
                                color=ft.Colors.WHITE_70,
                                expand=True,
                            ),
                            ft.TextButton(
                                ct('hist_btn_clear', lang),
                                style=ft.ButtonStyle(color=ft.Colors.WHITE_70),
                                on_click=_clear_filter,
                            ),
                            self._pill_button(ct('hist_btn_search', lang), ft.Icons.SEARCH_ROUNDED, _apply_filter),
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                ],
                spacing=10,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            padding=16,
            alignment=ft.Alignment.TOP_LEFT,
        )

        list_items: list[ft.Control] = (
            [self._build_expense_row(r) for r in rows]
            if rows
            else [ft.Text(ct('hist_no_match', lang), size=12, color=ft.Colors.WHITE_60)]
        )
        list_card = make_card(
            ft.Column(list_items, spacing=8, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
            padding=16,
            alignment=ft.Alignment.TOP_LEFT,
        )

        return ft.Column(
            [header_bar, filter_card, list_card],
            spacing=12,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

    @staticmethod
    def _strip_pie_legend_amounts(ctrl) -> None:
        """Strip euro amounts from the main-page pie chart legend, keeping only percentages (e.g. 'Cures informals · 51%')."""
        val = getattr(ctrl, 'value', None)
        if isinstance(val, str) and ' ·  (' in val and val.endswith(')'):
            ctrl.value = val.replace(' ·  (', ' · ')[:-1]
        for child in (getattr(ctrl, 'controls', None) or []):
            CostsPage._strip_pie_legend_amounts(child)
        inner = getattr(ctrl, 'content', None)
        if inner is not None:
            CostsPage._strip_pie_legend_amounts(inner)

    def _build_inline_expense_form(self) -> ft.Control:
        lang = self.lang
        today_str = datetime.date.today().isoformat()
        is_care = self._selected_exp_cat == 'care'
        val_tf = self._text_field(
            ct('exp_field_hours', lang) if is_care else ct('exp_field_amount', lang),
            value=self._exp_draft.get('hours', '5') if is_care else self._exp_draft.get('amount', '45'),
        )
        date_tf = self._text_field(
            ct('exp_field_date', lang),
            value=self._exp_draft.get('date') or today_str,
        )
        desc_tf = self._text_field(ct('exp_field_desc', lang), value=self._exp_draft.get('desc', ''))

        def _pick_cat(c: str):
            self._exp_draft['hours' if is_care else 'amount'] = val_tf.value or ''
            self._exp_draft['date'] = date_tf.value or ''
            self._exp_draft['desc'] = desc_tf.value or ''
            self._selected_exp_cat = c
            self.refresh()

        def _cancel_exp(_e):
            self._exp_draft = {'hours': '5', 'amount': '45', 'date': '', 'desc': ''}
            self._show_exp_form = False
            self.refresh()

        def _save(_e):
            try:
                num = max(0.0, float((val_tf.value or '0').replace(',', '.')))
            except ValueError:
                return
            if num <= 0:
                return
            raw_date = (date_tf.value or '').strip() or today_str
            try:
                date_val = self._normalize_date(raw_date)
            except ValueError:
                date_tf.border_color = '#F28B82'
                if getattr(self.app, 'page', None):
                    self.app.page.update()
                return
            if is_care:
                add_expense('care', amount=0.0, hours=num, date=date_val, description=(desc_tf.value or '').strip())
            else:
                add_expense(
                    self._selected_exp_cat,
                    amount=num,
                    date=date_val,
                    description=(desc_tf.value or '').strip(),
                )
            self._exp_draft = {'hours': '5', 'amount': '45', 'date': '', 'desc': ''}
            self._show_exp_form = False
            self.refresh()

        cat_options = [(c, ct(f'cat_{c}', lang)) for c in EXPENSE_CATEGORIES]
        items: list[ft.Control] = [
            self._chip_selector(cat_options, selected_key=self._selected_exp_cat, on_pick=_pick_cat),
            val_tf,
        ]
        if is_care:
            items.append(
                ft.Text(
                    ct('exp_care_rate_hint', lang, rate=f'{LEGAL_CARE_HOURLY_EUR:.2f}'),
                    size=11,
                    color=ACCENT,
                )
            )
        items.extend(
            [
                date_tf,
                desc_tf,
                ft.Row(
                    [
                        ft.TextButton(
                            ct('btn_cancel', lang),
                            style=ft.ButtonStyle(color=ft.Colors.WHITE_70),
                            on_click=_cancel_exp,
                        ),
                        self._pill_button(ct('btn_save', lang), ft.Icons.CHECK_ROUNDED, _save),
                    ],
                    alignment=ft.MainAxisAlignment.END,
                ),
            ]
        )

        return ft.Container(
            padding=12,
            border_radius=12,
            bgcolor='#1F000000',
            border=ft.Border.all(1, ACCENT),
            content=ft.Column(items, spacing=8),
        )

    # ------------------------------------------------------------------ 7. Collapsible bottom section: social work & policy report (GDPR)

    def _build_hidden_cost_report_section(self, snap: dict) -> ft.Control:
        lang = self.lang
        consents = snap['consents']
        wait = snap['waiting_impact']

        def _toggle_panel(_e):
            self._report_expanded = not self._report_expanded
            self.refresh()

        def _on_consent_toggle(purpose: str, val: bool):
            if hasattr(self.app, 'change_consent'):
                self.app.change_consent(purpose, val)
            else:
                set_privacy_consent(purpose, val)
            self.refresh()

        def _copy_report(_e):
            txt = format_social_worker_report(snap, lang=lang)
            page = getattr(self.app, 'page', None)
            if page:
                if hasattr(ft, 'Clipboard') and hasattr(page, 'run_task'):
                    async def _do_copy():
                        try:
                            await ft.Clipboard().set(txt)
                        except Exception:
                            pass
                    page.run_task(_do_copy)
                elif hasattr(page, 'set_clipboard'):
                    try:
                        page.set_clipboard(txt)
                    except Exception:
                        pass
            self._toast(ct('report_copied_toast', lang))

        header = ft.Container(
            on_click=_toggle_panel,
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.DESCRIPTION_OUTLINED, color=ACCENT, size=20),
                    ft.Column(
                        [
                            ft.Text(
                                ct('report_toggle_title', lang),
                                size=14,
                                weight=ft.FontWeight.W_600,
                                color=ft.Colors.WHITE,
                            ),
                            ft.Text(ct('report_toggle_subtitle', lang), size=11, color=ft.Colors.WHITE_60),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                    ft.Icon(
                        ft.Icons.EXPAND_LESS_ROUNDED if self._report_expanded else ft.Icons.EXPAND_MORE_ROUNDED,
                        color=ICON_COLOR,
                    ),
                ]
            ),
        )

        if not self._report_expanded:
            return make_card(header, padding=14, alignment=ft.Alignment.TOP_LEFT)

        # Expanded content: strictly gated by granular GDPR consents
        share_ok = consents['share_professional']
        research_ok = consents['research']

        detail_controls: list[ft.Control] = [
            header,
            ft.Divider(height=12, color=DIVIDER_COLOR),
            ft.Row(
                [
                    ft.Text(ct('report_consent_switch', lang), size=12, color=ft.Colors.WHITE, expand=True),
                    ft.CupertinoSwitch(
                        value=share_ok,
                        active_track_color=SWITCH_ACTIVE,
                        inactive_track_color=SWITCH_INACTIVE,
                        on_change=lambda e: _on_consent_toggle('share_professional', e.control.value),
                    ),
                ]
            ),
            ft.Row(
                [
                    ft.Text(ct('report_research_switch', lang), size=12, color=ft.Colors.WHITE_70, expand=True),
                    ft.CupertinoSwitch(
                        value=research_ok,
                        active_track_color=SWITCH_ACTIVE,
                        inactive_track_color=SWITCH_INACTIVE,
                        on_change=lambda e: _on_consent_toggle('research', e.control.value),
                    ),
                ]
            ),
        ]
        
        rate_str = f"{wait.get('care_hourly_rate', LEGAL_CARE_HOURLY_EUR):.2f}"
        using_fallback = wait.get('using_benchmark_fallback', True)
        basis_key = 'report_basis_benchmark' if using_fallback else 'report_basis_recorded'

        bm = snap.get('benchmark')
        ref_note_controls: list[ft.Control] = []
        if not using_fallback and bm:
            bench_m = bm['benchmark_monthly_eur']
            bench_261d = round((bench_m / 30.44) * CATALONIA_AVG_WAIT_DAYS, 2)
            ref_note_controls.append(
                ft.Text(
                    ct(
                        'report_benchmark_ref_note',
                        lang,
                        source=ct(f"source_{bm['source_code']}", lang),
                        bench_monthly=f"{bench_m:.0f}",
                        bench_261d=f"{bench_261d:.0f}",
                    ),
                    size=11,
                    color=ft.Colors.WHITE_54,
                    italic=True,
                )
            )

        detail_controls.append(
            ft.Container(
                padding=12,
                border_radius=12,
                bgcolor='#18000000',
                border=ft.Border.all(1, BORDER_COLOR),
                content=ft.Column(
                    [
                        ft.Text(
                            ct('report_wait_Cost_label', lang, days=wait['days_waited']),
                            size=12,
                            color=ft.Colors.WHITE_70,
                        ),
                        ft.Text(
                            f"{wait['assumed_total_eur']:.2f} €",
                            size=20,
                            weight=ft.FontWeight.BOLD,
                            color=ACCENT,
                        ),
                        ft.Text(
                            ct(
                                'report_direct_vs_care',
                                lang,
                                direct=f"{wait['assumed_direct_eur']:.2f}",
                                hours=wait['assumed_care_hours'],
                                rate=rate_str,
                                care=f"{wait['assumed_care_eur']:.2f}",
                            ),
                            size=12,
                            color=ft.Colors.WHITE_70,
                        ),
                        ft.Divider(height=10, color=DIVIDER_COLOR),
                        ft.Text(
                            ct(basis_key, lang, monthly=f"{wait['effective_monthly_eur']:.0f}"),
                            size=11,
                            color=ICON_COLOR,
                        ),
                        ft.Text(
                            ct(
                                'report_policy_comparison',
                                lang,
                                avg_eur=f"{wait['projected_261d_wait_eur']:.0f}",
                                goal_eur=f"{wait['projected_60d_pla_cura_eur']:.0f}",
                                saved_eur=f"{wait['pla_cura_savings_eur']:.0f}",
                            ),
                            size=12,
                            color=ft.Colors.WHITE_70,
                        ),
                        *ref_note_controls, 
                    ],
                    spacing=4,
                ),
            )
        )

        if not share_ok:
            detail_controls.append(
                ft.Text(ct('report_consent_warning', lang), size=12, color='#F4C56A')
            )
        else:
            detail_controls.append(
                ft.Row(
                    [self._pill_button(ct('report_btn_copy', lang), ft.Icons.CONTENT_COPY_ROUNDED, _copy_report)],
                    alignment=ft.MainAxisAlignment.END,
                )
            )
        return make_card(
            ft.Column(detail_controls, spacing=8, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
            padding=16,
            alignment=ft.Alignment.TOP_LEFT,
        )