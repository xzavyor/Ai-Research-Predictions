"""Transparent contract-cost and payout calculations for the practice planner."""


def contract_scenario(side, yes_bid_cents, yes_ask_cents, contracts, limit_price_cents=None):
    """Return cost, payout and P/L scenarios for buying YES or NO at the ask.

    A YES purchase uses the YES ask. A NO purchase uses 100 - YES bid,
    because YES/NO quotes are complementary. Fees and slippage are excluded.
    """
    if side not in ("YES", "NO"):
        raise ValueError("Side must be YES or NO")
    try:
        bid = float(yes_bid_cents)
        ask = float(yes_ask_cents)
        count = int(contracts)
    except (TypeError, ValueError):
        raise ValueError("Quotes and contract count must be numeric")
    if not (0 < bid <= 99 and 1 <= ask < 100 and ask >= bid):
        raise ValueError("YES bid and ask must be valid quotes with ask at or above bid")
    if count != contracts or count < 1:
        raise ValueError("Contracts must be a positive whole number")
    entry = int(round(ask if side == "YES" else 100 - bid)) if limit_price_cents is None else int(limit_price_cents)
    if limit_price_cents is not None and entry != limit_price_cents:
        raise ValueError("Limit price must be a whole-cent value")
    if not 1 <= entry <= 99:
        raise ValueError("Entry price must be from 1¢ to 99¢")
    cost = int(round(entry * count))
    payout = 100 * count
    return {
        "side": side, "entry_price_cents": entry, "contracts": count,
        "cost_cents": cost, "winning_payout_cents": payout,
        "max_profit_cents": payout - cost, "max_loss_cents": cost,
        "break_even_percent_before_fees": entry,
    }
