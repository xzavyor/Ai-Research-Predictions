# AI Research Predictions — product architecture

## Product goal

A sports-market research terminal that helps users understand bookmaker consensus, inspect separately validated sports models, maintain their own notes, and review model/market disagreement. It is not a sportsbook or automated wagering service.

## Product surfaces

- Sports Board: sport directory, event list, bookmaker consensus, best line, book counts, timestamps, stale-data labels, 24-hour movement, CFB and NFL model comparison.
- Overview: account command center.
- Discover: outbound links to publisher/league pages; no scraping.
- Research Lab: user-authored notes and reference URLs; optional AI organizes notes but does not open links or ingest publisher content.
- Watchlist / History: private account-scoped data.
- Practice Portfolio: simulations only, with deterministic risk controls.
- Sources & Permissions: registry of source rights/status.
- Settings: account, keys, scheduler, jurisdiction and privacy.

## Scheduled data agents

### The Odds API

Key: `THE_ODDS_API_KEY`. One US region × one head-to-head market request every two hours. Agent rotates among eight sports to remain below the free 500-credit monthly quota. Each sport is refreshed around every 16 hours. Raw quotes are private; public UI gets event metadata and derived consensus only. App polls the database every 60 seconds while open.

### CollegeFootballData.com

Key: `CFBD_API_KEY`. Historical FBS seasons fetched one per two-hour run from 2025 back to 2016, then current season refreshed every two hours. Free tier: 1,000 calls/month and historical/basic data; live play-by-play is not included. Terms allow commercial derived analysis and model training but prohibit public raw data mirrors/redistribution. Raw game table is service-role only.

### nflverse

No API key. Cron checks the release timestamp every 30 minutes. When it changes, the worker downloads the compressed schedules release and stores only game identifiers, season/type/week/date, team identifiers, final scores and neutral-site flag. CC BY 4.0 covers most nflverse-data releases; FTN data is CC BY-SA 4.0 and is excluded. Team marks/logos/photos/broadcast content are not used.

## Model methodology

### College Football
- Pre-game CFBD Elo ratings plus neutral-site/home indicator.
- Walk-forward chronological split: train through current season−3; holdout on the two most recent completed seasons.
- Minimum 500 train / 200 holdout games.
- Logistic calibration evaluated by Brier score against historical home-win-rate baseline.
- Publish only when holdout Brier beats baseline by at least 0.005.

### NFL
- Schedule/results only; team Elo starts at 1500, home advantage 55, K-factor 20, margin-of-victory multiplier and offseason regression toward 1500.
- Features are historical pregame Elo difference and neutral/home indicator.
- Chronological training and later-season holdout (two most recent completed seasons).
- Minimum 500 train / 200 holdout games.
- Logistic calibration compared with a historical home-win-rate baseline.
- Publish only when holdout Brier beats baseline by at least 0.003.

Neither model includes injuries, roster moves, quarterback/player stats or live weather in its current version. The scores are an experimental baseline, not a claim of edge or predictive certainty. Model/market divergence is not an expected-return estimate.

## Rights and security

See SOURCE_RIGHTS_MATRIX.md. Provider API credentials remain in Supabase Edge Function Secrets. Raw odds and raw licensed historical data are not exposed through public app tables; only allowed derived outputs and public-safe event metadata are exposed. User watchlists and notes are RLS-protected. No third-party wagering account credentials, money movement or betting automation.

ESPN/TikTok/BBC are link-only. Kalshi and Polymarket data ingestion is disabled pending written permissions and legal review. The Odds API and CFBD terms must be rechecked before monetization; a right to display derived data is not a right to resell raw feeds.

## Uptime

Agents run when the website is closed, but scheduled jobs are not an uptime guarantee. Availability depends on Supabase project state, Streamlit hosting, provider quotas and upstream availability. The main page polls stored data while open, but a sleeping web host, paused database or feed outage can interrupt service. Production requires monitoring/alerts, backup restore, security review and contracted uptime.
