# AI Research Predictions — product architecture

## Product goal

A sports-market research terminal that helps users understand bookmaker consensus, inspect a separately validated sports model when available, maintain research notes, and review model/market disagreement. It is not a sportsbook or automated wagering service.

## Current application

- Sports Board: sport directory, sport-specific event lists, bookmaker price references, no-vig average consensus, best quote per outcome, book coverage, freshness labels and market movement.
- College Football research: historical CFBD data, time-ordered Elo logistic model, Brier/accuracy holdout metrics and a CFB model-vs-market comparison when forecasts are validated.
- Overview: account command center.
- Discover: direct links to publishers, official leagues and search pages; no publisher scraping.
- Research Lab: user-authored notes and reference URLs; optional AI organizes user notes but does not open links or ingest publisher articles.
- Watchlist and History: private account-scoped storage.
- Practice Portfolio: simulated positions with deterministic database risk controls.
- Sources & Permissions: source registry with approved, link-only and disabled sources.
- Settings: account, provider setup, scheduler and privacy status.

## Data architecture

Supabase Auth provides email/password accounts. Postgres stores private user data, normalized odds events, server-only raw odds snapshots, derived consensus history, CFBD historical game records, validated model outputs, provider status and job logs. RLS protects user-owned rows. Raw odds quote rows and raw CFBD games are server-only; clients see event display fields, derived consensus and public predictions that have passed the model validation gate. API credentials stay in Edge Function Secrets.

## The Odds API

The provider key is `THE_ODDS_API_KEY`. Supabase Cron invokes the Edge Function every two hours. Each run requests one sport-specific feed, one US region and one head-to-head market. It rotates across eight sports, so each sport is refreshed roughly every 16 hours on the free 500-credit monthly plan. The UI polls the database every 60 seconds while open and rejects event snapshots older than 18 hours from the main board. It is not real-time streaming.

## CollegeFootballData.com and the CFB model

The provider key is `CFBD_API_KEY`. Supabase Cron invokes a second Edge Function every two hours, 30 minutes offset from the odds collector. It backfills one season per run from 2025 to 2016 and then pulls the current season every two hours. Free tier allocation is currently 1,000 calls/month. Historical backfill consumes approximately ten API calls; ongoing current-season refresh consumes roughly 360 per 30-day month. Free tier contains historical results and core stats, not live in-game play-by-play or premium live-data access.

The provider's current terms permit paid/commercial apps, caching, historical analysis, model training and publishing independently derived model outputs, while prohibiting raw API redistribution, public data mirrors, substitute APIs and direct third-party access to stored raw responses. Its terms do not grant team/league logos, marks, player likenesses, photos, audio or broadcast rights.

### Model design and publication gate

- Feature inputs: historical home/away pregame Elo, neutral-site indicator and final home/away points.
- Training set: completed FBS games in seasons through currentSeason−3.
- Holdout: the two most recent completed seasons, currentSeason−2 and currentSeason−1.
- Minimum sample: 500 training games and 200 holdout games.
- Baseline: training-set home-win rate, applied to each holdout game.
- Model: logistic calibration on Elo difference and home advantage.
- Publication: public probability rows only if the holdout Brier score improves on the baseline by at least 0.005. Otherwise no probabilities are exposed.
- Output: home/away probability, model version, sample sizes, holdout Brier, baseline Brier, holdout accuracy and generated timestamp.

This is an experimental Elo baseline with one time split. It is not a sophisticated multi-feature model or proof of an exploitable edge. Before public launch, test season-by-season stability, calibration, alias/venue handling, injuries/rosters, missing Elo, additional baseline models and prospective predictions. Do not describe the model as “AI picks” or “guaranteed prediction.”

## Market-consensus baseline

For each bookmaker head-to-head market, the odds agent:
1. Converts American odds to raw implied probability.
2. Normalizes each bookmaker's two-sided probabilities to remove the overround.
3. Averages normalized probabilities by outcome.
4. Records book count and best quoted line/bookmaker.
5. Stores historical observations for line-movement analysis.

The College Football model can be compared with a The Odds API market consensus only when exact teams and a sufficiently fresh event match. A model-minus-market gap is a research disagreement, not a value-bet/EV claim or wager instruction.

## Source rights and restrictions

See SOURCE_RIGHTS_MATRIX.md. Current automated data sources are The Odds API and CollegeFootballData under their published terms. Raw datasets are not public. ESPN/TikTok/BBC remain link-only. Polymarket public data endpoints can be queried without a key, but their terms restrict commercial redistribution and AI processing absent written permission; no integration is enabled. Kalshi ingestion remains disabled pending written data and AI-use permission.

## AI research boundaries

The optional AI assistant processes user-authored notes and their link references only. It cannot open or read added links. It must not invent source claims, injuries, statistics, odds, probabilities, expected return or betting instructions. It can structure uncertainty and counterpoints. No Kalshi market data or raw bookmaker/CFBD feeds are sent to the AI path.

## Authentication and practice risk

Supabase Auth supports email/password, confirmation and reset. Private user-owned tables use RLS. The practice ledger enforces $1,000 simulated starting balance, $50 per position, $200 open exposure and 50 contracts. No live account connection or wager placement exists.

## Uptime and operational constraints

The agent is scheduled, but uptime depends on Supabase project status, Edge Function quotas, provider availability, API plan limits and valid secrets. The Streamlit view polls stored data while open. The free odds plan rotates eight sports every two hours, refreshing each sport roughly every 16 hours. CFBD history sync runs every two hours; initial backfill takes about 20 hours. Production requires uptime SLAs, alerting, backup/restore tests, security testing, provider agreements and incident response.
