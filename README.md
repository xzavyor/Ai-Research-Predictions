# AI Research Predictions

A sports-market research dashboard with private accounts, persistent research notes, a scheduled odds collector and a transparent market-consensus baseline.

## Product experience

- Sports Board — sports directory, event board, bookmaker price comparisons, no-vig market consensus, best quoted line, book coverage and timestamps.
- Overview — account command center.
- Discover — direct links to original sports publishers, leagues and source searches; no scraping or republishing.
- Research Lab — user-authored notes, reference URLs and optional AI organization.
- My Watchlist — private saved matchups and research questions.
- Practice Portfolio — simulated positions with server-enforced limits; no real-money orders.
- Research History — private saved notes and links.
- Sources & Permissions — source registry with permitted use and current status.
- Settings — account, provider setup, automation and privacy.

## What the numbers mean

The displayed probability is market consensus, not our independent prediction. The collector converts each bookmaker's two-sided moneyline into implied probabilities, normalizes each pair to remove the bookmaker's overround, then averages those normalized values across books that supplied valid quotes. It also records the best quoted American line.

This baseline is descriptive, not a calibrated outcome model. It does not prove an edge, guarantee a return or provide a betting instruction. A credible independent model needs historical data, outcomes, point-in-time injuries and lineup information, leakage-safe backtesting, calibration and prospective testing. The product does not claim that work is complete.

## Data and integrations

- The Odds API: upcoming/live event odds. Its published terms permit commercial application display and derived values, and prohibit reselling the raw feed as a competing data service. Current free plan lists 500 credits/month. One US region × one head-to-head market request is one credit.
- Supabase: Auth, Postgres, RLS, private user data, odds snapshots, consensus history, run logs and a scheduled Edge Function.
- Streamlit: signed-in web app and 60-second display polling while the Sports Board is open.
- Optional Groq: organizes user-authored notes only; it does not read source links or receive Kalshi data.
- ESPN, TikTok, BBC and other publisher pages remain link-only unless exact commercial/API permission is documented.
- Kalshi and Polymarket market ingestion are disabled pending product-specific permissions and Arkansas legal review.

See docs/SOURCE_RIGHTS_MATRIX.md for source restrictions.

## Setup

Python 3.11+, Streamlit, pandas, requests and Supabase Python client.

Streamlit Cloud app secrets should contain the Supabase URL and publishable key under the supabase section. Optional AI summaries can be enabled with a Groq API key under the ai section. Never place a Supabase secret/service-role key or provider key in GitHub or chat.

### Enable scheduled odds collection

1. Create an API key on https://the-odds-api.com/.
2. In Supabase Dashboard, open Edge Function Secrets.
3. Add THE_ODDS_API_KEY and save it there. Do not put it in GitHub or the public Streamlit configuration.
4. Supabase Cron invokes sports-intelligence-agent every two hours. It makes one request with one market and one US region per run, approximately 360 credits in a 30-day month before retries.

If the secret is absent, the worker records needs_provider_key and makes no external odds request. The UI polls the database every 60 seconds while open, but collection itself is every two hours, not second-by-second live.

## Security and legal boundaries

- Email/password accounts use Supabase Auth and RLS.
- Provider API credentials and service keys stay in server-side Edge Function Secrets.
- No third-party sportsbook accounts, passwords, personal API keys or payment details are collected.
- No wagers are accepted, routed or executed. No direct bet-slip or affiliate placement links are enabled.
- Betting age and availability differ by state. Arkansas sportsbook terms require 21+ and in-state location. Prediction-market sports contracts are also subject to ongoing Arkansas litigation. The app is research-only and does not decide an individual's eligibility.

## Practice limits

The practice ledger uses database-side limits: $1,000 simulated starting balance, $50 per position, $200 total open exposure and 50 contracts maximum. Simulated results exclude fees, spreads, slippage and execution constraints.

## Reliability and beta limitations

Supabase Cron, Edge Functions, Streamlit and upstream APIs have quotas and provider dependencies. The free odds plan is quota-limited; quotes can be delayed, incomplete or incorrect. Supabase Free projects may pause after inactivity and do not include automatic backups. Production launch needs uptime planning, monitoring, backups, incident procedures, provider agreements, privacy/security review and legal advice.

## Tests

Run python -m compileall -q . and python -m unittest discover -s tests -v.

Deploy on Streamlit Community Cloud with app.py as the entry point. Configure Supabase settings in Streamlit Secrets and the odds API key only in Supabase Edge Function Secrets.
