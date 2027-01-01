# AI Research Predictions — product architecture

## Product goal

Make independent research easy to understand: users ask a question, compare reporting, see what is known and uncertain, and save their research. The product is an evidence workspace, not a guaranteed betting system.

## Current application

- **Overview:** one obvious starting point for a research question.
- **Discover:** current independent news headlines, publisher names, dates, excerpts, and original links.
- **Research Lab:** source-backed evidence brief; optional AI summary separates reported information, counter-evidence, scenarios, unknowns, and update triggers.
- **My Watchlist:** private saved questions with a one-click research sweep for up to eight topics.
- **Practice Portfolio:** simulated positions with server-enforced limits.
- **Research History:** private saved reports.
- **Settings:** account and privacy controls, feature status, and export.

## Data architecture

Supabase Auth provides verified email/password accounts. Supabase Postgres stores private practice positions, watchlist topics, and research reports. Row Level Security restricts each user's records to their authenticated user ID. Private AI quota tables have RLS enabled and no client policies. The app uses a publishable key only; never put a service-role or secret key in public app configuration.

The practice ledger uses atomic database functions to enforce limits: $1,000 starting simulated balance, $50 per position, $200 total open exposure, and 50 contracts maximum. The AI usage counter caps optional AI requests. The app can still search and save source-based research without an AI provider key.

## Research and prediction language

A source-coverage label is based on the number of publisher domains and dated headlines returned. It is not a measure of truth, accuracy, or probability. AI summaries may describe conditional scenarios and a tentative qualitative lean only when multiple sources support it. They must identify counter-evidence, cite the supplied source IDs, and state when no lean can be supported. No numerical probability, guaranteed win rate, or expected return may be invented.

The current headline search is a discovery aid, not exhaustive research or fact verification. Users should open original articles, find primary documents, compare independent reporting, and check whether multiple outlets are repeating one underlying source.

## Free-tier automation

Research runs on demand. The Watchlist research sweep performs a bounded, user-initiated refresh and saves source-based briefs. It is not a continuously running background agent. Any future scheduled worker must respect source terms, provider quotas, duplicate detection, freshness, audit logging, and account-level controls. It must not place trades.

## Kalshi data and real-money restrictions

The public app does not connect to personal Kalshi accounts, display live Kalshi data, or place real-money orders. Kalshi data display, third-party trading, and AI/ML use of Kalshi data remain gated until the required written ISV, data-license, and AI permissions are received. The independent-news AI path must not receive Kalshi market data, rules, prices, order books, or account details.

## Future approval-gated work

1. Kalshi ISV / Technology Service Vendor approval and a data license.
2. Specific written permission for each intended AI/ML use of Kalshi data.
3. Reviewed account connection through the approved route; never collect user passwords or personal API keys.
4. Independent risk engine with per-order, portfolio, daily-loss, liquidity, stale-quote, price-collar, and duplicate-order checks.
5. Explicit user authorization, order preview, idempotency, reconciliation, audit logs, and emergency stop.
6. Production monitoring, backups, incident response, privacy review, and independent security testing.

Any future execution layer must keep customer funds in their own Kalshi account. Profit is never guaranteed. The AI cannot raise or bypass deterministic risk limits.
