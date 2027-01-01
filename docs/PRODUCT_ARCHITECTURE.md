# AI Research Predictions — product architecture and launch gates

## Product goal

A multi-user platform where a person can sign in, research event topics, choose an explicit risk budget, and—only after Kalshi's ISV approval—authorize a software workflow to prepare, place, monitor, and manage trades through Kalshi. The user keeps their funds in their Kalshi account; this product is not designed to custody deposits or withdrawals.

The intended user experience is simple: a clear opportunity brief, side and contract explanation, entry range, contract quantity, total cost, worst-case loss, estimated payout, fees, and the user-configured risk budget. Any approved execution layer must show a preview and give the user transparent controls. Profit is never guaranteed.

## Current build

- Supabase Auth for verified email/password accounts.
- Supabase Postgres for practice positions, with row-level security.
- CSV export and self-service account deletion.
- Manual paper-trading positions while live Kalshi data is gated.
- News search from independent Google News RSS results.
- Optional Groq summarization of external headlines only, with source-index references and strict request quotas.
- No live exchange credentials, no real order endpoints, no autonomous live trading.

## Target architecture after written approvals

1. **Identity and user settings:** Supabase Auth; per-user risk settings and audit trail in Postgres. Use only a publishable key in the web app. Never place a Supabase service-role key in browser-facing code or Streamlit Secrets unless it is used by a trusted server-side operation with a narrowly defined purpose.
2. **Kalshi connection:** integrate through Kalshi's approved ISV/Technology Service Vendor route. Do not ask customers to paste or upload personal Kalshi API keys. Do not proxy their passwords, MFA codes, session cookies, or withdrawal credentials.
3. **Data permission boundary:** market listings, event descriptions, contract rules, prices, order books, account balances, positions, orders, and fills stay out of third-party AI prompts unless Kalshi explicitly authorizes the specific use in writing. Store and display only the data permitted by the executed agreements.
4. **Independent research:** gather external sources with publication timestamps, links, and publisher names. Keep unverified statements separate from confirmed facts and show conflicting reporting. Every AI claim must point back to source IDs; missing evidence must be stated.
5. **Decision support:** after permitted data is available, compare the event rules, independent evidence, fees, spread, depth, liquidity, and risk. Distinguish a market-implied price from the model's independent estimate. No result should be called a guaranteed edge.
6. **Risk engine:** separate deterministic limits from AI. The model cannot raise or bypass limits. Enforce per-order limits, per-market exposure, portfolio exposure, daily loss limits, maximum number of open positions, category restrictions, minimum liquidity, price collars, stale-quote checks, and no duplicate orders.
7. **Execution gateway:** only after ISV authorization. Use server-side secrets, idempotency keys, explicit user opt-in, order previews, and strict allowlisted order types. The user can revoke access and trigger a global/user kill switch.
8. **Monitoring and reconciliation:** reconcile intended orders, accepted orders, partial fills, cancellations, settlements, fees and account balances. Alert on mismatches, API errors, stale data, and unexpected open exposure. Never assume an order filled because a request was sent.
9. **Withdrawals and custody:** funds remain in the user's Kalshi account. Cash-out is handled on Kalshi's site/app under Kalshi's own procedures; this platform does not collect or hold customer funds.

## Required launch gates

- Kalshi ISV and Technology Service Vendor due diligence and agreements.
- A Kalshi data license for third-party data display and product use.
- Written, specific permission for AI/ML uses of the intended data sources and fields.
- Legal review of the commercial model, disclosures, and customer eligibility.
- Security review and independent penetration testing before real-money access.
- Production database/backups, monitoring, incident response, data export/deletion, and privacy policy.
- Test evidence for risk limits, partial fills, duplicate requests, reconnection, API outage, settlement and emergency stop.

## AI safety design

The AI may research, explain, compare, draft an order ticket, and alert. It cannot change deterministic risk limits. Once approved, live order placement must be explicitly enabled by the user and constrained by the risk engine. The product must clearly show max loss and fees before execution. Never optimize for turnover or encourage users to recover losses. Never claim that a model guarantees returns.

## Free-tier constraints

The current early beta uses free hosting tiers. Free services can pause, have rate limits, and lack production-grade backups or uptime guarantees. Do not represent the beta as suitable for customer funds or unattended live trading until the infrastructure is upgraded and reviewed.
