# Kalshi AI — Research Desk

A Streamlit research dashboard with Google OpenID Connect sign-in, account-isolated practice records, market-quality research tools, and headline discovery.

## Current capabilities

- Loads open public markets using bounded cursor pagination.
- Retrieves two-sided quote information from market listings and uses a bounded batch order-book fallback when quotes are missing.
- Ranks markets using activity, depth, spread quality, and price balance. These are descriptive market-quality rankings, not forecasts.
- Shows market details, rule text when returned by the API, and recent hourly price history.
- Includes a plain-language YES/NO contract calculator showing estimated entry cost, payout, maximum profit, maximum loss and break-even price, with a two-outcome chart.
- Includes an AI research and controls roadmap page that clearly identifies current permission and implementation gates; it does not claim an AI model is active.
- Searches public Google News RSS headline results. This is headline discovery, not full-web research or fact-checking.
- Records local YES/NO paper positions and simulated P/L.
- Requires Google sign-in and isolates paper positions by user ID. Per-user Kalshi account connections are not enabled yet.
- Includes automated tests and a GitHub Actions workflow.

## Public account sign-in

The app requires Google OpenID Connect sign-in and uses the provider-issued `sub` claim as the account boundary for paper-trading records. A user can only read, settle, and export their own practice positions. Existing unscoped records are retained under a legacy owner ID and are not exposed to new accounts.

To enable sign-in in Streamlit Community Cloud, create OAuth 2.0 credentials in Google Cloud Console for a Web application. Add the deployed app URL plus `/oauth2callback` to the authorized redirect URIs. Then add the following to Streamlit Cloud → app → Settings → Secrets, replacing the placeholders:

       [auth]
       redirect_uri = "https://YOUR-APP.streamlit.app/oauth2callback"
       cookie_secret = "GENERATE_A_LONG_RANDOM_SECRET"

       [auth.google]
       client_id = "YOUR_GOOGLE_OAUTH_CLIENT_ID"
       client_secret = "YOUR_GOOGLE_OAUTH_CLIENT_SECRET"
       server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
       client_kwargs = { "scope" = "openid email profile" }

Do not commit OAuth secrets to GitHub. The login screen stays closed until the provider credentials are configured. The current deployment must be configured by the site owner before anyone can sign in.

**Important:** account-isolated SQLite storage is an interim foundation, not production-grade multi-instance storage. Before a broad public launch, move user data to a managed database with row-level security, add account deletion/export flows, and implement per-user encrypted exchange credential storage. Individual Kalshi account connections are intentionally disabled in this build; the old site-wide demo key is no longer exposed to signed-in users.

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
