# $0 Supabase and AI setup for AI Research Predictions

This setup keeps the early beta on free tiers. Do not select a paid plan, add a billing upgrade, or share keys in chat.

## 1. Create the Supabase project

1. Open [Supabase](https://supabase.com/dashboard) and create an account.
2. Create a project and choose the Free plan.
3. Wait until the project is ready.
4. In the project's Connect dialog or Settings → API Keys, copy:
   - Project URL
   - Publishable API key beginning with `sb_publishable_`

**Use the publishable key only. Never use or disclose a secret key beginning `sb_secret_` or the legacy `service_role` key.** The publishable key is safe to place in app configuration only because the SQL schema enables row-level security and the server uses the signed-in user's session.

Official docs: [Supabase API keys](https://supabase.com/docs/guides/getting-started/api-keys).

## 2. Create the private practice database

1. Open the Supabase project's SQL Editor.
2. Open this repository's `supabase/schema.sql`.
3. Copy the complete contents into a new SQL query.
4. Run it once and confirm there are no SQL errors.

The schema creates user-owned practice positions, row-level security, atomic server-side risk checks and settlement, account deletion, and AI usage quotas.

## 3. Configure email sign-in and password reset

1. In Supabase, open Authentication → URL Configuration.
2. Set the Site URL to:

   `https://kalshi-ai-dashboard-mnrvatzzoikgdgktpvbgsl.streamlit.app`

3. Add the same URL to Redirect URLs.
4. Keep email confirmation enabled.
5. The default Supabase email sender is rate-limited. A public launch with more traffic may require custom SMTP, which may cost money; the beta should stay within free-tier limits.

Official docs: [Supabase Auth redirect URLs](https://supabase.com/docs/guides/auth/redirect-urls).

## 4. Connect Supabase to Streamlit

1. Open [Streamlit Community Cloud](https://share.streamlit.io/).
2. Open the AI Research Predictions app's Settings → Secrets.
3. Add this TOML, replacing the placeholders:

   ```toml
   [supabase]
   url = "https://YOUR-PROJECT.supabase.co"
   publishable_key = "sb_publishable_YOUR_KEY"
   app_url = "https://kalshi-ai-dashboard-mnrvatzzoikgdgktpvbgsl.streamlit.app"
   ```

4. Save the secrets and let the app restart.
5. The website should then show the email sign-up and sign-in screen.

Never paste the key into GitHub source files, issues, or chat. The app accepts the old `anon_key` setting for migration compatibility, but new projects should use `publishable_key`.

## 5. Optional: enable independent-news AI

The AI assistant only summarizes independent news headlines and excerpts. It must not receive Kalshi contract text, rules, prices, order books, positions, account data, or other Kalshi Data.

1. Open [Groq API Keys](https://console.groq.com/keys).
2. Create an API key on the Free plan.
3. Do not upgrade to a paid plan or add billing.
4. Add this separate block in Streamlit Secrets:

   ```toml
   [ai]
   groq_api_key = "YOUR_GROQ_API_KEY"
   ```

5. Save secrets and allow the app to restart.

The app uses `openai/gpt-oss-20b` with a shared cap of 80 requests per day and an individual cap of 5 per user per day, with at least 60 seconds between an individual user's requests. Groq currently lists a 100/day Free-plan limit for this model; the provider can change limits. If no key is configured, the AI section explains that the service is not connected.

Official docs: [Groq quickstart](https://console.groq.com/docs/quickstart) and [Groq rate limits](https://console.groq.com/docs/rate-limits?model=all&plan=free).

## 6. Before inviting public users

- Complete the privacy and terms templates in `docs/` with your legal business name and support contact.
- Have qualified counsel review the documents and the product's applicable legal obligations.
- Do not enable Kalshi market feeds, AI processing of Kalshi Data, Kalshi customer account connections, or live trading until Kalshi has approved the ISV/technology-vendor arrangement, data license, and AI/ML use in writing.
- Do not ask users for personal Kalshi API keys.
- Do not claim that AI can guarantee profits.

## Free-tier limitations

Supabase Free may pause inactive projects and does not include automatic backups. Its default email sending is limited. Groq Free is rate-limited. These are beta services, not a production uptime or disaster-recovery plan. No paid service is required for the described early-beta setup, but higher usage, custom SMTP, backups, and production hosting may later cost money.
