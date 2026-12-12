"""Gamification UI components: Apple-style progress ring, collectible badges, and calendar heatmap."""
import flet as ft

from app import gamification
from app.charts import ChartTheme, calendar_heatmap
from app.config import ACCENT, BORDER_COLOR, SUN_ICON_COLOR
from app.translations import t


def _two_lines(title):
    """Badge names on exactly two lines, split at the space nearest the middle ("Serene / Horizon",
    "Faro de / calma"), so every tile has the same height in every language and the badges, names and
    day labels line up in a row."""
    words = title.split()
    if len(words) < 2:
        return title + '\n'
    cut = min(range(1, len(words)), key=lambda i: abs(len(' '.join(words[:i])) - len(' '.join(words[i:]))))
    return ' '.join(words[:cut]) + '\n' + ' '.join(words[cut:])


def _badge_tile(badge, lang):
    unlocked = badge['unlocked']
    days = badge['days']
    title = t(badge['title_key'], lang)
    status = t('gamification_badge_unlocked', lang) if unlocked else t('gamification_badge_locked', lang, n=days)

    if badge['image_path']:
        visual = ft.Image(
            src=badge['image_path'],
            width=62,
            height=62,
            fit=ft.BoxFit.COVER,
            scale=1.32,
            opacity=1.0 if unlocked else 0.28,
        )
    else:
        visual = ft.Icon(
            ft.Icons.PARK_ROUNDED if unlocked else ft.Icons.LOCK_OUTLINE,
            size=26,
            color=ACCENT if unlocked else ft.Colors.WHITE_38,
        )

    rim_color = (SUN_ICON_COLOR if days >= 100 else ACCENT) if unlocked else BORDER_COLOR
    circle = ft.Container(
        visual,
        width=62,
        height=62,
        border_radius=31,
        bgcolor=None if badge['image_path'] else '#1A091A28',
        border=ft.Border.all(2 if unlocked else 1, rim_color),
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        alignment=ft.Alignment.CENTER,
        tooltip=f'{title} · {status}',
    )

    return ft.Container(
        ft.Column(
            [
                circle,
                ft.Text(
                    _two_lines(title),
                    size=11,
                    weight=ft.FontWeight.W_600 if unlocked else ft.FontWeight.NORMAL,
                    color=ft.Colors.WHITE if unlocked else ft.Colors.WHITE_60,
                    text_align=ft.TextAlign.CENTER,
                    max_lines=2,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
                ft.Text(
                    t('gamification_badge_days', lang, n=days),
                    size=10,
                    weight=ft.FontWeight.BOLD if unlocked else ft.FontWeight.NORMAL,
                    color=ACCENT if unlocked else ft.Colors.WHITE_38,
                    text_align=ft.TextAlign.CENTER,
                ),
            ],
            spacing=3,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        width=74,
    )


def build_gamification_card(ui, summary, lang):
    """Build the Apple-style progress ring and collectible badges card."""
    total_days = summary['total_days']
    next_goal = summary['next_goal']
    reached_all = summary['reached_all']

    ring_center_top = f'{total_days}' if reached_all else f'{total_days}/{next_goal}'
    ring_message = (
        t('gamification_ring_done', lang, current=total_days)
        if reached_all
        else t('gamification_ring_label', lang, current=total_days, goal=next_goal)
    )

    ring = ft.Stack(
        [
            ft.ProgressRing(
                value=summary['ratio'],
                width=116,
                height=116,
                stroke_width=11,
                color=ACCENT,
                bgcolor='#24FFFFFF',
                stroke_cap=ft.StrokeCap.ROUND,
            ),
            ft.Container(
                ft.Column(
                    [
                        ft.Text(ring_center_top, size=22, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
                        ft.Text(
                            t('gamification_badge_days', lang, n=total_days),
                            size=11,
                            color=ft.Colors.WHITE_70,
                        ),
                    ],
                    spacing=0,
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                width=116,
                height=116,
                alignment=ft.Alignment.CENTER,
            ),
        ],
        width=116,
        height=116,
    )

    ring_section = ft.Row(
        [
            ring,
            ft.Column(
                [
                    ft.Text(t('gamification_title', lang), size=17, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
                    ft.Text(ring_message, size=13, weight=ft.FontWeight.W_600, color=ACCENT),
                    ft.Text(t('gamification_subtitle', lang), size=12, color=ft.Colors.WHITE_70),
                ],
                spacing=4,
                expand=True,
            ),
        ],
        spacing=16,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )

    badges_header = ft.Text(
        t('gamification_badges_title', lang, unlocked=summary['unlocked_count'], total=len(summary['badges'])),
        size=13,
        weight=ft.FontWeight.W_600,
        color=ft.Colors.WHITE_70,
    )
    badges_grid = ft.Row(
        [_badge_tile(b, lang) for b in summary['badges']],
        wrap=True,
        spacing=8,
        run_spacing=12,
        alignment=ft.MainAxisAlignment.CENTER,
        # top, not centre: a taller tile (e.g. a name in large system font) never pushes its badge out of line
        vertical_alignment=ft.CrossAxisAlignment.START,
    )

    return ui.widget(
        ft.Column(
            [
                ring_section,
                ft.Divider(height=16, color='#26FFFFFF'),
                badges_header,
                badges_grid,
            ],
            spacing=10,
        ),
        padding=16,
        expand=False,
    )


def build_heatmap_card(ui, dates, lang, today=None):
    """Build the calendar heatmap card showing days with logged data."""
    data, start, end = gamification.heatmap_series(dates, weeks=16, today=today)
    months = tuple(t('heatmap_months', lang).split(','))
    weekdays = tuple(t('heatmap_weekdays', lang).split(','))
    theme = ChartTheme.on_dark()

    chart = calendar_heatmap(
        data,
        start=start,
        end=end,
        color=ACCENT,
        vmin=0.0,
        vmax=1.0,
        value_format=lambda _: t('heatmap_logged_day', lang),
        month_names=months if len(months) == 12 else None,
        weekday_labels=weekdays if len(weekdays) == 7 else None,
        title=t('heatmap_title', lang),
        subtitle=t('heatmap_subtitle', lang),
        show_scale=False,
        card=False,
        theme=theme,
        empty_text=t('heatmap_empty', lang),
    )
    return ui.widget(chart, padding=14, expand=False)
