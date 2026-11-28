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
