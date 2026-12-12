import os

APP_NAME = 'Demà, millor'
APP_VERSION = '0.1.0'

# Where the SQLite file lives.
# On a phone Flet gives a writable folder in FLET_APP_STORAGE_DATA; on a laptop it's ./data.
DATA_DIR = os.getenv('FLET_APP_STORAGE_DATA') or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data')
DB_FILE = os.path.join(DATA_DIR, 'data.db1')

# Colours (from UVify)
BG_COLOR = '#2a0845'
ACCENT = '#f27121'
ICON_COLOR = '#f8c4ec'
GRADIENT_COLORS = ['#6f1a86', '#f27121']

HTTP_TIMEOUT = 10  # seconds

# Consents (GDPR: explicit and granular, research kept separate).
# purpose key -> required? A required consent must be given to use the app;
# the optional ones can be switched on/off at any time from Settings.
# Texts for each purpose go in translations.py as 'consent_<key>' and 'consent_<key>_info'.
CONSENT_PURPOSES = {
    'health_data': True,          # store the daily log, expenses and aids on this device
    'weather_location': False,    # save daily weather of the user's city next to the log (model input)
    'share_professional': False,  # share the summary with the healthcare professional
    'research': False,            # use pseudonymised data for research
}
# Bump this when the consent texts change: everybody is asked again.
CONSENT_VERSION = '1'

# How many past days of weather to keep in the DB when the app opens (max 92 for the forecast API).
WEATHER_PAST_DAYS = 14
