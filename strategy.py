
import pandas as pd


def to_number(value, default=0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def analyze_markets(markets):
    rows = []

    for market in markets:
        yes_bid = to_number(market.get("yes_bid"))
        yes_ask = to_number(market.get("yes_ask"))
        volume = to_number(market.get("volume"))
        open_interest = to_number(market.get("open_interest"))

        if yes_bid <= 0 or yes_ask <= 0:
            continue

        if yes_ask < yes_bid:
            continue

        midpoint = (yes_bid + yes_ask) / 2
        spread = yes_ask - yes_bid

        rows.append({
            "ticker": market.get("ticker", ""),
            "title": market.get("title", "Untitled market"),
            "yes_bid_cents": yes_bid,
            "yes_ask_cents": yes_ask,
            "implied_yes_probability": midpoint / 100,
            "spread_cents": spread,
            "volume": volume,
            "open_interest": open_interest,
            "close_time": market.get("close_time", ""),
        })

    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame(rows)

    volume_rank = df["volume"].rank(pct=True)
    spread_rank = df["spread_cents"].rank(
        pct=True,
        ascending=False
    )

    df["research_score"] = (
        volume_rank * 50 + spread_rank * 50
    ).round(1)

    return df.sort_values(
        "research_score",
        ascending=False
    )
