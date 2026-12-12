"""Checks of the encryption of the health data, on temporary databases (the real one is not touched).

    venv/bin/python -m app.encryption_tests
"""
import asyncio
import datetime
import glob
import os
import sqlite3
import tempfile
import time

from app import encryption
from app.db_manager import Database
from app.encryption import DecryptionError, KeyUnavailableError

SECRET = 'secret-note-6d1f'          # must never appear in the database file


def check(name, cond):
    print(f"  {'ok  ' if cond else 'FAIL'} {name}")
    assert cond, name


def fresh_database():
    """New empty database and key file in a temporary folder, no key loaded."""
    folder = tempfile.mkdtemp()
    Database.DB_FILE = os.path.join(folder, 'data.db1')
    encryption.KEY_FILE = os.path.join(folder, '.db_key')
    Database.set_cipher(None)
    Database.initialize()
    return folder


def raw(sql, *params):
    db = sqlite3.connect(Database.DB_FILE)
    try:
        return db.execute(sql, params).fetchall()
    finally:
        db.close()


def raises(fn, error):
    try:
        fn()
    except error:
        return True
    return False


class FakeSecureStorage:
    """Stands in for flet_secure_storage.SecureStorage (no Flet page in a test)."""
    store, broken = {}, False

    async def get(self, key):
        if FakeSecureStorage.broken:
            raise TimeoutError('no answer')
        return FakeSecureStorage.store.get(key)

    async def set(self, key, value):
        if FakeSecureStorage.broken:
            raise TimeoutError('no answer')
        FakeSecureStorage.store[key] = value


