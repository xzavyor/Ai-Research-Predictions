"""Public, read-only client for Kalshi market data."""
import time
import requests

BASE_URL = "https://api.elections.kalshi.com/trade-api/v2"
SESSION = requests.Session()
SESSION.headers.update({
    "Accept": "application/json",
    "User-Agent": "KalshiAIResearch/2.0",
})


def _get_json(url, params=None, timeout=30, retries=2):
    last_error = None
    for attempt in range(retries + 1):
        try:
            response = SESSION.get(url, params=params, timeout=timeout)
            if response.status_code == 429 or response.status_code >= 500:
                response.raise_for_status()
            response.raise_for_status()
            return response.json()
        except requests.RequestException as error:
            last_error = error
            if attempt >= retries:
                raise
            time.sleep(0.5 * (attempt + 1))
    raise last_error


def get_open_markets(limit=1000, max_pages=10):
    """Fetch open markets using the API cursor; bounded to avoid runaway calls."""
    url = f"{BASE_URL}/markets"
    page_size = min(max(int(limit), 1), 1000)
    max_pages = min(max(int(max_pages), 1), 50)
    markets = []
    cursor = None

    for _ in range(max_pages):
        params = {"status": "open", "limit": page_size}
        if cursor:
            params["cursor"] = cursor
        data = _get_json(url, params=params)
        batch = data.get("markets", [])
        markets.extend(batch)
        cursor = data.get("cursor")
        if not cursor or not batch:
            break
    return markets


def add_orderbook_quotes(markets, batch_size=100):
    """Fill missing top-of-book quotes from Kalshi's public batch orderbook API."""
    url = "https://external-api.kalshi.com/trade-api/v2/markets/orderbooks"
    enriched = [dict(market) for market in markets]
    for offset in range(0, len(enriched), batch_size):
        batch = enriched[offset:offset + batch_size]
        tickers = [market.get("ticker") for market in batch if market.get("ticker")]
        if not tickers:
            continue
        data = _get_json(url, params={"tickers": ",".join(tickers)})
        books = data.get("orderbooks", [])
        for market, book in zip(batch, books):
            orderbook = book.get("orderbook_fp") or book.get("orderbook") or {}
            yes_levels = orderbook.get("yes_dollars") or []
            no_levels = orderbook.get("no_dollars") or []
            if not yes_levels or not no_levels:
                continue
            try:
                best_yes_bid = float(yes_levels[-1][0])
                best_no_bid = float(no_levels[-1][0])
            except (TypeError, ValueError, IndexError):
                continue
            # A NO bid at X is the complementary YES ask at 1-X.
            market["yes_bid_dollars"] = f"{best_yes_bid:.4f}"
            market["yes_ask_dollars"] = f"{1.0 - best_no_bid:.4f}"
    return enriched


def get_market(market_ticker):
    if not market_ticker:
        raise ValueError("Market ticker is required")
    url = f"{BASE_URL}/markets/{market_ticker}"
    return _get_json(url).get("market", {})


def get_market_history(market_ticker, start_ts=None, end_ts=None, period_interval=60):
    """Fetch market candlesticks for a valid time range (timestamps are Unix seconds)."""
    if period_interval not in (1, 60, 1440):
        raise ValueError("period_interval must be 1, 60, or 1440 minutes")
    end_ts = int(end_ts if end_ts is not None else time.time())
    default_span = 7 * 24 * 60 * 60
    start_ts = int(start_ts if start_ts is not None else end_ts - default_span)
    if start_ts >= end_ts:
        raise ValueError("start_ts must be earlier than end_ts")
    periods = (end_ts - start_ts) / (period_interval * 60)
    if periods > 5000:
        raise ValueError("Requested range exceeds Kalshi's 5,000-candle limit")

    market = get_market(market_ticker)
    series_ticker = market.get("series_ticker")
    if not series_ticker:
        raise ValueError(f"No series ticker available for {market_ticker}")
    url = f"{BASE_URL}/series/{series_ticker}/markets/{market_ticker}/candlesticks"
    params = {
        "start_ts": start_ts,
        "end_ts": end_ts,
        "period_interval": period_interval,
    }
    return _get_json(url, params=params)
