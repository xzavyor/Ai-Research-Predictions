# AI Research Predictions — current free-beta setup

This repository is configured to use the existing Supabase project. Do not create another project or choose a paid plan.

## 1. Database schema

The connected project is named kalshi-ai-dashboard and has project reference iyidgcnoytolzqhtywdl.

The current supabase/schema.sql has already been applied to that project. It creates:
- Private practice positions with RLS and atomic practice risk checks.
- A private research watchlist.
- Private saved research reports and source links.
- Private AI usage counters.

The public tables have RLS enabled. The security-definer functions that the app needs are executable only by authenticated users; the legacy automatic-RLS helper is no longer callable by app users.

## 2. Streamlit Secrets

Open Streamlit Community Cloud, choose the app, then Settings → Secrets. The app needs:

```toml
[supabase]
url = "https://iyidgcnoytolzqhtywdl.supabase.co"
publishable_key = "sb_publishable_YOUR_KEY"
app_url = "https://kalshi-ai-dashboard-mnrvatzzoikgdgktpvbgsl.streamlit.app"
```

Use the publishable key only. Never put a Supabase secret key or service-role key in GitHub, chat, or the app's public-facing configuration.

## 3. Supabase Auth URLs

In Supabase → Authentication → URL Configuration, set the Site URL to the Streamlit app URL above and add the same URL to Redirect URLs. Keep email confirmation enabled.

## 4. Optional AI research

AI is optional. Headline search, source-based research briefs, saved topics, report history, and simulated practice work without an AI provider key.

If you want the optional independent-news summarizer, create a key on the provider's free tier and add it only in Streamlit Secrets:

```toml
[ai]
groq_api_key = "YOUR_GROQ_FREE_TIER_API_KEY"
```

Do not paste keys into chat or commit them to GitHub. The AI only receives filtered independent news headlines and excerpts. It must not receive Kalshi data. Free-tier limits can change.

## 5. Current product boundaries

- The Watchlist can run a user-initiated research sweep for up to eight saved topics.
- Background, always-on autonomous research is not active.
- The app does not connect to personal Kalshi accounts, display live Kalshi market data, or place real-money orders.
- Simulated practice limits are $50 per position and $200 total open exposure.

Supabase Free may pause after inactivity and does not provide automatic backups. Treat this as a beta, not a production uptime guarantee.
