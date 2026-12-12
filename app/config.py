import os

APP_NAME = 'Demà, millor'
APP_VERSION = '0.1.0'

# Where the SQLite file lives.
# On a phone Flet gives a writable folder in FLET_APP_STORAGE_DATA; on a laptop it's ./data.
DATA_DIR = os.getenv('FLET_APP_STORAGE_DATA') or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data')
DB_FILE = os.path.join(DATA_DIR, 'data.db1')

# Theme & Colours (calm blue-green palette for MS patients)
BG_COLOR = '#091A28'
PAGE_GRADIENT_COLORS = ['#081724', '#0B2433']
SURFACE_COLOR = '#0F2638'
ACCENT = '#2ED1BA'
BUTTON_BG = '#178274'
ICON_COLOR = '#8EE8D8'
SUN_ICON_COLOR = '#FFD166'
GRADIENT_COLORS = ['#134E78', '#157D6E']
BORDER_COLOR = '#4D7ED9CE'
DIVIDER_COLOR = '#387ED9CE'
CARD_SHADOW_COLOR = '#45030D14'
PANEL_BG_COLOR = '#146673'
TEMP_PILL_BG = '#E6F8F5'
TEMP_PILL_TEXT = '#0A2E3D'
SWITCH_ACTIVE = '#24B09B'
SWITCH_INACTIVE = '#2C4D63'
INPUT_FILL_COLOR = '#26144C66'
NAV_INDICATOR_COLOR = '#382ED1BA'
WIDGET_RADIUS = 18
CONTAINER_RADIUS = 20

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

# Evolution screen
EVOLUTION_RANGES = (7, 14, 30)      # days offered in the range selector
EVOLUTION_DEFAULT_RANGE = 14
# Exported next-day model (numpy runtime). Task 2 (home forecast) uses the same file.
DAILY_MODEL_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'ml', 'artifacts', 'daily_model.json')
DEMO_PATIENT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'demo', 'demo_patient.json')
FATIGUE_HIGH = 6                    # "high fatigue" line in the chart (same cut as the model: P(tomorrow >= 6))
# The patient's day starts at this hour, not at midnight: logging at 1 a.m. is still about the day that
# just ended. Shared by the daily log screen and the prediction, so both always mean the same "today".
DAY_START_HOUR = 4
