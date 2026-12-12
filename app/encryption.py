"""Encryption at rest of the patient's health data (GDPR special category; CLAUDE.md 8.6 and 8.7).

What is encrypted: every value of the personal tables (Database.PERSONAL_TABLES: daily log, predictions,
weather of the city, expenses, aids, EQ-5D) except the row key and the dates used to sort and filter
(Database.PLAIN_COLUMNS). A copied database file shows on which days there is a record, not what it says.
The settings (language, city, units) and the consent history stay readable: they are needed before the
key can be read (first screens), and they are not health data.

How: AES-256-GCM, authenticated (a modified value is detected, never silently read), with a random
96-bit nonce per value and "table.column" as associated data (a value moved to another column does not
decrypt). Values are JSON-encoded first, so numbers and texts come back with their type, and stored as
BLOB b'E1' + nonce + ciphertext. NULL stays NULL (an unanswered question).

The key: 32 random bytes created on the first launch, kept in the platform's secure storage
(flet-secure-storage: Android Keystore, iOS / macOS Keychain, Windows Credential Manager, Linux
libsecret), never inside the database. A database without the key cannot be read. Scripts and tests,
which have no Flet page, use a key file next to the database instead (KEY_FILE, development only): the
next time the app starts it moves that key into the secure storage and deletes the file.

    status = await load_key()          # in main(), before any health data is read: 'ok', 'new' or 'reset'
    use_key_file()                     # scripts and tests
"""
import asyncio
import base64
import datetime
import json
import logging
import os
import sqlite3
import uuid

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import DATA_DIR

PREFIX = b'E1'                     # format version of an encrypted value
NONCE_BYTES = 12
KEY_NAME = 'demamillor_db_key_v1'  # entry in the secure storage, + '.' + the database's own random id
KEY_FILE = os.path.join(DATA_DIR, '.db_key')
STORAGE_TIMEOUT = 10               # seconds for each secure storage call
CANARY_CONTEXT = 'logged.key_check'


class DecryptionError(ValueError):
    """A value could not be decrypted: wrong key, or the stored value was modified."""


class KeyUnavailableError(RuntimeError):
    """The secure storage did not answer while the database already holds encrypted data. Nothing is
    created or moved (a new key would make the data unreadable): the app asks to restart."""


class Cipher:
    """AES-256-GCM for single database values."""

    def __init__(self, key):
        if len(key) != 32:
            raise ValueError('the key must be 32 bytes (AES-256)')
        self._aes = AESGCM(key)

    @classmethod
    def generate(cls):
        return cls(AESGCM.generate_key(bit_length=256))

    @staticmethod
    def is_sealed(value):
        return isinstance(value, bytes) and value.startswith(PREFIX)

    def encrypt(self, value, context):
        """Python value (int, float, str, bool, list, dict) -> BLOB. `context` is 'table.column'."""
        nonce = os.urandom(NONCE_BYTES)
        data = json.dumps(value, separators=(',', ':'), ensure_ascii=False).encode()
        return PREFIX + nonce + self._aes.encrypt(nonce, data, context.encode())

    def decrypt(self, blob, context):
        """BLOB -> Python value. A value that is not encrypted (written before encryption existed) is
        returned as it is; Database.encrypt_existing() encrypts those once."""
        if not self.is_sealed(blob):
            return blob
        nonce = blob[len(PREFIX):len(PREFIX) + NONCE_BYTES]
        try:
            data = self._aes.decrypt(nonce, blob[len(PREFIX) + NONCE_BYTES:], context.encode())
        except InvalidTag:
            raise DecryptionError(f'cannot decrypt {context}: wrong key or modified value') from None
        return json.loads(data)


def _encode_key(key):
    return base64.urlsafe_b64encode(key).decode()


def _decode_key(text):
    key = base64.urlsafe_b64decode(text.encode())
    if len(key) != 32:
        raise ValueError('stored key has the wrong length')
    return key


def _key_name():
    """One secure-storage entry per database, named by a random id kept in the database itself (not its
    path: on iOS the app's folder changes with updates). On a phone there is one database; on a developer's
    machine each database (FLET_APP_STORAGE_DATA=...) keeps its own key and none can overwrite another."""
    from app.db_manager import Database
    db_id = Database.get('db_id')
    if not db_id:
        db_id = uuid.uuid4().hex
        Database.set(db_id=db_id)
    return f'{KEY_NAME}.{db_id}'


