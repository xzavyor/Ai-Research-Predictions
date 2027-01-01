# Privacy Policy Template — AI Research Predictions Research Desk

**Draft only. Do not publish without completing placeholders and obtaining legal review.**

Effective date: [DATE]

Operator: [LEGAL BUSINESS NAME]  
Contact: [PRIVACY CONTACT EMAIL]  
Address: [BUSINESS ADDRESS]

## Information handled

The beta may process:
- Account email and authentication metadata through Supabase Auth.
- User-created simulated positions, including user-entered event labels, side, practice price, quantity, results, and creation timestamps in Supabase Postgres.
- User-entered independent-news research topics and up to eight public headline titles/excerpts retrieved from Google News RSS.
- Technical logs and service metadata collected by hosting, database, news, and AI providers.

The app does not request Kalshi passwords, MFA codes, session cookies, personal API keys, or withdrawal credentials. It does not custody customer funds or submit real-money Kalshi orders.

## AI research

When the user runs the optional AI research feature, the search topic is used only to retrieve external news. Groq receives only the selected, filtered independent-news headlines and excerpts, not the raw search topic. Do not enter Kalshi contract text, prices, order books, account data, or other Kalshi Data into the AI feature. The app does not intentionally send Kalshi data to the AI provider. Review Groq's current privacy, retention, and data-processing terms before activating the feature for the public.

## Purposes

Information is used to authenticate users, save and display their private practice records, provide requested independent-news summaries, prevent abuse through usage quotas, maintain security, and respond to support requests.

## Sharing and service providers

The app relies on Supabase for authentication/database hosting, Streamlit Community Cloud for app hosting, Google News RSS for headline discovery, and optionally Groq for AI summaries. Complete each provider's data-processing review and contractual requirements before public launch. Do not add analytics, ad tracking, or additional providers without updating this policy.

## User choices and deletion

Users can export their simulated practice history from the Account page and request account deletion from the same page. Account deletion removes the Supabase Auth account and associated practice rows through the configured database cascade. Backups, provider logs, and legally required records may have separate retention periods as described by the providers or applicable law.

## Security and limitations

The beta uses Supabase Auth and database row-level security. No system is perfectly secure. Supabase's free tier can pause inactive projects and does not include automatic database backups. Do not use this beta to store payment credentials or Kalshi account credentials.

## Children and eligibility

This product is not intended for minors. Any future product involving regulated event contracts must apply the eligibility, geographic, identity, and account restrictions required by Kalshi and applicable law.

## Changes and contact

We may update this policy as the product changes. For privacy questions or requests, contact [PRIVACY CONTACT EMAIL].

## Required completion before publication

- Replace every bracketed placeholder.
- Confirm exact hosting, AI, and support providers and their data retention terms.
- Confirm the account deletion flow and any backup retention.
- Add the legal entity/operator identity and jurisdiction.
- Have qualified counsel review the final policy, applicable privacy laws, and Kalshi agreements.
