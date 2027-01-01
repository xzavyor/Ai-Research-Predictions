# AI Research Predictions

A sports-market research dashboard with private accounts, a scheduled bookmaker-odds collector, a historical College Football model pipeline and a transparent market-consensus baseline.

## Product experience

- **Sports Board** — sport directory, bookmaker price comparisons, no-vig market consensus, best quoted line, book coverage, market movement and timestamps.
- **College Football research model** — CFBD historical results and pregame Elo features, a time-ordered train/holdout experiment, and matchup forecasts only when the model clears a holdout quality gate.
- **Overview** — account command center.
- **Discover** — direct links to original sports publishers, leagues and source searches; no scraping or republishing.
- **Research Lab** — user-authored notes, reference URLs and optional AI organization.
- **My Watchlist** — private saved matchups and research questions.
- **Practice Portfolio** — simulated positions with server-enforced limits; no real-money orders.
- **Research History** — private saved notes and links.
- **Sources & Permissions** — source registry with permitted use and current status.
- **Settings** — account, provider setup, automation and privacy.

## What the numbers mean

The bookmaker percentage is market consensus, not our independent prediction. The odds collector converts each bookmaker's two-sided moneyline into implied probabilities, normalizes the pair to remove that bookmaker's overround, then averages across books that supplied valid quotes. It also records the best quoted American line.

The College Football model is a separate Elo-based logistic model trained only on historical pregame Elo features and game outcomes. It trains on older seasons and tests on two later completed seasons. It publishes probabilities only when the holdout contains at least 200 games and model Brier score beats a simple historical home-win-rate baseline by at least 0.005, after at least 500 training games. Otherwise the model is labelled warming up or research only and no percentages are shown. This is a preliminary research gate, not proof of future accuracy, a profitable edge, or betting advice.

## Data and integrations

- **The Odds API:** commercial app display and derived analytics are allowed by its published terms; raw-feed resale/repackaging is prohibited. The current free Starter plan lists 500 credits/month. One market × one region request uses one credit. Key stays in Supabase Edge Function Secrets.
- **CollegeFootballData.com (CFBD):** current terms expressly permit commercial apps, private storage, historical analysis, model training, and commercialization of independently derived predictions. Raw API responses cannot be redistributed or exposed programmatically. Its free tier currently lists 1,000 calls/month. Key stays in Supabase Edge Function Secrets.
- **Supabase:** Auth, Postgres, RLS, private user data, raw odds snapshots, derived consensus history, CFBD history, model status and scheduled Edge Functions.
- **Streamlit:** signed-in web app and 60-second display polling while the Sports Board is open.
- **Optional Groq:** organizes user-authored notes only; it does not read source links, bookmaker data or Kalshi data.
- ESPN, TikTok, BBC and other publisher pages remain link-only unless exact commercial/API permission is documented.
- Kalshi and Polymarket market-data ingestion are disabled pending product-specific permissions. Polymarket US public endpoints do not require a key, but its App Terms restrict commercial redistribution and AI/ML training without an express license.

See [docs/SOURCE_RIGHTS_MATRIX.md](docs/SOURCE_RIGHTS_MATRIX.md) for provider-specific terms.

## Scheduled collectors and free quotas

### Bookmaker odds

Supabase Cron invokes the odds agent every two hours. It requests one sport-specific feed per run and rotates among eight categories: College Football, NFL, NBA, College Basketball, MLB, NHL, soccer and tennis. That uses about 360 one-credit calls per 30-day month. Each category therefore receives a new odds snapshot roughly every 16 hours, not every two hours. The dashboard polls stored data every 60 seconds while open and labels snapshot age. This is not a streaming, second-by-second service.

To activate, create a key at [The Odds API](https://the-odds-api.com/) and add it in Supabase Edge Function Secrets as `THE_ODDS_API_KEY`. Without it, the agent makes no odds requests.

### College Football history and model

The separate CFBD agent is scheduled every two hours, offset by 30 minutes from the odds agent. It backfills one historical season per run from 2025 down to 2016, then refreshes the current season every two hours. Ten initial season calls fit within the free tier's 1,000 monthly-call allocation, and one call every two hours uses about 360 calls per 30-day month. After adding a free key, the backfill takes about 20 hours at the current schedule. The free CFBD tier does not provide live in-game play-by-play; the model is a pregame/historical research workflow, not a live score product.

To activate, request a key at [CollegeFootballData.com](https://collegefootballdata.com/key) and add it in Supabase Edge Function Secrets as `CFBD_API_KEY`. Do not put either provider key in GitHub, Streamlit browser-visible settings, or chat. No redeploy is needed after adding secrets.

## Security and legal boundaries

- Email/password accounts use Supabase Auth and RLS.
- Provider API credentials and Supabase service keys stay in server-side Edge Function Secrets.
- No third-party sportsbook accounts, passwords, personal API keys or payment details are collected.
- No wagers are accepted, routed or executed. No direct bet-slip or affiliate placement links are enabled.
- Arkansas DraftKings and FanDuel sportsbook terms require 21+ and in-state location. Polymarket US separately states 18+ and U.S. availability except Nevada, subject to its own KYC, contract and market eligibility. Its public API being callable without a key does not grant this commercial app data rights.
- No real-money betting is available through this app.

## Practice limits

The practice ledger uses database-side limits: $1,000 simulated starting balance, $50 per position, $200 total open exposure and 50 contracts maximum. Simulated results exclude fees, spreads, slippage and execution constraints.

## Reliability and beta limitations

Supabase Cron, Edge Functions, Streamlit and upstream APIs have quotas and provider dependencies. The odds free plan refreshes each sport only about every 16 hours. Supabase Free projects may pause after inactivity and do not include automatic backups. CFBD free tier is historical/basic data and no production SLA. The app's UI polls saved data while open; a sleeping Streamlit host, paused database, provider outage or exhausted quota can interrupt updates. Production launch requires an uptime/SLA plan, alerting, backup/restore tests, security/privacy review, provider confirmations, incident procedures and legal review.

## Tests

Run `python -m compileall -q .` and `python -m unittest discover -s tests -v`. GitHub Actions runs both on pushes and pull requests.

Deploy on Streamlit Community Cloud with `app.py` as the entry point. Add only the Supabase publishable key to Streamlit Secrets; add The Odds API and CFBD keys only to Supabase Edge Function Secrets.