def _read_key_file():
    if not os.path.exists(KEY_FILE):
        return None
    with open(KEY_FILE, encoding='utf-8') as f:
        return _decode_key(f.read().strip())


def _write_key_file(key):
    os.makedirs(os.path.dirname(KEY_FILE), exist_ok=True)
    fd = os.open(KEY_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)   # readable by the owner only
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(_encode_key(key))


# ------------------------------------------------------------------ key <-> database

def _activate(key, on_mismatch):
    """Give the key to the database and check it against what the database already holds.
    on_mismatch: 'quarantine' (the app) or 'raise' (scripts). Returns 'ok', 'new' or 'reset'."""
    from app.db_manager import Database          # here: db_manager imports this module
    cipher = Cipher(key)
    Database.set_cipher(cipher)
    canary = Database.get('key_check')
    status = 'ok'
    if canary is None:
        status = 'new'                            # first key of this database (or a database from before encryption)
    else:
        try:
            cipher.decrypt(canary, CANARY_CONTEXT)
        except DecryptionError:
            if Database.has_personal_data():
                if on_mismatch == 'raise':
                    Database.set_cipher(None)
                    raise RuntimeError(
                        f'{Database.DB_FILE} is encrypted with another key (the app keeps it in the secure '
                        'storage). Use another database (FLET_APP_STORAGE_DATA=...) or delete its personal data.')
                quarantine()
                status = 'reset'
            else:
                status = 'new'                    # no personal data: nothing is lost, the new key replaces the old
    if status != 'ok':
        Database.set(key_check=cipher.encrypt('ok', CANARY_CONTEXT))
    Database.encrypt_existing()                   # values written before encryption existed
    return status


def quarantine():
    """The database holds health data encrypted with a key that is gone (e.g. phone restored from a
    backup: the file comes back, the key does not). Copy the whole file aside (it could be opened again if
    the old key ever comes back) and empty the personal tables, keeping settings and consents."""
    from app.db_manager import Database
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    target = f'{Database.DB_FILE}.locked-{stamp}'
    src = sqlite3.connect(Database.DB_FILE)
    dst = sqlite3.connect(target)
    src.backup(dst)
    dst.close()
    src.close()
    Database.delete_personal_data()
    logging.warning('encryption key missing: unreadable health data moved to %s', target)
    return target


def use_key_file(reset_personal_data=False):
    """Scripts and tests (no Flet page, no secure storage): key from KEY_FILE, created if missing.
    reset_personal_data: empty the personal tables first (then any key fits)."""
    from app.db_manager import Database
    if reset_personal_data:
        Database.delete_personal_data()
    key = _read_key_file()
    if key is None:
        key = AESGCM.generate_key(bit_length=256)
        _write_key_file(key)
    return _activate(key, on_mismatch='raise')


async def load_key():
    """The app's key, from the secure storage (created on the first launch). Call it in main() before
    any health data is read. Returns 'ok', 'new' (first key of this database) or 'reset' (the old key was
    gone: unreadable records were moved aside, see quarantine()).

    A key file left by a script is newer than the stored key (scripts refuse to touch data encrypted
    with another key): it is moved into the secure storage and deleted. If the secure storage does not
    work (e.g. a Linux desktop without a keyring), the key stays in KEY_FILE and a warning is logged."""
    import flet_secure_storage as fss
    storage = fss.SecureStorage()
    name = _key_name()
    file_key = _read_key_file()
    try:
        if file_key is not None:
            await asyncio.wait_for(storage.set(name, _encode_key(file_key)), STORAGE_TIMEOUT)
            os.remove(KEY_FILE)
            key = file_key
        else:
            stored = await asyncio.wait_for(storage.get(name), STORAGE_TIMEOUT)
            if stored:
                key = _decode_key(stored)
            else:
                key = AESGCM.generate_key(bit_length=256)
                await asyncio.wait_for(storage.set(name, _encode_key(key)), STORAGE_TIMEOUT)
    except Exception as error:   # the secure storage did not answer
        from app.db_manager import Database
        if file_key is None and Database.get('key_check') is not None:
            # the key probably exists but could not be read now: never replace it
            raise KeyUnavailableError('the secure storage did not answer') from error
        # no secure storage on this machine (e.g. a Linux desktop without a keyring): development fallback
        logging.warning('secure storage not available: the database key is kept in %s', KEY_FILE)
        key = file_key or AESGCM.generate_key(bit_length=256)
        if file_key is None:
            _write_key_file(key)
    return _activate(key, on_mismatch='quarantine')
