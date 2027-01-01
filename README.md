# AI Research Predictions — Research Desk

A Streamlit research dashboard with Supabase Auth, row-level-secured practice records, and headline discovery. Kalshi market display, AI analysis of Kalshi data, and live trade routing are gated pending written approvals.

## Current capabilities

- Supabase Auth provides email/password registration, email confirmation, sign-in, password reset, and self-service account deletion.
- Supabase Postgres stores practice positions; row-level security isolates each user's records.
- Users can export their practice history as CSV and manually enter simulated positions while live Kalshi feeds are gated.
- External Google News RSS headline discovery is available.
- Optional AI research summarizes independent news headlines and excerpts with source-index citations. It does not receive Kalshi market data.
- Existing live-market scanner, quote ranking, contract calculator, and Kalshi data functions remain in the codebase but are not exposed to public users until Kalshi approvals are obtained.
- No real-money orders are placed. No autonomous live trading is enabled.

## Accounts and persistent practice records

Hosted sign-in uses Supabase Auth, and simulated positions are stored in Supabase Postgres. The application uses only the publishable key (`sb_publishable_...`); never put a secret key (`sb_secret_...`) or legacy `service_role` key in the app. The SQL schema enables Row Level Security so each user can only read, insert, and settle their own practice positions.

Create a free Supabase project, obtain its Project URL and publishable key from the Connect dialog or Settings → API Keys, run `supabase/schema.sql` in its SQL Editor, then set the Supabase Auth Site URL to your Streamlit app URL and add that URL to Auth → URL Configuration → Redirect URLs. Then add to Streamlit Community Cloud → app → Settings → Secrets:

       [supabase]
       url = "https://YOUR-PROJECT.supabase.co"
       publishable_key = "sb_publishable_YOUR_KEY"
       app_url = "https://kalshi-ai-dashboard-mnrvatzzoikgdgktpvbgsl.streamlit.app"

Supabase currently lists a Free plan with 50,000 monthly active users and 500 MB of database storage. Free projects can pause after one week of inactivity and the Free plan has no automatic backups. The default email sender is limited to 2 emails per hour; public sign-up and password reset at scale require configured SMTP. This is an early beta tier, not a reliable always-on production setup. Check the current limits before launch.

## Kalshi demo/live connections

No user Kalshi API keys are collected or stored. Demo account connections and real-money trading are not available in this public multi-user version. If other people will trade through the product, Kalshi's current guidance requires the ISV/technology-vendor route rather than collecting individual users' API keys. See the approval gate below.

## Optional AI research setup

The AI research desk uses Groq's OpenAI-compatible API to summarize only external Google News RSS titles and excerpts. The default model is `openai/gpt-oss-20b`. In Streamlit Cloud Secrets, optionally add:

       [ai]
       groq_api_key = "YOUR_GROQ_FREE_TIER_API_KEY"

Use the Free tier only; do not upgrade to a paid plan. Groq's current published Free-plan rate table lists 100 requests/day and 8,000 tokens/minute for this model. The app applies a shared cap of 80 requests/day, plus per-user limits of 5 per day and 1 per minute. Provider limits can change, so check the account's live limits page. If no key is configured, the AI research feature stays unavailable; market scanning and practice mode remain separate.

## Safety, permissions, and current limits

**No real-money trading.** This public beta has no enabled production market feed, no user Kalshi credentials, and no order submission/cancellation method. No customer funds are held by this application. Any future authorized integration must leave funds in the user's Kalshi account.

**AI/data permission gate.** Kalshi's published Data Terms prohibit using Kalshi Data with AI/ML without prior written authorization. The optional AI assistant only summarizes independently retrieved news headlines and excerpts; never send Kalshi prices, order books, contract text or account data to it. Market-data-based AI remains disabled until Kalshi gives written permission.

Research summaries are not calibrated probabilities or recommendations. The contract calculator is a scenario tool, not a signal to buy either side; it excludes fees and slippage. News results are headline discovery, not verified evidence. Simulated P/L excludes fees, slippage, and real-world fill constraints.

Paper positions are stored in Supabase Postgres with row-level security. Supabase Free is suitable only for an early beta: projects may pause after seven days of inactivity and do not include automatic database backups.

## Run locally

Requires Python 3.10 or newer.

    python -m venv .venv
    # macOS/Linux:
    source .venv/bin/activate
    # Windows PowerShell:
    # .venv\\Scripts\\Activate.ps1
    pip install -r requirements.txt
    streamlit run app.py

The optional AI assistant requires a Groq API key. Market feeds and account connections remain disabled pending Kalshi approvals.

## Policies to complete before public launch

Draft templates are in `docs/PRIVACY_POLICY_TEMPLATE.md` and `docs/TERMS_OF_USE_TEMPLATE.md`. They contain placeholders and are not ready to publish. Complete the operator identity and support details and have qualified counsel review them before accepting public users.

## Product architecture

The intended longer-term architecture, data boundaries, launch gates, and user risk controls are documented in `docs/PRODUCT_ARCHITECTURE.md`. These plans do not grant permission to access Kalshi data or execute orders.

## Tests

    python -m compileall -q .
    python -m unittest discover -s tests -v

## Deploy

Deploy this repository with Streamlit Community Cloud and set the main file to `app.py`. Add demo credentials only through the app's Secrets settings, never through repository files.

## Kalshi integration approval gate

This application is not currently authorized to offer Kalshi trading to other users. Kalshi's current Build on Kalshi guidance says products through which other people trade must apply through its Independent Software Vendor route, and must not collect users' personal API keys. Displaying Kalshi data to users or building products on that data requires a data license. Kalshi's Data Terms explicitly prohibit using Kalshi Data with AI/ML without prior written authorization. Production market feeds, AI analysis of Kalshi data, and order routing are therefore disabled until the required agreements and approvals are received in writing.

Contact institutional@kalshi.com for the ISV/Technology Service Vendor application and data-license route. A draft request is available in `docs/KALSHI_PARTNER_REQUEST.md`; review and send it yourself. Ask Kalshi to confirm in writing whether and how an AI system may use market data.

## Risk controls for any future authorized trading

Before live execution, implement per-user order limits, maximum exposure, daily loss limits, stale-quote and price-collar checks, duplicate-order idempotency, order/fill reconciliation, emergency stop, audit logs, and explicit user authorization. Never represent the product as guaranteeing profit or preventing loss.
