"""Free account authentication for the Kalshi AI prototype.

Passwords are stored as PBKDF2-HMAC-SHA256 hashes with unique random salts.
This local SQLite implementation is an early-access prototype, not a
production identity platform.
"""
import hashlib
import hmac
import re
import secrets
import sqlite3
import uuid

DB_NAME = "paper_trades.db"
ITERATIONS = 310_000


def _connect():
    db = sqlite3.connect(DB_NAME, timeout=10)
    db.execute("PRAGMA busy_timeout = 10000")
    return db


def initialize_accounts():
    with _connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_salt TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)


def _normalise_email(email):
    value = (email or "").strip().lower()
    if len(value) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
        raise ValueError("Enter a valid email address.")
    return value


def _password_hash(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), ITERATIONS
    ).hex()


def create_user(email, password):
    email = _normalise_email(email)
    if not isinstance(password, str) or len(password) < 12:
        raise ValueError("Use a password with at least 12 characters.")
    if len(password) > 1024:
        raise ValueError("Password is too long.")
    salt = secrets.token_hex(16)
    password_hash = _password_hash(password, salt)
    user_id = str(uuid.uuid4())
    try:
        with _connect() as db:
            db.execute(
                "INSERT INTO users (user_id, email, password_salt, password_hash) VALUES (?, ?, ?, ?)",
                (user_id, email, salt, password_hash),
            )
    except sqlite3.IntegrityError:
        raise ValueError("An account with that email already exists. Sign in instead.")
    return {"user_id": user_id, "email": email}


def authenticate_user(email, password):
    try:
        email = _normalise_email(email)
    except ValueError:
        return None
    if not isinstance(password, str) or not password or len(password) > 1024:
        return None
    with _connect() as db:
        row = db.execute(
            "SELECT user_id, email, password_salt, password_hash FROM users WHERE email = ?",
            (email,),
        ).fetchone()
    if row is None:
        return None
    user_id, stored_email, salt, expected_hash = row
    actual_hash = _password_hash(password, salt)
    if not hmac.compare_digest(actual_hash, expected_hash):
        return None
    return {"user_id": user_id, "email": stored_email}


initialize_accounts()
