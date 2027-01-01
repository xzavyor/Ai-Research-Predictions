"""Read-only client for Kalshi's public market-data API."""
import time

import requests

BASE_URL = "https://external-api.kalshi.com/trade-api/v2"
SESSION = requests.Session()
SESSION.headers.update({
    "Accept": "application/json",
    "User-Agent": "KalshiAIResearch/3.0",
})


def _get_json(url, params=None, timeout=30, retries=3):
    """GET JSON with bounded retries and respect for Retry-After."""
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
            retry_after = None
            response = getattr(error, "response", None)
            if response is not None:
                try:
                    retry_after = float(response.headers.get("Retry-After", ""))
                except (TypeError, ValueError):
                    retry_after = None
            delay = retry_after if retry_after is not None else min(0.75 * (2 ** attempt), 8)
            time.sleep(max(0.0, min(delay, 15.0)))
    raise last_error


def get_open_markets(limit=1000, max_pages=10):
    """Fetch open markets using bounded cursor pagination."""
    url = f"{BASE_URL}/markets"
    page_size = min(max(int(limit), 1), 1000)
    page_count = min(max(int(max_pages), 1), 50)
    markets = []
    cursor = None

    for _ in range(page_count):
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


def _best_level_price(levels, dollars=True):
    """Return the highest bid from ascending [price, quantity] levels in cents."""
    if not levels:
        return None
    try:
        value = float(levels[-1][0])
        return value * 100 if dollars else value
    except (TypeError, ValueError, IndexError):
        return None


def add_orderbook_quotes(markets, batch_size=100):
    """
    Fill missing YES bid/ask quotes from public order books.

    Kalshi publishes YES bids and NO bids. A YES ask is 100¢ minus the
    best (highest) NO bid. The batch endpoint supports at most 100 tickers.
    """
    batch_size = min(max(int(batch_size), 1), 100)
    enriched = [dict(market) for market in markets]
    url = f"{BASE_URL}/markets/orderbooks"

    for offset in range(0, len(enriched), batch_size):
        batch = enriched[offset:offset + batch_size]
        tickers = [str(market.get("ticker")) for market in batch if market.get("ticker")]
        if not tickers:
            continue

        data = _get_json(url, params={"tickers": ",".join(tickers)})
        books = data.get("orderbooks", [])
        books_by_ticker = {
            str(book.get("ticker")): book
            for book in books
            if isinstance(book, dict) and book.get("ticker")
        }

        for index, market in enumerate(batch):
            ticker = str(market.get("ticker") or "")
            book = books_by_ticker.get(ticker)
            if book is None and index < len(books):
                # Some compatible responses omit the ticker but preserve request order.
                candidate = books[index]
                if isinstance(candidate, dict) and not candidate.get("ticker"):
                    book = candidate
            if not book:
                continue

            orderbook = book.get("orderbook_fp") or book.get("orderbook") or {}
            yes_levels = orderbook.get("yes_dollars")
            no_levels = orderbook.get("no_dollars")
            prices_are_dollars = yes_levels is not None or no_levels is not None
            if prices_are_dollars:
                yes_levels = yes_levels or []
                no_levels = no_levels or []
            else:
                # Legacy orderbook schema uses integer cent levels.
                yes_levels = orderbook.get("yes") or []
                no_levels = orderbook.get("no") or []

            best_yes_bid = _best_level_price(yes_levels, dollars=prices_are_dollars)
            best_no_bid = _best_level_price(no_levels, dollars=prices_are_dollars)
            if best_yes_bid is None or best_no_bid is None:
                continue

            yes_bid = best_yes_bid
            yes_ask = 100.0 - best_no_bid
            if not (0 < yes_bid <= 99 and 1 <= yes_ask < 100 and yes_ask >= yes_bid):
                continue

            # Preserve only valid market-list quotes. Empty "0.0000" values
            # are common placeholders and must not block the order-book fallback.
            existing_bid = market.get("yes_bid_dollars")
            existing_ask = market.get("yes_ask_dollars")
            try:
                existing_bid_cents = float(existing_bid) * 100
                existing_ask_cents = float(existing_ask) * 100
                existing_is_valid = (
                    0 < existing_bid_cents <= 99
                    and 1 <= existing_ask_cents < 100
                    and existing_ask_cents >= existing_bid_cents
                )
            except (TypeError, ValueError):
                existing_is_valid = False

            if not existing_is_valid:
                market["yes_bid_dollars"] = f"{yes_bid / 100:.4f}"
                market["yes_ask_dollars"] = f"{yes_ask / 100:.4f}"

    return enriched


def get_market(market_ticker):
    if not market_ticker:
        raise ValueError("Market ticker is required")
    url = f"{BASE_URL}/markets/{market_ticker}"
    return _get_json(url).get("market", {})


def get_market_history(market_ticker, start_ts=None, end_ts=None, period_interval=60):
    """Fetch recent candlesticks. Timestamps are Unix seconds."""
    if period_interval not in (1, 60, 1440):
        raise ValueError("period_interval must be 1, 60, or 1440 minutes")
    end_ts = int(end_ts if end_ts is not None else time.time())
    start_ts = int(start_ts if start_ts is not None else end_ts - 7 * 24 * 60 * 60)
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
