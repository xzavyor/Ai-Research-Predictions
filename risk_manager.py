
STARTING_BALANCE_CENTS = 100_000  # $1,000 paper balance

MAX_TRADE_CENTS = 5_000           # $50 maximum per trade
MAX_EXPOSURE_CENTS = 20_000       # $200 maximum total exposure
MAX_CONTRACTS = 50


def calculate_exposure(trades):
    exposure = 0

    for trade in trades:
        trade_id, ticker, side, price, contracts, status, result, created = trade

        if status == "OPEN":
            exposure += price * contracts

    return exposure


def check_trade(price_cents, contracts, trades):
    if price_cents < 1 or price_cents > 99:
        return False, "Invalid contract price."

    if contracts < 1 or contracts > MAX_CONTRACTS:
        return False, "Contract limit exceeded."

    trade_cost = price_cents * contracts

    if trade_cost > MAX_TRADE_CENTS:
        return False, "Trade exceeds the $50 paper-trading limit."

    current_exposure = calculate_exposure(trades)

    if current_exposure + trade_cost > MAX_EXPOSURE_CENTS:
        return False, "Total open exposure would exceed $200."

    return True, "Trade passed risk checks."


def get_available_balance(trades):
    exposure = calculate_exposure(trades)

    return max(
        0,
        STARTING_BALANCE_CENTS - exposure
    )
