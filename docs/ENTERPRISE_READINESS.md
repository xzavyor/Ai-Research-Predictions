# Enterprise readiness plan

**Last reviewed:** 2 January 2027  
**Scope:** Engineering and product roadmap for AI Research Predictions. This is not legal, financial, or regulatory advice.

## Product position

Build a sports and event research terminal, not a sportsbook. The product should help people compare independently generated probabilities with licensed market consensus, inspect the evidence and data freshness, and test ideas in a simulated portfolio. Do not promise profitable outcomes, label model disagreement as guaranteed value, or route real-money wagers.

The first enterprise milestone is trustworthy operation, not maximum feature count. A smaller set of accurate, permissioned, observable data feeds is more valuable than thousands of scraped pages with unclear rights or stale content.

## Current verified foundation

- Streamlit application with Supabase Auth and Postgres.
- Private account data and database-backed practice-trading controls.
- Scheduled Edge Functions for odds, NFL and college-football research.
- NFL historical schedule/results store and a walk-forward Elo/logistic baseline.
- College-football Elo/logistic baseline that requires a chronological holdout gate.
- A source-rights register that distinguishes enabled, link-only and disabled-pending-permission sources.
- GitHub Actions compile and unit-test workflow.

Current blockers are external configuration and operational evidence: the odds and CFBD provider keys are not configured; their live tables are empty; authentication email delivery/redirects still need an end-to-end test; some publisher feeds have returned HTTP 403. A successful code build does not prove a live integration is healthy.

## Non-negotiable product rules

1. **No fabricated coverage.** If a feed is missing, stale, quota-limited or failing, show that status next to the affected market or model.
2. **Separate model from market.** Bookmaker consensus is a benchmark, not our independent prediction. Show both with separate labels and timestamps.
3. **No probability without validation.** A model that fails its minimum sample or holdout gate is research-only and must not appear as a validated forecast.
4. **No look-ahead leakage.** Every feature for a historical or future fixture must use only information available before that fixture. Keep a regression test for this.
5. **No implied guarantee.** Historical holdout performance is not a promise of future accuracy or positive returns.
6. **No unlicensed ingestion.** Publicly accessible pages and endpoints are not automatically licensed for commercial display, caching, redistribution, or AI training.
7. **No real-money execution.** Keep the practice portfolio simulated until a separate legal, licensing, security, payments and exchange-partner review explicitly authorizes a different product.

## Model-quality program

### Evaluation

Track at least:
- Brier score and log loss on chronological holdouts.
- Accuracy only as a secondary, threshold-dependent metric.
- Reliability by probability bucket (forecast probability versus observed frequency).
- Calibration intercept and slope.
- Sample size and coverage by season, league, market type and probability range.
- Performance against simple baselines and, where permitted, a timestamped market-consensus baseline.
- Missing-data rates and feature availability.

Use rolling-origin evaluation across multiple seasons. Keep a final untouched test period for major model changes. Do not repeatedly tune against the same holdout and then continue calling it independent. Store model version, training window, holdout window, source snapshot time, feature schema and evaluation metrics with every published forecast.

Brier score is a proper scoring rule for probabilistic predictions, but it combines calibration, resolution and outcome uncertainty. It should not be treated as a calibration-only measure. Add reliability diagrams and calibration statistics before making calibration claims.

### Model development

Start with transparent baselines (Elo, logistic regression and market consensus). Add player availability, injuries, roster changes, schedule strength, rest, travel, weather and advanced team/player statistics only when a licensed source and point-in-time historical data are available. Each feature must have an availability timestamp to prevent future information leaking into historical training.

Prefer simple, reproducible models until a more complex model demonstrates durable out-of-sample improvement across multiple seasons and leagues. Record model cards and change logs. Run ablation tests so the team knows which inputs actually improve forecasts.

## Data and licensing program

Maintain a source register with:
- Provider and exact product/feed.
- Permitted commercial uses, display, caching, derived analytics and model-training rights.
- Redistribution restrictions, attribution, retention limits and geographic limits.
- Contract/license owner, effective date, review date and evidence URL.
- API key location, quota, rate limits and current integration status.

For each provider, distinguish a personal API connection from a multi-user software integration and from a data-redistribution license. Kalshi's published developer guidance describes separate routes for personal API use, independent software vendor integrations, and data licensing. Do not infer that personal API access grants rights to build a multi-user data product.

Keep publisher pages and social platforms link-only unless the exact feed, API, embed or commercial license authorizes the intended use. Do not scrape around access controls or treat HTTP 200 as permission.

## Reliability and operations

