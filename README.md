# AI Research Predictions

A clean, evidence-first research workspace built with Streamlit and Supabase.

## Product experience

- **Overview** — a calm command center with one obvious starting point: ask a question.
- **Discover** — search current independent news coverage and inspect publisher, date, excerpt, and original link.
- **Research Lab** — create a source-backed brief that separates reported information from unknowns. Optional AI summaries use independent news only.
- **My Watchlist** — save topics privately and return to them later.
- **Practice Portfolio** — learn with simulated positions and conservative limits; no real-money orders.
- **Research History** — save and revisit private research reports.
- **Settings** — account, privacy, and feature status.

## What a “prediction” means here

The product helps users research possible outcomes. It does **not** claim to have calibrated probabilities, guaranteed profitable picks, or a proven win rate. Evidence coverage is a simple measure of how many publisher domains and dated headlines were found; it is not a measure of truth or accuracy. Users should open original reporting, verify primary sources, compare disagreement, and record what would change their view.

## Stack and free-beta setup

- Python 3.11+, Streamlit, pandas
- Supabase Auth and Postgres with Row Level Security
- Google News RSS for headline discovery
- Optional Groq Free API for summarizing independent news only

Apply `supabase/schema.sql` in the connected Supabase project's SQL Editor. The schema creates private practice positions, a private watchlist, research report history, and usage counters. Each user-owned table has RLS policies. The application uses only the Supabase publishable key.

Streamlit Community Cloud → app → Settings → Secrets:

```toml
[supabase]
url = "https://YOUR-PROJECT.supabase.co"
publishable_key = "sb_publishable_YOUR_KEY"
app_url = "https://YOUR-STREAMLIT-APP.streamlit.app"

# Optional. Leave this section out to use the source-based research outline.
[ai]
groq_api_key = "YOUR_GROQ_FREE_TIER_API_KEY"
```

Never place a Supabase secret/service-role key or provider key in GitHub or in chat. Configure Supabase Auth Site URL and Redirect URLs to match the Streamlit app. The optional AI key is not required for headline search, watchlists, report storage, or practice mode.

## Automation status

A GitHub Actions worker refreshes public sports-news headline feeds about every 30 minutes and publishes `data/sports_news.json` for the Sports Board. The dashboard displays the latest cached headlines without waiting for a user to trigger a search. GitHub scheduled runs can be delayed, and a failed feed may leave some sports without fresh headlines. This background job does not process private watchlists, generate AI briefs, or place trades. Matchup-specific searches and private research remain user-triggered.

## Kalshi and real-money restrictions

The public version does not connect to a user's Kalshi account, display live Kalshi market data, or place orders. Kalshi market-data AI use and third-party trading require the relevant written permissions and product approvals. The current AI research path filters for independent news and must never receive Kalshi market data, contract rules, prices, order books, or account data.

All practice positions are simulated. Limits are enforced in Postgres: $1,000 starting practice balance, $50 per position, $200 total open exposure, and 50 contracts maximum. Simulated results exclude fees, slippage, and fill constraints.

## Privacy and beta limitations

User-owned reports, watchlist topics, and practice positions are protected with Supabase RLS. Supabase Free projects can pause after inactivity and do not include automatic backups. Provider quotas and terms can change. The privacy and terms templates in `docs/` need operator details and legal review before public launch.

## Tests

```bash
python -m compileall -q .
python -m unittest discover -s tests -v
```

## Deployment

Deploy this repository on Streamlit Community Cloud with `app.py` as the entry point. Add the Supabase settings as Streamlit Secrets. Add the optional AI key only if desired and only through Secrets.
