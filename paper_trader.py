
import sqlite3
from datetime import datetime, timezone

DB_NAME = "paper_trades.db"


def connect():
    return sqlite3.connect(DB_NAME)


def initialize_database():
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT NOT NULL,
                side TEXT NOT NULL,
                entry_price REAL NOT NULL,
                contracts INTEGER NOT NULL,
                status TEXT DEFAULT 'OPEN',
                result REAL DEFAULT 0,
                created_at TEXT NOT NULL
            )
        """)


def open_trade(ticker, side, price_cents, contracts=1):
    if side not in ("YES", "NO"):
        raise ValueError("Side must be YES or NO")

    if not 1 <= price_cents <= 99:
        raise ValueError("Price must be between 1 and 99 cents")

    if contracts < 1:
        raise ValueError("Contracts must be at least 1")

    with connect() as db:
        cursor = db.execute("""
            INSERT INTO trades
            (ticker, side, entry_price, contracts, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            ticker,
            side,
            price_cents,
            contracts,
            datetime.now(timezone.utc).isoformat()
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
        cost = contracts * price
        profit = payout - cost

        db.execute("""
            UPDATE trades
            SET status = 'SETTLED', result = ?
            WHERE id = ?
        """, (profit, trade_id))

        return profit


def get_trades():
    with connect() as db:
        rows = db.execute("""
            SELECT * FROM trades ORDER BY id DESC
        """).fetchall()

    return rows


initialize_database()
