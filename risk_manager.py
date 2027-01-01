"""Conservative limits for simulated paper positions only."""

STARTING_BALANCE_CENTS = 100_000  # $1,000 practice balance
MAX_TRADE_CENTS = 5_000           # $50 maximum simulated entry cost
MAX_EXPOSURE_CENTS = 20_000       # $200 maximum total open exposure
MAX_CONTRACTS = 50


def calculate_exposure(trades):
    """Total entry cost tied up in currently open positions."""
    exposure = 0
    for trade in trades:
        _, _, _, price, contracts, status, _, _ = trade
        if status == "OPEN":
            exposure += int(price * contracts)
    return exposure


def get_available_balance(trades):
    """Starting practice balance + realized simulated P/L - open exposure."""
    realized_pnl = 0
    for trade in trades:
        _, _, _, _, _, status, result, _ = trade
        if status == "SETTLED" and result is not None:
            try:
                realized_pnl += int(float(result))
            except (TypeError, ValueError):
                continue

    return max(0, STARTING_BALANCE_CENTS + realized_pnl - calculate_exposure(trades))


def check_trade(price_cents, contracts, trades):
    """Validate a proposed simulated position against every paper limit."""
    try:
        price_cents = int(price_cents)
        contracts = int(contracts)
    except (TypeError, ValueError):
        return False, "Enter a valid whole-cent price and contract count."

    if price_cents < 1 or price_cents > 99:
        return False, "Invalid contract price. It must be from 1¢ to 99¢."

    if contracts < 1 or contracts > MAX_CONTRACTS:
        return False, f"Contract limit exceeded. Maximum: {MAX_CONTRACTS}."

    trade_cost = price_cents * contracts
    if trade_cost > MAX_TRADE_CENTS:
        return False, "This position exceeds the $50 per-position practice limit."

    current_exposure = calculate_exposure(trades)
    if current_exposure + trade_cost > MAX_EXPOSURE_CENTS:
        return False, "This position would exceed the $200 total open-exposure limit."

    if trade_cost > get_available_balance(trades):
        return False, "Not enough simulated balance for this practice position."

    return True, "Position passed all paper-trading risk checks."
