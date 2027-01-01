from datetime import datetime, timezone
import os

import pandas as pd
import streamlit as st

from kalshi_client import (
    add_orderbook_quotes,
    get_market_history,
    get_open_markets,
)
from paper_trader import get_trades, open_trade, settle_trade
from risk_manager import (
    MAX_CONTRACTS,
    MAX_EXPOSURE_CENTS,
    MAX_TRADE_CENTS,
    STARTING_BALANCE_CENTS,
    calculate_exposure,
    check_trade,
    get_available_balance,
)
from strategy import analyze_markets
from trade_planner import contract_scenario
from research import search_news


# ---------------------------------------------------------------------------
# Page setup and visual system
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Kalshi Research Desk",
    page_icon="K",
    layout="wide",
    initial_sidebar_state="expanded",
)


# Supabase Auth + Postgres provide persistent user accounts and private practice records.
if os.environ.get("KALSHI_AI_TEST_MODE") == "1":
    supabase_client = None
    user_id = "test-user"
    user_email = "test@example.com"
else:
    from supabase import create_client

    try:
        supabase_config = st.secrets.get("supabase", {})
    except st.errors.StreamlitSecretNotFoundError:
        supabase_config = {}
    supabase_url = supabase_config.get("url", "") if hasattr(supabase_config, "get") else ""
    supabase_publishable_key = ""
    if hasattr(supabase_config, "get"):
        supabase_publishable_key = (
            supabase_config.get("publishable_key", "")
            or supabase_config.get("anon_key", "")
        )

    if not supabase_url or not supabase_publishable_key:
        st.title("Kalshi AI is setting up secure accounts")
        st.info(
            "The site owner must create a free Supabase project and add its URL and "
            "publishable key in Streamlit Cloud Secrets before account access opens."
        )
        st.stop()

    supabase_client = create_client(supabase_url, supabase_publishable_key)
    if "account_user" not in st.session_state:
        st.session_state.account_user = None

    # Complete Supabase PKCE links for sign-up confirmation and password recovery.
    auth_code = st.query_params.get("code")
    if auth_code:
        try:
            auth_result = supabase_client.auth.exchange_code_for_session({"auth_code": auth_code})
            if auth_result.session and auth_result.user:
                st.session_state.account_user = {
                    "user_id": str(auth_result.user.id), "email": auth_result.user.email
                }
                st.session_state.supabase_access_token = auth_result.session.access_token
                st.session_state.supabase_refresh_token = auth_result.session.refresh_token
                if st.session_state.pop("password_reset_pending", False) or st.query_params.get("type") == "recovery":
                    st.session_state.password_reset_mode = True
            st.query_params.clear()
        except Exception:
            st.query_params.clear()
            st.error("That email link is invalid or expired. Request a new link and try again.")

    # Rehydrate the session from this browser's Streamlit session state.
    if st.session_state.account_user and st.session_state.get("supabase_access_token"):
        try:
            supabase_client.auth.set_session(
                st.session_state.supabase_access_token,
                st.session_state.supabase_refresh_token,
            )
            verified = supabase_client.auth.get_user()
            verified_user = getattr(verified, "user", None)
            active_session = supabase_client.auth.get_session()
            if not verified_user or not active_session:
                raise RuntimeError("The saved login session could not be verified.")
            st.session_state.supabase_access_token = active_session.access_token
            st.session_state.supabase_refresh_token = active_session.refresh_token
            st.session_state.account_user = {
                "user_id": str(verified_user.id),
                "email": verified_user.email,
            }
        except Exception:
            st.session_state.account_user = None
            st.session_state.pop("supabase_access_token", None)
            st.session_state.pop("supabase_refresh_token", None)

    if not st.session_state.account_user:
        st.title("Welcome to Kalshi AI")
        st.write("Create a free account or sign in to your private workspace.")
        sign_in_tab, create_tab = st.tabs(["Sign in", "Create account"])
        with sign_in_tab:
            with st.form("supabase_sign_in"):
                email = st.text_input("Email address", key="signin_email")
                password = st.text_input("Password", type="password", key="signin_password")
                submitted = st.form_submit_button("Sign in", type="primary", use_container_width=True)
            if submitted:
                try:
                    result = supabase_client.auth.sign_in_with_password(
                        {"email": email.strip(), "password": password}
                    )
                    if result.session and result.user:
                        st.session_state.account_user = {
                            "user_id": str(result.user.id), "email": result.user.email
                        }
                        st.session_state.supabase_access_token = result.session.access_token
                        st.session_state.supabase_refresh_token = result.session.refresh_token
                        st.rerun()
                    st.error("Sign-in needs a verified account. Check your email confirmation.")
                except Exception:
                    st.error("Sign-in failed. Check your email and password.")

            with st.form("supabase_password_reset_request"):
                reset_email = st.text_input("Email for password reset")
                reset_submitted = st.form_submit_button("Send password reset link")
            if reset_submitted:
                try:
                    app_url = supabase_config.get(
                        "app_url",
                        "https://kalshi-ai-dashboard-mnrvatzzoikgdgktpvbgsl.streamlit.app",
                    )
                    supabase_client.auth.reset_password_for_email(
                        reset_email.strip(), {"redirect_to": app_url}
                    )
                    st.session_state.password_reset_pending = True
                    st.success("If an account exists for that address, a password reset link has been sent.")
                except Exception:
                    st.success("If an account exists for that address, a password reset link has been sent.")
        with create_tab:
            with st.form("supabase_create_account"):
                new_email = st.text_input("Email address", key="register_email")
                new_password = st.text_input("Password (12+ characters)", type="password", key="register_password")
                confirm_password = st.text_input("Confirm password", type="password", key="register_confirm")
                create_submitted = st.form_submit_button(
                    "Create free account", type="primary", use_container_width=True
                )
            if create_submitted:
                if len(new_password) < 12:
                    st.error("Use a password with at least 12 characters.")
                elif new_password != confirm_password:
                    st.error("The passwords do not match.")
                else:
                    try:
                        result = supabase_client.auth.sign_up(
                            {"email": new_email.strip(), "password": new_password,
                             "options": {"email_redirect_to": supabase_config.get(
                                 "app_url",
                                 "https://kalshi-ai-dashboard-mnrvatzzoikgdgktpvbgsl.streamlit.app",
                             )}}
                        )
                        if result.session and result.user:
                            st.session_state.account_user = {
                                "user_id": str(result.user.id), "email": result.user.email
                            }
                            st.session_state.supabase_access_token = result.session.access_token
                            st.session_state.supabase_refresh_token = result.session.refresh_token
                            st.rerun()
                        st.success("Account created. Check your email to confirm it, then sign in.")
                    except Exception:
                        st.error("Account creation failed. Check the email address.")
        st.caption("Practice only. Live trading is not enabled.")
        st.stop()

    if st.session_state.get("password_reset_mode"):
        st.title("Choose a new password")
        with st.form("supabase_password_reset_complete"):
            new_password = st.text_input("New password (12+ characters)", type="password")
            confirm_password = st.text_input("Confirm new password", type="password")
            complete_reset = st.form_submit_button("Update password", type="primary")
        if complete_reset:
            if len(new_password) < 12:
                st.error("Use a password with at least 12 characters.")
            elif new_password != confirm_password:
                st.error("The passwords do not match.")
            else:
                try:
                    supabase_client.auth.update_user({"password": new_password})
                    st.session_state.password_reset_mode = False
                    st.success("Password updated. You can now use your new password.")
                    st.rerun()
                except Exception:
                    st.error("Password update failed. Request a fresh reset link and try again.")
        st.stop()

    user_id = st.session_state.account_user["user_id"]
    user_email = st.session_state.account_user["email"]

