import datetime
import os
import sqlite3

from app.config import CONSENT_PURPOSES, CONSENT_VERSION, DB_FILE


def _now():
    return datetime.datetime.now().isoformat(timespec='seconds')


class Database:
    """Same idea as in UVify: one table `logged` with one row of user settings,
    plus one table per kind of data (daily log, weather, expenses, aids, consents).

    To store a new setting, add a column to COLUMNS (name -> SQL type + default).
    To store a new field in a data table, add it to that table in TABLES.
    `initialize()` creates missing tables and adds missing columns to existing
    databases automatically, so nobody on the team has to delete their data.db1.

    PRIVACY: the personal tables (daily_log, predictions, daily_weather, expenses, aids, eq5d_log) are health
    data (GDPR special category). Their values are stored encrypted (AES-256-GCM, app/encryption.py) by the
    helpers below: save_day / save_days / add / update encrypt, get_day / get_rows decrypt. Use them, never
    raw SQL, for those tables. Without the key (encryption.load_key() / use_key_file()) they raise.
    """
    DB_FILE = DB_FILE

    COLUMNS = {
        'user_logged': 'INTEGER DEFAULT 1',
        'city_set': 'TEXT',
        'country_set': 'TEXT',
        'lat': 'REAL',
        'lon': 'REAL',
        'units': "TEXT DEFAULT 'metric'",
        'lang': "TEXT DEFAULT 'ca'",
        'lang_selected': 'INTEGER DEFAULT 0',
        'gamification_enabled': 'INTEGER DEFAULT 1',
        'disease_type': "TEXT DEFAULT 'em'",  # 'em' | 'ela'
        'key_check': 'BLOB',                  # "ok" encrypted with the database key: tells if a key fits
        'db_id': 'TEXT',                      # random id of this database: names its key in the secure storage
    }

    # Data tables. The first column is the key:
    #   'date TEXT PRIMARY KEY' -> one row per day, written with save_day()
    #   'id INTEGER PRIMARY KEY' -> any number of rows, written with add()
    # Dates are ISO strings 'YYYY-MM-DD', so they sort and compare as text.
    TABLES = {
        # One row per day, filled by the patient in the daily log (< 30 s).
        # Scales are a first guess: adjust them to the synthetic dataset when we get it.
        'daily_log': {
            'date': 'TEXT PRIMARY KEY',
            'fatigue': 'INTEGER',            # 1 (none) .. 10 (extreme)
            'sleep_hours': 'REAL',
            'sleep_quality': 'INTEGER',      # 1 (very bad) .. 5 (very good)
            'stress': 'INTEGER',             # 0 .. 10
            'activity': 'INTEGER',           # 0 (rest) .. 3 (intense); too much can also make it worse
            'symptoms': 'TEXT',              # comma-separated symptom keys, e.g. 'vision,balance'
            'symptoms_over_24h': 'INTEGER DEFAULT 0',  # 1 -> possible real relapse: warn and refer to the clinic
            'note': 'TEXT',
            'created_at': 'TEXT',
            'updated_at': 'TEXT',
        },
        # One row per day for the user's city. Always metric (°C, hPa), whatever the UI units are,
        # so the model never mixes units. Forecast rows are overwritten by real data later.
        'daily_weather': {
            'date': 'TEXT PRIMARY KEY',
            'lat': 'REAL',
            'lon': 'REAL',
            't_max': 'REAL',
            't_min': 'REAL',
            't_mean': 'REAL',
            'humidity': 'REAL',              # mean relative humidity, %
            'pressure': 'REAL',              # mean surface pressure, hPa
            'daylight_hours': 'REAL',
            'precipitation': 'REAL',         # mm
            'is_forecast': 'INTEGER DEFAULT 0',
            'updated_at': 'TEXT',
        },
        # What the app predicted for each day (written the day before by app/prediction/service.py).
        # Kept so the patient and the professional see exactly what was shown, and so the personal
        # sensitivities can be learned again at any time from (prediction, reported fatigue) pairs.
        'predictions': {
            'date': 'TEXT PRIMARY KEY',      # the day the prediction is for
            'made_on': 'TEXT',               # the day it was computed (date - 1)
            'expected': 'REAL',              # fatigue 1..10 shown to the patient (with personal sensitivities)
            'sd': 'REAL',
            'usual': 'REAL',                 # the patient's usual level at that moment
            'p_high': 'REAL',
            'p_worse': 'REAL',
            'population_expected': 'REAL',   # before personal sensitivities (needed to learn them)
            'population_sd': 'REAL',
            'phi': 'TEXT',                   # JSON {factor: value} of the personal factors
            'reasons': 'TEXT',               # JSON list shown as reasons
            'alerts': 'TEXT',                # JSON list of alerts
            'days': 'INTEGER',               # reported days the prediction was based on
            'model_version': 'TEXT',
            'created_at': 'TEXT',
            'updated_at': 'TEXT',
        },
        # Out-of-pocket expenses (hidden cost).
        'expenses': {
            'id': 'INTEGER PRIMARY KEY',
            'date': 'TEXT NOT NULL',
            'category': 'TEXT NOT NULL',     # therapy | transport | adaptation | care | other
            'amount': 'REAL DEFAULT 0',      # EUR
            'hours': 'REAL',                 # informal care hours (category 'care')
            'description': 'TEXT',
            'created_at': 'TEXT',
        },
        # Requested aids: waiting days = resolved_on - applied_on (or today if still pending).
        'aids': {
            'id': 'INTEGER PRIMARY KEY',
            'type': 'TEXT NOT NULL',         # disability | dependency | other
            'name': 'TEXT',
            'applied_on': 'TEXT NOT NULL',
            'resolved_on': 'TEXT',           # NULL while waiting
            'status': "TEXT DEFAULT 'pending'",  # pending | granted | denied
            'amount': 'REAL',                # EUR per month, if granted
            'note': 'TEXT',
            'created_at': 'TEXT',
            'updated_at': 'TEXT',
        },
        # EQ-5D-5L functional assessments (multiple rows allowed, e.g. same-day reassessment).
        'eq5d_log': {
            'id': 'INTEGER PRIMARY KEY',
            'date': 'TEXT NOT NULL',
            'mobility': 'INTEGER NOT NULL',
            'self_care': 'INTEGER NOT NULL',
            'usual_activities': 'INTEGER NOT NULL',
            'pain': 'INTEGER NOT NULL',
            'anxiety': 'INTEGER NOT NULL',
            'profile': 'TEXT',               # 5-digit state code, e.g. '23221'
            'utility': 'REAL',               # Spanish EQ-5D-5L utility index
            'note': 'TEXT',
            'created_at': 'TEXT',
        },
        # Consent history: every change is a new row (never updated), so we can show
        # when each consent was given or withdrawn. The current value is the latest row.
        'consents': {
            'id': 'INTEGER PRIMARY KEY',
            'purpose': 'TEXT NOT NULL',      # a key of CONSENT_PURPOSES in config.py
            'granted': 'INTEGER NOT NULL',
            'version': 'TEXT',               # CONSENT_VERSION the user saw
            'created_at': 'TEXT',
        },
    }

    # Encryption (app/encryption.py): every value of the personal tables is stored encrypted, except these
    # columns, which SQL sorts and filters by (dates and keys only: when, never what).
    PLAIN_COLUMNS = ('id', 'date', 'applied_on', 'created_at', 'updated_at')
    _cipher = None

    # Tables with the patient's own data: emptied by delete_personal_data().
    PERSONAL_TABLES = ('daily_log', 'daily_weather', 'predictions', 'expenses', 'aids', 'eq5d_log')

    @classmethod
    def connect(cls):
        os.makedirs(os.path.dirname(cls.DB_FILE), exist_ok=True)
        db = sqlite3.connect(cls.DB_FILE)
        db.row_factory = sqlite3.Row   # rows can be read as row['column']
        return db

    @staticmethod
    def _add_missing_columns(cur, table, columns):
        existing = {row[1] for row in cur.execute(f"PRAGMA table_info({table})")}
        for name, sql_type in columns.items():
            if name not in existing:
                cur.execute(f"ALTER TABLE {table} ADD COLUMN {name} {sql_type}")

    @classmethod
    def initialize(cls):
        db = cls.connect()
        cur = db.cursor()
        cur.execute("CREATE TABLE IF NOT EXISTS logged (id INTEGER PRIMARY KEY)")
        cls._add_missing_columns(cur, 'logged', cls.COLUMNS)

        cur.execute("SELECT id FROM logged WHERE user_logged = 1")
        if not cur.fetchone():
            cur.execute("INSERT INTO logged (user_logged) VALUES (1)")

        for table, columns in cls.TABLES.items():
            key, key_type = next(iter(columns.items()))
            cur.execute(f"CREATE TABLE IF NOT EXISTS {table} ({key} {key_type})")
            cls._add_missing_columns(cur, table, columns)
        cur.execute("CREATE INDEX IF NOT EXISTS idx_expenses_date ON expenses (date)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_eq5d_date ON eq5d_log (date)")

        db.commit()
        db.close()

    # --- generic helpers: use these for new settings ---

    @classmethod
    def get(cls, column):
        db = cls.connect()
        value = db.execute(f"SELECT {column} FROM logged WHERE user_logged = 1").fetchone()[0]
        db.close()
        return value

    @classmethod
    def set(cls, **values):
        """Database.set(units='imperial') or Database.set(city_set='Barcelona', lat=41.4)"""
        sets = ', '.join(f"{k} = ?" for k in values)
        db = cls.connect()
        db.execute(f"UPDATE logged SET {sets} WHERE user_logged = 1", tuple(values.values()))
        db.commit()
        db.close()

    # --- generic helpers for the data tables ---

    @classmethod
    def _check(cls, table, values=()):
        """Fail early with a clear message on a typo in a table or column name."""
        if table not in cls.TABLES:
            raise KeyError(f"Unknown table '{table}'. Add it to Database.TABLES.")
        unknown = set(values) - set(cls.TABLES[table])
        if unknown:
            raise KeyError(f"Unknown columns {sorted(unknown)} in '{table}'. Add them to Database.TABLES.")

    @classmethod
    def save_day(cls, table, date, **values):
        """Create or update the row of one day, keeping the columns not given.
        Database.save_day('daily_log', '2026-12-12', fatigue=6, sleep_hours=5.5)"""
        db = cls.connect()
        db.execute(*cls._upsert(table, date, values))
        db.commit()
        db.close()

    @classmethod
    def save_days(cls, table, rows, **common):
        """save_day() for many days in ONE transaction (one connection, one disk write): much faster on
        phones than a save_day() per row. rows: dicts with 'date'; `common` is added to every row.
        Database.save_days('daily_weather', days, lat=41.4, lon=2.2)"""
        if not rows:
            return
        db = cls.connect()
        try:
            for row in rows:
                values = {**row, **common}
                db.execute(*cls._upsert(table, values.pop('date'), values))
            db.commit()
        finally:
            db.close()

    @classmethod
    def _upsert(cls, table, date, values):
        """(sql, params) that inserts or updates one day row."""
        cls._check(table, values)
        values = {k: v for k, v in values.items() if k != 'date'}
        cols = cls.TABLES[table]
        if 'created_at' in cols:
            values.setdefault('created_at', _now())
        if 'updated_at' in cols:
            values['updated_at'] = _now()
        values = cls._seal(table, values)
        names = ['date', *values]
        # on conflict keep created_at from the first save
        updates = ', '.join(f"{k} = excluded.{k}" for k in values if k != 'created_at') or 'date = date'
        sql = (f"INSERT INTO {table} ({', '.join(names)}) VALUES ({', '.join('?' * len(names))}) "
               f"ON CONFLICT(date) DO UPDATE SET {updates}")
        return sql, (str(date), *values.values())

    @classmethod
    def get_day(cls, table, date):
        """Row of one day as a dict, or None."""
        cls._check(table)
        if table in cls.PERSONAL_TABLES:
            cls._require_cipher(table)
        db = cls.connect()
        row = db.execute(f"SELECT * FROM {table} WHERE date = ?", (str(date),)).fetchone()
        db.close()
        return cls._open(table, dict(row)) if row else None

    @classmethod
    def add(cls, table, **values):
        """Insert a new row and return its id.
        Database.add('expenses', date='2026-12-12', category='therapy', amount=45)"""
        cls._check(table, values)
        if 'created_at' in cls.TABLES[table]:
            values.setdefault('created_at', _now())
        values = cls._seal(table, values)
        db = cls.connect()
        cur = db.execute(
            f"INSERT INTO {table} ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})",
            tuple(values.values()),
        )
        db.commit()
        row_id = cur.lastrowid
        db.close()
        return row_id

    @classmethod
    def update(cls, table, row_id, **values):
        """Database.update('aids', 3, resolved_on='2026-12-12', status='granted')"""
        cls._check(table, values)
        if 'updated_at' in cls.TABLES[table]:
            values.setdefault('updated_at', _now())
        values = cls._seal(table, values)
        db = cls.connect()
        db.execute(f"UPDATE {table} SET {', '.join(f'{k} = ?' for k in values)} WHERE id = ?",
                   (*values.values(), row_id))
        db.commit()
        db.close()

    @classmethod
    def delete(cls, table, row_id):
        cls._check(table)
        db = cls.connect()
        db.execute(f"DELETE FROM {table} WHERE id = ?", (row_id,))
        db.commit()
        db.close()

    @classmethod
    def get_rows(cls, table, start=None, end=None, date_column=None):
        """All rows as dicts, oldest first. start / end ('YYYY-MM-DD') are optional and inclusive.
        Database.get_rows('daily_log', start='2026-11-01')
        Database.get_rows('aids', start='2026-01-01', date_column='applied_on')
        date_column: column to filter and sort by; default 'date', or the id if the table has no date."""
        date_column = date_column or ('date' if 'date' in cls.TABLES.get(table, {}) else 'id')
        if date_column == 'id' and (start or end):
            raise ValueError(f"'{table}' has no 'date' column: pass date_column=...")
        cls._check(table, [date_column])
        if table in cls.PERSONAL_TABLES:
            cls._require_cipher(table)
        where, params = [], []
        if start:
            where.append(f"{date_column} >= ?"); params.append(str(start))
        if end:
            where.append(f"{date_column} <= ?"); params.append(str(end))
        sql = f"SELECT * FROM {table}" + (f" WHERE {' AND '.join(where)}" if where else '') + f" ORDER BY {date_column}"
        db = cls.connect()
        rows = [dict(r) for r in db.execute(sql, params)]
        db.close()
        return [cls._open(table, r) for r in rows] if table in cls.PERSONAL_TABLES else rows

    # --- encryption (app/encryption.py) ---

    @classmethod
    def set_cipher(cls, cipher):
        """Key for the personal tables (encryption.load_key() in the app, use_key_file() in scripts)."""
        cls._cipher = cipher

    @classmethod
    def get_cipher(cls):
        return cls._cipher

    @classmethod
    def _require_cipher(cls, table):
        if cls._cipher is None:
            raise RuntimeError(f"'{table}' holds health data and the encryption key is not loaded: "
                               'encryption.load_key() (app) or encryption.use_key_file() (scripts) first.')
        return cls._cipher

    @classmethod
    def _seal(cls, table, values):
        """Encrypt the values of a personal table (except PLAIN_COLUMNS and NULLs)."""
        if table not in cls.PERSONAL_TABLES:
            return values
        cipher = cls._require_cipher(table)
        return {k: v if v is None or k in cls.PLAIN_COLUMNS else cipher.encrypt(v, f'{table}.{k}')
                for k, v in values.items()}

    @classmethod
    def _open(cls, table, row):
        """Decrypt one row of a personal table."""
        if table not in cls.PERSONAL_TABLES:
            return row
        cipher = cls._require_cipher(table)
        return {k: v if v is None or k in cls.PLAIN_COLUMNS else cipher.decrypt(v, f'{table}.{k}')
                for k, v in row.items()}

    @classmethod
    def has_personal_data(cls):
        db = cls.connect()
        try:
            return any(db.execute(f"SELECT 1 FROM {t} LIMIT 1").fetchone() for t in cls.PERSONAL_TABLES)
        finally:
            db.close()

    @classmethod
    def encrypt_existing(cls):
        """Encrypt, in place and once, the values written before encryption existed. Returns how many."""
        cipher = cls._require_cipher('personal tables')
        db = cls.connect()
        changed = 0
        try:
            for table in cls.PERSONAL_TABLES:
                for row in db.execute(f"SELECT rowid AS _rowid_, * FROM {table}").fetchall():
                    row = dict(row)
                    rowid = row.pop('_rowid_')
                    todo = {k: cipher.encrypt(v, f'{table}.{k}') for k, v in row.items()
                            if v is not None and k not in cls.PLAIN_COLUMNS and not cipher.is_sealed(v)}
                    if todo:
                        db.execute(f"UPDATE {table} SET {', '.join(f'{k} = ?' for k in todo)} WHERE rowid = ?",
                                   (*todo.values(), rowid))
                        changed += len(todo)
            db.commit()
        finally:
            db.close()
        return changed

    # --- consents (see CONSENT_PURPOSES in config.py) ---

    @classmethod
    def set_consent(cls, purpose, granted):
        if purpose not in CONSENT_PURPOSES:
            raise KeyError(f"Unknown consent purpose '{purpose}'. Add it to CONSENT_PURPOSES in config.py.")
        cls.add('consents', purpose=purpose, granted=int(bool(granted)), version=CONSENT_VERSION)

    @classmethod
    def get_consent(cls, purpose):
        """True only if the latest answer for this purpose is 'yes' to the current CONSENT_VERSION."""
        db = cls.connect()
        row = db.execute("SELECT granted, version FROM consents WHERE purpose = ? ORDER BY id DESC LIMIT 1",
                         (purpose,)).fetchone()
        db.close()
        return bool(row) and bool(row['granted']) and row['version'] == CONSENT_VERSION

    @classmethod
    def get_consents(cls):
        """{purpose: True/False} for every purpose in CONSENT_PURPOSES."""
        return {p: cls.get_consent(p) for p in CONSENT_PURPOSES}

    @classmethod
    def consent_needed(cls):
        """True if the consent screen must be shown: a required consent is missing,
        or the consent text changed (CONSENT_VERSION) since the user accepted it."""
        return not all(cls.get_consent(p) for p, required in CONSENT_PURPOSES.items() if required)

    @classmethod
    def delete_personal_data(cls):
        """Right to erasure: empties the patient's data tables.
        The consent history and the settings (city, language) are kept."""
        db = cls.connect()
        for table in cls.PERSONAL_TABLES:
            db.execute(f"DELETE FROM {table}")
        db.commit()
        db.close()

    # --- the getters UVify already had ---

    @classmethod
    def get_city(cls):
        city, country = cls.get('city_set'), cls.get('country_set')
        return f"{city}, {country}" if city and country else None

    @classmethod
    def get_coords(cls):
        lat, lon = cls.get('lat'), cls.get('lon')
        return (lat, lon) if lat is not None and lon is not None else None

    @classmethod
    def get_units(cls):
        return cls.get('units')

    @classmethod
    def get_lang(cls):
        return cls.get('lang') or 'ca'

    @classmethod
    def lang_needed(cls):
        """True on first launch before the user has confirmed their language."""
        return not bool(cls.get('lang_selected'))

    @classmethod
    def is_gamification_enabled(cls):
        val = cls.get('gamification_enabled')
        return True if val is None else bool(val)

    @classmethod
    def set_gamification_enabled(cls, enabled):
        cls.set(gamification_enabled=1 if enabled else 0)
