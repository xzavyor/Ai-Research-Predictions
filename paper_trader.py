"""SQLite-backed simulated positions. No exchange order functions exist here."""
import sqlite3
from datetime import datetime, timezone

DB_NAME = "paper_trades.db"
MAX_CONTRACTS = 50


def connect():
    db = sqlite3.connect(DB_NAME, timeout=10)
    db.execute("PRAGMA busy_timeout = 10000")
    return db


def initialize_database():
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT NOT NULL,
                side TEXT NOT NULL CHECK (side IN ('YES', 'NO')),
                entry_price REAL NOT NULL,
                contracts INTEGER NOT NULL,
                status TEXT DEFAULT 'OPEN' CHECK (status IN ('OPEN', 'SETTLED')),
                result REAL DEFAULT 0,
                created_at TEXT NOT NULL
            )
        """)


def open_trade(ticker, side, price_cents, contracts=1):
    if not ticker or not str(ticker).strip():
        raise ValueError("Market ticker is required")
    if side not in ("YES", "NO"):
        raise ValueError("Side must be YES or NO")
    if not isinstance(price_cents, (int, float)) or not 1 <= price_cents <= 99:
        raise ValueError("Price must be between 1 and 99 cents")
    if not isinstance(contracts, int) or not 1 <= contracts <= MAX_CONTRACTS:
        raise ValueError(f"Contracts must be between 1 and {MAX_CONTRACTS}")

    with connect() as db:
        cursor = db.execute("""
            INSERT INTO trades
            (ticker, side, entry_price, contracts, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            str(ticker).strip(),
            side,
            int(price_cents),
            contracts,
            datetime.now(timezone.utc).isoformat(),
        ))
        return cursor.lastrowid


def settle_trade(trade_id, outcome):
    if outcome not in ("YES", "NO"):
        raise ValueError("Outcome must be YES or NO")

    with connect() as db:
        trade = db.execute("""
            SELECT side, entry_price, contracts, status
            FROM trades
            WHERE id = ?
        """, (trade_id,)).fetchone()

        if not trade:
            raise ValueError("Trade not found")

        side, price, contracts, status = trade
        if status != "OPEN":
            raise ValueError("Trade is already settled")

        won = side == outcome
        payout = contracts * 100 if won else 0
        profit = payout - contracts * price

        db.execute("""
            UPDATE trades
            SET status = 'SETTLED', result = ?
            WHERE id = ?
        """, (profit, trade_id))
        return profit


def get_trades():
    with connect() as db:
        return db.execute("""
            SELECT * FROM trades ORDER BY id DESC
        """).fetchall()


initialize_database()
