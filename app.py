from datetime import datetime, timezone
import json
from urllib.parse import urlparse
from pathlib import Path
import os
import re

import pandas as pd
import streamlit as st

from paper_trader import get_trades, open_trade, settle_trade
from risk_manager import (
    MAX_CONTRACTS, MAX_EXPOSURE_CENTS, MAX_TRADE_CENTS,
    STARTING_BALANCE_CENTS, calculate_exposure, get_available_balance,
)
from research import search_news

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
    pages = ["Sports Board", "Overview", "Discover", "Research Lab", "My Watchlist", "Practice Portfolio", "Research History", "Settings"]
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
    st.markdown("<div class='hero'><div class='hero-tag'>Sports research desk</div><h1>Matchups. Markets. Research.</h1><p>Compare market information with independent reporting. Clear numbers, small cards, and simple practice scenarios.</p></div>", unsafe_allow_html=True)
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
    dcols = st.columns(7)
    for i, league in enumerate(sport_dirs):
        with dcols[i]:
            if st.button(league, key=f"dir_{league}", use_container_width=True):
                st.session_state.sport_directory = league
    selected_sport = st.session_state.get("sport_directory", "NFL")
    @st.fragment(run_every="60s")
    def render_background_sports_feed(sport_name):
        cache_path = Path(__file__).parent / "data" / "sports_news.json"
        try:
            background_cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
        except (OSError, ValueError):
            background_cache = {}
        background_items = background_cache.get("feeds", {}).get(sport_name, [])
        if background_items:
            st.markdown("#### Latest automatically refreshed headlines")
            st.caption(f"Background feed · last successful file update {background_cache.get('updated_at', 'time unavailable')} · scheduled about every 30 minutes")
            for item in background_items[:4]:
                title = str(item.get("title") or "Untitled")
                link = str(item.get("link") or "")
                source = str(item.get("source_name") or "Unknown source")
                if link.startswith(("https://", "http://")):
                    st.markdown(f"- [{title}]({link}) · {source}")
                else:
                    st.markdown(f"- {title} · {source}")
            st.caption("Headlines are automatically collected, not fact-checked or AI predictions. Open the original sources before relying on them.")
        else:
            st.info("The automatic sports feed is waiting for its first scheduled refresh. You can still research a matchup below.")

    render_background_sports_feed(selected_sport)
    st.caption("Browse a league, then enter the matchup or event you want to investigate.")
    with st.container(border=True):
        st.markdown(f"**{selected_sport} · Matchup finder**")
        with st.form("sports_matchup"):
            team_a, team_b = st.columns(2)
            team_options = sport_dirs[selected_sport]
            first = team_a.selectbox("Team / side A", team_options, index=0, key=f"team_a_{selected_sport}")
            second = team_b.selectbox("Team / side B", team_options, index=1 if len(team_options) > 1 else 0, key=f"team_b_{selected_sport}")
            event_extra = st.text_input("Game date or event detail (optional)", placeholder="Example: Week 8 · Sunday")
            find_matchup = st.form_submit_button("Research matchup", type="primary", use_container_width=True)
        if find_matchup:
            if not first.strip() or not second.strip():
                st.warning("Enter both sides of the matchup.")
            else:
                matchup = f"{first.strip()} vs {second.strip()}"
                query = f"{matchup} {selected_sport} game preview injuries team news"
                with st.spinner("Reviewing recent independent sports reporting…"):
                    try:
                        found = search_news(query, limit=12)
                        grade, note = evidence_grade(found)
                        st.session_state.sports_matchup = matchup
                        st.session_state.sports_articles = found
                        st.session_state.sports_grade = grade
                        st.session_state.sports_note = note
                        st.session_state.sports_detail = event_extra.strip()
                        st.session_state.sports_error = ""
                    except Exception:
                        st.session_state.sports_error = "The news search is temporarily unavailable."
    if st.session_state.get("sports_error"):
        st.error(st.session_state.sports_error)
    if st.session_state.get("sports_matchup"):
        matchup = st.session_state.sports_matchup
        articles = st.session_state.get("sports_articles", [])
        grade = st.session_state.get("sports_grade", "Insufficient")
        domains = {article_domain(a) for a in articles if article_domain(a)}
        left, center, right = st.columns([1.15, 1, 1])
        with left:
            with st.container(border=True):
                st.caption("MATCHUP")
                st.markdown(f"### {html.escape(matchup)}")
                st.caption(st.session_state.get("sports_detail") or selected_sport)
                st.markdown("<span class='pill'>NEWS RESEARCH</span>", unsafe_allow_html=True)
        with center:
            with st.container(border=True):
                st.caption("KALSHI MARKET")
                st.markdown("### Not connected")
                st.caption("Live market price is unavailable until approved market-data access is configured. No quote is being guessed.")
        with right:
            with st.container(border=True):
                st.caption("OUR RESEARCH READ")
                st.markdown(f"### {grade}")
                st.caption("Evidence coverage only — not a win probability or a side recommendation.")
        st.markdown("#### Quick evidence view")
        e1,e2,e3 = st.columns(3)
        e1.metric("Reports found", len(articles))
        e2.metric("Publisher domains", len(domains))
        e3.metric("Dated reports", sum(bool(a.get("published_at")) for a in articles))
        coverage_pct = min(100, round(len(domains) / 6 * 100)) if domains else 0
        circle = f"<div style='width:92px;height:92px;border-radius:50%;background:conic-gradient(#70a0ff {coverage_pct}%,#263650 0);display:grid;place-items:center;margin:auto'><div style='width:68px;height:68px;border-radius:50%;background:#101a2d;display:grid;place-items:center;font-size:1.05rem;font-weight:800;color:#eaf0ff'>{len(domains)}<span style='font-size:.55rem;font-weight:500'>/6</span></div></div>"
        g1,g2 = st.columns([1,3])
        with g1:
            st.markdown(circle, unsafe_allow_html=True)
            st.caption("Publisher breadth")
        with g2:
            st.markdown("**What the evidence says so far**")
            st.caption(st.session_state.get("sports_note", "No source-coverage note available."))
            if len(domains) < 2:
                st.info("Not enough independent publisher coverage to support a research lean.")
            elif len(domains) < 4:
                st.info("Coverage is developing. Check injuries, lineup news, recent form and opposing reporting before drawing a conclusion.")
            else:
                st.info("Coverage is broad. Read original reports and verify key facts; broad coverage is not proof of an outcome.")
        st.markdown("#### Simple practice return calculator")
        st.caption("Illustrative only. Enter a price you have independently verified. This is not a live Kalshi quote or a trade instruction.")
        with st.container(border=True):
            p1,p2,p3 = st.columns(3)
            practice_side = p1.selectbox("Contract side", ["YES", "NO"], key="sports_practice_side")
            entry_cents = p2.number_input("Your entry price (¢)", min_value=1, max_value=99, value=50, key="sports_entry_price")
            stake_dollars = p3.number_input("Practice amount ($)", min_value=1.0, max_value=50.0, value=10.0, step=1.0, key="sports_stake")
            stake_cents = int(round(stake_dollars * 100))
            contracts = stake_cents // int(entry_cents)
            total_cost = contracts * int(entry_cents)
            payout = contracts * 100
            profit = payout - total_cost
            r1,r2,r3,r4 = st.columns(4)
            r1.metric("Contracts", contracts)
            r2.metric("Cost", money(total_cost))
            r3.metric("Payout if correct", money(payout))
            r4.metric("Profit if correct", money(profit))
            st.caption(f"If wrong: lose {money(total_cost)}. Fees, spread and slippage are not included. Simplified practice example.")
            if st.button("Save matchup to my watchlist", type="primary"):
                try:
                    supabase_client.table("research_watchlist").insert({"user_id":user_id,"question":f"{selected_sport}: {matchup}"}).execute()
                    st.success("Saved to your private watchlist.")
                except Exception:
                    st.info("Could not save this matchup. It may already be saved.")
        st.markdown("#### Reporting table")
        if articles:
            table_rows = [{
                "Headline": a.get("title", "Untitled")[:90],
                "Publisher": a.get("source_name", "Unknown"),
                "Date": (a.get("published_at") or "")[:10],
                "Source": a.get("link", ""),
            } for a in articles[:8]]
            st.dataframe(pd.DataFrame(table_rows), use_container_width=True, hide_index=True, column_config={"Source": st.column_config.LinkColumn("Open", display_text="Read")})
            if st.button("Save matchup research report"):
                try:
                    brief = local_brief(matchup, articles, grade)
                    save_report(f"{selected_sport}: {matchup}", brief, articles, grade)
                    st.success("Saved to Research History.")
                except Exception:
                    st.error("Could not save the research report.")
        else:
            st.info("No usable reporting found. Try the teams' full names or a more specific event.")
    else:
        st.markdown("#### Matchup examples")
        ex1,ex2,ex3 = st.columns(3)
        for col, name, desc in [(ex1,"Cowboys vs Ravens","NFL · game preview and team news"),(ex2,"Knicks vs Suns","NBA · injuries and recent form"),(ex3,"Dodgers vs Yankees","MLB · pitching and lineup updates")]:
            with col:
                with st.container(border=True):
                    st.markdown(f"**{name}**")
                    st.caption(desc)
        st.info("Choose a league and enter a matchup to build its research card. Market prices stay marked unavailable until a permitted live data source is connected.")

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