def main():
    today = datetime.date.today().isoformat()

    print('without the key')
    fresh_database()
    check('health tables refuse to be written without the key (never in plain text)',
          raises(lambda: Database.save_day('daily_log', today, fatigue=5), RuntimeError))
    check('... and to be read', raises(lambda: Database.get_rows('daily_log'), RuntimeError))
    Database.set(lang='es')
    Database.set_consent('research', True)
    check('settings and consents work without the key (first screens, before the key is read)',
          Database.get_lang() == 'es' and Database.get_consent('research'))

    print('values at rest')
    check('first key of the database -> "new"', encryption.use_key_file() == 'new')
    Database.save_day('daily_log', today, fatigue=7, sleep_hours=6.5, note=SECRET, symptoms='vision,pain',
                      stress=None)
    row = Database.get_day('daily_log', today)
    check('read back with the same values and types',
          row['fatigue'] == 7 and isinstance(row['fatigue'], int) and row['sleep_hours'] == 6.5
          and row['note'] == SECRET and row['symptoms'] == 'vision,pain')
    with open(Database.DB_FILE, 'rb') as f:
        check('the note is not in the database file', SECRET.encode() not in f.read())
    fatigue, stress, date = raw('SELECT fatigue, stress, date FROM daily_log')[0]
    check('stored as an encrypted blob', isinstance(fatigue, bytes) and fatigue.startswith(b'E1'))
    check('unanswered stays NULL; the date stays plain (sorting, date ranges)', stress is None and date == today)
    check('the same value encrypts differently every time (random nonce)',
          Database._seal('daily_log', {'fatigue': 7})['fatigue'] != fatigue)

    print('every write path')
    Database.save_days('daily_weather', [{'date': today, 't_max': 31.5, 'humidity': 60}], lat=41.4, lon=2.2)
    exp = Database.add('expenses', date=today, category='therapy', amount=45.5, description=SECRET)
    aid = Database.add('aids', type='dependency', applied_on='2026-03-25')
    Database.update('aids', aid, resolved_on='2026-12-11', status='granted', amount=300.0)
    Database.add('eq5d_log', date=today, mobility=2, self_care=1, usual_activities=3, pain=2, anxiety=1,
                 profile='21321', utility=0.81)
    w = Database.get_rows('daily_weather')[0]
    e = Database.get_rows('expenses')[0]
    a = Database.get_rows('aids')[0]
    q = Database.get_rows('eq5d_log')[0]
    check('save_days / add / update round trip (weather, expenses, aids, EQ-5D)',
          w['t_max'] == 31.5 and w['lat'] == 41.4 and e['amount'] == 45.5 and e['id'] == exp
          and a['status'] == 'granted' and a['resolved_on'] == '2026-12-11' and a['applied_on'] == '2026-03-25'
          and q['utility'] == 0.81 and q['profile'] == '21321')
    amount, category = raw('SELECT amount, category FROM expenses')[0]
    check('expenses encrypted too', isinstance(amount, bytes) and isinstance(category, bytes))
    check('date filters still work on encrypted tables',
          len(Database.get_rows('aids', start='2026-01-01', date_column='applied_on')) == 1)

    print('tampering')
    blob = bytearray(raw('SELECT fatigue FROM daily_log')[0][0])
    blob[-1] ^= 1
    raw_db = sqlite3.connect(Database.DB_FILE)
    raw_db.execute('UPDATE daily_log SET fatigue = ?', (bytes(blob),))
    raw_db.commit()
    check('a modified value is detected, not read', raises(lambda: Database.get_day('daily_log', today), DecryptionError))
    good = Database._seal('daily_log', {'fatigue': 7})['fatigue']
    raw_db.execute('UPDATE daily_log SET fatigue = ?, stress = ?', (good, good))   # copy fatigue into stress
    raw_db.commit()
    raw_db.close()
    check('a value copied into another column does not decrypt',
          raises(lambda: Database.get_day('daily_log', today), DecryptionError))

    print('databases from before encryption')
    fresh_database()
    raw_db = sqlite3.connect(Database.DB_FILE)
    raw_db.execute("INSERT INTO daily_log (date, fatigue, sleep_hours, note) VALUES (?, 6, 8.0, ?)", (today, SECRET))
    raw_db.execute("INSERT INTO expenses (date, category, amount) VALUES (?, 'transport', 12.5)", (today,))
    raw_db.commit()
    raw_db.close()
    encryption.use_key_file()
    row = Database.get_day('daily_log', today)
    check('old plain values are encrypted in place at the first start',
          isinstance(raw('SELECT fatigue FROM daily_log')[0][0], bytes)
          and isinstance(raw('SELECT amount FROM expenses')[0][0], bytes))
    check('... and read back unchanged', row['fatigue'] == 6 and row['sleep_hours'] == 8.0 and row['note'] == SECRET
          and Database.get_rows('expenses')[0]['amount'] == 12.5)
    check('nothing left to encrypt afterwards', Database.encrypt_existing() == 0)

    print('lost key')
    folder = Database.DB_FILE.rsplit(os.sep, 1)[0]
    Database.set(lang='ca')
    os.remove(encryption.KEY_FILE)                      # the key is gone, the data is still there
    check('scripts refuse a database encrypted with another key (nothing touched)',
          raises(encryption.use_key_file, RuntimeError) and raw('SELECT count(*) FROM daily_log')[0][0] == 1)
    status = encryption._activate(os.urandom(32), on_mismatch='quarantine')   # the app with another key
    locked = glob.glob(os.path.join(folder, 'data.db1.locked-*'))
    check(f'the app moves the unreadable records aside ({status}) and starts fresh',
          status == 'reset' and len(locked) == 1 and not Database.has_personal_data())
    check('settings and consents are kept', Database.get_lang() == 'ca')
    Database.save_day('daily_log', today, fatigue=3)
    check('new records work with the new key', Database.get_day('daily_log', today)['fatigue'] == 3)
    check('the locked copy still has the old encrypted records',
          sqlite3.connect(locked[0]).execute('SELECT count(*) FROM daily_log').fetchone()[0] == 1)

    print('new key over an empty database')
    fresh_database()
    encryption.use_key_file()
    os.remove(encryption.KEY_FILE)
    check('no health data: another key simply replaces the old one', encryption.use_key_file() == 'new')
    Database.save_day('daily_log', today, fatigue=4)
    Database.set_cipher(None)
    check('... and the key check follows it (next start: "ok", data readable)',
          encryption.use_key_file() == 'ok' and Database.get_day('daily_log', today)['fatigue'] == 4)

    print('the app key in the secure storage')
    import flet_secure_storage
    real = flet_secure_storage.SecureStorage
    flet_secure_storage.SecureStorage = FakeSecureStorage
    try:
        fresh_database()
        FakeSecureStorage.store, FakeSecureStorage.broken = {}, False
        check('first launch: key created and stored', asyncio.run(encryption.load_key()) == 'new'
              and len(FakeSecureStorage.store) == 1 and not os.path.exists(encryption.KEY_FILE))
        name_a = next(iter(FakeSecureStorage.store))
        Database.save_day('daily_log', today, fatigue=8)
        Database.set_cipher(None)
        check('next launch: same key from the storage, data readable',
              asyncio.run(encryption.load_key()) == 'ok' and Database.get_day('daily_log', today)['fatigue'] == 8)
        Database.set_cipher(None)
        encryption.use_key_file(reset_personal_data=True)                 # a script with its own key file
        Database.save_day('daily_log', today, fatigue=2)
        Database.set_cipher(None)
        check("a script's key file is moved into the storage and deleted",
              asyncio.run(encryption.load_key()) == 'ok' and not os.path.exists(encryption.KEY_FILE)
              and Database.get_day('daily_log', today)['fatigue'] == 2)
        Database.set_cipher(None)
        db_a = Database.DB_FILE
        fresh_database()                                    # a second database on the same machine
        asyncio.run(encryption.load_key())
        Database.save_day('daily_log', today, fatigue=9)
        check('each database has its own key entry (none overwrites another)',
              len(FakeSecureStorage.store) == 2 and name_a in FakeSecureStorage.store)
        Database.set_cipher(None)
        Database.DB_FILE = db_a
        check('... and the first one still opens with its key',
              asyncio.run(encryption.load_key()) == 'ok' and Database.get_day('daily_log', today)['fatigue'] == 2)
        Database.set_cipher(None)
        encryption.KEY_FILE = os.path.join(os.path.dirname(db_a), '.db_key')
        FakeSecureStorage.broken = True
        check('storage silent with encrypted data -> no new key, nothing moved (asks to restart)',
              raises(lambda: asyncio.run(encryption.load_key()), KeyUnavailableError)
              and raw('SELECT count(*) FROM daily_log')[0][0] == 1 and not os.path.exists(encryption.KEY_FILE))
        fresh_database()
        check('no secure storage on a fresh install (desktop without keyring) -> key file fallback',
              asyncio.run(encryption.load_key()) == 'new' and os.path.exists(encryption.KEY_FILE)
              and oct(os.stat(encryption.KEY_FILE).st_mode & 0o777) == '0o600')
    finally:
        flet_secure_storage.SecureStorage = real
        FakeSecureStorage.broken = False

    print('speed')
    fresh_database()
    encryption.use_key_file()
    from app.prediction import service
    d0 = datetime.date(2026, 1, 1)
    for i in range(365):
        Database.save_day('daily_log', (d0 + datetime.timedelta(days=i)).isoformat(), fatigue=1 + i % 9,
                          sleep_hours=7.5, stress=i % 10, activity=i % 4)
    for i in range(0, 365, 30):
        service.refresh(d0 + datetime.timedelta(days=i))
    service.refresh(d0 + datetime.timedelta(days=364))
    runs = []
    for _ in range(10):
        t0 = time.perf_counter()
        service.refresh(d0 + datetime.timedelta(days=364))
        runs.append(time.perf_counter() - t0)
    ms = sorted(runs)[len(runs) // 2] * 1000
    check(f'prediction refresh with a year of encrypted data: {ms:.1f} ms (median, this laptop)', ms < 150)
    t0 = time.perf_counter()
    for i in range(20):
        Database.save_day('daily_log', (d0 + datetime.timedelta(days=i)).isoformat(), fatigue=5, sleep_hours=7)
    ms = (time.perf_counter() - t0) / 20 * 1000
    check(f'one daily-log save (encrypt + write): {ms:.1f} ms', ms < 50)
    print('all checks passed')


if __name__ == '__main__':
    main()
