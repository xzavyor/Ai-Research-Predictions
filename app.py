from datetime import datetime, timezone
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
else:
    from supabase import create_client
    try:
        supabase_config = st.secrets.get("supabase", {})
    except st.errors.StreamlitSecretNotFoundError:
        supabase_config = {}
    supabase_url = supabase_config.get("url", "") if hasattr(supabase_config, "get") else ""
    supabase_key = ""
    if hasattr(supabase_config, "get"):
        supabase_key = supabase_config.get("publishable_key", "") or supabase_config.get("anon_key", "")
    if not supabase_url or not supabase_key:
        st.markdown("<div class='hero'><div class='hero-tag'>Your independent research workspace</div><h1>AI Research Predictions</h1><p>A calmer, clearer way to investigate events, compare evidence and learn from your research.</p></div>", unsafe_allow_html=True)
        st.error("Secure account setup is not finished. The site owner needs to add the Supabase project URL and publishable key in Streamlit Cloud → Settings → Secrets.")
        st.stop()
    supabase_client = create_client(supabase_url, supabase_key)
    if "account_user" not in st.session_state:
        st.session_state.account_user = None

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

    if not st.session_state.account_user:
        st.markdown("<div class='hero'><div class='hero-tag'>Independent research · made simple</div><h1>Think clearly. Research deeply.</h1><p>One place to explore a question, compare reporting, and build a record of what the evidence actually says.</p></div>", unsafe_allow_html=True)
        left, right = st.columns([1.05, .95], gap="large")
        with left:
            st.subheader("A better way to research")
            st.markdown("- **Discover** topics worth investigating\n- **Compare** independent reporting and source dates\n- **Understand** what is known, disputed and still unclear\n- **Track** your own research history privately")
            st.caption("Free beta · Private accounts · Simulated practice only")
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
                        app_url = supabase_config.get("app_url", "https://kalshi-ai-dashboard-mnrvatzzoikgdgktpvbgsl.streamlit.app")
                        supabase_client.auth.reset_password_for_email(reset_email.strip(), {"redirect_to": app_url})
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
                            app_url = supabase_config.get("app_url", "https://kalshi-ai-dashboard-mnrvatzzoikgdgktpvbgsl.streamlit.app")
                            result = supabase_client.auth.sign_up({"email": new_email.strip(), "password": new_password, "options": {"email_redirect_to": app_url}})
                            if result.session and result.user:
                                st.session_state.account_user = {"user_id": str(result.user.id), "email": result.user.email}
                                st.session_state.supabase_access_token = result.session.access_token
                                st.session_state.supabase_refresh_token = result.session.refresh_token
                                st.rerun()
                            st.success("Account created. Check your inbox to confirm your email, then sign in.")
                        except Exception:
                            st.error("Account creation failed. Check the email address.")
        st.stop()

    user_id = st.session_state.account_user["user_id"]
    user_email = st.session_state.account_user["email"]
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

# ----------------------------- helpers ----------------------------------
def money(cents):
    return f"${float(cents)/100:,.2f}"

def clean_domain(url):
    try:
        return urlparse(url).netloc.lower().removeprefix("www.")
    except Exception:
        return ""

def article_domain(article):
    publisher_domain = str(article.get("source_domain") or "").lower().removeprefix("www.")
    return publisher_domain or clean_domain(article.get("link", ""))

def evidence_grade(articles):
    domains = {article_domain(a) for a in articles if article_domain(a)}
    dated = sum(bool(a.get("published_at")) for a in articles)
    if len(articles) < 2:
        return "Insufficient", "Only one or no usable reports were found."
    if len(domains) >= 4 and dated >= 4:
        return "Broad", "Several publishers and dated reports are available."
    if len(domains) >= 2:
        return "Developing", "More than one publisher is represented; check for independent confirmation."
    return "Limited", "Coverage is concentrated. Find another independent source before drawing conclusions."

