# AI Research Predictions

A public-first sports-market research dashboard. Anyone can browse available markets, validated model outputs, market comparisons, source coverage and public research without signing in. Accounts protect private watchlists, saved research and practice history. Planned personal modules such as newsletters, valuations, time tracking and personal data collection will also be account-only. The app includes a scheduled bookmaker-odds collector, a historical College Football model, an NFL Elo model and transparent market-consensus baselines.

## Product experience

- **Sports Board** — sports directory, bookmaker price comparisons, no-vig market consensus, best quoted line, book coverage, market movement and timestamps.
- **College Football research model** — CFBD historical results and pregame Elo features, time-ordered train/holdout tests and matchup forecasts only after a holdout quality gate.
- **NFL research model** — nflverse game schedules/results, rolling Elo ratings, out-of-sample metrics and forecast/market comparison after validation.
- **Overview** — public research coverage, feed status and model validation metrics; no account required.
- **Discover** — direct links to original sports publishers, leagues and source searches; no scraping or republishing.
- **Research Lab** — user-authored notes, reference URLs and optional AI organization.
- **My Watchlist** — private saved matchups and questions.
- **Practice Portfolio** — simulated positions with database-enforced limits; no real-money orders.
- **Research History** — private saved notes and links.
- **Sources & Permissions** — source registry and current usage restrictions.
- **Settings** — account, provider setup, automation and privacy.

## Model vs market

The bookmaker percentage is **market consensus**, not our own prediction. It is calculated by converting each book's two-sided moneyline to implied probabilities, removing each bookmaker's overround, then averaging across valid quotes. Best quoted lines and observation times are also shown.

The College Football model is an Elo-based logistic model from CFBD pregame Elo fields. It only publishes if it has at least 500 training games and 200 holdout games and beats a historical-rate baseline on later seasons by at least 0.005 Brier.

The NFL model uses historical schedules/results and a walk-forward Elo rating system. It only publishes if it has at least 500 training games and 200 holdout games and beats a simple historical-rate baseline on later seasons by at least 0.003 Brier.

Both are preliminary, relatively simple models. They do not include injuries, player availability, depth charts, roster changes or every relevant factor. A historical holdout pass is not proof of future accuracy, positive expected value, or a profitable edge. The model–market gap is a research disagreement, not a bet instruction.

## Data and integrations

- **The Odds API:** commercial app display and derived values are allowed by its published terms; raw feed resale/repackaging is prohibited. Current free Starter lists 500 credits/month. We use one US region × one head-to-head market request every two hours, rotating eight sports, so each sport is refreshed roughly every 16 hours.
- **CollegeFootballData.com:** current published terms permit commercial derived analytics and model training, with restrictions on exposing or redistributing raw data. Free tier lists 1,000 calls/month and is historical/basic rather than live in-game data.
- **nflverse:** schedule/results dataset is CC BY 4.0 for most releases; the FTN dataset is CC BY-SA 4.0 and is excluded. The NFL worker checks the source timestamp every 30 minutes and downloads the compressed schedule only when the timestamp changes.
- **Supabase:** Auth, Postgres, RLS, private user data, model history and scheduled Edge Functions.
- **Streamlit:** public-first web app; sports markets and public research load without an account, with private account pages shown only after sign-in. The dashboard polls stored values every 60 seconds.
- **Optional Groq:** organizes user-authored notes only; it does not read reference URLs, market feeds or Kalshi data.
- ESPN, TikTok, BBC and other publisher pages remain link-only unless exact commercial/API permission is documented.
- Kalshi and Polymarket market-data ingestion remain disabled pending product-specific permissions.

See [docs/SOURCE_RIGHTS_MATRIX.md](docs/SOURCE_RIGHTS_MATRIX.md) for source-by-source terms and restrictions.

## Background automation and required keys

All three Supabase jobs run independently of whether a person has the website open:

1. The Odds API collector: every two hours, rotates among eight sports; one pull per sport about every 16 hours. Requires `THE_ODDS_API_KEY`.
2. College Football history/model agent: every two hours. Requires `CFBD_API_KEY`; first 10-season backfill is about 20 hours.
3. NFL schedule/model agent: checks the nflverse release timestamp every 30 minutes; no API key required. It downloads the compressed schedule only when the source timestamp changes.

Add The Odds API and CFBD keys only in [Supabase Edge Function Secrets](https://supabase.com/dashboard/project/iyidgcnoytolzqhtywdl/settings/functions). Never put keys in GitHub, public/browser code or chat. Detailed steps: [docs/FREE_BETA_SETUP.md](docs/FREE_BETA_SETUP.md).

## Security and legal boundaries

- Supabase Auth handles email/password accounts and Row Level Security protects user-owned data.
- Provider keys and Supabase service-role keys stay in server-side Edge Function Secrets.
- No sportsbook account passwords, personal trading keys, payment information or wallet credentials are collected.
- No wagers are accepted, routed or executed; no bet-slip links or operator-account connections are enabled.
- Arkansas DraftKings and FanDuel sportsbook terms require 21+ and physical location in-state. Polymarket US separately describes 18+ eligibility under its own terms, but public API access does not grant this app rights to ingest or commercialize its data.
- Kalshi and Polymarket data stays disabled pending the permissions described in the source matrix.

## Limitations

Scheduled tasks are not a 24/7 uptime guarantee. Supabase Free projects may pause after inactivity; Streamlit may sleep; providers can be delayed, unavailable or quota-limited. The Odds API free plan refreshes each sport only about every 16 hours. CFBD free data is historical/basic, not live play-by-play. Production needs paid reliability SLAs, backups, alerting, security/privacy review, legal review and confirmed data-provider rights.

## Tests

Run `python -m compileall -q .` and `python -m unittest discover -s tests -v`. GitHub Actions runs both on pushes and pull requests.
