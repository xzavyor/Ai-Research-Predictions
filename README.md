# AI Research Predictions

A sports-market research dashboard with private accounts, persistent research notes, a scheduled odds collector and a transparent market-consensus baseline.

## Product experience

- Sports Board — sports directory, sport-specific bookmaker prices, no-vig market consensus, best quoted line, book coverage, market movement and timestamps.
- Overview — account command center.
- Discover — direct links to original sports publishers, leagues and source searches; no scraping or republishing.
- Research Lab — user-authored notes, reference URLs and optional AI organization.
- My Watchlist — private saved matchups and research questions.
- Practice Portfolio — simulated positions with server-enforced limits; no real-money orders.
- Research History — private saved notes and links.
- Sources & Permissions — source registry with permitted use and current status.
- Settings — account, provider setup, automation and privacy.

## What the numbers mean

The displayed percentage is market consensus, not our independent prediction. The collector converts each bookmaker's two-sided moneyline into implied probabilities, normalizes each pair to remove the bookmaker's overround, then averages those normalized values across books that supplied valid quotes. It also records the best quoted American line.

This baseline is descriptive, not a calibrated outcome model. It does not prove an edge, guarantee a return or provide a betting instruction. A credible independent model needs historical data, outcomes, point-in-time injuries and lineup information, leakage-safe backtesting, calibration and prospective testing. The product does not claim that work is complete.

## Data and integrations

- The Odds API: upcoming/live event odds. Its published terms permit commercial application display and derived values, and prohibit reselling the raw feed as a competing data service. Current free plan lists 500 credits/month. One market × one region request is one credit.
- Supabase: Auth, Postgres, RLS, private user data, odds snapshots, consensus history, run logs and a scheduled Edge Function.
- Streamlit: signed-in web app and 60-second display polling while the Sports Board is open.
- Optional Groq: organizes user-authored notes only; it does not read source links or receive Kalshi data.
- ESPN, TikTok, BBC and other publisher pages remain link-only unless exact commercial/API permission is documented.
- Kalshi and Polymarket market-data ingestion are disabled pending product-specific permissions. Polymarket US public endpoints do not require a key, but its App Terms restrict commercial redistribution and AI/ML training without an express license.

See docs/SOURCE_RIGHTS_MATRIX.md for source restrictions.

## Scheduled collector and free quota

Supabase Cron invokes the agent every two hours. To avoid exhausting the 500-credit free quota, the agent requests one sport-specific feed per run and rotates among eight sports: College Football, NFL, NBA, College Basketball, MLB, NHL, EPL soccer and ATP tennis. That is about 12 pulls per sport per 30-day month, or 360 total requests. Each league therefore gets a new provider snapshot roughly every 16 hours, not every 2 hours. The dashboard checks stored data every 60 seconds while open and clearly labels older snapshots. It is not a streaming, second-by-second service.

To activate, create an API key on The Odds API and add it in Supabase Edge Function Secrets as THE_ODDS_API_KEY. Do not put the key in GitHub, Streamlit public secrets, or chat. Without it, the agent records needs_provider_key and makes no external odds requests.

## Security and legal boundaries

- Email/password accounts use Supabase Auth and RLS.
- Provider API credentials and service keys stay in server-side Edge Function Secrets.
- No third-party sportsbook accounts, passwords, personal API keys or payment details are collected.
- No wagers are accepted, routed or executed. No direct bet-slip or affiliate placement links are enabled.
- Arkansas sportsbook operator terms for DraftKings and FanDuel require 21+ and in-state location. Polymarket US separately states 18+ and broad US availability, subject to its own KYC, eligibility and terms; that does not create third-party data rights for this app. This is not an individual legal eligibility determination.
- No real-money betting is available through this app.

## Practice limits

The practice ledger uses database-side limits: $1,000 simulated starting balance, $50 per position, $200 total open exposure and 50 contracts maximum. Simulated results exclude fees, spreads, slippage and execution constraints.

## Reliability and beta limitations

Supabase Cron, Edge Functions, Streamlit and upstream APIs have quotas and provider dependencies. The free odds plan is quota-limited; quotes can be delayed, incomplete or incorrect. Each sport is refreshed roughly every 16 hours. Supabase Free projects may pause after inactivity and do not include automatic backups. Production launch needs uptime planning, monitoring, backups, incident procedures, provider agreements, privacy/security review and legal advice.

## Tests

Run python -m compileall -q . and python -m unittest discover -s tests -v.

Deploy on Streamlit Community Cloud with app.py as the entry point. Configure Supabase settings in Streamlit Secrets and the odds API key only in Supabase Edge Function Secrets.
