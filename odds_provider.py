"""The Odds API adapter: normalizes licensed public odds into transparent baselines.

The API provider's published terms permit commercial UI display and derived values.
Keep the API key server-side. This module never places or routes wagers.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import requests

API_URL = "https://api.the-odds-api.com/v4/sports/upcoming/odds"
PROVIDER_NAME = "The Odds API"
PROVIDER_URL = "https://the-odds-api.com/"

SPORT_LABELS = {
    "americanfootball_nfl": "NFL",
    "americanfootball_ncaaf": "College Football",
    "basketball_nba": "NBA",
    "basketball_ncaab": "College Basketball",
    "baseball_mlb": "MLB",
    "icehockey_nhl": "NHL",
}


class OddsAPIError(RuntimeError):
    """Safe, user-facing error from the odds provider."""


def american_to_implied_probability(price: Any) -> float | None:
    """Convert American odds to an unadjusted implied probability."""
    try:
        value = float(price)
    except (TypeError, ValueError):
        return None
    if value == 0 or not (-100000 <= value <= 100000):
        return None
    if value > 0:
        return 100.0 / (value + 100.0)
    return abs(value) / (abs(value) + 100.0)


def american_to_decimal(price: Any) -> float | None:
    try:
        value = float(price)
    except (TypeError, ValueError):
        return None
    if value == 0 or not (-100000 <= value <= 100000):
        return None
    if value > 0:
        return 1.0 + value / 100.0
    return 1.0 + 100.0 / abs(value)


def decimal_to_american(decimal_price: float) -> int | None:
    try:
        decimal_price = float(decimal_price)
    except (TypeError, ValueError):
        return None
    if decimal_price <= 1.0:
        return None
    if decimal_price >= 2.0:
        return int(round((decimal_price - 1.0) * 100.0))
    return int(round(-100.0 / (decimal_price - 1.0)))


def _clean_name(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(value.split())[:180]


def devig_book_market(outcomes: list[dict[str, Any]]) -> dict[str, float]:
    """Normalize one bookmaker's implied probabilities to remove its overround."""
    raw: dict[str, float] = {}
    for outcome in outcomes:
        if not isinstance(outcome, dict):
            continue
        name = _clean_name(outcome.get("name"))
        probability = american_to_implied_probability(outcome.get("price"))
        if name and probability is not None:
            raw[name] = probability
    total = sum(raw.values())
    if total <= 0 or len(raw) < 2:
        return {}
    return {name: probability / total for name, probability in raw.items()}


