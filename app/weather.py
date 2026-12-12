"""Weather from Open-Meteo (https://open-meteo.com/en/docs) — free, no API key.

Only two things are used: the city search, and the daily weather the prediction model reads
(get_daily_weather / get_daily_history -> rows of the daily_weather table). Weather is an input of the
model, never shown on its own (CLAUDE.md: internal mechanic, no screen of its own).
"""
import datetime

import requests

from app.config import HTTP_TIMEOUT

GEOCODING_URL = 'https://geocoding-api.open-meteo.com/v1/search'
FORECAST_URL = 'https://api.open-meteo.com/v1/forecast'
# Historical data, same params as the forecast + start_date / end_date:
ARCHIVE_URL = 'https://archive-api.open-meteo.com/v1/archive'

# One shared connection: the TLS handshake is done once, next requests are faster.
session = requests.Session()


def search_city(name, lang='ca', count=5):
    """City search in any language ('Barcelona', 'Барселона'...).
    `lang` only sets the language of the returned names."""
    r = session.get(GEOCODING_URL, params={'name': name, 'count': count, 'language': lang, 'format': 'json'},
                     timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    return [
        {
            'name': x.get('name', ''),
            'region': x.get('admin1', ''),
            'country': x.get('country', ''),
            'lat': x['latitude'],
            'lon': x['longitude'],
        }
        for x in r.json().get('results', [])
    ]


# Daily values used by the model. Same names in FORECAST_URL and ARCHIVE_URL.
DAILY_VARS = {
    # Open-Meteo name -> column in the daily_weather table
    'temperature_2m_max': 't_max',
    'temperature_2m_min': 't_min',
    'temperature_2m_mean': 't_mean',
    'relative_humidity_2m_mean': 'humidity',
    'surface_pressure_mean': 'pressure',
    'daylight_duration': 'daylight_hours',   # seconds -> hours below
    'precipitation_sum': 'precipitation',
}


def _parse_daily(daily, today=None):
    """Open-Meteo 'daily' block -> list of rows ready for Database.save_day('daily_weather', ...).
    Days with no data yet (the archive is a few days behind) are skipped."""
    today = today or datetime.date.today().isoformat()
    days = []
    for i, date in enumerate(daily['time']):
        row = {col: daily[var][i] for var, col in DAILY_VARS.items()}
        if row['t_mean'] is None:
            continue
        if row['daylight_hours'] is not None:
            row['daylight_hours'] = round(row['daylight_hours'] / 3600, 2)
        row['date'] = date
        row['is_forecast'] = int(date > today)
        days.append(row)
    return days


def get_daily_weather(lat, lon, past_days=14, forecast_days=2):
    """Last `past_days` days + today + tomorrow (forecast_days=2), one dict per day.
    Always metric: the model must not depend on the units chosen in the UI.
    `today` is the city's local date, not the phone's."""
    r = session.get(FORECAST_URL, params={
        'latitude': lat,
        'longitude': lon,
        'timezone': 'auto',
        'past_days': past_days,
        'forecast_days': forecast_days,
        'daily': ','.join(DAILY_VARS),
        'current': 'temperature_2m',   # only to know the local date
    }, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    data = r.json()
    return _parse_daily(data['daily'], today=data['current']['time'][:10])


def get_daily_history(lat, lon, start_date, end_date):
    """Past days from the archive (data since 1940; the last few days may be missing), e.g. to train the model
    with the dates of an existing dataset. Dates as 'YYYY-MM-DD'."""
    r = session.get(ARCHIVE_URL, params={
        'latitude': lat,
        'longitude': lon,
        'timezone': 'auto',
        'start_date': str(start_date),
        'end_date': str(end_date),
        'daily': ','.join(DAILY_VARS),
    }, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    return _parse_daily(r.json()['daily'])