For every scheduled agent:
- Record start, finish, status, provider, selected sport/season, rows read/written, quota remaining and sanitized error.
- Use bounded timeouts, exponential backoff with jitter for retryable failures, and no retries for authorization or permission failures.
- Make writes idempotent and use stable provider IDs plus source timestamps.
- Preserve last-known-good data, but label it stale after a feed-specific freshness threshold.
- Separate provider failure from model failure and from database failure.
- Alert on missed heartbeats, repeated failures, unexpected empty responses, quota depletion and stale production data.
- Add retention/partitioning before history grows materially.
- Test restore procedures, not just backup creation.

Never report a worker as healthy merely because its scheduled function returned HTTP 200. Health should include whether the expected provider call succeeded and whether useful records were actually stored.

## Security and privacy

- Keep service-role/secret keys and provider credentials server-side only.
- Use publishable keys in the client and RLS for every exposed user-data table.
- Keep raw licensed datasets in server-only tables; expose only fields the relevant license permits.
- Review every SECURITY DEFINER function for a fixed search_path, explicit authentication and ownership checks, narrow EXECUTE grants, and tests for cross-user access.
- Enable leaked-password protection and MFA for administrators where supported.
- Test signup, email confirmation, password reset, session refresh, logout and account deletion on the actual deployed URL.
- Keep secrets out of Git, logs, error messages, screenshots and chat.
- Add dependency scanning, pinned versions, lockfiles, code review and a documented incident-response path.

An RLS-enabled table with no policies can be intentionally server-only; verify grants, schema exposure and service-role usage before adding broad policies. Do not create permissive policies merely to silence an advisor.

## User experience

The main board should be compact and mobile-first:
- Event, league and start time.
- Independent model probability and validation label.
- Market consensus, number of books and source timestamp.
- Difference between model and market, clearly described as disagreement rather than expected profit.
- Data freshness and provider status.
- Drill-down evidence, methodology, sample size and model version.

Use a consistent visual hierarchy, small readable tables, restrained charts and clear empty states. Avoid decorative confidence scores unless they are mathematically defined and empirically validated. Explain missing data rather than filling gaps with guesses.

## Phased delivery gates

### Phase 1 — Trustworthy beta
- Resolve email confirmation and password-reset flow on the deployed domain.
- Configure the approved odds and CFBD provider keys in Supabase secrets.
- Verify each feed end-to-end with stored records and timestamps.
- Fix failing source adapters or disable them cleanly.
- Keep the NFL/CFB leakage tests and make CI green on the latest main commit.
- Add a compact operations/health panel.

### Phase 2 — Research quality
- Add reliability tables/plots and calibration statistics.
- Add rolling multi-season backtests and a final untouched holdout.
- Add point-in-time feature availability and model cards.
- Compare model probabilities to timestamped, licensed market consensus.

### Phase 3 — Commercial readiness
- Obtain written data rights for every feed displayed or used in training.
- Complete privacy, security, accessibility and legal reviews.
- Add monitoring, alerting, backups, restore drills and incident response.
- Establish usage limits, quota budgets, support process and transparent pricing.
- Load-test concurrent users and database query patterns before scaling.

### Phase 4 — Scale
- Separate ingestion, model training/inference and web presentation as load justifies.
- Use a durable queue or scheduled job system for long-running work.
- Add multi-region/replica architecture only with measured demand and an operational budget.
- Introduce additional sports only when each sport has a licensed data source, adequate history and its own validation evidence.

## Reference material

- [Streamlit application best practices](https://docs.streamlit.io/develop/concepts/design/best-practices)
- [Streamlit caching and performance](https://docs.streamlit.io/develop/concepts/architecture/caching)
- [Streamlit production scaling](https://docs.streamlit.io/deploy/concepts/production-scaling)
- [Streamlit secrets management](https://docs.streamlit.io/deploy/concepts/secrets)
- [Supabase production security checklist](https://supabase.com/docs/guides/security/production-checklist)
- [Supabase production Edge Function secrets](https://supabase.com/docs/guides/functions/secrets)
- [Supabase architecture guidance](https://supabase.com/docs/guides/getting-started/the-supabase-way-to-build)
- [Kalshi developer and data access routes](https://t.co/1XknCCTcsB)
- [Scikit-learn probability scoring and Brier score](https://scikit-learn.org/stable/modules/model_evaluation.html)
- [Walsh & Joshi, model selection by calibration versus accuracy](https://arxiv.org/abs/2303.06021)

This plan is a working engineering document. Provider terms and API behavior must be rechecked before any paid launch or expansion.