def local_brief(question, articles, grade):
    if not articles:
        return "No usable reporting was found. Try a more specific or broader search."
    publishers = sorted({a.get("source_name") or clean_domain(a.get("link", "")) for a in articles})
    lines = [
        "### What the search found",
        f"The search returned **{len(articles)} headlines** across **{len(publishers)} publisher labels**.",
        f"**Evidence coverage: {grade}.** This measures source coverage only; it is not a probability or prediction score.",
        "",
        "### Main reporting to inspect",
    ]
    for i, article in enumerate(articles[:6], 1):
        lines.append(f"{i}. **{article.get('title','Untitled')}** — {article.get('source_name','Unknown publisher')}.")
    lines += [
        "",
        "### What remains uncertain",
        "- Headlines are not full articles and may omit context.",
        "- Similar stories may repeat the same original report.",
        "- No outcome probability is estimated from this evidence alone.",
        "",
        "### Next research steps",
        "- Open the original reporting and check its publication date.",
        "- Look for primary documents, official statements or direct data.",
        "- Search for a credible source that disagrees or adds missing context.",
        "- Revisit the question when new evidence appears.",
    ]
    return "\n".join(lines)

def safe_load_trades():
    try:
        return get_trades(user_id, client=supabase_client)
    except Exception:
        st.error("Practice storage is unavailable. Run the current supabase/schema.sql in the connected project and check the app's Supabase Secrets.")
        st.stop()

def save_report(question, brief, articles, grade):
    domains = sorted({article_domain(a) for a in articles if article_domain(a)})
    rows = [{
        "title": a.get("title", "")[:300],
        "publisher": a.get("source_name", "")[:100],
        "url": a.get("link", ""),
        "published_at": a.get("published_at", ""),
    } for a in articles[:30]]
    supabase_client.table("research_reports").insert({
        "user_id": user_id, "question": question[:300], "brief": brief[:20000],
        "evidence_level": grade, "source_count": len(articles),
        "source_domains": domains, "sources": rows,
    }).execute()

# ------------------------------ navigation ------------------------------
with st.sidebar:
    st.markdown("<div style='display:flex;gap:.65rem;align-items:center'><div style='width:38px;height:38px;border-radius:12px;background:linear-gradient(135deg,#6e8fff,#58d9bd);display:grid;place-items:center;color:#071321;font-weight:900;font-size:1.25rem'>✦</div><div><b style='font-size:1rem'>AI RESEARCH</b><div class='mini'>PREDICTIONS</div></div></div>", unsafe_allow_html=True)
    st.divider()
    pages = ["Sports Board", "Overview", "Discover", "Research Lab", "My Watchlist", "Practice Portfolio", "Research History", "Sources & Permissions", "Settings"]
    target = st.session_state.pop("nav_target", None)
    if target in pages:
        st.session_state["workspace_page"] = target
    page = st.radio("WORKSPACE", pages, index=0, key="workspace_page", label_visibility="visible")
    st.divider()
    st.markdown("<span class='pill'>FREE BETA</span>", unsafe_allow_html=True)
    st.caption("Independent news research")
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
        st.rerun()

