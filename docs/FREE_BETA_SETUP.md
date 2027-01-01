# AI Research Predictions — free-beta setup

Keep the existing Supabase project and current app. No second project is required.

## Supabase account data

Project ref: `iyidgcnoytolzqhtywdl`.

The app uses Supabase Auth for email/password, confirmation and password reset. Private user tables use Row Level Security. In Streamlit Cloud → App → Settings → Secrets, add the project URL and **publishable** key using this top-level format:

```toml
SUPABASE_URL = "https://iyidgcnoytolzqhtywdl.supabase.co"
SUPABASE_KEY = "sb_publishable_your_full_key"
```

Also set the app's redirect address in Streamlit Secrets (use the exact URL that opens your deployed app):

```toml
APP_URL = "https://kalshi-ai-dashboard-mnrvatzzoikgdgktpvbgsl.streamlit.app"
```

Then in Supabase Dashboard → Authentication → URL Configuration:
1. Set **Site URL** to that same deployed app URL.
2. Add that exact URL to **Redirect URLs**. You may add the app path wildcard `https://kalshi-ai-dashboard-mnrvatzzoikgdgktpvbgsl.streamlit.app/**` if the app uses paths under the same host.

Supabase uses the Site URL as a fallback for email confirmations and password resets; requested redirect URLs must be on the allow list. See the [Supabase redirect URL guide](https://supabase.com/docs/guides/auth/redirect-urls).

The app also accepts the nested `[supabase]` format with `url` and `publishable_key`. Never put a Supabase secret/service-role key in Streamlit's public app configuration, GitHub or browser code.

## The Odds API

1. Create a key at https://the-odds-api.com/.
2. Open https://supabase.com/dashboard/project/iyidgcnoytolzqhtywdl/settings/functions.
3. Add the key as `THE_ODDS_API_KEY` and save.

Collector cadence: one US region and one head-to-head market request every two hours, rotating eight sports. Each sport is checked about every 16 hours. Current free plan lists 500 credits/month. The collector stores only data permitted for app display/derived analysis; raw quotes are server-only. It will show a "needs key" status until the key exists.

## College Football model

1. Request a free key at https://collegefootballdata.com/key.
2. In the same Supabase Edge Function Secrets page, add `CFBD_API_KEY`.
3. Do not paste the key into chat, GitHub or public Streamlit settings.

The CFB model backfills one historic FBS season every two-hour job from 2025 to 2016, then refreshes current-season games every two hours. Free CFBD tier lists 1,000 calls/month and provides historical/basic data, not live play-by-play. It takes about 20 hours to backfill, then the model runs every two hours. It only exposes probabilities when its later-season holdout meets sample and Brier improvement thresholds.

## NFL model — no API key required

The NFL agent uses the public nflverse schedule/results release under CC BY 4.0, with attribution. It is scheduled at minutes 15 and 45 of each hour. It first checks the tiny timestamp file; if unchanged, it does not download the large schedule. If changed, it fetches the compressed CSV, stores core game schedule/results fields only, then runs a walk-forward Elo model. The dataset's FTN CC BY-SA source is excluded. No team logos, photos or broadcast footage are copied.

The model publishes only after a 500-game training / 200-game later-season holdout and Brier-improvement gate. No injury, player, depth-chart or roster features are included yet.

## Optional AI

Groq is optional; it organizes user-authored notes and does not open URLs or ingest publisher content, market odds or Kalshi data. Add a Groq key only under `[ai]` in Streamlit Secrets, never in chat.

## Still disabled

- ESPN, TikTok and BBC automatic content extraction (link-only until the precise commercial/feed rights are confirmed).
- Kalshi and Polymarket market-data ingestion and AI use (product-specific written permission/legal review required).
- Real money wagers, sportsbook account connection, deposits, order placement or automated betting.

Arkansas DraftKings and FanDuel sportsbook terms require 21+ and in-state location. This app does not facilitate wagering or decide a user's eligibility.

## Reliability

The agents work when the website is closed, but this is not guaranteed 24/7 hosting. Supabase Free projects can pause; Streamlit hosting can sleep; source feeds can fail or be delayed. Current odds sports refresh every ~16 hours on free quota; CFB every two hours after its initial backfill; NFL release timestamp checked every 30 minutes. Production requires paid reliability, alerting, backups and independent legal/security review.
