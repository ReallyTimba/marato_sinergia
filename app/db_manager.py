import os
import sqlite3

from app.config import DB_FILE


class Database:
    """Same idea as in UVify: one table `logged` with one row of user settings.

    To store something new, add a column to COLUMNS (name -> SQL type + default).
    `initialize()` adds missing columns to existing databases automatically,
    so nobody on the team has to delete their data.db1.

    For real data (several rows per day etc.) create a new table in `initialize()`.
    """
    DB_FILE = DB_FILE

    COLUMNS = {
        'user_logged': 'INTEGER DEFAULT 1',
        'city_set': 'TEXT',
        'country_set': 'TEXT',
        'lat': 'REAL',
        'lon': 'REAL',
        'units': "TEXT DEFAULT 'metric'",
        'lang': "TEXT DEFAULT 'en'",
    }

    @classmethod
    def connect(cls):
        os.makedirs(os.path.dirname(cls.DB_FILE), exist_ok=True)
        return sqlite3.connect(cls.DB_FILE)

    @classmethod
    def initialize(cls):
        db = cls.connect()
        cur = db.cursor()
        cur.execute("CREATE TABLE IF NOT EXISTS logged (id INTEGER PRIMARY KEY)")

        existing = {row[1] for row in cur.execute("PRAGMA table_info(logged)")}
        for name, sql_type in cls.COLUMNS.items():
            if name not in existing:
                cur.execute(f"ALTER TABLE logged ADD COLUMN {name} {sql_type}")

        cur.execute("SELECT id FROM logged WHERE user_logged = 1")
        if not cur.fetchone():
            cur.execute("INSERT INTO logged (user_logged) VALUES (1)")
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
        return cls.get('lang')