# ------------------------------ sports board ----------------------------
if page == "Sports Board":
    st.markdown("<div class='hero'><div class='hero-tag'>Live sports intelligence</div><h1>Scores, evidence and context.</h1><p>Live data from a provider whose published terms permit early-stage commercial use with attribution. External news and restricted market data are linked out, not copied into this app.</p></div>", unsafe_allow_html=True)
    sport_dirs = {
        "NFL": ["Cowboys", "Ravens", "Chiefs", "Bills", "Eagles", "49ers", "Lions", "Packers"],
        "NBA": ["Celtics", "Lakers", "Warriors", "Knicks", "Suns", "Bucks", "Nuggets", "Mavericks"],
        "MLB": ["Dodgers", "Yankees", "Braves", "Mets", "Phillies", "Cubs"],
        "NHL": ["Oilers", "Panthers", "Rangers", "Bruins", "Avalanche", "Maple Leafs"],
        "Soccer": ["Premier League", "Champions League", "MLS", "La Liga", "Serie A"],
        "College Football": ["Ohio State", "Georgia", "Alabama", "Texas", "Oregon", "Michigan", "Penn State", "Notre Dame", "Clemson", "LSU", "Tennessee", "Florida State"],
        "College Basketball": ["NCAA Men", "NCAA Women", "March Madness"],
        "Tennis": ["ATP", "WTA", "Grand Slams"],
    }
    st.markdown("#### Sports directory")
    dcols = st.columns(4)
    for i, league in enumerate(sport_dirs):
        with dcols[i % 4]:
            if st.button(league, key=f"dir_{league}", use_container_width=True):
                st.session_state.sport_directory = league
    selected_sport = st.session_state.get("sport_directory", "College Football")
    provider_sport = {
        "Soccer": "Soccer",
        "NBA": "Basketball",
        "College Basketball": "Basketball",
        "Tennis": "Tennis",
    }.get(selected_sport)

    @st.fragment(run_every="60s")
    def render_live_agent_status():
        try:
            status_rows = supabase_client.table("agent_status").select(
                "status,last_heartbeat,last_sports_refresh_at,sports_event_count,sports_feeds_ok,sports_feeds_failed,last_error,kalshi_status,tiktok_status,publisher_news_status,ai_status"
            ).eq("id", 1).limit(1).execute().data or []
            status = status_rows[0] if status_rows else {}
            refresh_time = status.get("last_sports_refresh_at") or status.get("last_heartbeat")
            if refresh_time:
                try:
                    dt = datetime.fromisoformat(str(refresh_time).replace("Z", "+00:00"))
                    refresh_label = dt.astimezone().strftime("%b %d · %I:%M:%S %p")
                except ValueError:
                    refresh_label = str(refresh_time)
            else:
                refresh_label = "Waiting for first run"
            status_text = str(status.get("status") or "waiting").upper()
            metrics = st.columns(4)
            metrics[0].metric("Agent status", status_text)
            metrics[1].metric("Sports events stored", int(status.get("sports_event_count") or 0))
            metrics[2].metric("Feeds okay", int(status.get("sports_feeds_ok") or 0))
            metrics[3].metric("Last refresh", refresh_label)
            if status.get("last_error"):
                st.warning("Latest feed issue: " + str(status["last_error"])[:500])
            st.caption("The collector runs on Supabase's scheduler every minute. The page checks the database every 60 seconds while open. Provider updates are not guaranteed real-time.")
        except Exception:
            st.warning("The live agent status could not be read. Existing account and saved research data remain separate.")
    render_live_agent_status()

    st.markdown(f"#### {selected_sport} · live board")
    if provider_sport:
        @st.fragment(run_every="60s")
        def render_sports_events(sport_name):
            try:
                event_rows = supabase_client.table("agent_sports_events").select(
                    "event_key,sport,competition,home_team,away_team,home_score,away_score,status,starts_at,provider,provider_url,data_updated_at"
                ).eq("sport", sport_name).order("starts_at", desc=True).limit(40).execute().data or []
            except Exception:
                event_rows = []
                st.error("The sports database could not be reached.")
            if not event_rows:
                st.info("No events are currently available from this provider feed. That does not prove there are no games scheduled.")
            else:
                def event_sort(item):
                    status_text = str(item.get("status") or "").lower()
                    is_live = any(word in status_text for word in ("live", "progress", "half", "quarter", "set"))
                    return (0 if is_live else 1, str(item.get("starts_at") or ""))
                event_rows = sorted(event_rows, key=event_sort)[:24]
                cards = st.columns(2)
                for index, item in enumerate(event_rows):
                    with cards[index % 2]:
                        with st.container(border=True):
                            st.caption((item.get("competition") or sport_name) + " · " + str(item.get("status") or "status unavailable").upper())
                            score_text = "—"
                            if item.get("home_score") is not None or item.get("away_score") is not None:
                                score_text = f"{item.get('home_score') or '0'} – {item.get('away_score') or '0'}"
                            st.markdown(f"**{item.get('home_team','Home')}**  vs  **{item.get('away_team','Away')}**")
                            st.markdown(f"<div style='font-size:1.65rem;font-weight:800;letter-spacing:-.04em'>{score_text}</div>", unsafe_allow_html=True)
                            if item.get("starts_at"):
                                try:
                                    starts = datetime.fromisoformat(str(item["starts_at"]).replace("Z","+00:00")).astimezone().strftime("%a %b %d · %I:%M %p")
                                except ValueError:
                                    starts = str(item["starts_at"])
                                st.caption("Event time · " + starts)
                            st.caption("Updated " + str(item.get("data_updated_at") or "time unavailable")[:19].replace("T", " "))
                st.markdown("[Powered by SportScore](https://sportscore.com/)")
                st.caption("Scores and schedules are supplied by SportScore. They can be corrected or delayed; verify important details with the competition or team.")
        render_sports_events(provider_sport)
    elif selected_sport == "College Football":
        st.info("College Football is in the directory. The provider currently exposes its NCAA scoreboard as a public page, but we have not verified a documented API endpoint permitted for automated ingestion. Open its scoreboard directly rather than copying its page into our database.")
        st.markdown("[Open SportScore NCAA College Football scoreboard](https://sportscore.com/gridiron/)")
    else:
        st.info(f"No commercial-use live data provider is configured for {selected_sport}. The app will not scrape unofficial score feeds.")
        if selected_sport == "NFL":
            st.markdown("[Open ESPN NFL coverage](https://www.espn.com/nfl/)")
        elif selected_sport == "MLB":
            st.markdown("[Open MLB official site](https://www.mlb.com/)")
        elif selected_sport == "NHL":
            st.markdown("[Open NHL official site](https://www.nhl.com/)")
    st.markdown("---")
    st.markdown("#### Matchup research")
    st.caption("Search official publisher pages yourself. We open their search pages; we do not scrape, copy or send their articles to AI.")
    matchup = st.text_input("Team or matchup", placeholder="Example: Cowboys vs Ravens", key="safe_matchup_search")
    if matchup.strip():
        query = quote(matchup.strip() + " sports news", safe="")
        link_cols = st.columns(3)
        link_cols[0].markdown(f"[Search ESPN] (https://www.espn.com/search/results?q={query})")
        link_cols[1].markdown(f"[Search TikTok] (https://www.tiktok.com/search?q={quote(matchup.strip(), safe='')})")
        link_cols[2].markdown(f"[Search the web] (https://www.google.com/search?q={query})")
    st.markdown("#### Market data")
    st.warning("Kalshi prices, order books, contract wording and AI analysis of Kalshi data are disabled until written authorization covers this product. Open Kalshi directly to view its own current market pages.")
    st.markdown("[Open Kalshi](https://kalshi.com/)")
    with st.expander("Why some sections are link-only"):
        st.write("Publicly viewable does not automatically mean freely reusable. TikTok prohibits automated scraping without written approval. BBC requires permission for business RSS/metadata use. Kalshi's data terms restrict automated extraction, caching, redistribution and AI use without prior written authorization. ESPN content is link-only until the exact feed/API rights for this use are confirmed.")
    with st.container(border=True):
        st.markdown("**Save this matchup privately**")
        st.caption("This saves the label only. No article text or market data is copied.")
        if st.button("Add matchup to watchlist", type="primary", disabled=not matchup.strip()):
            try:
                supabase_client.table("research_watchlist").insert({
                    "user_id": user_id,
                    "question": f"{selected_sport}: {matchup.strip()}"[:300],
                }).execute()
                st.success("Saved to your private watchlist.")
            except Exception:
                st.info("This matchup may already be saved, or the watchlist could not be reached.")