def build_event_consensus(event: dict[str, Any]) -> dict[str, Any]:
    """Create a transparent no-vig average for one event's head-to-head market."""
    bookmakers = event.get("bookmakers")
    if not isinstance(bookmakers, list):
        bookmakers = []

    book_probabilities: list[dict[str, float]] = []
    book_lines: dict[str, list[dict[str, Any]]] = {}
    bookmaker_updates: list[str] = []

    for book in bookmakers:
        if not isinstance(book, dict):
            continue
        book_name = _clean_name(book.get("title") or book.get("key")) or "Unknown book"
        last_update = book.get("last_update")
        if isinstance(last_update, str) and last_update:
            bookmaker_updates.append(last_update)
        markets = book.get("markets")
        if not isinstance(markets, list):
            continue
        for market in markets:
            if not isinstance(market, dict) or market.get("key") != "h2h":
                continue
            outcomes = market.get("outcomes")
            if not isinstance(outcomes, list):
                continue
            normalized = devig_book_market(outcomes)
            if not normalized:
                continue
            book_probabilities.append(normalized)
            for outcome in outcomes:
                if not isinstance(outcome, dict):
                    continue
                name = _clean_name(outcome.get("name"))
                probability = american_to_implied_probability(outcome.get("price"))
                american = outcome.get("price")
                if name and probability is not None:
                    try:
                        price = int(american)
                    except (TypeError, ValueError, OverflowError):
                        continue
                    book_lines.setdefault(name, []).append({
                        "bookmaker": book_name,
                        "price_american": price,
                        "last_update": last_update,
                    })

    outcomes = sorted({name for book in book_probabilities for name in book})
    consensus: dict[str, float] = {}
    for name in outcomes:
        values = [book[name] for book in book_probabilities if name in book]
        if values:
            consensus[name] = sum(values) / len(values)
    total = sum(consensus.values())
    if total > 0:
        consensus = {name: probability / total for name, probability in consensus.items()}

    best_lines = {}
    for name, lines in book_lines.items():
        # American odds compare numerically: +115 is better than +110;
        # -105 is better than -115 for the same outcome.
        best = max(lines, key=lambda item: item["price_american"])
        best_lines[name] = best

    event_id = _clean_name(event.get("id"))
    sport_key = _clean_name(event.get("sport_key"))
    sport_title = _clean_name(event.get("sport_title"))
    home_team = _clean_name(event.get("home_team"))
    away_team = _clean_name(event.get("away_team"))
    commence_time = event.get("commence_time")
    event_url = PROVIDER_URL

    return {
        "event_id": event_id,
        "sport_key": sport_key,
        "sport_title": sport_title or SPORT_LABELS.get(sport_key, "Other"),
        "home_team": home_team,
        "away_team": away_team,
        "commence_time": commence_time if isinstance(commence_time, str) else None,
        "market_key": "h2h",
        "consensus_probability": consensus,
        "best_lines": best_lines,
        "books_count": len(book_probabilities),
        "bookmakers": bookmakers,
        "last_update": max(bookmaker_updates) if bookmaker_updates else None,
        "source": PROVIDER_NAME,
        "source_url": event_url,
    }


def normalize_upcoming_response(payload: Any) -> list[dict[str, Any]]:
    if not isinstance(payload, list):
        raise OddsAPIError("The odds provider returned an unexpected response format.")
    normalized = []
    for event in payload:
        if not isinstance(event, dict):
            continue
        item = build_event_consensus(event)
        if item["event_id"] and item["home_team"] and item["away_team"]:
            normalized.append(item)
    return normalized


def fetch_upcoming_odds(api_key: str, timeout: int = 15) -> dict[str, Any]:
    """Fetch the single upcoming-sports endpoint (one region × one market credit)."""
    key = str(api_key or "").strip()
    if not key:
        raise OddsAPIError("The Odds API key is not configured.")
    try:
        response = requests.get(
            API_URL,
            params={
                "regions": "us",
                "markets": "h2h",
                "oddsFormat": "american",
                "dateFormat": "iso",
                "apiKey": key,
            },
            headers={"Accept": "application/json", "User-Agent": "AIResearchPredictions/1.0"},
            timeout=timeout,
        )
    except requests.Timeout as error:
        raise OddsAPIError("The odds provider timed out. Cached data may still be available.") from error
    except requests.RequestException as error:
        raise OddsAPIError("The odds provider could not be reached.") from error

    if response.status_code == 401:
        raise OddsAPIError("The odds provider rejected the API key. Check the server-side secret.")
    if response.status_code == 429:
        raise OddsAPIError("The free API quota or rate limit was reached. The app will keep showing the last saved snapshot.")
    if response.status_code >= 500:
        raise OddsAPIError("The odds provider is temporarily unavailable.")
    if not response.ok:
        raise OddsAPIError(f"The odds provider returned HTTP {response.status_code}.")

    try:
        payload = response.json()
    except ValueError as error:
        raise OddsAPIError("The odds provider returned invalid JSON.") from error

    remaining = response.headers.get("x-requests-remaining")
    used = response.headers.get("x-requests-used")
    last_cost = response.headers.get("x-requests-last")

    def maybe_int(value):
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    return {
        "events": normalize_upcoming_response(payload),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "requests_remaining": maybe_int(remaining),
        "requests_used": maybe_int(used),
        "last_request_cost": maybe_int(last_cost),
        "source": PROVIDER_NAME,
        "source_url": PROVIDER_URL,
    }
