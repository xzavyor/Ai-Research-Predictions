"""Transparent market-quality ranking; this is not a probability or prediction model."""
from datetime import datetime, timezone

import pandas as pd


def to_number(value, default=0.0):
    try:
        number = float(value)
        return number if pd.notna(number) else default
    except (TypeError, ValueError):
        return default


def _market_price_cents(market, legacy_key, dollars_key):
    """Read current Kalshi fixed-point dollar quotes or legacy cent quotes."""
    if market.get(dollars_key) not in (None, ""):
        return to_number(market.get(dollars_key)) * 100
    return to_number(market.get(legacy_key), default=float("nan"))


def _percentile(series, ascending=True):
    if len(series) <= 1:
        return pd.Series([50.0] * len(series), index=series.index)
    return series.rank(pct=True, method="average", ascending=ascending) * 100


def analyze_markets(markets):
    """Rank valid markets by observable activity and quote quality."""
    rows = []
    for market in markets:
        bid = _market_price_cents(market, "yes_bid", "yes_bid_dollars")
        ask = _market_price_cents(market, "yes_ask", "yes_ask_dollars")
        if not (pd.notna(bid) and pd.notna(ask) and 0 < bid <= 99 and 1 <= ask < 100 and ask >= bid):
            continue

        volume = max(0.0, to_number(market.get("volume_fp", market.get("volume"))))
        volume_24h = max(0.0, to_number(market.get("volume_24h_fp", market.get("volume_24h"))))
        open_interest = max(0.0, to_number(market.get("open_interest_fp", market.get("open_interest"))))
        liquidity = max(0.0, to_number(market.get("liquidity_dollars", market.get("liquidity"))))
        midpoint = (bid + ask) / 2
        spread = ask - bid

        close_time = market.get("close_time") or market.get("expiration_time") or ""
        hours_to_close = None
        if close_time:
            try:
                parsed = datetime.fromisoformat(str(close_time).replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=timezone.utc)
                hours_to_close = (parsed - datetime.now(timezone.utc)).total_seconds() / 3600
            except (TypeError, ValueError):
                pass

        rows.append({
            "ticker": market.get("ticker", ""),
            "title": market.get("title", "Untitled market"),
            "yes_bid_cents": bid,
            "yes_ask_cents": ask,
            "midpoint_cents": round(midpoint, 2),
            "implied_yes_probability": round(midpoint / 100, 4),
            "spread_cents": round(spread, 2),
            "volume": volume,
            "volume_24h": volume_24h,
            "open_interest": open_interest,
            "liquidity": liquidity,
            "close_time": close_time,
            "hours_to_close": round(hours_to_close, 1) if hours_to_close is not None else None,
        })

    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame(rows)
    # Rank-based components avoid mixing dollars/contracts/cents directly.
    activity = (_percentile(df["volume_24h"]) * 0.6 +
                _percentile(df["volume"]) * 0.4)
    depth = (_percentile(df["open_interest"]) * 0.5 +
             _percentile(df["liquidity"]) * 0.5)
    quote_quality = _percentile(df["spread_cents"], ascending=False)
    # Avoid treating near-0¢/near-100¢ quotes as inherently attractive.
    price_balance = 100 - (df["midpoint_cents"] - 50).abs() * 2

    df["activity_score"] = activity.round(1)
    df["depth_score"] = depth.round(1)
    df["quote_quality_score"] = quote_quality.round(1)
    df["price_balance_score"] = price_balance.clip(0, 100).round(1)
    df["research_score"] = (
        activity * 0.35 + depth * 0.25 +
        quote_quality * 0.25 + price_balance.clip(0, 100) * 0.15
    ).round(1)
    df["research_note"] = df.apply(
        lambda row: (
            "Wide spread: execution may be costly" if row["spread_cents"] >= 8
            else "Low recent activity" if row["volume_24h"] == 0
            else "Research candidate; verify event details and sources"
        ), axis=1
    )
    return df.sort_values(
        ["research_score", "volume_24h"], ascending=[False, False]
    ).reset_index(drop=True)