# ------------------------------ overview --------------------------------
if page == "Overview":
    st.markdown("<div class='hero'><div class='hero-tag'>Your research command center</div><h1>See the story behind the question.</h1><p>Explore events, compare reporting, and build a clearer view from evidence — without getting buried in complicated numbers.</p></div>", unsafe_allow_html=True)
    trades = safe_load_trades()
    exposure = calculate_exposure(trades)
    available = get_available_balance(trades)
    reports = supabase_client.table("research_reports").select("id,question,evidence_level,created_at").eq("user_id", user_id).order("created_at", desc=True).limit(5).execute().data or []
    watch = supabase_client.table("research_watchlist").select("id,question").eq("user_id", user_id).order("created_at", desc=True).limit(5).execute().data or []
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Saved research", str(len(reports)))
    c2.metric("Watchlist topics", str(len(watch)))
    c3.metric("Open practice positions", str(sum(1 for t in trades if t[5] == "OPEN")))
    c4.metric("Practice balance", money(available))
    st.subheader("Start with a question")
    with st.form("quick_research"):
        q = st.text_input("What do you want to understand?", placeholder="Example: What could affect the next U.S. inflation report?")
        submit = st.form_submit_button("Open Research Lab", type="primary")
    if submit and q.strip():
        st.session_state.research_question = q.strip()
        st.session_state.run_research_now = True
        st.session_state.nav_target = "Research Lab"
        st.rerun()
    st.markdown("### Your workspace")
    a,b,c = st.columns(3)
    with a:
        with st.container(border=True):
            st.markdown("**01 · Discover**")
            st.write("Find current reporting on an event or topic.")
            st.caption("Headlines · publishers · dates")
    with b:
        with st.container(border=True):
            st.markdown("**02 · Research**")
            st.write("Build an evidence brief and see what is still unknown.")
            st.caption("AI-assisted · source-backed")
    with c:
        with st.container(border=True):
            st.markdown("**03 · Learn**")
            st.write("Track your practice positions and review outcomes.")
            st.caption("Simulated only · private history")
    if reports:
        st.subheader("Recent research")
        for report in reports:
            with st.container(border=True):
                st.write("**"+report["question"]+"**")
                st.caption(f"{report['evidence_level']} evidence coverage · {report['created_at'][:10]}")

