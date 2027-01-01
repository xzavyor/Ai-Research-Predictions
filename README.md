# Kalshi AI — Research Desk

A Streamlit research dashboard with Supabase Auth, row-level-secured practice records, and headline discovery. Kalshi market display, AI analysis of Kalshi data, and live trade routing are gated pending written approvals.

## Current capabilities

- Includes a test-mode market fixture; production Kalshi market feeds are gated pending written permission.
- Retrieves two-sided quote information from market listings and uses a bounded batch order-book fallback when quotes are missing.
- Retains descriptive market-ranking code for future authorized use; no live Kalshi market rankings are shown to public users until approved.
- Retains market-detail and price-history components for future use after the applicable Kalshi data approval.
- Includes a plain-language YES/NO contract calculator showing estimated entry cost, payout, maximum profit, maximum loss and break-even price, with a two-outcome chart.
- Includes an AI research and controls roadmap page that clearly identifies current permission and implementation gates; it does not claim an AI model is active.
- Searches external news headlines independently of Kalshi market data. This is headline discovery, not full-web research or fact-checking.
- Records simulated YES/NO practice positions and simulated P/L in each user's isolated database rows.
- Uses Supabase Auth for accounts and Supabase Postgres with RLS for private practice positions. Includes email confirmation, password reset, data export, and account deletion.
- Includes automated tests and a GitHub Actions workflow.

## Accounts and persistent practice records

Hosted sign-in uses Supabase Auth, and simulated positions are stored in Supabase Postgres. The application uses only the publishable/anon key; never put the service-role key in Streamlit Secrets. The SQL schema enables Row Level Security so each user can only read, insert, and settle their own practice positions.

Create a free Supabase project, run `supabase/schema.sql` in its SQL Editor, then set the Supabase Auth Site URL to your Streamlit app URL and add that URL to Auth → URL Configuration → Redirect URLs. Then add to Streamlit Community Cloud → app → Settings → Secrets:

       [supabase]
       url = "https://YOUR-PROJECT.supabase.co"
       anon_key = "YOUR_SUPABASE_PUBLISHABLE_OR_ANON_KEY"
       app_url = "https://kalshi-ai-dashboard-mnrvatzzoikgdgktpvbgsl.streamlit.app"

Supabase currently lists a Free plan with 50,000 monthly active users and 500 MB of database storage. Free projects can pause after one week of inactivity and the Free plan has no automatic backups. The default email sender is limited to 2 emails per hour; public sign-up and password reset at scale require configured SMTP. This is an early beta tier, not a reliable always-on production setup. Check the current limits before launch.

## Demo account connection

1. Create or sign in to a separate demo account at https://demo.kalshi.co.
2. In the demo account, open Account & security and create a demo API key with account-read permission.
3. In Streamlit Community Cloud, open this app's Settings → Secrets.
4. Add the following TOML, replacing the placeholders with the **demo** key ID and private key:

       [kalshi_demo]
       key_id = "YOUR_DEMO_KEY_ID"
       private_key = """-----BEGIN PRIVATE KEY-----
       YOUR_DEMO_PRIVATE_KEY
       -----END PRIVATE KEY-----"""

5. Save the secrets, allow the app to restart, open the **Demo account** page, and select **Test demo account connection**.

Never paste the private key into chat, commit it to GitHub, or put it in a source file. Demo credentials are separate from production credentials.

## Safety, permissions, and current limits

**No real-money trading.** This version has no production API host, no production credentials, and no order submission or cancellation method. The demo connector only reads the demo account balance. Demo order-entry will be a separate future step, after authentication and risk controls are verified.

**AI/data permission gate.** Kalshi's published Data Terms of Use currently prohibit using Kalshi Data in connection with AI or machine-learning tools without prior written authorization. This project therefore does not send Kalshi market or account data to an AI model. Before adding an AI that reasons over Kalshi prices, order books, rules, or account data, obtain written clarification/permission from Kalshi and review the applicable Developer Agreement. The current score is a deterministic heuristic, not an AI prediction model.

Research scores are not calibrated probabilities or recommendations. The contract calculator is a scenario tool, not a signal to buy either side; it uses displayed quotes and excludes fees and slippage. News results are headline discovery, not verified evidence. Simulated P/L excludes fees, slippage, and real-world fill constraints.

Paper positions are stored in an account-scoped local SQLite database as an interim step. A managed cloud database with row-level security is required before scaling across multiple app instances.

## Run locally

Requires Python 3.10 or newer.

    python -m venv .venv
    # macOS/Linux:
    source .venv/bin/activate
    # Windows PowerShell:
    # .venv\\Scripts\\Activate.ps1
    pip install -r requirements.txt
    streamlit run app.py

The public market scanner and headline search do not require an API key. The demo account page requires demo credentials in Streamlit secrets.

## Tests

    python -m compileall -q .
    python -m unittest discover -s tests -v

## Deploy

Deploy this repository with Streamlit Community Cloud and set the main file to `app.py`. Add demo credentials only through the app's Secrets settings, never through repository files.

## Kalshi integration approval gate

This application is not currently authorized to offer Kalshi trading to other users. Kalshi's current Build on Kalshi guidance says products through which other people trade must apply through its Independent Software Vendor route, and must not collect users' personal API keys. Displaying Kalshi data to users or building products on that data requires a data license. Kalshi's Data Terms explicitly prohibit using Kalshi Data with AI/ML without prior written authorization. Production market feeds, AI analysis of Kalshi data, and order routing are therefore disabled until the required agreements and approvals are received in writing.

Contact institutional@kalshi.com for the ISV/Technology Service Vendor application and data-license route. Ask them to confirm in writing whether and how an AI system may use market data.

## Risk controls for any future authorized trading

Before live execution, implement per-user order limits, maximum exposure, daily loss limits, stale-quote and price-collar checks, duplicate-order idempotency, order/fill reconciliation, emergency stop, audit logs, and explicit user authorization. Never represent the product as guaranteeing profit or preventing loss.