st.markdown(
    """
    <style>
      .block-container { max-width: 1440px; padding: 2rem 2.25rem 3rem; }
      [data-testid="stSidebar"] { border-right: 1px solid rgba(128, 150, 190, 0.16); }
      [data-testid="stSidebar"] > div:first-child { padding-top: 1.5rem; }
      [data-testid="stSidebar"] [role="radiogroup"] label { padding: .55rem .65rem; border-radius: 9px; }
      [data-testid="stSidebar"] [role="radiogroup"] label:hover { background: rgba(128,150,190,.10); }
      h1, h2, h3 { letter-spacing: -0.035em; }
      div.stButton > button { border-radius: 9px; font-weight: 650; min-height: 2.55rem; }
      div[data-testid="stMetric"] { background: rgba(128,150,190,.045); }
      div[data-testid="stTabs"] button { font-weight: 650; }
      .topline { display:flex; align-items:center; gap:.55rem; opacity:.65; font-size:.78rem; letter-spacing:.08em; text-transform:uppercase; font-weight:700; }
      .brand-mark { display:inline-flex; align-items:center; justify-content:center; width:30px; height:30px; border-radius:8px; background:#2D6CDF; color:white; font-weight:850; letter-spacing:-.05em; }
      .hero-panel {
        padding: 1.55rem 1.7rem; border: 1px solid rgba(128,150,190,.18);
        border-radius: 16px; background: linear-gradient(115deg, rgba(45,108,223,.13), rgba(25,32,48,.12));
        margin-bottom: 1.15rem;
      }
      .hero-kicker { color:#74A7FF; font-size:.72rem; font-weight:750; letter-spacing:.12em; text-transform:uppercase; }
      .hero-title { font-size:clamp(1.7rem,4vw,2.35rem); line-height:1.08; font-weight:800; letter-spacing:-.055em; margin:.4rem 0 .5rem; }
      .hero-subtitle { opacity: 0.78; font-size: 1rem; margin: 0; }
      .section-kicker {
        color: #74A7FF; font-size: 0.72rem; font-weight: 700;
        letter-spacing: 0.10em; text-transform: uppercase;
      }
      div[data-testid="stMetric"] {
        border: 1px solid rgba(128, 150, 190, 0.20);
        border-radius: 14px; padding: 0.8rem 0.95rem;
        background: rgba(120, 140, 180, 0.055);
      }
      div[data-testid="stMetricLabel"] { opacity: 0.78; }
      div[data-testid="stDataFrame"] { border-radius: 12px; overflow: hidden; }
      .small-muted { opacity: 0.70; font-size: 0.82rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


def render_hero():
    st.markdown(
        """
        <div class="hero-panel">
          <div class="hero-kicker">Independent research · Private practice workspace</div>
          <div class="hero-title">Kalshi AI Research Desk</div>
          <p class="hero-subtitle">
            Research outside sources, track simulated positions, and understand risk.
            Kalshi data and live execution are gated pending written approval.
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.info(
        "EARLY ACCESS — This build supports private accounts, independent-source AI research, "
        "and simulated practice only. It does not place real-money orders or promise profits."
    )


def money(cents):
    return "$" + f"{float(cents) / 100:,.2f}"


def market_activity(market):
    for key in ("volume_24h_fp", "volume_24h", "volume_fp", "volume"):
        try:
            value = float(market.get(key) or 0)
            if pd.notna(value):
                return max(0.0, value)
        except (TypeError, ValueError):
            continue
    return 0.0


def safe_get_trades(user_id, client=None):
    try:
        return get_trades(user_id, client=client)
    except Exception:
        st.error(
            "Private practice storage is unavailable. Confirm that the Supabase SQL "
            "setup in supabase/schema.sql has been run and that the app's Supabase "
            "URL and publishable key are correct."
        )
        st.stop()


def trades_frame(user_id, client=None):
    rows = safe_get_trades(user_id, client=client)
    columns = [
        "id", "ticker", "side", "entry_price", "contracts",
        "status", "result", "created_at",
    ]
    return pd.DataFrame(rows, columns=columns) if rows else pd.DataFrame(columns=columns)


# ---------------------------------------------------------------------------
# Market data: 10 pages of listings, plus a bounded order-book fallback.
# The public market-list endpoint can contain empty quote placeholders. When
# that happens, check up to 300 high-activity markets via batch orderbooks.
# ---------------------------------------------------------------------------
@st.cache_data(ttl=90, show_spinner="Loading open markets and checking quotes…")
def load_market_data(no_markets=False):
    if os.environ.get("KALSHI_AI_TEST_MODE") == "1":
        if no_markets:
            return {
                "markets": [],
                "markets_loaded": 0,
                "orderbooks_checked": 0,
                "markets_with_quotes": 0,
                "list_quote_markets": 0,
                "orderbook_error": "",
                "refreshed_at": datetime.now(timezone.utc).isoformat(),
            }
        sample = [{
            "ticker": "TEST-CI-MARKET",
            "title": "Test market for dashboard rendering",
            "yes_bid_dollars": "0.4000",
            "yes_ask_dollars": "0.4200",
            "volume_fp": "100.00",
            "volume_24h_fp": "20.00",
            "open_interest_fp": "50.00",
            "liquidity_dollars": "12.00",
            "rules_primary": "Test-only market data.",
        }]
        return {
            "markets": sample,
            "markets_loaded": 1,
            "orderbooks_checked": 0,
            "markets_with_quotes": 1,
            "list_quote_markets": 1,
            "orderbook_error": "",
            "refreshed_at": datetime.now(timezone.utc).isoformat(),
        }

    all_markets = get_open_markets(limit=1000, max_pages=10)
    initial_rankings = analyze_markets(all_markets)
    already_quoted = set(initial_rankings["ticker"].astype(str)) if not initial_rankings.empty else set()

    missing_quotes = [
        market for market in all_markets
        if market.get("ticker") and str(market.get("ticker")) not in already_quoted
    ]
    missing_quotes.sort(key=market_activity, reverse=True)

    # Three bounded calls at most (100 tickers per request). This avoids
    # issuing one request per market while focusing on the most active listings.
    orderbook_candidates = missing_quotes[:300]
    orderbooks_checked = 0
    orderbook_error = ""
    if orderbook_candidates:
        try:
            enriched = add_orderbook_quotes(orderbook_candidates, batch_size=100)
            replacements = {
                str(market.get("ticker")): market
                for market in enriched
                if market.get("ticker")
            }
            all_markets = [
                replacements.get(str(market.get("ticker")), market)
                for market in all_markets
            ]
            orderbooks_checked = len(orderbook_candidates)
        except Exception as error:
            orderbook_error = f"{type(error).__name__}: {error}"

    final_rankings = analyze_markets(all_markets)
    return {
        "markets": all_markets,
        "markets_loaded": len(all_markets),
        "orderbooks_checked": orderbooks_checked,
        "markets_with_quotes": len(final_rankings),
        "list_quote_markets": len(initial_rankings),
        "orderbook_error": orderbook_error,
        "refreshed_at": datetime.now(timezone.utc).isoformat(),
    }


@st.cache_data(ttl=300, show_spinner="Loading recent market history…")
def load_market_history(ticker):
    if os.environ.get("KALSHI_AI_TEST_MODE") == "1":
        return {"candlesticks": []}
    return get_market_history(ticker, period_interval=60)


@st.cache_data(ttl=300, show_spinner="Searching recent headlines…")
def load_news_headlines(query):
    return search_news(query, limit=15)


def history_frame(candles):
    points = []
    for candle in candles:
        price_blocks = [
            candle.get("price") or {},
            candle.get("yes_bid") or {},
            candle.get("yes_ask") or {},
        ]
        close_cents = None
        try:
            for price_data in price_blocks:
                if not isinstance(price_data, dict):
                    continue
                close_dollars = price_data.get("close_dollars")
                close_legacy = price_data.get("close")
                if close_dollars not in (None, ""):
                    close_cents = float(close_dollars) * 100
                    break
                if close_legacy not in (None, ""):
                    # Legacy candlestick responses report integer cent prices.
                    close_cents = float(close_legacy)
                    break
            if close_cents is None:
                continue

            timestamp = candle.get("end_period_ts")
            if timestamp is None or not 0 <= close_cents <= 100:
                continue
            points.append({
                "Time": pd.to_datetime(timestamp, unit="s", utc=True),
                "Market price (¢)": close_cents,
            })
        except (TypeError, ValueError, OverflowError):
            continue

    if not points:
        return pd.DataFrame()
    return pd.DataFrame(points).drop_duplicates("Time").set_index("Time").sort_index()


# ---------------------------------------------------------------------------
# Sidebar navigation and data refresh
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown('<div class="topline"><span class="brand-mark">K</span> KALSHI RESEARCH</div>', unsafe_allow_html=True)
    st.markdown("### Your workspace")
    st.caption("Choose what you want to do:")
    page = st.radio(
        "Go to",
        [
            "1. Find markets",
            "2. Practice trades",
            "3. Demo account",
            "4. Results",
            "5. News & context",
            "6. AI research & controls",
            "7. How to use",
            "8. Account",
        ],
        help="Kalshi market access is awaiting written approval. News research and simulated practice are available.",
    )
    st.divider()
    if os.environ.get("KALSHI_AI_TEST_MODE") == "1":
        refresh_clicked = st.button("Refresh market data", use_container_width=True)
    else:
        refresh_clicked = False
        st.button("Kalshi market access pending", disabled=True, use_container_width=True)
    st.caption("Live Kalshi market data is hidden pending written approval.")
    st.caption(f"Signed in as {user_email}")
    if st.button("Sign out"):
        try:
            supabase_client.auth.sign_out()
        except Exception:
            pass
        st.session_state.account_user = None
        st.session_state.pop("supabase_access_token", None)
        st.session_state.pop("supabase_refresh_token", None)
        st.rerun()

if refresh_clicked:
    load_market_data.clear()
    load_market_history.clear()
    st.rerun()

render_hero()

# Third-party display of Kalshi data and AI processing of Kalshi data require
# written data-license/AI authorization. Keep production market data off until approved.
if os.environ.get("KALSHI_AI_TEST_MODE") != "1":
    st.warning(
        "Live Kalshi market data, AI analysis of Kalshi data, and live trade routing "
        "are disabled pending the required written Kalshi approvals."
    )

try:
    if os.environ.get("KALSHI_AI_TEST_MODE") == "1":
        data = load_market_data(no_markets=os.environ.get("KALSHI_AI_TEST_NO_MARKETS") == "1")
    else:
        data = {
            "markets": [],
            "markets_loaded": 0,
            "orderbooks_checked": 0,
            "markets_with_quotes": 0,
            "list_quote_markets": 0,
            "orderbook_error": "",
            "refreshed_at": "",
        }
    raw_markets = data["markets"]
    markets = analyze_markets(raw_markets)
    load_error = ""
except Exception as error:
    data = {
        "markets_loaded": 0,
        "orderbooks_checked": 0,
        "markets_with_quotes": 0,
        "list_quote_markets": 0,
        "orderbook_error": "",
        "refreshed_at": "",
    }
    raw_markets = []
    markets = pd.DataFrame()
    load_error = f"{type(error).__name__}: {error}"

if load_error:
    st.error("Market data could not be loaded.")
    st.code(load_error)
    st.info(
        "Use Refresh market data to retry. The paper-trading records are separate "
        "from the live market feed."
    )

if data.get("refreshed_at"):
    try:
        refresh_time = pd.to_datetime(data["refreshed_at"], utc=True).strftime("%b %d, %Y · %I:%M:%S %p UTC")
    except (TypeError, ValueError):
        refresh_time = "Unknown"
else:
    refresh_time = "Not available"


# ---------------------------------------------------------------------------
# Kalshi demo account connection — read-only balance verification.
# Credentials are stored in Streamlit secrets, never in source control or UI.
# ---------------------------------------------------------------------------
if page == "3. Demo account":
    st.markdown('<div class="section-kicker">ACCOUNT / DEMO ENVIRONMENT</div>', unsafe_allow_html=True)
    st.header("Kalshi connection status")
    st.info(
        "Kalshi account connections are not enabled in this beta. This product will use "
        "Kalshi's approved ISV connection route after written authorization; it will not "
        "collect your Kalshi password or personal API key."
    )
    st.caption(
        "This app does not hold customer money. If a future approved integration is enabled, "
        "funds remain in your Kalshi account and withdrawals are handled directly by Kalshi."
    )


# ---------------------------------------------------------------------------
# Market scanner
# ---------------------------------------------------------------------------
if page == "1. Find markets":
    st.markdown('<div class="section-kicker">MARKETS / DISCOVERY</div>', unsafe_allow_html=True)
    st.header("1. Find markets")
    st.write(
        "This area will display eligible Kalshi markets after the required ISV and data "
        "permissions are approved. Live market data is intentionally unavailable in this beta."
    )

    if os.environ.get("KALSHI_AI_TEST_MODE") == "1":
        metric_columns = st.columns(4)
        metric_columns[0].metric("Open markets loaded", f"{data['markets_loaded']:,}")
        metric_columns[1].metric("Two-sided quotes", f"{len(markets):,}")
        metric_columns[2].metric("Order books checked", f"{data['orderbooks_checked']:,}")
        metric_columns[3].metric("Top rows shown", f"{min(10, len(markets)):,}")
        st.caption(f"Last refresh: {refresh_time}")
    else:
        st.info(
            "Market listings and quotes are hidden while the Kalshi ISV and data-license "
            "approval process is pending. This page will activate only after written approval."
        )
        st.markdown(
            "**Activation checklist**\n"
            "- Kalshi ISV / technology-vendor approval\n"
            "- Data license for the specific data fields shown\n"
            "- Written AI/ML permission before any market data enters an AI model\n"
            "- Reviewed risk controls and authorized order-routing design"
        )

    if data.get("orderbook_error"):
        st.warning(
            "The market list loaded, but the additional order-book check had an issue. "
            "Some markets may be missing from the ranking."
        )
        with st.expander("See data connection detail"):
            st.code(data["orderbook_error"])

    if markets.empty:
        if os.environ.get("KALSHI_AI_TEST_MODE") != "1":
            st.info(
                "Kalshi market data is gated pending the required written agreements. "
                "Use News & context for independent reporting or Practice trades for manual simulations."
            )
        else:
            st.info(
                "The market list loaded, but no valid two-sided YES quotes were found "
                "in the checked sample. This is a data-coverage issue, not evidence "
                "that Kalshi has no open markets."
            )
        st.markdown(
            "**What was checked**\n"
            f"- Open market listings loaded: {data['markets_loaded']:,}\n"
            f"- Additional order books checked: {data['orderbooks_checked']:,}\n"
            "- A market is ranked only when both sides of its YES quote are valid."
        )
        st.button(
            "Try loading the market data again",
            on_click=lambda: (load_market_data.clear(), load_market_history.clear()),
        )
    else:
        with st.container(border=True):
            st.markdown("**Find a market**")
            search = st.text_input(
                "Search by event name or ticker",
                placeholder="Example: basketball, inflation, KX...",
                help="Type a word or ticker fragment. Leave blank to see every ranked market.",
            )
            filter_columns = st.columns([1, 1])
            max_volume = int(max(0, markets["volume_24h"].max()))
            min_volume = filter_columns[0].number_input(
                "Minimum 24-hour volume",
                min_value=0,
                max_value=max_volume,
                value=0,
                step=1,
            )
            sort_choice = filter_columns[1].selectbox(
                "Sort results by",
                [
                    "Research score",
                    "Highest 24-hour volume",
                    "Tightest spread",
                    "Nearest closing time",
                ],
            )

        filtered = markets.copy()
        if search.strip():
            title_match = filtered["title"].astype(str).str.contains(search.strip(), case=False, regex=False, na=False)
            ticker_match = filtered["ticker"].astype(str).str.contains(search.strip(), case=False, regex=False, na=False)
            filtered = filtered[title_match | ticker_match]
        filtered = filtered[filtered["volume_24h"] >= float(min_volume)]

        if sort_choice == "Highest 24-hour volume":
            filtered = filtered.sort_values(["volume_24h", "research_score"], ascending=[False, False])
        elif sort_choice == "Tightest spread":
            filtered = filtered.sort_values(["spread_cents", "research_score"], ascending=[True, False])
        elif sort_choice == "Nearest closing time":
            filtered = filtered.sort_values("hours_to_close", ascending=True, na_position="last")
        else:
            filtered = filtered.sort_values("research_score", ascending=False)

        st.caption(
            f"Showing {len(filtered):,} matching markets. The score ranks observable "
            "market activity and quote quality — it does not rank the chance of an outcome."
        )

        if filtered.empty:
            st.info("No markets match those filters. Clear the search or lower the volume filter.")
        else:
            st.subheader("Research shortlist")
            st.caption("These are the highest market-quality scores in your filtered list — not predictions or instructions to buy.")
            shortlist = filtered.head(3)
            shortlist_columns = st.columns(len(shortlist))
            for column, (_, candidate) in zip(shortlist_columns, shortlist.iterrows()):
                with column:
                    with st.container(border=True):
                        st.markdown(f"**{candidate['title']}**")
                        st.metric("Market-quality score", f"{candidate['research_score']:.1f}/100")
                        st.caption(f"YES {candidate['yes_bid_cents']:.1f}¢ bid · {candidate['yes_ask_cents']:.1f}¢ ask")
                        st.caption(f"Spread {candidate['spread_cents']:.1f}¢ · 24h volume {candidate['volume_24h']:,.0f}")
                        st.caption(str(candidate["research_note"]))
            display_columns = [
                "research_score", "title", "ticker", "midpoint_cents",
                "spread_cents", "volume_24h", "open_interest",
            ]
            st.dataframe(
                filtered[display_columns].head(100),
                use_container_width=True,
                hide_index=True,
                column_config={
                    "research_score": st.column_config.ProgressColumn(
                        "Research score", min_value=0, max_value=100, format="%.1f"
                    ),
                    "midpoint_cents": st.column_config.NumberColumn("YES midpoint", format="%.1f¢"),
                    "spread_cents": st.column_config.NumberColumn("Spread", format="%.1f¢"),
                    "volume_24h": st.column_config.NumberColumn("24h volume", format="%.0f"),
                    "open_interest": st.column_config.NumberColumn("Open interest", format="%.0f"),
                },
            )
            if len(filtered) > 100:
                st.caption("The table shows the first 100 rows. Use search and filters to narrow the list.")

            st.divider()
            st.subheader("Market details")
            ticker = st.selectbox(
                "Choose a market to inspect",
                filtered["ticker"].astype(str).tolist(),
                format_func=lambda value: filtered.loc[filtered["ticker"].astype(str) == value, "title"].iloc[0],
            )
            selected = filtered.loc[filtered["ticker"].astype(str) == ticker].iloc[0]

            st.markdown(f"### {selected['title']}")
            st.caption(f"Market ticker: {ticker}")
            price_columns = st.columns(4)
            price_columns[0].metric("YES bid", f"{selected['yes_bid_cents']:.1f}¢")
            price_columns[1].metric("YES ask", f"{selected['yes_ask_cents']:.1f}¢")
            price_columns[2].metric("YES midpoint", f"{selected['midpoint_cents']:.1f}¢")
            price_columns[3].metric("Bid–ask spread", f"{selected['spread_cents']:.1f}¢")

            # Plain-language contract calculator: quote references only, no order is sent.
            st.divider()
            st.subheader("Trade planner — understand the numbers first")
            st.caption("This calculator estimates buying at the current ask: YES uses the YES ask; NO uses 100¢ minus the YES bid. A lower resting limit bid may not fill. This is not a prediction and does not place an order.")
            side_choice = st.radio("Which side are you examining?", ["YES", "NO"], horizontal=True, key=f"planner_side_{ticker}")
            entry_price = int(round(float(selected["yes_ask_cents"] if side_choice == "YES" else 100 - selected["yes_bid_cents"])))
            max_contracts_by_cost = max(1, min(MAX_CONTRACTS, MAX_TRADE_CENTS // max(entry_price, 1)))
            planner_columns = st.columns([1, 2])
            planner_columns[0].metric("Current estimated buy price", f"{entry_price}¢ per contract")
            limit_price = st.number_input("Your planned limit price (¢ per contract)", min_value=1, max_value=99, value=entry_price, step=1, key=f"planner_price_{ticker}_{side_choice}", help="Set the maximum price you would be willing to pay. A lower limit may not fill.")
            contracts = st.number_input("Number of contracts", min_value=1, max_value=max_contracts_by_cost, value=1, step=1, key=f"planner_contracts_{ticker}_{side_choice}")
            scenario = contract_scenario(side_choice, selected["yes_bid_cents"], selected["yes_ask_cents"], int(contracts), limit_price_cents=int(limit_price))
            entry_cost = scenario["cost_cents"]
            winning_payout = scenario["winning_payout_cents"]
            max_profit = scenario["max_profit_cents"]
            scenario_df = pd.DataFrame({"Outcome": [f"{side_choice} wins", f"{side_choice} loses"], "Simulated P/L ($)": [max_profit / 100, -entry_cost / 100]})
            potential_return = max_profit / entry_cost * 100 if entry_cost else 0.0
            result_columns = st.columns(5)
            result_columns[0].metric("Estimated cost", money(entry_cost))
            result_columns[1].metric("Payout if correct", money(winning_payout))
            result_columns[2].metric("Potential profit", money(max_profit))
            result_columns[3].metric("Return if correct", f"{potential_return:.1f}%")
            result_columns[4].metric("Maximum loss", money(entry_cost))
            st.bar_chart(scenario_df.set_index("Outcome"))
            st.markdown(f"**Break-even price:** {int(limit_price)}% before fees. The event would need to occur at least this often just to break even at this price, before fees and execution costs.")
            st.info(f"At your {int(limit_price)}¢ limit, {int(contracts)} contract(s) cost {money(entry_cost)}. If the selected side wins, the payout is {money(winning_payout)} and the estimated profit is {money(max_profit)}. If it loses, the estimated loss is {money(entry_cost)}. Actual fills, fees and slippage can change these numbers.")
            st.caption("The research score is not a recommendation to buy YES or NO. Compare the official rules, current quotes, source quality and your own view before deciding.")

            detail_tabs = st.tabs(["Overview", "Score breakdown", "Price history"])
            with detail_tabs[0]:
                info_columns = st.columns(3)
                info_columns[0].metric("24-hour volume", f"{selected['volume_24h']:,.0f}")
                info_columns[1].metric("Open interest", f"{selected['open_interest']:,.0f}")
                if pd.notna(selected["hours_to_close"]):
                    info_columns[2].metric("Hours to close", f"{selected['hours_to_close']:,.1f}")
                else:
                    info_columns[2].metric("Hours to close", "Not listed")
                st.info(str(selected["research_note"]))
                market_record = next(
                    (item for item in raw_markets if str(item.get("ticker")) == ticker),
                    {},
                )
                rules = market_record.get("rules_primary") or market_record.get("rules") or ""
                secondary_rules = market_record.get("rules_secondary") or ""
                with st.expander("Read the market rules"):
                    if rules:
                        st.write(rules)
                    else:
                        st.write("No primary rules text was included in the market-list response.")
                    if secondary_rules:
                        st.write("**Additional rules**")
                        st.write(secondary_rules)
                    st.caption("Always verify the official market rules before interpreting a contract.")

            with detail_tabs[1]:
                st.write("Each component contributes to the overall market-quality ranking.")
                component_df = pd.DataFrame({
                    "Component": ["Activity", "Depth", "Quote quality", "Price balance"],
                    "Weight": ["35%", "25%", "25%", "15%"],
                    "Score": [
                        selected["activity_score"],
                        selected["depth_score"],
                        selected["quote_quality_score"],
                        selected["price_balance_score"],
                    ],
                    "Meaning": [
                        "Recent and lifetime trading activity",
                        "Open interest and reported liquidity",
                        "Tighter bid–ask spreads score higher",
                        "Avoids automatically favoring extreme prices",
                    ],
                })
                st.dataframe(component_df, use_container_width=True, hide_index=True)
                st.caption(
                    "Scores are relative rankings within the scanned sample. "
                    "They are not forecasts or calibrated probabilities."
                )

            with detail_tabs[2]:
                try:
                    history = load_market_history(ticker)
                    chart = history_frame(history.get("candlesticks", []))
                    if chart.empty:
                        st.info("No usable hourly price history was returned for this market.")
                    else:
                        st.line_chart(chart)
                        if len(chart) > 1:
                            change = chart["Market price (¢)"].iloc[-1] - chart["Market price (¢)"].iloc[0]
                            st.caption(
                                f"Observed change across the displayed history: {change:+.1f}¢. "
                                "Past movement is descriptive, not a forecast."
                            )
                except Exception as error:
                    st.info(f"Price history is unavailable right now: {type(error).__name__}: {error}")


# ---------------------------------------------------------------------------
# News evidence desk — headline discovery, not automated claim verification.
# ---------------------------------------------------------------------------
elif page == "6. AI research & controls":
    st.markdown('<div class="section-kicker">AI RESEARCH / INDEPENDENT SOURCES</div>', unsafe_allow_html=True)
    st.header("AI research desk")
    st.write(
        "The assistant can synthesize independent news coverage, highlight conflicting "
        "evidence and list what remains unknown. It does not produce betting picks or "
        "probabilities, and it does not access Kalshi market data."
    )
    st.warning(
        "Do not paste Kalshi contract wording, prices, order books, account details or "
        "other Kalshi data here. AI use of Kalshi Data is disabled pending Kalshi's "
        "prior written authorization."
    )
    ai_config = {}
    if os.environ.get("KALSHI_AI_TEST_MODE") != "1":
        try:
            ai_config = st.secrets.get("ai", {})
        except st.errors.StreamlitSecretNotFoundError:
            ai_config = {}
    groq_api_key = ai_config.get("groq_api_key", "") if hasattr(ai_config, "get") else ""
    if not groq_api_key:
        st.info(
            "AI is not connected yet. The no-cost beta option is a Groq Free API key, "
            "subject to the provider's published rate limits. Add it privately in "
            "Streamlit Cloud → Settings → Secrets; never put it in GitHub."
        )
        st.code('[ai]\ngroq_api_key = "YOUR_GROQ_API_KEY"')
        st.caption("The application does not upgrade a provider account or enable paid billing.")
    else:
        st.success("AI research provider configured.")
        with st.form("independent_ai_research"):
            topic = st.text_input(
                "Independent news topic",
                placeholder="Example: latest U.S. inflation report",
                help="Enter a general news topic, not Kalshi contract text or trading data.",
            )
            st.caption(
                "Your topic is used only to search external news. The AI receives filtered "
                "headlines and excerpts, not the raw topic you typed."
            )
            run_ai = st.form_submit_button("Research this topic", type="primary")
        if run_ai:
            if not topic.strip():
                st.warning("Enter a topic first.")
            else:
                try:
                    articles = load_news_headlines(topic.strip())[:8]
                    if not articles:
                        st.info("No independent news headlines were found. Try a broader topic.")
                    else:
                        quota_result = supabase_client.rpc("claim_ai_research_request").execute()
                        quota_allowed = quota_result.data is True or quota_result.data == [True]
                        if not quota_allowed:
                            st.warning(
                                "The free AI research allowance is used for now. Each account "
                                "has a small daily limit and the site shares a daily provider cap."
                            )
                        else:
                            from ai_research import summarize_external_news
                            result = summarize_external_news(topic.strip(), articles, groq_api_key)
                            st.session_state["ai_research_result"] = result
                            st.session_state["ai_research_articles"] = articles
                            st.session_state["ai_research_topic"] = topic.strip()
                except Exception:
                    st.error(
                        "The AI research request could not be completed. The provider may "
                        "be rate-limited or temporarily unavailable. No trade was placed."
                    )
        if st.session_state.get("ai_research_result"):
            st.subheader("Research brief")
            st.caption("Topic: " + st.session_state.get("ai_research_topic", ""))
            st.markdown(st.session_state["ai_research_result"])
            st.subheader("Sources reviewed")
            for index, article in enumerate(st.session_state.get("ai_research_articles", []), start=1):
                with st.container(border=True):
                    st.write(f"[{index}] {article.get('title', 'Untitled')}")
                    st.caption(
                        f"{article.get('source_name', 'Unknown source')} · "
                        f"{article.get('published_at') or 'Publication date unavailable'}"
                    )
                    st.link_button("Open original source", article["link"])
    st.divider()
    st.subheader("Automation status")
    status_cols = st.columns(3)
    status_cols[0].metric("AI on independent news", "Optional")
    status_cols[1].metric("Kalshi market-data AI", "Disabled")
    status_cols[2].metric("Live order automation", "Disabled")
    st.markdown(
        "**Next authorization gates:** Kalshi ISV/technology-vendor approval, data license, "
        "and explicit written approval for any AI use of Kalshi data. Live orders also need "
        "account-level permission, independent risk limits, reconciliation, and emergency stop."
    )


elif page == "5. News & context":
    st.markdown('<div class="section-kicker">External context</div>', unsafe_allow_html=True)
    st.header("News evidence desk")
    st.write(
        "Search recent news headlines about an event or market. Use these links "
        "to compare coverage and check the original reporting."
    )
    if not markets.empty:
        suggested_query = str(markets.iloc[0]["title"])
    else:
        suggested_query = "Kalshi prediction market events"
    default_query = st.session_state.get("news_query", suggested_query)

    with st.form("news_search_form"):
        query = st.text_input(
            "Topic or market name",
            value=default_query,
            placeholder="Enter an event, person, company, or market topic",
            help="A short, specific phrase usually gives better results.",
        )
        submitted = st.form_submit_button("Search recent headlines", type="primary")

    if submitted:
        if not query.strip():
            st.warning("Enter a topic before searching.")
        else:
            st.session_state["news_query"] = query.strip()
            try:
                st.session_state["news_articles"] = load_news_headlines(query.strip())
                st.session_state["news_last_query"] = query.strip()
                st.session_state["news_error"] = ""
            except Exception as error:
                st.session_state["news_error"] = f"{type(error).__name__}: {error}"
                st.session_state["news_articles"] = []

    if st.session_state.get("news_error"):
        st.error("The headline search could not be completed.")
        st.code(st.session_state["news_error"])
    elif "news_articles" not in st.session_state:
        st.info("Enter a topic and tap Search recent headlines to begin.")
    else:
        articles = st.session_state.get("news_articles", [])
        st.caption(
            f"Search: {st.session_state.get('news_last_query', '')} · "
            f"{len(articles)} headlines returned · headline search is cached for 5 minutes."
        )
        if not articles:
            st.info("No headlines were returned. Try a shorter or more specific search phrase.")
        else:
            for article in articles:
                with st.container(border=True):
                    st.write(article["title"])
                    published = article.get("published_at")
                    if published:
                        try:
                            published_label = pd.to_datetime(published, utc=True).strftime("%b %d, %Y · %I:%M %p UTC")
                        except (TypeError, ValueError):
                            published_label = published
                    else:
                        published_label = "Publication time not supplied"
                    source_label = article.get("source_name") or article.get("source_domain") or "Unknown publisher"
                    st.caption(f"{source_label} · {published_label}")
                    if article.get("summary"):
                        st.write(article["summary"])
                    st.link_button("Read article", article["link"])

    st.divider()
    st.caption(
        "Source: Google News RSS headline results. This is a discovery aid, not "
        "an exhaustive web search, independent fact-check, credibility rating, "
        "or AI-generated conclusion. Headlines and excerpts can be incomplete; "
        "open the original article and compare multiple reputable sources."
    )


# ---------------------------------------------------------------------------
# Paper trading
# ---------------------------------------------------------------------------
elif page == "2. Practice trades":
    st.markdown('<div class="section-kicker">TRADING / SIMULATION</div>', unsafe_allow_html=True)
    st.header("2. Practice trades")
    st.write(
        "A paper position is a practice record. It does not send an order to Kalshi "
        "and does not use real money."
    )

    current_trades = safe_get_trades(user_id, client=supabase_client)
    exposure = calculate_exposure(current_trades)
    available = get_available_balance(current_trades)
    remaining_exposure = max(0, MAX_EXPOSURE_CENTS - exposure)

    metric_columns = st.columns(4)
    metric_columns[0].metric("Starting practice balance", money(STARTING_BALANCE_CENTS))
    metric_columns[1].metric("Open exposure", money(exposure))
    metric_columns[2].metric("Available simulated balance", money(available))
    metric_columns[3].metric("Room under exposure cap", money(remaining_exposure))
    st.caption(
        f"Practice limits: {money(MAX_TRADE_CENTS)} per position · "
        f"{money(MAX_EXPOSURE_CENTS)} total open exposure · "
        f"{MAX_CONTRACTS} contracts maximum."
    )

    if markets.empty:
        st.info(
            "Live Kalshi quotes are currently unavailable while product approvals are pending. "
            "You can still practice with a manually entered event label and reference price."
        )
        with st.form("manual_practice_position"):
            manual_label = st.text_input("Event or practice contract label")
            manual_side = st.radio("Side", ["YES", "NO"], horizontal=True, key="manual_paper_side")
            manual_price = st.number_input(
                "Practice entry price (¢)",
                min_value=1,
                max_value=99,
                value=50,
                step=1,
            )
            manual_contracts = st.number_input(
                "Number of practice contracts",
                min_value=1,
                max_value=MAX_CONTRACTS,
                value=1,
                step=1,
            )
            manual_submit = st.form_submit_button("Save practice position", type="primary")
        st.caption("Manual prices are user-entered examples, not live quotes or execution offers.")
        if manual_submit:
            if not manual_label.strip():
                st.error("Enter an event or practice label.")
            else:
                try:
                    allowed, reason = check_trade(
                        int(manual_price), int(manual_contracts),
                        safe_get_trades(user_id, client=supabase_client),
                    )
                    if not allowed:
                        st.error(reason)
                    else:
                        trade_id = open_trade(
                            manual_label.strip(), manual_side, int(manual_price),
                            int(manual_contracts), user_id=user_id, client=supabase_client,
                        )
                        st.success(f"Practice position #{trade_id} was saved.")
                        st.rerun()
                except ValueError as error:
                    st.error(str(error))
    else:
        st.subheader("Open a simulated position")
        market_by_ticker = markets.set_index("ticker", drop=False)
        ticker = st.selectbox(
            "1. Choose a market",
            markets["ticker"].astype(str).tolist(),
            format_func=lambda value: str(market_by_ticker.loc[value, "title"]),
            key="paper_market",
        )
        side = st.radio("2. Choose a side", ["YES", "NO"], horizontal=True, key="paper_side")
        selected = market_by_ticker.loc[ticker]
        if isinstance(selected, pd.DataFrame):
            selected = selected.iloc[0]

        if side == "YES":
            price = int(round(float(selected["yes_ask_cents"])))
            price_help = "The simulated YES entry uses the current YES ask."
        else:
            price = int(round(100 - float(selected["yes_bid_cents"])))
            price_help = "The simulated NO entry is estimated as 100¢ minus the current YES bid."

        contracts = st.number_input(
            "3. Number of contracts",
            min_value=1,
            max_value=MAX_CONTRACTS,
            value=1,
            step=1,
            key="paper_contract_count",
        )
        estimated_cost = price * int(contracts)
        st.caption(price_help)
        cost_columns = st.columns(3)
        cost_columns[0].metric("Estimated entry price", f"{price}¢")
        cost_columns[1].metric("Contracts", f"{int(contracts)}")
        cost_columns[2].metric("Estimated practice cost", money(estimated_cost))

        if st.button("Open simulated position", type="primary", use_container_width=True):
            allowed, reason = check_trade(price, int(contracts), safe_get_trades(user_id, client=supabase_client))
            if allowed:
                try:
                    trade_id = open_trade(ticker, side, price, int(contracts), user_id=user_id, client=supabase_client)
                    st.success(f"Practice position #{trade_id} was saved.")
                    st.rerun()
                except ValueError as error:
                    st.error(str(error))
            else:
                st.error(reason)

    st.divider()
    st.subheader("Your positions")
    df = trades_frame(user_id, client=supabase_client)
    if df.empty:
        st.info("No practice positions yet. Open one above to start tracking a simulation.")
    else:
        view = df.rename(columns={
            "id": "Position",
            "ticker": "Market ticker",
            "side": "Side",
            "entry_price": "Entry price (¢)",
            "contracts": "Contracts",
            "status": "Status",
            "result": "Simulated P/L (¢)",
            "created_at": "Created (UTC)",
        })
        st.dataframe(view, use_container_width=True, hide_index=True)
        st.download_button(
            "Download positions backup (CSV)",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name="kalshi_ai_paper_positions.csv",
            mime="text/csv",
            use_container_width=True,
        )
        st.caption(
            "Keep a CSV backup of your practice history. This app currently uses a "
            "local SQLite file; a separate persistent cloud database is not configured."
        )

        open_positions = df[df["status"] == "OPEN"]
        if not open_positions.empty:
            st.subheader("Settle a practice position")
            st.caption("Only settle after you have checked the official Kalshi result.")
            selected_trade_id = st.selectbox(
                "Choose an open position",
                open_positions["id"].astype(int).tolist(),
                format_func=lambda value: (
                    f"#{value} · "
                    f"{open_positions.loc[open_positions['id'] == value, 'ticker'].iloc[0]} · "
                    f"{open_positions.loc[open_positions['id'] == value, 'side'].iloc[0]}"
                ),
            )
            outcome = st.radio("Official outcome", ["YES", "NO"], horizontal=True, key="settle_outcome")
            verified = st.checkbox("I checked the official result on Kalshi.")
            if st.button("Save settlement result", disabled=not verified):
                try:
                    result = settle_trade(int(selected_trade_id), outcome, user_id=user_id, client=supabase_client)
                    st.success(f"Position settled. Simulated profit/loss: {money(result)}")
                    st.rerun()
                except ValueError as error:
                    st.error(str(error))

    st.info(
        "Practice results do not include exchange fees or guarantee that a real "
        "order would have filled at the displayed price."
    )


# ---------------------------------------------------------------------------
# Performance
# ---------------------------------------------------------------------------
elif page == "4. Results":
    st.markdown('<div class="section-kicker">ANALYTICS / PERFORMANCE</div>', unsafe_allow_html=True)
    st.header("4. Results")
    st.write("This page summarizes only the positions recorded in the paper-trading simulator.")

    df = trades_frame(user_id, client=supabase_client)
    if df.empty:
        st.info("There is no practice history to summarize yet. Open a simulated position first.")
    else:
        settled = df[df["status"] == "SETTLED"].copy()
        opened = df[df["status"] == "OPEN"].copy()
        settled_count = len(settled)
        wins = int((settled["result"] > 0).sum()) if settled_count else 0
        losses = int((settled["result"] < 0).sum()) if settled_count else 0
        break_even = int((settled["result"] == 0).sum()) if settled_count else 0
        decisive = wins + losses
        win_rate = wins / decisive * 100 if decisive else 0.0
        net_cents = float(settled["result"].sum()) if settled_count else 0.0
        settled_stake = float((settled["entry_price"] * settled["contracts"]).sum()) if settled_count else 0.0
        roi = net_cents / settled_stake * 100 if settled_stake else 0.0

        metric_columns = st.columns(4)
        metric_columns[0].metric("Settled positions", f"{settled_count:,}")
        metric_columns[1].metric("Open positions", f"{len(opened):,}")
        metric_columns[2].metric("Win rate", f"{win_rate:.1f}%", help="Wins divided by wins plus losses; break-even positions are excluded.")
        metric_columns[3].metric("Net simulated P/L", money(net_cents))

        detail_columns = st.columns(4)
        detail_columns[0].metric("Wins", f"{wins:,}")
        detail_columns[1].metric("Losses", f"{losses:,}")
        detail_columns[2].metric("Break-even", f"{break_even:,}")
        detail_columns[3].metric("Simulated return on stake", f"{roi:+.1f}%")

        if settled_count:
            chart = settled.sort_values("created_at").copy()
            chart["Cumulative simulated P/L ($)"] = chart["result"].cumsum() / 100
            st.subheader("Cumulative simulated P/L")
            st.line_chart(chart.set_index("created_at")["Cumulative simulated P/L ($)"])
            st.subheader("Settled positions")
            st.dataframe(
                settled.rename(columns={
                    "id": "Position",
                    "ticker": "Market ticker",
                    "side": "Side",
                    "entry_price": "Entry price (¢)",
                    "contracts": "Contracts",
                    "result": "P/L (¢)",
                    "created_at": "Created (UTC)",
                }),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("Once you settle a practice position after an official result, performance will appear here.")
        st.caption(
            "Simulated figures exclude fees, slippage and real-world execution constraints. "
            "A short practice record is not evidence of a profitable strategy."
        )


# ---------------------------------------------------------------------------
# Beginner guide
# ---------------------------------------------------------------------------elif page == "8. Account":
    st.markdown('<div class="section-kicker">ACCOUNT / PRIVACY</div>', unsafe_allow_html=True)
    st.header("Your account")
    st.write("Signed in as **" + user_email + "**")
    account_trades = trades_frame(user_id, client=supabase_client)
    st.metric("Practice positions saved", len(account_trades))
    st.download_button(
        "Export my practice history (CSV)",
        data=account_trades.to_csv(index=False).encode("utf-8"),
        file_name="kalshi_ai_practice_history.csv",
        mime="text/csv",
        use_container_width=True,
    )
    st.subheader("Delete your account")
    st.warning("Deleting your account permanently removes your sign-in and, through the database foreign key, your saved practice positions. This cannot be undone.")
    confirmed = st.checkbox("I understand that my account and practice history will be permanently deleted.")
    typed_confirmation = st.text_input('Type DELETE to confirm')
    if st.button(
        "Permanently delete account",
        type="secondary",
        disabled=not (confirmed and typed_confirmation == "DELETE"),
    ):
        try:
            response = supabase_client.rpc("delete_my_account").execute()
            st.session_state.account_user = None
            st.session_state.pop("supabase_access_token", None)
            st.session_state.pop("supabase_refresh_token", None)
            st.success("Your account deletion request was completed.")
            st.rerun()
        except Exception:
            st.error("Account deletion could not be completed. Please contact support.")


elif page == "7. How to use":
    st.markdown('<div class="section-kicker">REFERENCE / GETTING STARTED</div>', unsafe_allow_html=True)
    st.header("Beginner guide")
    st.write("You do not need to know trading terminology to explore this dashboard.")

    with st.container(border=True):
        st.subheader("1 · Market access (approval pending)")
        st.write(
            "Live Kalshi listings, prices, contract rules and order-book views remain "
            "hidden until the required ISV and data-license approvals are granted."
        )
    with st.container(border=True):
        st.subheader("2 · Understand the research score")
        st.write(
            "The existing ranking logic is descriptive only. It does not estimate "
            "the chance an event will happen and is not currently shown on live markets."
        )
        st.dataframe(
            pd.DataFrame({
                "Factor": ["Activity", "Depth", "Quote quality", "Price balance"],
                "Weight": ["35%", "25%", "25%", "15%"],
                "Plain-language meaning": [
                    "How much trading activity is reported",
                    "Reported open interest and available liquidity",
                    "How narrow the YES bid–ask spread is",
                    "Whether the quote is near the middle of the 0–100¢ range",
                ],
            }),
            use_container_width=True,
            hide_index=True,
        )
    with st.container(border=True):
        st.subheader("3 · Search news evidence")
        st.write(
            "Use the News evidence page to find recent headlines about a topic. "
            "Open the original reporting and compare more than one source; headlines "
            "are not proof that a claim is true."
        )
    with st.container(border=True):
        st.subheader("4 · Practice with paper trading")
        st.write(
            "Enter an event label, a hypothetical price, YES or NO, and a small "
            "contract count. The app records a simulation only; no Kalshi order is sent."
        )
    with st.container(border=True):
        st.subheader("5 · Review performance")
        st.write(
            "After the official market result is known, verify it on Kalshi and "
            "record the result in the simulator. The Performance page will summarize "
            "the practice record."
        )

    st.divider()
    st.subheader("Important limitations")
    st.markdown(
        """
        - **No real trading:** the app has no user trading keys, no order-entry function and no connection to personal Kalshi accounts.
        - **AI limits:** the optional AI assistant summarizes independent news only. It does not evaluate Kalshi data, provide betting picks, or place trades.
        - **Market access:** live Kalshi data is disabled pending written data-license and ISV approvals.
        - **Fees are not modeled:** simulated outcomes do not include exchange fees, slippage or whether an actual order would have filled.
        - **Storage:** paper positions are stored in Supabase Postgres with row-level security. Supabase Free may pause inactive projects and does not include automatic backups.
        """
    )
    st.caption(
        "Review original independent sources and keep uncertainty visible. "
        "No current Kalshi prices or contract data are being served in this beta."
    )