# ------------------------------- discover --------------------------------
elif page == "Discover":
    st.markdown("<div class='kicker'>01 / EXPLORE</div>", unsafe_allow_html=True)
    st.title("Discover what's happening")
    st.write("Search a topic and get a clean reading list from current news coverage.")
    with st.form("discover_form"):
        topic = st.text_input("Topic or event", value=st.session_state.get("discover_topic", ""), placeholder="Example: Federal Reserve interest rates")
        count = st.slider("How many headlines?", 5, 20, 12)
        go = st.form_submit_button("Find reporting", type="primary")
    if go:
        if not topic.strip():
            st.warning("Enter a topic first.")
        else:
            with st.spinner("Finding recent headlines…"):
                try:
                    st.session_state.discover_articles = search_news(topic.strip(), limit=count)
                    st.session_state.discover_topic = topic.strip()
                    st.session_state.discover_error = ""
                except Exception as error:
                    st.session_state.discover_error = type(error).__name__
                    st.session_state.discover_articles = []
    if st.session_state.get("discover_error"):
        st.error("The news search is temporarily unavailable. Try again in a moment.")
    articles = st.session_state.get("discover_articles", [])
    if articles:
        domains = {article_domain(a) for a in articles if article_domain(a)}
        grade, note = evidence_grade(articles)
        x,y,z = st.columns(3)
        x.metric("Headlines found", str(len(articles)))
        y.metric("Publisher domains", str(len(domains)))
        z.metric("Coverage", grade)
        st.caption(note)
        for i,a in enumerate(articles,1):
            with st.container(border=True):
                st.markdown(f"**{i:02d} · {a.get('title','Untitled')}**")
                st.caption(f"{a.get('source_name','Unknown publisher')} · {a.get('published_at') or 'Date not supplied'}")
                if a.get("summary"):
                    st.write(a["summary"])
                st.markdown(f"[Read original report]({a.get('link','#')})")
        if st.button("Investigate this topic in Research Lab", type="primary"):
            st.session_state.research_question = st.session_state.discover_topic
            st.session_state.research_articles = articles
            st.session_state.run_research_now = True
            st.session_state.nav_target = "Research Lab"
            st.rerun()
    else:
        st.info("Your results will appear here. Start with a specific event, person, policy or company.")

