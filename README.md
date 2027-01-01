# Kalshi AI — Research Desk

A beginner-friendly market research dashboard built with Streamlit. It reads public Kalshi market data, ranks markets by observable quote and activity quality, discovers recent news headlines, and lets people record simulated positions.

## What it does

- Loads open public markets using bounded cursor pagination.
- Retrieves two-sided quote information from market listings and uses a bounded batch order-book fallback when quotes are missing.
- Ranks markets using activity, depth, spread quality, and price balance.
- Shows market details, rule text when returned by the API, and recent hourly price history.
- Searches public Google News RSS headline results for an event or topic. This is headline discovery, not full-web research, AI fact-checking, or proof that a claim is true.
- Records YES/NO practice positions in local SQLite, applies conservative paper limits, tracks simulated P/L, and provides CSV backups.
- Includes automated tests and a GitHub Actions workflow.

## Safety and limitations

**Paper trading only.** The app has no Kalshi trading credentials, no order-entry endpoint, and no capability to place real orders. The paper-trading screen records hypothetical positions locally.

The research score is a transparent market-quality heuristic. It is not a forecast, a calibrated probability, or a recommendation to buy a contract. The news page retrieves headline metadata and links; it does not read every article, verify claims, measure source credibility, or generate AI conclusions. Simulated P/L excludes fees, slippage, and actual order-fill constraints.

Market-list quotes can be incomplete. When needed, the app checks up to 300 high-activity markets through the public batch order-book endpoint; rankings therefore include only markets for which both sides of the YES quote could be validated.

Paper positions are stored in a local SQLite file in the app environment. A separate persistent cloud database is not configured. Download the CSV backup regularly; do not assume the app's local file is a permanent archive.

## Run locally

Requires Python 3.10 or newer.

    python -m venv .venv
    # macOS/Linux:
    source .venv/bin/activate
    # Windows PowerShell:
    # .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    streamlit run app.py

No API key is needed for the public read-only market-data endpoints or public RSS headline search.

## Tests

    python -m compileall -q .
    python -m unittest discover -s tests -v

## Deploy

Deploy this repository with Streamlit Community Cloud and set the main file to app.py. The theme is configured in .streamlit/config.toml. No secrets are required for the current features.
