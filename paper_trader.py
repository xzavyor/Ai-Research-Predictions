"""Paper-trade ledger with Supabase Postgres for signed-in users.

SQLite is retained for automated tests and local development only. Hosted app
calls pass the authenticated Supabase client; Postgres RLS enforces ownership.
"""
import sqlite3
from datetime import datetime, timezone

from risk_manager import check_trade

DB_NAME = "paper_trades.db"
MAX_CONTRACTS = 50
COLUMNS = ("id", "ticker", "side", "entry_price", "contracts", "status", "result", "created_at")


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
                created_at TEXT NOT NULL,
                user_id TEXT NOT NULL DEFAULT 'legacy-owner'
            )
        """)
        columns = {row[1] for row in db.execute("PRAGMA table_info(trades)").fetchall()}
        if "user_id" not in columns:
            db.execute("ALTER TABLE trades ADD COLUMN user_id TEXT NOT NULL DEFAULT 'legacy-owner'")
        db.execute("CREATE INDEX IF NOT EXISTS idx_trades_user_id ON trades(user_id)")


def _validate_position(ticker, side, price_cents, contracts):
    if not ticker or not str(ticker).strip():
        raise ValueError("Market ticker is required")
    if side not in ("YES", "NO"):
        raise ValueError("Side must be YES or NO")
    try:
        numeric_price = float(price_cents)
        numeric_contracts = int(contracts)
    except (TypeError, ValueError):
        raise ValueError("Enter a valid whole-cent price and contract count")
    if not numeric_price.is_integer() or not 1 <= numeric_price <= 99:
        raise ValueError("Price must be a whole-cent value from 1 to 99")
    if numeric_contracts != contracts or not 1 <= numeric_contracts <= MAX_CONTRACTS:
        raise ValueError(f"Contracts must be a whole number from 1 to {MAX_CONTRACTS}")
    return int(numeric_price), numeric_contracts



def _rpc_error_message(error):
    """Map known database validation errors to safe, readable UI messages."""
    message = str(getattr(error, "message", "") or error)
    known = (
        "Authentication required",
        "This position exceeds the $50 practice limit",
        "This position would exceed the $200 total open practice exposure limit",
        "Not enough simulated practice balance",
        "Maximum 50 practice contracts",
        "Price must be between 1 and 99 cents",
        "Side must be YES or NO",
        "Trade not found",
        "Trade is already settled",
        "Outcome must be YES or NO",
        "Enter a valid event or market label",
    )
    for item in known:
        if item.lower() in message.lower():
            return item
    return "The practice action could not be completed. Refresh the page and try again."


def _rpc_scalar(value):
    """Normalize scalar PostgREST RPC results across supported response shapes."""
    if isinstance(value, list):
        if not value:
            return None
        value = value[0]
    if isinstance(value, dict):
        if not value:
            return None
        return next(iter(value.values()))
    return value


def get_trades(user_id="local", client=None):
    if client is not None:
        response = (
            client.table("paper_trades")
            .select("id,ticker,side,entry_price,contracts,status,result,created_at")
            .eq("user_id", str(user_id))
            .order("id", desc=True)
            .execute()
        )
        return [tuple(row.get(column) for column in COLUMNS) for row in (response.data or [])]
    with connect() as db:
        return db.execute(
            """SELECT id, ticker, side, entry_price, contracts, status, result, created_at
               FROM trades WHERE user_id = ? ORDER BY id DESC""",
            (user_id,),
        ).fetchall()


def open_trade(ticker, side, price_cents, contracts=1, user_id="local", client=None):
    price_cents, contracts = _validate_position(ticker, side, price_cents, contracts)
    existing = get_trades(user_id, client=client)
    allowed, reason = check_trade(price_cents, contracts, existing)
    if not allowed:
        raise ValueError(reason)
    if client is not None:
        try:
            response = client.rpc("open_practice_trade", {
                "p_ticker": str(ticker).strip(),
                "p_side": side,
                "p_price_cents": price_cents,
                "p_contracts": contracts,
            }).execute()
            trade_id = _rpc_scalar(response.data)
            if trade_id is None:
                raise ValueError("The database did not confirm the practice position.")
            return int(trade_id)
        except ValueError:
            raise
        except Exception as error:
            raise ValueError(_rpc_error_message(error)) from error
    with connect() as db:
        cursor = db.execute("""
            INSERT INTO trades
            (ticker, side, entry_price, contracts, created_at, user_id)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            str(ticker).strip(), side, price_cents, contracts,
            datetime.now(timezone.utc).isoformat(), user_id,
        ))
        return cursor.lastrowid


def settle_trade(trade_id, outcome, user_id="local", client=None):
    if outcome not in ("YES", "NO"):
        raise ValueError("Outcome must be YES or NO")
    if client is not None:
        try:
            response = client.rpc("settle_practice_trade", {
                "p_trade_id": int(trade_id),
                "p_outcome": outcome,
            }).execute()
            result = _rpc_scalar(response.data)
            if result is None:
                raise ValueError("Trade not found or could not be settled.")
            return int(result)
        except ValueError:
            raise
        except Exception as error:
            raise ValueError(_rpc_error_message(error)) from error
    with connect() as db:
        trade = db.execute("""
            SELECT side, entry_price, contracts, status
            FROM trades WHERE id = ? AND user_id = ?
        """, (trade_id, user_id)).fetchone()
        if not trade:
            raise ValueError("Trade not found")
        side, price, contracts, status = trade
        if status != "OPEN":
            raise ValueError("Trade is already settled")
        profit = (contracts * 100 if side == outcome else 0) - contracts * price
        db.execute("""
            UPDATE trades SET status = 'SETTLED', result = ?
            WHERE id = ? AND user_id = ? AND status = 'OPEN'
        """, (profit, trade_id, user_id))
        return profit


initialize_database()