# ------------------------------ research lab -----------------------------
elif page == "Research Lab":
    st.markdown("<div class='kicker'>02 / EVIDENCE STUDIO</div>", unsafe_allow_html=True)
    st.title("Research Lab")
    st.write("Ask a clear question. Review multiple reports. Separate facts from assumptions.")
    with st.form("research_form"):
        question = st.text_area("Your research question", value=st.session_state.get("research_question", ""), height=85, placeholder="What is happening, what could change, and what evidence would confirm it?")
        limit = st.slider("Sources to review", 5, 20, 12)
        run = st.form_submit_button("Research question", type="primary")
    if st.session_state.pop("run_research_now", False):
        run = True
        question = st.session_state.get("research_question", "")
    if run:
        if len(question.strip()) < 5:
            st.warning("Write a little more detail so the search has context.")
        else:
            with st.spinner("Collecting independent coverage…"):
                try:
                    articles = search_news(question.strip(), limit=limit)
                    st.session_state.research_articles = articles
                    st.session_state.research_question = question.strip()
                    st.session_state.research_error = ""
                    grade, note = evidence_grade(articles)
                    brief = local_brief(question.strip(), articles, grade)
                    ai_cfg = {}
                    try:
                        ai_cfg = st.secrets.get("ai", {})
                    except st.errors.StreamlitSecretNotFoundError:
                        pass
                    api_key = ai_cfg.get("groq_api_key", "") if hasattr(ai_cfg, "get") else ""
                    if api_key and articles:
                        try:
                            quota = supabase_client.rpc("claim_ai_research_request").execute()
                            allowed = quota.data is True or quota.data == [True]
                            if allowed:
                                from ai_research import summarize_external_news
                                brief = summarize_external_news(question.strip(), articles, api_key)
                            else:
                                st.warning("The shared free AI allowance is used for now. Showing the source-based research outline instead.")
                        except Exception:
                            st.warning("AI is temporarily unavailable. Showing the source-based research outline instead.")
                    st.session_state.research_brief = brief
                    st.session_state.research_grade = grade
                    st.session_state.research_note = note
                except Exception as error:
                    st.session_state.research_error = type(error).__name__
    if st.session_state.get("research_error"):
        st.error("The research search could not be completed. Try another question.")
    if st.session_state.get("research_brief"):
        articles = st.session_state.get("research_articles", [])
        grade = st.session_state.get("research_grade", "Insufficient")
        note = st.session_state.get("research_note", "")
        one,two,three = st.columns(3)
        one.metric("Evidence coverage", grade)
        two.metric("Sources found", str(len(articles)))
        three.metric("Independent domains", str(len({article_domain(a) for a in articles if article_domain(a)})))
        st.caption(note)
        st.markdown("---")
        st.markdown(st.session_state.research_brief)
        st.warning("This is an evidence review, not a calibrated probability, guaranteed prediction, or instruction to place a bet. News search can miss relevant sources.")
        if st.button("Save this research report", type="primary"):
            try:
                save_report(st.session_state.research_question, st.session_state.research_brief, articles, grade)
                st.success("Saved to your private Research History.")
            except Exception:
                st.error("Could not save the report. Check that the latest Supabase schema has been applied.")
        with st.expander("Sources reviewed", expanded=True):
            for i,a in enumerate(articles,1):
                st.markdown(f"**[{i}] {a.get('title','Untitled')}**")
                st.caption(f"{a.get('source_name','Unknown')} · {a.get('published_at') or 'Date unavailable'}")
                st.markdown(f"[Open source]({a.get('link','#')})")
    else:
        st.info("A useful research brief will show the reporting, source coverage, unresolved questions and next steps here.")

