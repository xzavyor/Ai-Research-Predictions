# Kalshi AI — Research & Paper Trading

A read-only Kalshi market research dashboard with simulated positions. Built with Streamlit, pandas and the public Kalshi Trade API.

## Features

- Retrieves open public markets using bounded cursor pagination.
- Ranks markets using observable activity, open interest/liquidity, bid/ask spread quality and price balance.
- Shows score components and plain-language research notes.
- Simulates YES/NO positions in SQLite; supports manual settlement and performance tracking.
- Enforces paper risk limits: $50 maximum entry cost per position, $200 total open exposure and 50 contracts maximum.
- Includes unit tests and a GitHub Actions test workflow.

## Run locally

Requires Python 3.10 or newer.

```bash
python -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows PowerShell:
# .venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

The app uses the public Kalshi market data API. No API key is required for these read-only public endpoints. Paper positions are stored in `paper_trades.db` in the app's working directory.

## Tests

```bash
python -m unittest discover -s tests -v
```

## Deploy

Deploy the repository with Streamlit Community Cloud and set the app entry point to `app.py`. No secrets are required for the current read-only data integration.

## Research limitations and safety

The research score is a transparent heuristic for comparing market data quality. It is **not** a forecast, calibrated probability, or recommendation to buy a contract. It does not autonomously browse all news sources or verify event claims. Read each market's official rules and verify important information independently.

This project is paper-trading only. It contains no real-money order placement, no trading credentials, and no automatic execution. Simulated performance does not establish an edge or guarantee future results. Keep the simulator separate from any real-money account.
