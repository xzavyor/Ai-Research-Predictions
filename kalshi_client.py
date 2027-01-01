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


def get_market(market_ticker):
    if not market_ticker:
        raise ValueError("Market ticker is required")
    url = f"{BASE_URL}/markets/{market_ticker}"
    return _get_json(url).get("market", {})


def get_market_history(market_ticker, limit=500, period_interval=60):
    """Fetch candlesticks using the market's actual series ticker."""
    market = get_market(market_ticker)
    series_ticker = market.get("series_ticker")
    if not series_ticker:
        raise ValueError(f"No series ticker available for {market_ticker}")
    url = f"{BASE_URL}/series/{series_ticker}/markets/{market_ticker}/candlesticks"
    params = {
        "limit": min(max(int(limit), 1), 1000),
        "period_interval": int(period_interval),
    }
    return _get_json(url, params=params)