# ------------------------------ watchlist -------------------------------
elif page == "My Watchlist":
    st.markdown("<div class='kicker'>03 / FOLLOW</div>", unsafe_allow_html=True)
    st.title("My Watchlist")
    st.write("Keep the questions you want to revisit. These are private to your account.")
    with st.form("watch_add"):
        q = st.text_input("Add a topic or question", placeholder="Example: U.S. jobs report")
        add = st.form_submit_button("Save topic", type="primary")
    if add:
        if len(q.strip()) < 5:
            st.warning("Enter at least five characters.")
        else:
            try:
                supabase_client.table("research_watchlist").insert({"user_id":user_id,"question":q.strip()}).execute()
                st.success("Topic saved.")
            except Exception:
                st.info("That topic may already be on your list.")
    rows = supabase_client.table("research_watchlist").select("id,question,created_at").eq("user_id",user_id).order("created_at",desc=True).execute().data or []
    if not rows:
        st.info("Your watchlist is empty. Save a question to come back to it later.")
    elif st.button("Research all saved topics", type="primary", help="Runs a fresh headline search for each saved topic and stores a source-coverage brief."):
        completed = 0
        with st.spinner("Researching your saved topics…"):
            for saved in rows[:8]:
                try:
                    articles = search_news(saved["question"], limit=10)
                    grade, note = evidence_grade(articles)
                    brief = local_brief(saved["question"], articles, grade)
                    save_report(saved["question"], brief, articles, grade)
                    completed += 1
                except Exception:
                    continue
        st.success(f"Finished {completed} of {min(len(rows), 8)} saved topics. Open Research History to review the briefs.")
    for row in rows:
        with st.container(border=True):
            left,right = st.columns([5,1])
            left.markdown("**"+row["question"]+"**")
            left.caption("Added "+row["created_at"][:10])
            if right.button("Research",key=f"research_{row['id']}"):
                st.session_state.research_question = row["question"]
                st.session_state.run_research_now = True
                st.session_state.nav_target = "Research Lab"
                st.rerun()
            if right.button("Remove",key=f"remove_{row['id']}"):
                supabase_client.table("research_watchlist").delete().eq("id",row["id"]).eq("user_id",user_id).execute()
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

# -------------------------------- settings -------------------------------
elif page == "Settings":
    st.markdown("<div class='kicker'>06 / ACCOUNT</div>", unsafe_allow_html=True)
    st.title("Settings")
    st.markdown("### Account")
    st.write(user_email)
    st.markdown("### Research behavior")
    st.write("- Research uses independent news headlines and excerpts.\n- AI summaries are optional and use the configured provider only when available.\n- Evidence coverage describes source diversity and date coverage, not accuracy.\n- No market data is sent to an AI provider.")
    st.markdown("### Automation")
    st.info("A GitHub Actions worker refreshes public sports-news headline feeds about every 30 minutes and publishes the cache for the Sports Board. Scheduled runs can be delayed by GitHub, and the feed may be incomplete or unavailable. Private watchlists and AI briefs are not automatically processed; no trades are placed.")
    st.markdown("### Trading")
    st.info("Real-money order placement and automated trading are not available. Practice positions are simulations only.")
    st.markdown("### Privacy")
    st.write("Your saved topics, reports and practice positions are private to your signed-in account under Supabase Row Level Security.")
    if st.button("Export my saved research data"):
        reports = supabase_client.table("research_reports").select("*").eq("user_id",user_id).execute().data or []
        watch = supabase_client.table("research_watchlist").select("*").eq("user_id",user_id).execute().data or []
        st.download_button("Download research JSON",data=json.dumps({"reports":reports,"watchlist":watch},indent=2).encode("utf-8"),file_name="my-research-export.json",mime="application/json")
    with st.expander("Delete my account"):
        st.warning("This permanently deletes your account, saved reports, watchlist and practice history.")
        confirm_delete = st.checkbox("I understand this cannot be undone.")
        if st.button("Permanently delete account",disabled=not confirm_delete):
            try:
                supabase_client.rpc("delete_my_account").execute()
                supabase_client.auth.sign_out()
                st.session_state.clear()
                st.success("Account deletion requested. Sign in again only if you intended to keep your account.")
                st.stop()
            except Exception:
                st.error("Account deletion failed. Please contact support.")
