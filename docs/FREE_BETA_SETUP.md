# AI Research Predictions — current free-beta setup

Keep the existing Supabase project and free-beta architecture. Do not create another project or select a paid plan.

## 1. Supabase project and sign-in

Project: kalshi-ai-dashboard  
Project ref: iyidgcnoytolzqhtywdl

The app uses Supabase email/password authentication, email confirmation, password reset and Row Level Security. Streamlit Cloud → App → Settings → Secrets should contain only the Supabase project URL and publishable key under the supabase section.

Do not put a Supabase secret/service-role key in Streamlit Secrets, GitHub, a browser or chat. Set the Supabase Auth Site URL and Redirect URL to the Streamlit app URL.

## 2. Enable the scheduled bookmaker-odds agent

The Supabase Edge Function `sports-intelligence-agent` is deployed. A Supabase Cron job is active every two hours. It makes no provider request until its key exists.

1. Create a free key at https://the-odds-api.com/.
2. Open https://supabase.com/dashboard/project/iyidgcnoytolzqhtywdl/settings/functions.
3. Add secret name `THE_ODDS_API_KEY` and paste the provider key as its value. Save it.
4. Return to the app. No redeploy is required.

The current free plan lists 500 credits/month. The worker makes one request per two-hour run, using one sport, one US region and one head-to-head market. It rotates among eight sports, so each sports feed is refreshed roughly every 16 hours. The dashboard polls stored values every 60 seconds while the page is open and hides stale events. It is not second-by-second odds streaming.

## 3. Enable the College Football research model

A second Supabase Edge Function, `college-football-research-agent`, is deployed and its Cron job is active every two hours at a 30-minute offset from the odds collector.

1. Request a free CFBD key at https://collegefootballdata.com/key.
2. Open the same Supabase Edge Function Secrets page: https://supabase.com/dashboard/project/iyidgcnoytolzqhtywdl/settings/functions.
3. Add secret name `CFBD_API_KEY` and paste the CFBD key as its value. Save it.
4. Do not put it in GitHub, Streamlit secrets, browser code or chat.

The free CFBD tier lists 1,000 API calls/month and includes historical games and basic endpoints. The agent uses one call per two-hour run: it first backfills one season per run from 2025 down to 2016, about ten calls total, then refreshes the current season every two hours. That ongoing cadence is about 360 calls in 30 days, within the currently listed free quota. The initial 10-season backfill takes about 20 hours after the key is set. It does not provide live in-game play-by-play at this tier.

The model uses historical pregame Elo and outcomes, then tests on the two most recent completed seasons. It publishes percentages only after a minimum sample and out-of-sample Brier improvement over a simple baseline. Until then, the UI will say `needs_cfbd_api_key`, `backfilling`, `warming_up` or `research_only`; no probability is invented.

## 4. Optional AI note organizer

AI is optional. It receives user-authored research notes and URL references only; it cannot open links or fetch article text. If using Groq, add its key to Streamlit Secrets under the ai section. Do not paste keys into chat or commit them to GitHub. If no AI key is configured, Research Lab still saves and displays a structured note without AI.

## 5. Current integrations and boundaries

- The Odds API: commercial display and derived analytics allowed under current published terms; raw-feed resale is prohibited.
- CollegeFootballData.com: current terms expressly permit commercial applications and independently derived models; stored raw data cannot be provided to third parties as a feed or bulk download.
- ESPN/TikTok/BBC: outbound links only; no scraping or copying.
- Polymarket US: public data endpoints do not require a key, but its App Terms restrict commercial redistribution and AI/ML use without an express license; no app integration is enabled.
- Kalshi: market-data and AI ingestion disabled pending written product-specific permissions and legal review.
- No sportsbook account connection, deposits, bet-slip links, real-money order placement or automatic wagers.
- Arkansas DraftKings/FanDuel sportsbook terms require 21+ and in-state location. Polymarket US separately states 18+ and broad US availability, subject to KYC, event availability and its own terms; this does not make Polymarket data freely reusable by this app.

## 6. Limitations

The no-vig consensus is an aggregate of bookmaker prices, not an independent forecast. The CFB Elo model is an experimental baseline and must continue to be prospectively tested. Other sports currently have market consensus only, not independently validated model probabilities.

Supabase Free projects may pause after inactivity and do not include automatic backups. The The Odds API free plan has limited refresh frequency; CFBD free data is historical/basic rather than live in-game. The system is scheduled and monitored, but not guaranteed 24/7 and has no production SLA. Before commercial launch, obtain source/league rights where needed, legal review, privacy/security review, monitoring, backup and restoration procedures.
