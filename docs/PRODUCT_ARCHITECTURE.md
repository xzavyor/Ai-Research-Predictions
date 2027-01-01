# AI Research Predictions — product architecture

## Product goal

A sports-market research terminal that helps users understand event markets, compare available bookmaker pricing, maintain research notes and review what the evidence supports. It is not a sportsbook or an automated wagering service.

## Current application

- Sports Board: sport directory, event list, bookmaker price references, no-vig average consensus, best quote per outcome, book coverage and provider timestamps.
- Overview: account and portfolio command center.
- Discover: direct links to publishers, official leagues and search pages; no publisher scraping.
- Research Lab: user-authored notes and reference URLs; optional AI organizes user notes but does not open links or ingest copyrighted articles.
- Watchlist and History: private account-scoped storage.
- Practice Portfolio: simulated positions with deterministic database risk controls.
- Sources & Permissions: source registry with approved, link-only and disabled sources.
- Settings: account, provider setup, scheduler and privacy status.

## Data architecture

Supabase Auth provides verified email/password accounts. Postgres stores private user data, normalized odds events, server-only quote snapshots, derived consensus history, provider status and job logs. RLS protects user-owned rows. Public app access to raw bookmaker quote snapshots is revoked; the UI receives only product display/derived values and event metadata. API credentials stay in Edge Function Secrets.

The The Odds API provider key is THE_ODDS_API_KEY. A Supabase Cron job invokes the Edge Function every two hours. Each run calls one endpoint with one US region and one market, expected to cost one credit. The UI polls the database every 60 seconds while the Sports Board is open. If the secret is absent, the worker records a setup status and makes no provider request.

The current free provider plan lists 500 credits/month. Two-hour polling is approximately 360 requests in 30 days, leaving room for retries and tests. This is not WebSocket streaming or second-by-second real time.

## Market-consensus baseline

For each bookmaker head-to-head market, the collector:
1. Converts American odds to raw implied probability.
2. Normalizes each bookmaker's two-sided probabilities to remove overround.
3. Averages normalized bookmaker probabilities by outcome.
4. Records book count and the best quoted American line/bookmaker.
5. Stores historical snapshots for line movement and future evaluation.

This is labeled market consensus. It is not an independent model prediction, calibrated win probability, positive expected value or bet instruction. A separate prediction model requires licensed historical outcomes, event/team/player data and injury/lineup sources, point-in-time snapshots, feature versioning, leakage-safe training, out-of-sample calibration, a prospective paper track record and independent review.

## Source rights and restrictions

See SOURCE_RIGHTS_MATRIX.md. The current enabled market-data source is The Odds API under its published commercial display/derived-data terms. Raw feed resale is prohibited. ESPN, TikTok and other publisher pages remain link-only. SportScore server-side requests returned HTTP 403 in an integration test, so the background collector is not using it. Kalshi and Polymarket ingestion remain disabled pending written product-specific permissions and legal review.

## AI research boundaries

The optional AI assistant processes user-authored notes only. It cannot fetch or read added links. It must not invent source claims, injuries, statistics, odds, probabilities, expected return or betting instructions. It can structure uncertainty and counterpoints. No Kalshi market data or raw sportsbook feed is sent to the AI path.

## Authentication and practice risk

Supabase Auth supports email/password, confirmation and reset. The practice ledger enforces $1,000 simulated starting balance, $50 per position, $200 open exposure and 50 contracts. No live account connection or wager placement exists.

## Uptime and operational constraints

The agent is scheduled, but uptime depends on Supabase project status, Edge Function quotas, provider availability, API plan limits and valid secrets. The Streamlit view polls stored data; it does not need a manual refresh while the page is active. The free plan's collector runs every two hours, not continuously. Production requires uptime SLAs, alerting, backup/restore tests, security testing, provider agreements and incident response.
