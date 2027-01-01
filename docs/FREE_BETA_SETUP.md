# AI Research Predictions — current free-beta setup

Keep the existing Supabase project and free-beta architecture. Do not create another project or select a paid plan.

## 1. Supabase project and sign-in

Project: kalshi-ai-dashboard  
Project ref: iyidgcnoytolzqhtywdl

The app uses Supabase email/password authentication, email confirmation, password reset and Row Level Security. Streamlit Cloud → App → Settings → Secrets should contain only the Supabase project URL and publishable key under the supabase section.

Do not put a Supabase secret/service-role key in Streamlit Secrets, GitHub, a browser or chat. Set the Supabase Auth Site URL and Redirect URL to the Streamlit app URL.

## 2. Turn on the scheduled odds agent

The Supabase Edge Function sports-intelligence-agent is deployed. A Supabase Cron job is already scheduled every two hours. It does not make odds requests until the provider API key is configured.

1. Create a key on https://the-odds-api.com/.
2. Open https://supabase.com/dashboard/project/iyidgcnoytolzqhtywdl/settings/functions.
3. Add the secret name THE_ODDS_API_KEY and paste the API key as its value. Save it.
4. Return to the app. No redeploy is required.

The provider currently publishes a free plan with 500 credits/month. The worker makes one request for one US region and one head-to-head market every two hours, approximately 360 credits per 30 days. It rotates eight sport-specific feeds (College Football, NFL, NBA, College Basketball, MLB, NHL, EPL soccer and ATP tennis), so each sport is updated roughly every 16 hours. The database stores event metadata, server-only quote snapshots and derived consensus. Raw quotes are not exposed through the public app Data API.

The dashboard polls stored data every 60 seconds while open and hides event snapshots older than 18 hours. It displays the exact age of each quote snapshot. This is a scheduled sports research feed, not a live streaming scoreboard.

## 3. Optional AI note organizer

AI is optional. It receives user-authored research notes and source URLs only; it cannot open links or fetch article text. If using Groq, add its key to Streamlit Secrets under the ai section. Do not paste keys into chat or commit them to GitHub. If no AI key is configured, Research Lab still saves and displays a structured note without AI.

## 4. Live now and still disabled

- Scheduled odds collection is deployed and scheduled, but waits for THE_ODDS_API_KEY.
- The Odds API terms permit commercial display and derived values; the app does not resell its raw feed.
- ESPN/TikTok/BBC are outbound links only; no scraping or copying.
- Polymarket US public endpoints do not need a key, but its App Terms restrict commercial redistribution and AI/ML training without an express license; no app integration is enabled.
- Kalshi data ingestion is disabled pending written product-specific permission and legal review.
- No user account connection, real-money trading, affiliate bet-slip links or automatic wagers are enabled.
- Arkansas DraftKings/FanDuel sportsbook terms require 21+. Polymarket US states 18+ and U.S. availability except Nevada, subject to its own KYC and contract availability. That venue statement is not a legal opinion for every contract.

## 5. Limitations

The no-vig market consensus is an aggregate of available bookmaker prices, not an independently validated forecast or expected-value edge. A real predictive model requires licensed historical datasets, time-aware backtesting, calibration and a prospective track record.

Supabase Free projects may pause after inactivity and do not include automatic backups. The current free API plan has a small monthly quota and no production SLA. Before public commercial launch, obtain legal advice, provider confirmations for the exact product, security/privacy review, monitoring and backups.
