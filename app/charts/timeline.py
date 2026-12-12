"""Línia de temps d'esdeveniments (puntuals i amb durada)."""
from __future__ import annotations

from typing import Mapping

from datetime import date, datetime, timedelta
from typing import Callable, Sequence

import flet as ft

from ._common import customized, framed, on_color, txt
from .models import Event
from .theme import ChartTheme, resolve


def _d(v) -> date:
    return v.date() if isinstance(v, datetime) else v


def event_timeline(
    events: Sequence[Event],
    *,
    start: date | None = None,
    end: date | None = None,
    ticks: int = 5,
    date_format: str = "%d/%m/%y",
    row_height: int | None = None,
    title: str | None = None,
    subtitle: str | None = None,
    card: bool | None = None,
    theme: ChartTheme | None = None,
    style: Mapping[str, Any] | None = None,
    customize: Callable[[Any], Any] | None = None,
    empty_text: str | None = None,
    on_select: Callable[[Event], None] | None = None,
) -> ft.Control:
    """Una fila per esdeveniment, ordenades per data, sobre un eix temporal comú.
    Si l'``Event`` té ``end`` es dibuixa com una barra amb el text a dins; si no,
    com un punt amb el text al costat. S'adapta a l'amplada disponible."""
    theme = resolve(theme, style)
    row_height = row_height or theme.row_height
    evs = sorted(events, key=lambda e: _d(e.start))

    def render(_hidden: set[str]) -> ft.Control:
        d0 = start or min(_d(e.start) for e in evs)
        d1 = end or max(_d(e.end or e.start) for e in evs)
        total = max((d1 - d0).days, 1)
        rows = []
        for i, ev in enumerate(evs):
            color = ev.color or theme.color(i)
            a = max((_d(ev.start) - d0).days, 0)
            lab = lambda c, **kw: txt(theme, ev.label, size=theme.label_size + 1, color=c, no_wrap=True,
                                          overflow=ft.TextOverflow.ELLIPSIS, **kw)
            if ev.end is not None:
                b = max((_d(ev.end) - _d(ev.start)).days, 1)
                c = max(total - a - b, 0)
                parts = ([ft.Container(expand=a)] if a else []) + [
                    ft.Container(expand=b, height=row_height - 6, bgcolor=color, border_radius=theme.bar_radius + 2,
                                 padding=ft.Padding.symmetric(horizontal=6), alignment=ft.Alignment.CENTER_LEFT,
                                 content=lab(on_color(color)))] + ([ft.Container(expand=c)] if c else [])
            else:
                dot = ft.Container(width=12, height=12, border_radius=6, bgcolor=color)
                if a / total > 0.65:   # a la dreta: el text va a l'esquerra del punt
                    parts = [ft.Container(expand=max(a, 1), alignment=ft.Alignment.CENTER_RIGHT,
                                          content=lab(theme.text_color, text_align=ft.TextAlign.RIGHT)),
                             dot, ft.Container(expand=max(total - a, 1))]
                else:
                    parts = ([ft.Container(expand=a)] if a else []) + [
                        dot, ft.Container(expand=max(total - a, 1), padding=ft.Padding.only(left=6),
                                          content=lab(theme.text_color))]
            rows.append(ft.Container(
                content=ft.Row(parts, spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                height=row_height, border=ft.Border(bottom=ft.BorderSide(1, theme.grid_color)) if theme.show_row_dividers else None,
                on_click=(lambda e, ev=ev: on_select(ev)) if on_select else None,
                tooltip=f"{ev.label}\n{_d(ev.start):%d/%m/%Y}" + (f" → {_d(ev.end):%d/%m/%Y}" if ev.end else "")))

        k = max(ticks, 2)
        labels = []
        for j in range(k):
            day = d0 + timedelta(days=round(total * j / (k - 1)))
            al = ft.Alignment.CENTER_LEFT if j == 0 else ft.Alignment.CENTER_RIGHT if j == k - 1 else ft.Alignment.CENTER
            labels.append(ft.Container(expand=1, alignment=al, content=txt(theme, 
                day.strftime(date_format), size=theme.label_size, color=theme.muted_color, no_wrap=True)))
        return customized(ft.Column(rows + [ft.Row(labels, spacing=0)], spacing=0, expand=True), customize)

    return framed(render, items=[], has_data=bool(evs), theme=theme, title=title, subtitle=subtitle,
                  show_legend=False, toggle_legend=False, card=card, empty_text=empty_text, empty_height=120)
