# AI Research Predictions — product architecture

## Product goal

A sports-market research terminal that helps users understand event markets, compare bookmaker pricing, maintain research notes and review what the evidence supports. It is not a sportsbook or an automated wagering service.

## Current application

- Sports Board: sport directory, sport-specific event lists, bookmaker price references, no-vig average consensus, best quote per outcome, book coverage, freshness labels and market-movement chart.
- Overview: account command center.
- Discover: direct links to publishers, official leagues and search pages; no publisher scraping.
- Research Lab: user-authored notes and reference URLs; optional AI organizes user notes but does not open links or ingest copyrighted articles.
- Watchlist and History: private account-scoped storage.
- Practice Portfolio: simulated positions with deterministic database risk controls.
- Sources & Permissions: source registry with approved, link-only and disabled sources.
- Settings: account, provider setup, scheduler and privacy status.

## Data architecture

Supabase Auth provides verified email/password accounts. Postgres stores private user data, normalized odds events, server-only quote snapshots, derived consensus history, provider status and job logs. RLS protects user-owned rows. Public app access to raw bookmaker quote snapshots is revoked; the UI receives only product display/derived values and event metadata. API credentials stay in Edge Function Secrets.

The The Odds API provider key is THE_ODDS_API_KEY. Supabase Cron invokes the Edge Function every two hours. Each run requests one sport-specific feed, one US region and one market. The agent rotates among eight leagues/sports, so each individual sport is refreshed roughly every 16 hours. The UI polls the database every 60 seconds while open and rejects event snapshots older than 18 hours from the main board. This avoids spending more than the free 500-credit monthly allowance, but it is not a live streaming service.

## Market-consensus baseline

For each bookmaker head-to-head market, the collector:
1. Converts American odds to raw implied probability.
2. Normalizes each bookmaker's two-sided probabilities to remove overround.
3. Averages normalized bookmaker probabilities by outcome.
4. Records book count and the best quoted American line/bookmaker.
5. Stores historical snapshots for line movement and future evaluation.

This is labeled market consensus. It is not an independent model prediction, calibrated win probability, positive expected value or bet instruction. A separate prediction model requires licensed historical outcomes, event/team/player data and injury/lineup sources, point-in-time snapshots, feature versioning, leakage-safe training, out-of-sample calibration, a prospective paper track record and independent review.

## Source rights and restrictions

See SOURCE_RIGHTS_MATRIX.md. The current enabled market-data source is The Odds API under its published commercial display/derived-data terms. Raw feed resale is prohibited. ESPN and TikTok pages remain link-only. The Polymarket US public data API does not require a key, but its App Terms restrict commercial redistribution and AI/ML training absent an express license. Kalshi and Polymarket ingestion remain disabled pending appropriate permissions and legal review.

## AI research boundaries

The optional AI assistant processes user-authored notes only. It cannot fetch or read added links. It must not invent source claims, injuries, statistics, odds, probabilities, expected return or betting instructions. It can structure uncertainty and counterpoints. No Kalshi market data or raw sportsbook feed is sent to the AI path.

## Authentication and practice risk

Supabase Auth supports email/password, confirmation and reset. The practice ledger enforces $1,000 simulated starting balance, $50 per position, $200 open exposure and 50 contracts. No live account connection or wager placement exists.

## Uptime and operational constraints

The agent is scheduled, but uptime depends on Supabase project status, Edge Function quotas, provider availability, API plan limits and valid secrets. The Streamlit view polls stored data; it does not need a manual refresh while the page is open. The free plan collector rotates eight sports every two hours, so each sport is refreshed roughly every 16 hours. Production requires uptime SLAs, alerting, backup/restore tests, security testing, provider agreements and incident response.
