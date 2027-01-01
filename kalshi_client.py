
import requests

BASE_URL = "https://api.elections.kalshi.com/trade-api/v2"

SESSION = requests.Session()
SESSION.headers.update({
    "Accept": "application/json",
    "User-Agent": "KalshiAIResearch/1.0"
})


def get_open_markets(limit=1000):
    """Retrieve open Kalshi markets."""
    url = f"{BASE_URL}/markets"

    params = {
        "status": "open",
        "limit": limit
    }

    response = SESSION.get(
        url,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    data = response.json()
    return data.get("markets", [])


def get_market(market_ticker):
    """Retrieve an individual market."""
    url = f"{BASE_URL}/markets/{market_ticker}"

    response = SESSION.get(url, timeout=30)
    response.raise_for_status()

    return response.json().get("market", {})


def get_market_history(market_ticker, limit=500):
    """Retrieve historical market candlesticks."""
    url = (
        f"{BASE_URL}/series/"
        f"{market_ticker}/markets/{market_ticker}/candlesticks"
    )

    params = {"limit": limit}

    response = SESSION.get(
        url,
        params=params,
        timeout=30
    )

    response.raise_for_status()
    return response.json()
