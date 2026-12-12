"""Gamification logic: cumulative logged days, non-guilt milestones, badges, and calendar heatmap data."""
import datetime
import os

from app.db_manager import Database
from app.prediction import service

MILESTONES = (3, 10, 30, 100, 300, 1000)

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BADGES_DIR = os.path.join(_PROJECT_ROOT, 'assets', 'badges')

_LOG_DATA_FIELDS = (
    'fatigue', 'sleep_hours', 'sleep_quality', 'stress', 'activity', 'symptoms', 'note',
)


def _has_entry(row):
    """True when a daily_log row contains at least one user-entered value."""
    for field in _LOG_DATA_FIELDS:
        val = row.get(field)
        if val is not None and val != '':
            return True
    return False


def logged_dates():
    """Sorted list of datetime.date objects for every day the patient logged data."""
    rows = Database.get_rows('daily_log')
    dates = []
    for row in rows:
        if not _has_entry(row):
            continue
        try:
            dates.append(datetime.date.fromisoformat(row['date']))
        except (TypeError, ValueError):
            continue
    return sorted(set(dates))


def total_logged_days(dates=None):
    """Cumulative number of days with data (never resets when a day is skipped)."""
    return len(logged_dates() if dates is None else dates)


def badge_image_path(milestone):
    """Return Flet asset-relative path to badge_<milestone>.jpg/.png if present, else None."""
    for ext in ('jpg', 'png'):
        filename = f'badge_{milestone}.{ext}'
        if os.path.isfile(os.path.join(BADGES_DIR, filename)):
            return f'badges/{filename}'
    return None


def progress_summary(total_days=None):
    """Return ring progress and badge unlock status for all milestones."""
    if total_days is None:
        total_days = total_logged_days()

    next_goal = next((m for m in MILESTONES if total_days < m), MILESTONES[-1])
    reached_all = total_days >= MILESTONES[-1]
    ratio = 1.0 if reached_all else min(total_days / next_goal, 1.0)

    badges = [
        {
            'days': m,
            'unlocked': total_days >= m,
            'image_path': badge_image_path(m),
            'title_key': f'badge_{m}_title',
        }
        for m in MILESTONES
    ]
    return {
        'total_days': total_days,
        'next_goal': next_goal,
        'reached_all': reached_all,
        'ratio': ratio,
        'unlocked_count': sum(1 for b in badges if b['unlocked']),
        'badges': badges,
    }


def heatmap_series(dates=None, weeks=16, today=None):
    """Return ({date: 1.0}, start_date, end_date) for the calendar heatmap."""
    today = today or service.today()
    dates = logged_dates() if dates is None else dates
    end = today
    start = today - datetime.timedelta(days=weeks * 7 - 1)
    data = {d: 1.0 for d in dates if d <= end}
    if dates and dates[0] < start:
        # Keep the last `weeks` weeks as default window, or include earlier if within range
        data = {d: 1.0 for d in dates if start <= d <= end}
    return data, start, end
