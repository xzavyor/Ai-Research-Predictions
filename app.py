from datetime import datetime, timezone, timedelta
import json
from urllib.parse import urlparse, quote
import os
import re

import pandas as pd
import streamlit as st

from paper_trader import get_trades, open_trade, settle_trade
from risk_manager import (
    MAX_CONTRACTS, MAX_EXPOSURE_CENTS, MAX_TRADE_CENTS,
    STARTING_BALANCE_CENTS, calculate_exposure, get_available_balance,
)
from supabase_config import StreamlitAuthStorage, read_supabase_settings

st.set_page_config(
    page_title="AI Research Predictions",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------- visual identity ----------------------------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Manrope:wght@500;600;700;800&display=swap');
:root { --ink:#eaf0ff; --muted:#98a6c3; --line:rgba(161,180,220,.14); --panel:#111b31; --blue:#7c9cff; --mint:#65dfc0; }
html, body, [class*="css"] { font-family:'DM Sans',sans-serif; }
.stApp { background:radial-gradient(ellipse at 82% -8%,rgba(81,104,205,.22),transparent 34%),radial-gradient(ellipse at 8% 8%,rgba(45,177,159,.10),transparent 28%),#080e1c; color:var(--ink); }
.block-container { max-width:1180px; padding:1.1rem .9rem 3rem; }
[data-testid="stSidebar"] { background:linear-gradient(180deg,#101a2d,#0b1222); border-right:1px solid var(--line); }
[data-testid="stSidebar"] .block-container { padding-top:1.4rem; }
h1,h2,h3 { font-family:'Manrope',sans-serif; letter-spacing:-.045em; }
h1 { font-size:1.85rem !important; font-weight:800 !important; }
h2 { font-weight:750 !important; }
div[data-testid="stMetric"] { background:linear-gradient(145deg,rgba(23,36,61,.94),rgba(14,24,42,.94)); border:1px solid var(--line); border-radius:13px; padding:.65rem .75rem; }
div[data-testid="stMetricLabel"] { color:#9eacc8; }
div[data-testid="stMetricValue"] { font-family:'Manrope',sans-serif; letter-spacing:-.04em; }
div.stButton > button, div.stDownloadButton > button { border-radius:11px; min-height:2.65rem; font-weight:700; border:1px solid rgba(147,169,215,.22); }
div.stButton > button[kind="primary"], div.stFormSubmitButton > button[kind="primary"] { background:linear-gradient(110deg,#6687f6,#6a9eff); border:0; color:white; }
div[data-testid="stTextInput"] input, div[data-testid="stNumberInput"] input, div[data-testid="stTextArea"] textarea { border-radius:10px; }
div[data-testid="stTabs"] button { font-weight:700; }
div[data-testid="stVerticalBlockBorderWrapper"] { background:linear-gradient(145deg,rgba(20,32,54,.78),rgba(12,21,38,.82)); border:1px solid var(--line); border-radius:17px; }
.hero { padding:1.35rem 1.4rem; border:1px solid rgba(133,159,220,.22); border-radius:22px; background:radial-gradient(circle at 82% 12%,rgba(103,130,244,.27),transparent 32%),linear-gradient(115deg,#14243e,#10192c 65%,#12283a); margin-bottom:1.1rem; }
.hero-tag { color:#8de8d3; font-size:.72rem; font-weight:800; letter-spacing:.15em; text-transform:uppercase; }
.hero h1 { font-size:clamp(1.65rem,3.2vw,2.45rem)!important; margin:.55rem 0 .35rem; line-height:1.08; }
.hero p { color:#bdc9df; font-size:1.02rem; max-width:800px; margin:0; }
.kicker { color:#8aa8ff; font-size:.72rem; font-weight:800; letter-spacing:.14em; text-transform:uppercase; margin-bottom:.25rem; }
.mini { color:#9eacc8; font-size:.83rem; }
.signal { border:1px solid var(--line); border-radius:14px; padding:1rem; background:rgba(18,30,51,.8); }
.signal strong { font-size:1.05rem; }
.pill { display:inline-block; padding:.22rem .55rem; border-radius:99px; background:rgba(103,132,245,.15); color:#a8bdff; font-size:.72rem; font-weight:800; }
a { color:#9db8ff !important; }
hr { border-color:var(--line); }
</style>
""", unsafe_allow_html=True)

# ----------------------------- Supabase auth -----------------------------
if os.environ.get("KALSHI_AI_TEST_MODE") == "1":
    supabase_client = None
    user_id, user_email = "test-user", "test@example.com"
    supabase_config = {}
    is_signed_in = True
    if "account_user" not in st.session_state:
        st.session_state.account_user = None
else:
    from supabase import ClientOptions, create_client
    try:
        streamlit_secrets = st.secrets
    except st.errors.StreamlitSecretNotFoundError:
        streamlit_secrets = {}

    supabase_settings = read_supabase_settings(streamlit_secrets)
    supabase_url = supabase_settings["url"]
    supabase_key = supabase_settings["key"]
    supabase_app_url = (os.environ.get("APP_URL") or supabase_settings["app_url"] or st.context.url).rstrip("/")
    if not supabase_url or not supabase_key:
        st.markdown("<div class='hero'><div class='hero-tag'>Your independent research workspace</div><h1>AI Research Predictions</h1><p>A calmer, clearer way to investigate events, compare evidence and learn from your research.</p></div>", unsafe_allow_html=True)
        st.error("Secure account setup is not finished. Add SUPABASE_URL and SUPABASE_KEY (a publishable key) in Streamlit Cloud → App → Settings → Secrets. The nested [supabase] format is also supported.")
        st.stop()
    supabase_client = create_client(
        supabase_url,
        supabase_key,
        options=ClientOptions(storage=StreamlitAuthStorage(st.session_state)),
    )
    if "account_user" not in st.session_state:
        st.session_state.account_user = None

    # Token-hash callbacks do not depend on a PKCE verifier stored in the
    # browser session that initiated signup. Wait for an explicit button press
    # before consuming the one-time token so email security scanners cannot
    # use it just by previewing the message.
    token_hash = st.query_params.get("token_hash")
    callback_type = st.query_params.get("type")
    if token_hash and callback_type in ("email", "recovery"):
        st.markdown(
            "<div class='hero'><div class='hero-tag'>SECURE ACCOUNT VERIFICATION</div>"
            "<h1>Finish signing in</h1><p>Confirm this one-time email link to activate your account.</p></div>",
            unsafe_allow_html=True,
        )
        st.info("Tap the button below to confirm your email and open your private workspace.")
        if st.button("Confirm email and sign in", type="primary", use_container_width=True):
            try:
                result = supabase_client.auth.verify_otp({
                    "token_hash": token_hash,
                    "type": callback_type,
                })
                if result.session and result.user:
                    st.session_state.account_user = {"user_id": str(result.user.id), "email": result.user.email}
                    st.session_state.supabase_access_token = result.session.access_token
                    st.session_state.supabase_refresh_token = result.session.refresh_token
                    if callback_type == "recovery":
                        st.session_state.password_reset_mode = True
                    st.query_params.clear()
                    st.rerun()
                st.error("The email link could not start a session. Request a new link.")
            except Exception:
                st.query_params.clear()
                st.error("That email link is invalid or expired. Request a new one.")
        st.stop()

    # Keep PKCE code exchange available for existing confirmation links and
    # other Supabase auth flows that still return ?code=...
    auth_code = st.query_params.get("code")
    if auth_code:
        try:
            result = supabase_client.auth.exchange_code_for_session({"auth_code": auth_code})
            if result.session and result.user:
                st.session_state.account_user = {"user_id": str(result.user.id), "email": result.user.email}
                st.session_state.supabase_access_token = result.session.access_token
                st.session_state.supabase_refresh_token = result.session.refresh_token
                if st.session_state.pop("password_reset_pending", False) or st.query_params.get("type") == "recovery":
                    st.session_state.password_reset_mode = True
            st.query_params.clear()
        except Exception:
            st.query_params.clear()
            st.error("That email link is invalid or expired. Request a new one.")

    if st.session_state.account_user and st.session_state.get("supabase_access_token"):
        try:
            supabase_client.auth.set_session(st.session_state.supabase_access_token, st.session_state.supabase_refresh_token)
            verified = supabase_client.auth.get_user()
            active = supabase_client.auth.get_session()
            if not getattr(verified, "user", None) or not active:
                raise RuntimeError("Session could not be verified")
            st.session_state.supabase_access_token = active.access_token
            st.session_state.supabase_refresh_token = active.refresh_token
            st.session_state.account_user = {"user_id": str(verified.user.id), "email": verified.user.email}
        except Exception:
            st.session_state.account_user = None
            st.session_state.pop("supabase_access_token", None)
            st.session_state.pop("supabase_refresh_token", None)

    # Public research is the default. Accounts are used only for private workspace features.
    is_signed_in = (
        os.environ.get("KALSHI_AI_TEST_MODE") == "1"
        or bool(st.session_state.account_user)
    )
    if st.session_state.account_user:
        user_id = st.session_state.account_user["user_id"]
        user_email = st.session_state.account_user["email"]
    elif os.environ.get("KALSHI_AI_TEST_MODE") != "1":
        user_id = None
        user_email = None
    if st.session_state.get("password_reset_mode"):
        st.title("Set a new password")
        with st.form("finish_reset"):
            p1 = st.text_input("New password (12+ characters)", type="password")
            p2 = st.text_input("Confirm new password", type="password")
            submit = st.form_submit_button("Update password", type="primary")
        if submit:
            if len(p1) < 12 or p1 != p2:
                st.error("Use 12+ characters and make both entries match.")
            else:
                try:
                    supabase_client.auth.update_user({"password": p1})
                    st.session_state.password_reset_mode = False
                    st.success("Password updated.")
                    st.rerun()
                except Exception:
                    st.error("Could not update the password. Request a fresh reset link.")
        st.stop()

def render_account_page():
    st.markdown("<div class='hero'><div class='hero-tag'>YOUR PRIVATE WORKSPACE</div><h1>Sign in when you need your own tools.</h1><p>Sports markets, public forecasts, market comparisons and research browsing stay open to everyone. An account is for private saved data and personal tools.</p></div>", unsafe_allow_html=True)
    if st.session_state.get("account_user"):
        st.success("You are signed in.")
        st.write(st.session_state.account_user.get("email", ""))
        st.caption("Your private watchlist, practice portfolio and saved research are available in the sidebar.")
        return

    left, right = st.columns([1.05, .95], gap="large")
    with left:
        st.subheader("Public access stays open")
        st.markdown("- Browse the sports board without an account\\n- View available model forecasts and research stats\\n- Explore source directories and market history\\n- Sign in only when you want private, saved tools")
        st.caption("Free beta · No real-money orders · Private account data")
    with right:
        signin, signup = st.tabs(["Sign in", "Create account"])
        with signin:
            with st.form("signin"):
                email = st.text_input("Email address")
                password = st.text_input("Password", type="password")
                go = st.form_submit_button("Sign in", type="primary", use_container_width=True)
            if go:
                try:
                    result = supabase_client.auth.sign_in_with_password({"email": email.strip(), "password": password})
                    if result.session and result.user:
                        st.session_state.account_user = {"user_id": str(result.user.id), "email": result.user.email}
                        st.session_state.supabase_access_token = result.session.access_token
                        st.session_state.supabase_refresh_token = result.session.refresh_token
                        st.rerun()
                    st.error("Check your email confirmation and try again.")
                except Exception:
                    st.error("Sign-in failed. Check your email and password.")
            with st.form("reset_request"):
                reset_email = st.text_input("Email for password reset")
                reset = st.form_submit_button("Send password reset link")
            if reset:
                try:
                    supabase_client.auth.reset_password_for_email(
                        reset_email.strip(),
                        {"redirect_to": supabase_app_url},
                    )
                    st.session_state.password_reset_pending = True
                except Exception:
                    pass
                st.success("If that account exists, a reset link has been sent.")
        with signup:
            with st.form("signup"):
                new_email = st.text_input("Email address", key="new_email")
                new_password = st.text_input("Password (12+ characters)", type="password", key="new_password")
                confirm = st.text_input("Confirm password", type="password")
                create = st.form_submit_button("Create free account", type="primary", use_container_width=True)
            if create:
                if len(new_password) < 12:
                    st.error("Use at least 12 characters.")
                elif new_password != confirm:
                    st.error("Passwords do not match.")
                else:
                    try:
                        result = supabase_client.auth.sign_up({
                            "email": new_email.strip(),
                            "password": new_password,
                            "options": {"email_redirect_to": supabase_app_url},
                        })
                        if result.session and result.user:
                            st.session_state.account_user = {"user_id": str(result.user.id), "email": result.user.email}
                            st.session_state.supabase_access_token = result.session.access_token
                            st.session_state.supabase_refresh_token = result.session.refresh_token
                            st.rerun()
                        st.success("Account created. Check your inbox to confirm your email, then sign in.")
                    except Exception:
                        st.error("Account creation failed. Check the email address.")


# ----------------------------- helpers ----------------------------------
def money(cents):
    return f"${float(cents)/100:,.2f}"

def clean_domain(url):
    try:
        return urlparse(url).netloc.lower().removeprefix("www.")
    except Exception:
        return ""

def parse_source_urls(raw_text):
    urls = []
    seen = set()
    for line in str(raw_text or "").splitlines():
        candidate = line.strip()
        if not candidate:
            continue
        parsed = urlparse(candidate)
        if parsed.scheme not in ("http", "https") or not parsed.netloc or parsed.username or parsed.password:
            continue
        normalized = parsed.geturl()
        if normalized not in seen:
            seen.add(normalized)
            urls.append(normalized)
        if len(urls) >= 20:
            break
    return urls

def format_time(value):
    if not value:
        return "Time unavailable"
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone().strftime("%b %d · %I:%M %p")
    except (TypeError, ValueError):
        return str(value)[:24]

def save_report(question, brief, source_urls, evidence_level="Insufficient"):
    urls = parse_source_urls("\\n".join(source_urls) if isinstance(source_urls, list) else source_urls)
    domains = sorted({clean_domain(url) for url in urls if clean_domain(url)})
    rows = [{
        "title": "User-added reference link",
        "publisher": clean_domain(url) or "User-supplied link",
        "url": url,
        "published_at": "",
    } for url in urls]
    supabase_client.table("research_reports").insert({
        "user_id": user_id,
        "question": str(question)[:300],
        "brief": str(brief)[:20000],
        "evidence_level": evidence_level,
        "source_count": len(rows),
        "source_domains": domains,
        "sources": rows,
    }).execute()

def load_agent_status():
    try:
        rows = supabase_client.table("agent_status").select(
            "status,last_heartbeat,last_odds_refresh_at,odds_last_sport_key,odds_event_count,odds_books_count,odds_requests_remaining,odds_status,odds_error,cfbd_status,last_cfbd_refresh_at,cfbd_games_count,cfbd_error,nfl_model_status,last_nfl_sync_at,nfl_games_count,nfl_model_error,kalshi_status,tiktok_status,publisher_news_status"
        ).eq("id", 1).limit(1).execute().data or []
        return rows[0] if rows else {}
    except Exception:
        return {}

# ------------------------------ navigation ------------------------------
PUBLIC_PAGES = ["Sports Board", "Overview", "Discover", "Research Lab", "Sources & Permissions"]
PRIVATE_PAGES = ["My Watchlist", "Practice Portfolio", "Research History", "Settings"]
pages = PUBLIC_PAGES + (PRIVATE_PAGES if is_signed_in else []) + ["Account"]

with st.sidebar:
    st.markdown("<div style='display:flex;gap:.65rem;align-items:center'><div style='width:38px;height:38px;border-radius:12px;background:linear-gradient(135deg,#6e8fff,#58d9bd);display:grid;place-items:center;color:#071321;font-weight:900;font-size:1.25rem'>✦</div><div><b style='font-size:1rem'>AI RESEARCH</b><div class='mini'>PREDICTIONS</div></div></div>", unsafe_allow_html=True)
    st.divider()
    target = st.session_state.pop("nav_target", None)
    if target in pages:
        st.session_state["workspace_page"] = target
    current_page = st.session_state.get("workspace_page", "Sports Board")
    if current_page not in pages:
        current_page = "Sports Board"
        st.session_state["workspace_page"] = current_page
    page = st.radio("EXPLORE" if not is_signed_in else "WORKSPACE", pages,
                    index=pages.index(current_page), key="workspace_page", label_visibility="visible")
    st.divider()
    st.markdown("<span class='pill'>PUBLIC BETA</span>", unsafe_allow_html=True)
    st.caption("Markets and public research are open without an account.")
    if is_signed_in and st.session_state.get("account_user"):
        st.caption("Signed in as")
        st.caption(user_email)
        if st.button("Sign out", use_container_width=True):
            try:
                supabase_client.auth.sign_out()
            except Exception:
                pass
            st.session_state.account_user = None
            st.session_state.pop("supabase_access_token", None)
            st.session_state.pop("supabase_refresh_token", None)
            st.session_state["workspace_page"] = "Sports Board"
            st.rerun()
    else:
        st.caption("Browsing as a guest")
        st.caption("Sign in is optional.")

if page == "Account":
    if os.environ.get("KALSHI_AI_TEST_MODE") == "1":
        st.info("Account sign-in is disabled in automated test mode.")
    else:
        render_account_page()

# ------------------------------ sports board ----------------------------
elif page == "Sports Board":
    st.markdown("<div class='hero'><div class='hero-tag'>AI RESEARCH PREDICTIONS · SPORTS INTELLIGENCE</div><h1>Know the market. Question the consensus.</h1><p>Compare bookmaker pricing, no-vig market consensus, event timing and your own research in one clean workspace.</p></div>", unsafe_allow_html=True)

    sport_keys = {
        "College Football": ("americanfootball_ncaaf",),
        "NFL": ("americanfootball_nfl",),
        "NBA": ("basketball_nba",),
        "College Basketball": ("basketball_ncaab",),
        "MLB": ("baseball_mlb",),
        "NHL": ("icehockey_nhl",),
        "Soccer": ("soccer_",),
        "Tennis": ("tennis",),
    }
    directory = list(sport_keys)
    chosen = st.session_state.get("sport_directory", "NFL")
    if chosen not in sport_keys:
        chosen = "NFL"
    dcols = st.columns(4)
    for idx, sport_name in enumerate(directory):
        with dcols[idx % 4]:
            if st.button(sport_name, key=f"sport_nav_{sport_name}", use_container_width=True,
                          type="primary" if chosen == sport_name else "secondary"):
                st.session_state.sport_directory = sport_name
                st.rerun()
    selected_sport = st.session_state.get("sport_directory", "NFL")

    @st.fragment(run_every="60s")
    def render_agent_status():
        status = load_agent_status()
        updated = status.get("last_odds_refresh_at")
        is_stale = True
        if updated:
            try:
                age_seconds = (datetime.now(timezone.utc) - datetime.fromisoformat(str(updated).replace("Z", "+00:00"))).total_seconds()
                is_stale = age_seconds > 3 * 60 * 60
            except (TypeError, ValueError):
                is_stale = True
        s1, s2, s3, s4 = st.columns(4)
        s1.metric("Agent", str(status.get("odds_status") or "Not configured").replace("_", " ").title())
        s2.metric("Events in latest pull", int(status.get("odds_event_count") or 0))
        s3.metric("Books in latest pull", int(status.get("odds_books_count") or 0))
        s4.metric("API credits left", status.get("odds_requests_remaining") if status.get("odds_requests_remaining") is not None else "—")
        if not status.get("last_odds_refresh_at"):
            st.warning("The background market collector is installed but needs a The Odds API key before it can start collecting.")
            with st.expander("Connect the free odds feed"):
                st.markdown("[Create your free API key](https://the-odds-api.com/)")
                st.markdown("[Open secure Supabase Edge Function Secrets](https://supabase.com/dashboard/project/iyidgcnoytolzqhtywdl/settings/functions)")
                st.write("Save the key under the exact name THE_ODDS_API_KEY. Keep it in Supabase only; never paste it into chat or GitHub.")
        elif is_stale:
            st.warning("The last odds snapshot is older than three hours. Treat the prices as stale until the next successful collector run.")
        else:
            st.caption(f"Last background snapshot: {format_time(updated)} · scheduled every two hours on the free 500-credit plan.")
        if status.get("last_odds_refresh_at"):
            st.caption(f"Last league pulled: {status.get('odds_last_sport_key') or 'Unknown'} · one of eight feeds is checked every two hours; each feed rotates about every 16 hours on the free quota.")
        if status.get("odds_error"):
            st.caption("Agent note: " + str(status.get("odds_error"))[:300])

    render_agent_status()
    @st.fragment(run_every="60s")
    def render_odds_events(sport_name):
        try:
            now_utc = datetime.now(timezone.utc)
            cutoff_iso = (now_utc - timedelta(hours=4)).replace(microsecond=0).isoformat()
            fresh_cutoff = (now_utc - timedelta(hours=18)).replace(microsecond=0).isoformat()
            event_rows = supabase_client.table("agent_odds_events").select(
                "event_id,sport_key,sport_title,home_team,away_team,commence_time,last_observed_at,source_url"
            ).gte("commence_time", cutoff_iso).gte("last_observed_at", fresh_cutoff).order("commence_time", desc=False).limit(60).execute().data or []
        except Exception:
            event_rows = []
            st.error("The odds event store could not be reached.")
        def matches_sport(item):
            key = str(item.get("sport_key") or "").lower()
            return any(key == token or (token.endswith("_") and key.startswith(token)) or (token == "tennis" and "tennis" in key) for token in sport_keys[sport_name])
        filtered = [item for item in event_rows if matches_sport(item)]
        if not filtered:
            st.info(f"No upcoming {sport_name} events were returned in the last fresh sport-specific snapshot. This league is checked on a rotating schedule, roughly every 16 hours; an empty board does not mean no game exists.")
            if sport_name == "College Football":
                st.markdown("[Open the NCAA football scoreboard](https://sportscore.com/gridiron/)")
            return

        event_ids = [item["event_id"] for item in filtered[:40]]
        latest = {}
        movement_rows = []
        try:
            consensus_rows = supabase_client.table("agent_odds_consensus_history").select(
                "event_id,outcome_name,consensus_probability,books_count,best_price_american,best_bookmaker,observed_at"
            ).in_("event_id", event_ids).order("observed_at", desc=True).limit(500).execute().data or []
            for row in consensus_rows:
                key = (row.get("event_id"), row.get("outcome_name"))
                if key not in latest:
                    latest[key] = row
            history_cutoff = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
            movement_rows = supabase_client.table("agent_odds_consensus_history").select(
                "event_id,outcome_name,consensus_probability,observed_at"
            ).in_("event_id", event_ids).gte("observed_at", history_cutoff).order("observed_at", desc=False).limit(2000).execute().data or []
        except Exception:
            st.warning("The consensus history could not be loaded for these events.")

        for event in filtered[:24]:
            outcomes = [latest[(event["event_id"], name)] for name in {k[1] for k in latest if k[0] == event["event_id"]}]
            outcomes.sort(key=lambda item: float(item.get("consensus_probability") or 0), reverse=True)
            with st.container(border=True):
                head_left, head_right = st.columns([4, 1])
                head_left.markdown(f"**{event.get('home_team','Home')}**  vs  **{event.get('away_team','Away')}**")
                head_left.caption(f"{event.get('sport_title') or sport_name} · {format_time(event.get('commence_time'))}")
                head_right.markdown("<span class='pill'>MARKET SNAPSHOT</span>", unsafe_allow_html=True)
                if outcomes:
                    out_cols = st.columns(min(len(outcomes), 3))
                    for i, outcome in enumerate(outcomes[:3]):
                        with out_cols[i]:
                            probability = float(outcome.get("consensus_probability") or 0)
                            st.metric(str(outcome.get("outcome_name") or "Outcome"), f"{probability * 100:.1f}%")
                            st.progress(min(1.0, max(0.0, probability)))
                            line = outcome.get("best_price_american")
                            book = outcome.get("best_bookmaker") or "Book not supplied"
                            if line is not None:
                                st.caption(f"Best quote: {int(line):+d} · {book}")
                            st.caption(f"{int(outcome.get('books_count') or 0)} books in consensus")
                    st.caption("No-vig average across available bookmaker quotes. This is market consensus, not an independently validated forecast or bet recommendation.")
                else:
                    st.info("Event found, but no valid two-sided moneyline quotes were supplied in the last snapshot.")
                observed_at = event.get("last_observed_at")
                try:
                    observed_dt = datetime.fromisoformat(str(observed_at).replace("Z", "+00:00"))
                    age_hours = max(0.0, (datetime.now(timezone.utc) - observed_dt).total_seconds() / 3600)
                    freshness = "FRESH" if age_hours <= 3 else ("AGED" if age_hours <= 9 else "STALE")
                    st.caption(f"{freshness} snapshot · observed {format_time(observed_at)} · {age_hours:.1f}h old · The Odds API")
                    if age_hours > 9:
                        st.warning("This market snapshot is aging. Do not treat it as a current executable quote.")
                except (TypeError, ValueError):
                    st.caption("Snapshot time unavailable · The Odds API")
        if movement_rows:
            st.markdown("#### 24-hour market movement")
            movement_event_options = {
                f"{item.get('home_team','Home')} vs {item.get('away_team','Away')}": item["event_id"]
                for item in filtered[:24]
            }
            if movement_event_options:
                selected_event_label = st.selectbox(
                    "Choose a matchup",
                    list(movement_event_options),
                    key=f"movement_event_{sport_name}",
                )
                chosen_event_id = movement_event_options[selected_event_label]
                chosen_history = [row for row in movement_rows if row.get("event_id") == chosen_event_id]
                if chosen_history:
                    chart_df = pd.DataFrame(chosen_history)
                    chart_df["observed_at"] = pd.to_datetime(chart_df["observed_at"], utc=True, errors="coerce")
                    chart_df["consensus_probability"] = pd.to_numeric(chart_df["consensus_probability"], errors="coerce") * 100
                    chart_df = chart_df.dropna(subset=["observed_at", "consensus_probability"])
                    if not chart_df.empty:
                        chart_df = chart_df.pivot_table(
                            index="observed_at",
                            columns="outcome_name",
                            values="consensus_probability",
                            aggfunc="last",
                        ).sort_index()
                        if len(chart_df) >= 2:
                            st.line_chart(chart_df, height=220, y_label="No-vig market consensus (%)")
                            st.caption("Saved snapshots from the last 24 hours. This is market movement, not a model forecast.")
                        else:
                            st.caption("One snapshot is available so far. A movement chart appears after additional scheduled observations.")
                else:
                    st.caption("No 24-hour history for this event yet. Movement appears after the next scheduled observations.")
            else:
                st.caption("No current events are available for a movement chart.")
        elif filtered:
            st.caption("Market-movement history will appear after the next successful scheduled snapshots.")

    render_odds_events(selected_sport)

    if selected_sport == "College Football":
        @st.fragment(run_every="60s")
        def render_college_football_model():
            st.markdown("---")
            st.markdown("#### College Football · independent model vs market")
            try:
                model_status_rows = supabase_client.table("agent_cfb_model_status").select(
                    "status,last_sync_at,latest_season,backfill_next_season,games_stored,training_games,holdout_games,holdout_brier,baseline_brier,holdout_accuracy,predictions_count,last_error"
                ).eq("id", 1).limit(1).execute().data or []
                model_status = model_status_rows[0] if model_status_rows else {}
            except Exception:
                model_status = {}
                st.error("The College Football model status could not be loaded.")
            status_name = str(model_status.get("status") or "needs_cfbd_api_key")
            status_cols = st.columns(4)
            status_cols[0].metric("Model", status_name.replace("_", " ").title())
            status_cols[1].metric("Games in archive", int(model_status.get("games_stored") or 0))
            status_cols[2].metric("Training sample", int(model_status.get("training_games") or 0))
            status_cols[3].metric("Holdout sample", int(model_status.get("holdout_games") or 0))

            if status_name == "needs_cfbd_api_key":
                st.warning("The CollegeFootballData worker is installed and scheduled, but it needs its free API key. No CFB probabilities are being guessed.")
                with st.expander("Activate the College Football model"):
                    st.markdown("[Request a free CollegeFootballData API key](https://collegefootballdata.com/)")
                    st.markdown("[Open Supabase Edge Function Secrets](https://supabase.com/dashboard/project/iyidgcnoytolzqhtywdl/settings/functions)")
                    st.write("Add the key under the exact name CFBD_API_KEY. Keep it in Supabase only; never place it in GitHub or chat.")
            elif status_name == "backfilling_historical_seasons":
                st.info(f"Historical backfill is running. Next season queued: {model_status.get('backfill_next_season')}. The model will not publish probabilities until its later-season holdout test is complete.")
            elif status_name == "warming_up":
                st.info("The model is waiting for enough historical training and holdout games. No probabilities are published yet.")
            elif status_name == "research_only":
                st.warning("The experimental model did not beat its historical-rate baseline by the required margin. No probabilities are published.")
            elif status_name == "validated":
                st.success("The model passed its current out-of-sample holdout test. This is a research quality gate, not a guarantee of future accuracy.")
            elif status_name == "error":
                st.error("The model agent reported: " + str(model_status.get("last_error") or "Unknown error")[:350])

            if model_status.get("holdout_brier") is not None:
                brier_cols = st.columns(3)
                brier_cols[0].metric("Model Brier", f"{float(model_status['holdout_brier']):.3f}")
                brier_cols[1].metric("Baseline Brier", f"{float(model_status.get('baseline_brier') or 0):.3f}")
                accuracy = model_status.get("holdout_accuracy")
                brier_cols[2].metric("Holdout accuracy", f"{float(accuracy) * 100:.1f}%" if accuracy is not None else "—")
                st.caption("Lower Brier is better. The baseline predicts the training-set home-win rate. Training uses earlier seasons; the two most recent completed seasons form the holdout.")
            if model_status.get("last_sync_at"):
                st.caption(f"Last CFB model sync: {format_time(model_status.get('last_sync_at'))} · CollegeFootballData.com")

            if status_name != "validated":
                return

            try:
                predictions = supabase_client.table("agent_cfb_predictions").select(
                    "game_id,season,week,start_date,home_team,away_team,neutral_site,home_win_probability,away_win_probability,holdout_brier,baseline_brier,holdout_accuracy,training_games,holdout_games,generated_at"
                ).order("start_date", desc=False).limit(40).execute().data or []
            except Exception:
                predictions = []
                st.warning("Validated model forecasts could not be loaded.")
            if not predictions:
                st.info("The model is validated, but there are no upcoming FBS games with enough rating data to forecast.")
                return

            cutoff = (datetime.now(timezone.utc) - timedelta(hours=18)).isoformat()
            try:
                odds_events = supabase_client.table("agent_odds_events").select(
                    "event_id,home_team,away_team,last_observed_at"
                ).eq("sport_key", "americanfootball_ncaaf").gte("last_observed_at", cutoff).limit(40).execute().data or []
                event_ids = [row["event_id"] for row in odds_events]
                market_rows = []
                if event_ids:
                    market_rows = supabase_client.table("agent_odds_consensus_history").select(
                        "event_id,outcome_name,consensus_probability,books_count,observed_at"
                    ).in_("event_id", event_ids).order("observed_at", desc=True).limit(500).execute().data or []
            except Exception:
                odds_events, market_rows = [], []
                st.caption("The latest bookmaker market comparison is unavailable. Model forecasts remain shown with their own validation metrics.")

            market_by_event = {}
            for row in market_rows:
                key = (row.get("event_id"), str(row.get("outcome_name") or "").strip().lower())
                if key not in market_by_event:
                    market_by_event[key] = row
            events_by_teams = {}
            for event in odds_events:
                pair = (
                    str(event.get("home_team") or "").strip().lower(),
                    str(event.get("away_team") or "").strip().lower(),
                )
                events_by_teams[pair] = event

            output = []
            for item in predictions:
                home_probability = float(item.get("home_win_probability") or 0)
                away_probability = float(item.get("away_win_probability") or 0)
                pair = (
                    str(item.get("home_team") or "").strip().lower(),
                    str(item.get("away_team") or "").strip().lower(),
                )
                event = events_by_teams.get(pair)
                market_home = None
                market_away = None
                market_age = "Not matched"
                if event:
                    home_row = market_by_event.get((event["event_id"], pair[0]))
                    away_row = market_by_event.get((event["event_id"], pair[1]))
                    if home_row:
                        market_home = float(home_row.get("consensus_probability") or 0)
                    if away_row:
                        market_away = float(away_row.get("consensus_probability") or 0)
                    try:
                        age = max(0.0, (datetime.now(timezone.utc) - datetime.fromisoformat(
                            str(event.get("last_observed_at")).replace("Z", "+00:00")
                        )).total_seconds() / 3600)
                        market_age = f"{age:.1f}h"
                    except (TypeError, ValueError):
                        market_age = "Time unavailable"
                gap = (home_probability - market_home) * 100 if market_home is not None else None
                output.append({
                    "Matchup": f"{item.get('home_team')} vs {item.get('away_team')}",
                    "Kickoff": format_time(item.get("start_date")),
                    "Model home": f"{home_probability * 100:.1f}%",
                    "Model away": f"{away_probability * 100:.1f}%",
                    "Market home": f"{market_home * 100:.1f}%" if market_home is not None else "—",
                    "Model − market": f"{gap:+.1f} pp" if gap is not None else "—",
                    "Market age": market_age,
                })
            st.dataframe(pd.DataFrame(output), use_container_width=True, hide_index=True)
            st.caption("Model–market divergence is a research signal, not an expected-value edge or betting recommendation. Markets are matched by exact team name; unmatched events are left blank.")
            st.markdown("[Model data provided by CollegeFootballData.com](https://collegefootballdata.com/) · [Market data provided by The Odds API](https://the-odds-api.com/)")

        render_college_football_model()

    if selected_sport == "NFL":
        @st.fragment(run_every="60s")
        def render_nfl_model():
            st.markdown("---")
            st.markdown("#### NFL · independent model vs market")
            try:
                nfl_status_rows = supabase_client.table("agent_nfl_model_status").select(
                    "status,last_sync_at,source_updated_at,games_stored,training_games,holdout_games,holdout_brier,baseline_brier,holdout_accuracy,predictions_count,last_error"
                ).eq("id", 1).limit(1).execute().data or []
                nfl_status = nfl_status_rows[0] if nfl_status_rows else {}
            except Exception:
                nfl_status = {}
                st.error("The NFL model status could not be loaded.")

            nfl_state = str(nfl_status.get("status") or "waiting_for_first_sync")
            metric_cols = st.columns(4)
            metric_cols[0].metric("Model", nfl_state.replace("_", " ").title())
            metric_cols[1].metric("Games archived", int(nfl_status.get("games_stored") or 0))
            metric_cols[2].metric("Training sample", int(nfl_status.get("training_games") or 0))
            metric_cols[3].metric("Holdout sample", int(nfl_status.get("holdout_games") or 0))

            if nfl_state == "waiting_for_first_sync":
                st.info("The NFL data agent is waiting for its first schedule release check. No API key is required.")
            elif nfl_state == "warming_up":
                st.info("The NFL Elo model is waiting for enough training and holdout seasons. No percentages are published yet.")
            elif nfl_state == "research_only":
                st.warning("The NFL model did not beat its historical-rate baseline by the required margin. No probabilities are published.")
            elif nfl_state == "validated":
                st.success("The NFL model passed its current time-ordered holdout check. This is not a guarantee of future accuracy.")
            elif nfl_state == "error":
                st.error("NFL data agent: " + str(nfl_status.get("last_error") or "Unknown error")[:350])

            if nfl_status.get("holdout_brier") is not None:
                brier_cols = st.columns(3)
                brier_cols[0].metric("Model Brier", f"{float(nfl_status['holdout_brier']):.3f}")
                brier_cols[1].metric("Baseline Brier", f"{float(nfl_status.get('baseline_brier') or 0):.3f}")
                accuracy = nfl_status.get("holdout_accuracy")
                brier_cols[2].metric("Holdout accuracy", f"{float(accuracy) * 100:.1f}%" if accuracy is not None else "—")
                st.caption("The score-only Elo model uses historical final results, home/neutral site and walk-forward team ratings. It does not include injuries, depth charts or player availability.")
            if nfl_status.get("last_sync_at"):
                st.caption(f"Last schedule sync: {format_time(nfl_status.get('last_sync_at'))} · Source timestamp {nfl_status.get('source_updated_at') or 'unavailable'}")

            if nfl_state != "validated":
                st.caption("The model only publishes future probabilities after its later-season holdout score beats the baseline.")
                return

            try:
                nfl_predictions = supabase_client.table("agent_nfl_predictions").select(
                    "game_id,season,game_type,week,gameday,home_team,away_team,neutral_site,home_win_probability,away_win_probability,holdout_brier,baseline_brier,holdout_accuracy,training_games,holdout_games"
                ).order("gameday", desc=False).limit(50).execute().data or []
            except Exception:
                nfl_predictions = []
                st.warning("Validated NFL forecasts could not be loaded.")
            if not nfl_predictions:
                st.info("The model is validated, but there are no future NFL games with forecast rows at this time.")
                return

            team_names = {
                "ARI": "Arizona Cardinals", "ATL": "Atlanta Falcons", "BAL": "Baltimore Ravens",
                "BUF": "Buffalo Bills", "CAR": "Carolina Panthers", "CHI": "Chicago Bears",
                "CIN": "Cincinnati Bengals", "CLE": "Cleveland Browns", "DAL": "Dallas Cowboys",
                "DEN": "Denver Broncos", "DET": "Detroit Lions", "GB": "Green Bay Packers",
                "HOU": "Houston Texans", "IND": "Indianapolis Colts", "JAX": "Jacksonville Jaguars",
                "KC": "Kansas City Chiefs", "LA": "Los Angeles Rams", "LAC": "Los Angeles Chargers",
                "LV": "Las Vegas Raiders", "MIA": "Miami Dolphins", "MIN": "Minnesota Vikings",
                "NE": "New England Patriots", "NO": "New Orleans Saints", "NYG": "New York Giants",
                "NYJ": "New York Jets", "PHI": "Philadelphia Eagles", "PIT": "Pittsburgh Steelers",
                "SEA": "Seattle Seahawks", "SF": "San Francisco 49ers", "TB": "Tampa Bay Buccaneers",
                "TEN": "Tennessee Titans", "WAS": "Washington Commanders",
            }

            fresh_cutoff = (datetime.now(timezone.utc) - timedelta(hours=18)).isoformat()
            try:
                odds_events = supabase_client.table("agent_odds_events").select(
                    "event_id,home_team,away_team,last_observed_at"
                ).eq("sport_key", "americanfootball_nfl").gte("last_observed_at", fresh_cutoff).limit(50).execute().data or []
                nfl_event_ids = [event["event_id"] for event in odds_events]
                quote_history = []
                if nfl_event_ids:
                    quote_history = supabase_client.table("agent_odds_consensus_history").select(
                        "event_id,outcome_name,consensus_probability,books_count,observed_at"
                    ).in_("event_id", nfl_event_ids).order("observed_at", desc=True).limit(700).execute().data or []
            except Exception:
                odds_events, quote_history = [], []
                st.caption("The latest NFL market comparison is unavailable. Model forecasts remain visible with their own validation metrics.")

            latest_quotes = {}
            for quote in quote_history:
                key = (quote.get("event_id"), str(quote.get("outcome_name") or "").strip().lower())
                if key not in latest_quotes:
                    latest_quotes[key] = quote

            events_by_teams = {}
            for event in odds_events:
                pair = (
                    str(event.get("home_team") or "").strip().lower(),
                    str(event.get("away_team") or "").strip().lower(),
                )
                events_by_teams[pair] = event

            rows = []
            for item in nfl_predictions:
                home_abbr = str(item.get("home_team") or "").strip().upper()
                away_abbr = str(item.get("away_team") or "").strip().upper()
                home_name = team_names.get(home_abbr)
                away_name = team_names.get(away_abbr)
                home_probability = float(item.get("home_win_probability") or 0)
                away_probability = float(item.get("away_win_probability") or 0)
                event = events_by_teams.get((
                    home_name.lower() if home_name else "",
                    away_name.lower() if away_name else "",
                ))
                market_home = None
                market_age = "Not matched"
                if event and home_name:
                    market_row = latest_quotes.get((event["event_id"], home_name.lower()))
                    if market_row:
                        market_home = float(market_row.get("consensus_probability") or 0)
                    try:
                        age = max(0.0, (datetime.now(timezone.utc) - datetime.fromisoformat(
                            str(event.get("last_observed_at")).replace("Z", "+00:00")
                        )).total_seconds() / 3600)
                        market_age = f"{age:.1f}h"
                    except (TypeError, ValueError):
                        market_age = "Time unavailable"
                gap = (home_probability - market_home) * 100 if market_home is not None else None
                rows.append({
                    "Matchup": f"{home_name or home_abbr} vs {away_name or away_abbr}",
                    "Week": item.get("week") or "—",
                    "Date": str(item.get("gameday") or "—"),
                    "Model home": f"{home_probability * 100:.1f}%",
                    "Model away": f"{away_probability * 100:.1f}%",
                    "Market home": f"{market_home * 100:.1f}%" if market_home is not None else "—",
                    "Model − market": f"{gap:+.1f} pp" if gap is not None else "—",
                    "Market age": market_age,
                })
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            st.caption("The model–market gap is a research disagreement, not an expected-value estimate or a wager instruction. Unmatched or stale market data is left blank.")
            st.markdown("[Schedule and results data provided by nflverse](https://nflverse.com/data.html) · [Bookmaker market data provided by The Odds API](https://the-odds-api.com/)")
            st.caption("NFL Elo baseline: 1999+ schedule/results, walk-forward Elo ratings, later-season holdout validation. This model does not include injuries, depth charts, weather or player-level inputs.")

        render_nfl_model()

    st.markdown("---")
    st.markdown("#### Research this matchup")
    matchup = st.text_input("Team or matchup", placeholder="Example: Arkansas vs Tennessee", key="safe_matchup_search")
    if matchup.strip():
        query = quote(matchup.strip() + " sports news", safe="")
        search_cols = st.columns(3)
        search_cols[0].markdown(f"[Search ESPN](https://www.espn.com/search/results?q={query})")
        search_cols[1].markdown(f"[Search TikTok](https://www.tiktok.com/search?q={quote(matchup.strip(), safe='')})")
        search_cols[2].markdown(f"[Search the web](https://www.google.com/search?q={query})")
        if is_signed_in:
            if st.button("Save matchup to watchlist", type="primary"):
                try:
                    supabase_client.table("research_watchlist").insert({
                        "user_id": user_id, "question": f"{selected_sport}: {matchup.strip()}"[:300],
                    }).execute()
                    st.success("Saved to your private watchlist.")
                except Exception:
                    st.info("This matchup may already be saved.")
        else:
            st.caption("You can research this matchup publicly. Sign in only to save it to a private watchlist.")
    with st.expander("How to read these numbers"):
        st.write("Each bookmaker's two-sided moneyline is converted into implied probabilities and normalized to remove that bookmaker's overround. The displayed baseline is the average of those normalized probabilities across the books that returned a valid quote. Best quoted American odds are shown as source comparisons only.")
        st.write("This is not our own trained prediction model, does not prove an edge, and is not a calibrated forecast. The feed can omit games, props, books or states. Always verify freshness and the operator's own rules.")

    st.markdown("#### Restricted data sources")
    st.caption("Kalshi contracts and prices are not connected. The product will not scrape TikTok, ESPN or bookmaker websites. Only the licensed odds API is ingested; other publisher sources are opened directly.")
    source_cols = st.columns(3)
    source_cols[0].markdown("[Open Kalshi](https://kalshi.com/)")
    source_cols[1].markdown("[Open ESPN](https://www.espn.com/)")
    source_cols[2].markdown("[Open TikTok](https://www.tiktok.com/)")
    st.markdown("[Data provided by The Odds API](https://the-odds-api.com/)")


# ------------------------------ overview --------------------------------
elif page == "Overview":
    st.markdown("<div class='hero'><div class='hero-tag'>OPEN SPORTS INTELLIGENCE</div><h1>Research first. Accounts optional.</h1><p>Explore public market snapshots, independent model coverage and source transparency. You do not need an account to use the research dashboard.</p></div>", unsafe_allow_html=True)
    status = load_agent_status()
    cfb_status = {}
    nfl_status = {}
    try:
        rows = supabase_client.table("agent_cfb_model_status").select(
            "status,games_stored,training_games,holdout_games,holdout_brier,baseline_brier,predictions_count,last_sync_at"
        ).eq("id", 1).limit(1).execute().data or []
        cfb_status = rows[0] if rows else {}
    except Exception:
        pass
    try:
        rows = supabase_client.table("agent_nfl_model_status").select(
            "status,games_stored,training_games,holdout_games,holdout_brier,baseline_brier,predictions_count,last_sync_at"
        ).eq("id", 1).limit(1).execute().data or []
        nfl_status = rows[0] if rows else {}
    except Exception:
        pass

    a, b, c, d = st.columns(4)
    a.metric("Events in latest odds pull", int(status.get("odds_event_count") or 0))
    b.metric("Books in latest odds pull", int(status.get("odds_books_count") or 0))
    c.metric("College football model", str(cfb_status.get("status") or "Needs provider key").replace("_", " ").title())
    d.metric("NFL model", str(nfl_status.get("status") or "Waiting").replace("_", " ").title())
    st.caption("Public data is shown only when a provider or model has supplied it. Missing feeds are labelled; the app does not invent prices or probabilities.")

    st.subheader("Research coverage")
    coverage = [
        {"Research feed": "Bookmaker market consensus", "Status": str(status.get("odds_status") or "needs_the_odds_api_key").replace("_", " ").title(),
         "Last update": format_time(status.get("last_odds_refresh_at")) if status.get("last_odds_refresh_at") else "Not yet"},
        {"Research feed": "College football model", "Status": str(cfb_status.get("status") or "needs_cfbd_api_key").replace("_", " ").title(),
         "Last update": format_time(cfb_status.get("last_sync_at")) if cfb_status.get("last_sync_at") else "Not yet"},
        {"Research feed": "NFL model", "Status": str(nfl_status.get("status") or "waiting_for_first_sync").replace("_", " ").title(),
         "Last update": format_time(nfl_status.get("last_sync_at")) if nfl_status.get("last_sync_at") else "Not yet"},
    ]
    st.dataframe(pd.DataFrame(coverage), use_container_width=True, hide_index=True)
    if nfl_status.get("holdout_brier") is not None:
        x, y, z = st.columns(3)
        x.metric("NFL holdout Brier", f"{float(nfl_status['holdout_brier']):.3f}")
        y.metric("NFL baseline Brier", f"{float(nfl_status.get('baseline_brier') or 0):.3f}")
        accuracy = nfl_status.get("holdout_accuracy")
        z.metric("NFL holdout accuracy", f"{float(accuracy) * 100:.1f}%" if accuracy is not None else "—")
        st.caption("The NFL model's historical holdout results are a research diagnostic, not a guarantee of future accuracy.")
    if cfb_status.get("holdout_brier") is not None:
        x, y, z = st.columns(3)
        x.metric("College holdout Brier", f"{float(cfb_status['holdout_brier']):.3f}")
        y.metric("College baseline Brier", f"{float(cfb_status.get('baseline_brier') or 0):.3f}")
        z.metric("Validated forecasts", int(cfb_status.get("predictions_count") or 0))
    st.subheader("Explore the public dashboard")
    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.markdown("**Sports Board**")
            st.write("Browse available events, bookmaker consensus, market movement and validated model comparisons.")
            if st.button("Open Sports Board", type="primary", use_container_width=True):
                st.session_state.nav_target = "Sports Board"
                st.rerun()
    with right:
        with st.container(border=True):
            st.markdown("**Discover**")
            st.write("Open official league, publisher and source directories without signing in.")
            if st.button("Explore sources", use_container_width=True):
                st.session_state.nav_target = "Discover"
                st.rerun()
    st.info("Public sports research never requires an account. Private saved data stays protected; planned personal modules such as newsletters, valuations, time tracking and data collection will be account-only.")

# ------------------------------- discover --------------------------------
elif page == "Discover":
    st.markdown("<div class='kicker'>01 / SOURCE DIRECTORY</div>", unsafe_allow_html=True)
    st.title("Discover the story")
    st.write("Find original reporting and official team updates. We link to publisher pages instead of copying their articles or videos.")
    topic = st.text_input("Team, matchup or research topic", value=st.session_state.get("discover_topic", ""), placeholder="Example: Arkansas vs Tennessee")
    if topic.strip():
        encoded = quote(topic.strip(), safe="")
        general_query = quote(topic.strip() + " sports news", safe="")
        st.markdown("### Open source searches")
        source_cols = st.columns(2)
        with source_cols[0]:
            st.markdown(f"[ESPN search](https://www.espn.com/search/results?q={general_query})")
            st.markdown(f"[Official NCAA coverage](https://www.ncaa.com/search?query={encoded})")
            st.markdown(f"[General web search](https://www.google.com/search?q={general_query})")
        with source_cols[1]:
            st.markdown(f"[TikTok search](https://www.tiktok.com/search?q={encoded})")
            st.markdown("[The Odds API documentation](https://the-odds-api.com/liveapi/guides/v4/)")
            st.markdown("[SportScore NCAA football scoreboard](https://sportscore.com/gridiron/)")
        if is_signed_in:
            if st.button("Save this topic to my watchlist", type="primary"):
                try:
                    supabase_client.table("research_watchlist").insert({
                        "user_id": user_id,
                        "question": topic.strip()[:300],
                    }).execute()
                    st.success("Topic saved privately.")
                except Exception:
                    st.info("This topic may already be saved.")
        else:
            st.caption("Source searches are public. Sign in only if you want to save this topic privately.")
        if st.button("Open a research note for this topic"):
            st.session_state.research_question = topic.strip()
            st.session_state.nav_target = "Research Lab"
            st.rerun()
    else:
        st.info("Enter a team or topic to generate direct links to original sources.")
    st.markdown("---")
    st.markdown("### Official data and publisher directories")
    d1, d2, d3 = st.columns(3)
    with d1:
        st.markdown("**Leagues & competitions**")
        st.markdown("[NFL](https://www.nfl.com/)")
        st.markdown("[NCAA](https://www.ncaa.com/)")
        st.markdown("[NBA](https://www.nba.com/)")
        st.markdown("[MLB](https://www.mlb.com/)")
    with d2:
        st.markdown("**More sports**")
        st.markdown("[NHL](https://www.nhl.com/)")
        st.markdown("[ESPN Soccer](https://www.espn.com/soccer/)")
        st.markdown("[ATP Tour](https://www.atptour.com/)")
        st.markdown("[WTA](https://www.wtatennis.com/)")
    with d3:
        st.markdown("**Research sources**")
        st.markdown("[Reuters](https://www.reuters.com/)")
        st.markdown("[Associated Press](https://apnews.com/)")
        st.markdown("[Official team news](https://www.ncaa.com/)")
        st.markdown("[The Odds API](https://the-odds-api.com/)")
    st.caption("Publisher pages are external sources. This app does not scrape or republish their text, video, photos, captions or live broadcasts.")

# ------------------------------ research lab -----------------------------
elif page == "Research Lab":
    st.markdown("<div class='kicker'>02 / EVIDENCE WORKSPACE</div>", unsafe_allow_html=True)
    st.title("Research Lab")
    st.write("Write your own summary of what you have found, add original source links, and separate facts from assumptions.")
    with st.form("research_form"):
        question = st.text_input(
            "Research question",
            value=st.session_state.get("research_question", ""),
            placeholder="Example: What factors matter most in this matchup?",
        )
        notes = st.text_area(
            "Your own research notes",
            value=st.session_state.get("research_notes", ""),
            height=170,
            placeholder="Summarize what you observed in your own words. Note dates, confirmed facts, disagreements and unknowns.",
        )
        source_text = st.text_area(
            "Original source URLs (one per line)",
            value=st.session_state.get("research_source_text", ""),
            height=90,
            placeholder="https://www.espn.com/...\nhttps://www.ncaa.com/...",
        )
        use_ai = st.checkbox("Create an AI-assisted analysis from my notes", value=True)
        run = st.form_submit_button("Analyze my notes", type="primary")
    if run:
        if len(question.strip()) < 5:
            st.warning("Enter a more specific research question.")
        elif len(notes.strip()) < 20:
            st.warning("Add at least a few sentences of your own notes before analyzing.")
        else:
            source_urls = parse_source_urls(source_text)
            st.session_state.research_question = question.strip()
            st.session_state.research_notes = notes.strip()
            st.session_state.research_source_text = "\n".join(source_urls)
            plain_brief = (
                "### Research question\n" + question.strip() +
                "\n\n### User-authored notes\n" + notes.strip() +
                "\n\n### Reference links\n" +
                ("\n".join(f"- {url}" for url in source_urls) if source_urls else "No source links added.") +
                "\n\n### What remains unknown\n- The linked pages have not been fetched or independently verified by this app.\n- Check dates, primary sources, injuries, lineup news and credible counter-evidence.\n- No independent win probability or proven edge has been calculated."
            )
            brief = plain_brief
            ai_used = False
            if use_ai:
                ai_cfg = {}
                try:
                    ai_cfg = st.secrets.get("ai", {})
                except st.errors.StreamlitSecretNotFoundError:
                    pass
                api_key = ai_cfg.get("groq_api_key", "") if hasattr(ai_cfg, "get") else ""
                if api_key:
                    try:
                        quota = supabase_client.rpc("claim_ai_research_request").execute()
                        allowed = quota.data is True or quota.data == [True]
                        if allowed:
                            from ai_research import summarize_research_notes
                            brief = summarize_research_notes(
                                question.strip(),
                                notes.strip(),
                                source_urls,
                                api_key,
                            )
                            ai_used = True
                        else:
                            st.warning("The shared free AI allowance is used for now. Showing your source-linked note instead.")
                    except Exception as error:
                        st.warning("AI analysis is unavailable right now. Your note is still saved in this session.")
                else:
                    st.info("AI is optional and is not configured yet. Showing your structured research note.")
            st.session_state.research_brief = brief
            st.session_state.research_ai_used = ai_used
            st.session_state.research_source_urls = source_urls
            st.session_state.research_error = ""

    if st.session_state.get("research_error"):
        st.error("The research note could not be prepared.")
    if st.session_state.get("research_brief"):
        source_urls = st.session_state.get("research_source_urls", [])
        left, middle, right = st.columns(3)
        left.metric("Your notes", "Ready")
        middle.metric("Reference links", len(source_urls))
        right.metric("Analysis", "AI-assisted" if st.session_state.get("research_ai_used", False) else "Evidence note")
        st.markdown("---")
        st.markdown(st.session_state.research_brief)
        st.warning("The app does not open or verify your links. AI can organize your notes, but it is not a calibrated sports prediction model and does not provide a betting instruction.")
        if is_signed_in:
            if st.button("Save this research note", type="primary"):
                try:
                    save_report(
                        st.session_state.research_question,
                        st.session_state.research_brief,
                        source_urls,
                        "Limited" if source_urls else "Insufficient",
                    )
                    st.success("Saved to your private Research History.")
                except Exception:
                    st.error("Could not save the note. Check your Supabase connection.")
        else:
            st.info("You can use the Research Lab without an account. Sign in only to save this note to your private history.")
        if source_urls:
            with st.expander("Original source links", expanded=True):
                for url in source_urls:
                    st.markdown(f"- [{clean_domain(url) or url}]({url})")
    else:
        st.info("Your research note will appear here. Add your own observations and links to original sources.")

# ------------------------------ watchlist -------------------------------
elif page == "My Watchlist":
    st.markdown("<div class='kicker'>03 / FOLLOW</div>", unsafe_allow_html=True)
    st.title("My Watchlist")
    st.write("Keep matchups and research questions private to your account.")
    with st.form("watch_add"):
        q = st.text_input("Add a topic or matchup", placeholder="Example: College Football · Arkansas vs Tennessee")
        add = st.form_submit_button("Save topic", type="primary")
    if add:
        if len(q.strip()) < 5:
            st.warning("Enter at least five characters.")
        else:
            try:
                supabase_client.table("research_watchlist").insert({
                    "user_id": user_id,
                    "question": q.strip()[:300],
                }).execute()
                st.success("Topic saved.")
            except Exception:
                st.info("That topic may already be on your list.")
    rows = supabase_client.table("research_watchlist").select(
        "id,question,created_at"
    ).eq("user_id", user_id).order("created_at", desc=True).execute().data or []
    if not rows:
        st.info("Your watchlist is empty. Save a question or matchup to return to it later.")
    for row in rows:
        with st.container(border=True):
            left, middle, right = st.columns([5, 1.3, 1])
            left.markdown("**" + row["question"] + "**")
            left.caption("Saved " + str(row["created_at"])[:10])
            if middle.button("Research", key=f"research_{row['id']}"):
                st.session_state.research_question = row["question"]
                st.session_state.nav_target = "Research Lab"
                st.rerun()
            if right.button("Remove", key=f"remove_{row['id']}"):
                supabase_client.table("research_watchlist").delete().eq(
                    "id", row["id"]
                ).eq("user_id", user_id).execute()
                st.rerun()

# ---------------------------- practice portfolio -------------------------
elif page == "Practice Portfolio":
    st.markdown("<div class='kicker'>04 / LEARN WITHOUT RISKING CASH</div>", unsafe_allow_html=True)
    st.title("Practice Portfolio")
    st.write("Simulated positions only. Nothing here connects to a real account or places orders.")
    trades = safe_load_trades()
    exposure = calculate_exposure(trades)
    available = get_available_balance(trades)
    a,b,c,d = st.columns(4)
    a.metric("Starting balance", money(STARTING_BALANCE_CENTS))
    b.metric("Available practice funds", money(available))
    c.metric("Open exposure", money(exposure))
    d.metric("Open positions", str(sum(1 for t in trades if t[5] == "OPEN")))
    st.caption(f"Limits: {money(MAX_TRADE_CENTS)} per position · {money(MAX_EXPOSURE_CENTS)} total open · {MAX_CONTRACTS} contracts maximum.")
    with st.container(border=True):
        st.subheader("Create a practice position")
        with st.form("practice_open"):
            label = st.text_input("Event or contract label")
            col1,col2,col3 = st.columns(3)
            side = col1.selectbox("Side",["YES","NO"])
            price = col2.number_input("Entry price (cents)",min_value=1,max_value=99,value=50)
            contracts = col3.number_input("Contracts",min_value=1,max_value=MAX_CONTRACTS,value=1)
            cost = int(price)*int(contracts)
            st.caption(f"Practice cost: {money(cost)} · Possible winning payout: {money(100*int(contracts))} before fees.")
            create = st.form_submit_button("Save simulated position",type="primary")
        if create:
            try:
                trade_id = open_trade(label,side,int(price),int(contracts),user_id=user_id,client=supabase_client)
                st.success(f"Practice position #{trade_id} saved.")
                st.rerun()
            except ValueError as error:
                st.error(str(error))
            except Exception:
                st.error("Could not save the position. Check your Supabase schema.")
    if trades:
        df = pd.DataFrame(trades,columns=["id","ticker","side","entry_price","contracts","status","result","created_at"])
        view = df.copy()
        view["Entry cost"] = view["entry_price"]*view["contracts"]/100
        view["Simulated P/L"] = view["result"]/100
        st.subheader("Position history")
        st.dataframe(view[["id","ticker","side","entry_price","contracts","status","Entry cost","Simulated P/L","created_at"]],use_container_width=True,hide_index=True)
        opened = df[df["status"]=="OPEN"]
        if not opened.empty:
            st.subheader("Settle a practice position")
            options = opened["id"].astype(int).tolist()
            with st.form("settle_practice"):
                chosen = st.selectbox("Open position",options,format_func=lambda i:f"#{i} · "+str(opened.loc[opened.id==i,"ticker"].iloc[0]))
                outcome = st.radio("Verified official outcome",["YES","NO"],horizontal=True)
                settle = st.form_submit_button("Settle simulation")
            if settle:
                try:
                    pnl = settle_trade(chosen,outcome,user_id=user_id,client=supabase_client)
                    st.success("Settled. Simulated P/L: "+money(pnl))
                    st.rerun()
                except ValueError as error:
                    st.error(str(error))
        st.download_button("Export practice history (CSV)",df.to_csv(index=False).encode("utf-8"),"practice-history.csv","text/csv")
    else:
        st.info("No practice positions yet. Start with one small simulation.")

# ------------------------------ history ----------------------------------
elif page == "Research History":
    st.markdown("<div class='kicker'>05 / YOUR RECORD</div>", unsafe_allow_html=True)
    st.title("Research History")
    rows = supabase_client.table("research_reports").select("id,question,brief,evidence_level,source_count,source_domains,created_at").eq("user_id",user_id).order("created_at",desc=True).limit(100).execute().data or []
    if not rows:
        st.info("Saved reports will appear here. Research is only stored when you choose Save this research report.")
    for row in rows:
        with st.expander(f"{row['question']} · {row['created_at'][:10]} · {row['evidence_level']}"):
            st.caption(f"{row['source_count']} sources · {', '.join(row.get('source_domains') or [])}")
            st.markdown(row["brief"])
            if st.button("Delete report",key=f"delete_report_{row['id']}"):
                supabase_client.table("research_reports").delete().eq("id",row["id"]).eq("user_id",user_id).execute()
                st.rerun()

# ------------------------ source permissions ------------------------------
elif page == "Sources & Permissions":
    st.markdown("<div class='kicker'>06 / TRANSPARENCY</div>", unsafe_allow_html=True)
    st.title("Sources & permissions")
    st.write("Every automated source has a recorded purpose, status and use restriction. A public URL is not blanket permission to scrape, republish or train on its contents.")
    try:
        source_rows = supabase_client.table("agent_source_registry").select(
            "source_key,source_name,source_url,data_type,permitted_use,attribution_required,status,terms_checked_at,notes"
        ).order("source_name").execute().data or []
    except Exception:
        source_rows = []
    if not source_rows:
        st.info("The source registry is not available yet.")
    for source in source_rows:
        status = str(source.get("status") or "unknown")
        with st.container(border=True):
            top, badge_col = st.columns([4, 1])
            top.markdown(f"**{source.get('source_name','Source')}**")
            badge_col.caption(status.replace("_", " ").title())
            st.caption(str(source.get("data_type") or ""))
            st.write(str(source.get("permitted_use") or "No use description recorded."))
            if source.get("attribution_required"):
                st.caption("Attribution: " + str(source["attribution_required"]))
            if source.get("notes"):
                st.caption(str(source["notes"]))
            if source.get("source_url"):
                st.markdown(f"[Open provider terms / source]({source['source_url']})")
            st.caption("Terms checked: " + str(source.get("terms_checked_at") or "not recorded")[:10])
    st.markdown("---")
    st.markdown("### Current product rules")
    st.write("- We ingest only data from providers whose published terms support this exact app use.")
    st.write("- Publisher content such as ESPN articles, TikTok videos and BBC feeds stays link-only until the correct commercial/API permission is documented.")
    st.write("- Kalshi prices, contracts and order books remain disconnected pending written market-data and AI permissions plus legal review.")
    st.write("- The Odds API normalized odds can be displayed and used for derived analysis under its published terms; raw quote snapshots remain server-side and are not offered as a public data feed.")
    st.write("- No operator credentials are collected and no real-money bets are placed by this app.")

# -------------------------------- settings -------------------------------
elif page == "Settings":
    st.markdown("<div class='kicker'>07 / ACCOUNT & CONNECTIVITY</div>", unsafe_allow_html=True)
    st.title("Settings")
    st.markdown("### Account")
    st.write(user_email)
    st.markdown("### Activate the scheduled sports-odds collector")
    st.write("The background worker is already deployed and scheduled. It needs one provider key before it can collect data.")
    st.markdown("[Create a free The Odds API account](https://the-odds-api.com/)")
    st.caption("The provider currently lists a free Starter plan with 500 credits per month. This app makes one request for one market and one US region every two hours, approximately 360 credits in a 30-day month. It rotates across eight sport feeds, so each feed is checked about every 16 hours. Provider pricing and quotas can change.")
    st.markdown("1. Create your free API key at The Odds API.")
    st.markdown("2. Open [Supabase Edge Function Secrets](https://supabase.com/dashboard/project/iyidgcnoytolzqhtywdl/settings/functions).")
    st.markdown("3. Add a secret with the exact name `THE_ODDS_API_KEY` and paste the provider key as its value, then save.")
    st.markdown("4. Return here. The scheduled worker reads the new secret automatically; no redeploy is needed.")
    st.warning("Never paste an API key into this chat, a public GitHub file, or a public Streamlit form. The secret belongs only in Supabase Edge Function Secrets.")
    current_status = load_agent_status()
    a,b,c1 = st.columns(3)
    a.metric("Collector", str(current_status.get("odds_status") or "Not configured").replace("_", " ").title())
    b.metric("Last successful pull", format_time(current_status.get("last_odds_refresh_at")) if current_status.get("last_odds_refresh_at") else "Not yet")
    c1.metric("Credits remaining", current_status.get("odds_requests_remaining") if current_status.get("odds_requests_remaining") is not None else "—")
    if current_status.get("odds_error"):
        st.caption("Collector note: " + str(current_status["odds_error"])[:400])
    st.caption("The worker checks one sport-specific feed every two hours and rotates through eight feeds; each individual sport is checked about every 16 hours. The website checks saved data every 60 seconds while the page is open. This is not a second-by-second real-time feed.")
    st.markdown("### Activate the College Football research model")
    st.write("A separate scheduled worker backfills ten historical FBS seasons, fits an Elo-based logistic model, and tests it against the two most recent completed seasons before publishing any probabilities.")
    st.markdown("[Request a free CollegeFootballData API key](https://collegefootballdata.com/)")
    st.markdown("[Open secure Supabase Edge Function Secrets](https://supabase.com/dashboard/project/iyidgcnoytolzqhtywdl/settings/functions)")
    st.markdown("Add the key under the exact name CFBD_API_KEY. The agent processes one season each two-hour run during backfill, then refreshes the current season every two hours. This is not live in-game play-by-play.")
    cfb_current = {}
    if supabase_client is not None:
        try:
            cfb_status_rows = supabase_client.table("agent_cfb_model_status").select(
                "status,last_sync_at,games_stored,training_games,holdout_games,holdout_brier,baseline_brier,predictions_count,last_error"
            ).eq("id", 1).limit(1).execute().data or []
            cfb_current = cfb_status_rows[0] if cfb_status_rows else {}
        except Exception:
            st.caption("College Football model status is temporarily unavailable.")
    ca, cb, cc = st.columns(3)
    ca.metric("College model", str(cfb_current.get("status") or "Needs key").replace("_", " ").title())
    cb.metric("Games archived", int(cfb_current.get("games_stored") or 0))
    cc.metric("Validated forecasts", int(cfb_current.get("predictions_count") or 0))
    if cfb_current.get("last_error"):
        st.caption("CFB agent note: " + str(cfb_current["last_error"])[:350])
    st.markdown("### NFL research model")
    st.write("The NFL agent uses the public nflverse schedule/results release, which is updated when its upstream source changes. It checks the provider timestamp every 30 minutes and downloads the compressed schedule only when that timestamp changes. No API key is needed.")
    nfl_current = {}
    if supabase_client is not None:
        try:
            nfl_rows = supabase_client.table("agent_nfl_model_status").select(
                "status,last_sync_at,games_stored,training_games,holdout_games,holdout_brier,baseline_brier,predictions_count,last_error"
            ).eq("id", 1).limit(1).execute().data or []
            nfl_current = nfl_rows[0] if nfl_rows else {}
        except Exception:
            st.caption("NFL model status is temporarily unavailable.")
    na, nb, nc = st.columns(3)
    na.metric("NFL model", str(nfl_current.get("status") or "Waiting").replace("_", " ").title())
    nb.metric("NFL games archived", int(nfl_current.get("games_stored") or 0))
    nc.metric("Validated forecasts", int(nfl_current.get("predictions_count") or 0))
    if nfl_current.get("last_error"):
        st.caption("NFL agent note: " + str(nfl_current["last_error"])[:350])
    st.markdown("[nflverse data and attribution details](https://nflverse.com/data.html)")
    st.markdown("### AI summaries")
    st.write("Optional Groq summaries process only notes you write and the source URLs you add as references. The AI does not open links, ingest odds feeds, read publisher articles or receive Kalshi data.")
    st.markdown("[Groq API keys](https://console.groq.com/keys)")
    st.caption("To enable AI summaries, add `[ai]` with `groq_api_key = \"YOUR_KEY\"` to Streamlit Cloud → App → Settings → Secrets. The AI feature remains optional.")
    st.markdown("### Jurisdiction and age")
    st.info("This is an information and research product, not a sportsbook or prediction-market operator. It does not accept deposits, route wagers, or provide bet-slip links. In Arkansas, DraftKings and FanDuel sportsbook terms require users to be at least 21 and physically in the state. Polymarket US separately states that new users must be 18+ and that it is available across the US except Nevada, with sports trading unavailable in Michigan. That is the venue's own eligibility statement, not a legal opinion or a guarantee that every contract is available to every user. Complete the venue's own KYC and check current local requirements.")
    st.markdown("### Restricted integrations")
    st.write("- Kalshi: data integration disabled until written third-party market-data and AI use authorization is confirmed, and Arkansas legal status is reviewed.")
    st.write("- Polymarket US: public endpoints do not require a key, but its app terms prohibit commercial redistribution and AI/ML training without an express license; no data is ingested. [Read its terms](https://polymarket.us/tos).")
    st.write("- TikTok: public content is link-only; automated scraping is not enabled.")
    st.write("- ESPN and other publishers: links only until a commercial feed/API license is confirmed.")
    st.write("- Real-money trading and automatic wagering: not available.")
    st.markdown("### Privacy")
    st.write("Your saved research notes, watchlist and practice positions are private to your signed-in account under Supabase Row Level Security. Public sports odds and derived consensus are shared product data.")
    if st.button("Export my saved research data"):
        reports = supabase_client.table("research_reports").select("*").eq("user_id", user_id).execute().data or []
        watch = supabase_client.table("research_watchlist").select("*").eq("user_id", user_id).execute().data or []
        st.download_button(
            "Download research JSON",
            data=json.dumps({"reports": reports, "watchlist": watch}, indent=2).encode("utf-8"),
            file_name="my-research-export.json",
            mime="application/json",
        )
    with st.expander("Delete my account"):
        st.warning("This permanently deletes your account, saved reports, watchlist and practice history.")
        confirm_delete = st.checkbox("I understand this cannot be undone.")
        if st.button("Permanently delete account", disabled=not confirm_delete):
            try:
                supabase_client.rpc("delete_my_account").execute()
                supabase_client.auth.sign_out()
                st.session_state.clear()
                st.success("Account deletion requested. Sign in again only if you intended to keep your account.")
                st.stop()
            except Exception:
                st.error("Account deletion failed. Please contact support.")
