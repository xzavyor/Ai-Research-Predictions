# AI Research Predictions — current free-beta setup

Keep the existing Supabase project and free-beta architecture. Do not create another project or select a paid plan.

## 1. Supabase project and sign-in

Project: kalshi-ai-dashboard
Project ref: iyidgcnoytolzqhtywdl

The app uses Supabase email/password authentication, email confirmation, password reset and Row Level Security. Streamlit Cloud → App → Settings → Secrets should contain only the Supabase project URL and publishable key under the supabase section.

Do not put a Supabase secret/service-role key in Streamlit Secrets, GitHub, a browser or chat. Set the Supabase Auth Site URL and Redirect URL to the Streamlit app URL.

## 2. Turn on the background odds agent

The Supabase Edge Function sports-intelligence-agent is deployed. A Supabase Cron job is already scheduled every two hours. It does not make odds requests until the provider API key is configured.

1. Create a key on https://the-odds-api.com/.
2. Open https://supabase.com/dashboard/project/iyidgcnoytolzqhtywdl/settings/functions.
3. Add the secret name THE_ODDS_API_KEY and paste the API key as its value. Save it.
4. Return to the app. No redeploy is required.

The provider currently publishes a free plan with 500 credits/month. The worker uses one US region and one head-to-head market per request, approximately 360 credits per 30 days at a two-hour interval. It stores normalized event metadata, odds observations and derived consensus. Raw quote snapshots are not exposed through the public app Data API.

This plan is not second-by-second real time. The dashboard polls stored data every 60 seconds while open, while the collector runs every two hours. Provider quotas, update intervals and plan terms can change.

## 3. Optional AI note organizer

AI is optional. It receives user-authored research notes and source URLs only; it cannot open links or fetch article text. If using Groq, add its key to Streamlit Secrets under the ai section. Do not paste keys into chat or commit them to GitHub. If no AI key is configured, Research Lab still saves and displays a structured note without AI.

## 4. Live now and still disabled

- Scheduled odds collection is deployed and scheduled, but waits for THE_ODDS_API_KEY.
- The Odds API current free tier supports market odds; terms allow commercial display and derived values. The app does not resell its raw feed.
- ESPN/TikTok/BBC are outbound links only; no scraping or copying.
- Kalshi/Polymarket data ingestion is disabled pending written product-specific permission and Arkansas legal review.
- No user account connection, real-money trading, affiliate bet-slip links or automatic wagers are enabled.
- The app is not a licensed sportsbook and does not determine legal eligibility.

## 5. Limitations

The current no-vig market consensus is an aggregate of available bookmaker prices, not an independently validated forecast or expected-value edge. A real predictive model requires licensed historical datasets, time-aware backtesting, calibration and a prospective track record.

Supabase Free projects may pause after inactivity and do not include automatic backups. The current free API plan has a small monthly quota and no production SLA. Before public commercial launch, obtain legal advice, provider confirmations for the exact product, security/privacy review, monitoring and backups.
