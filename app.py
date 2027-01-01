import pandas as pd
import streamlit as st

from kalshi_client import get_open_markets, get_market_history, add_orderbook_quotes
from paper_trader import get_trades, open_trade, settle_trade
from risk_manager import (
    STARTING_BALANCE_CENTS,
    calculate_exposure,
    check_trade,
    get_available_balance,
)
from strategy import analyze_markets


st.set_page_config(page_title="Kalshi AI Research", page_icon="📊", layout="wide")
st.title("Kalshi AI — Research & Paper Trading")
st.caption("Public market data • Transparent research rankings • Simulated positions only")
st.warning(
    "Paper trading only. This app never places real orders. Research scores are "
    "market-quality rankings, not predictions, probabilities of winning, or financial advice."
)


@st.cache_data(ttl=60, show_spinner="Loading public Kalshi markets…")
def load_markets():
    markets = get_open_markets(limit=1000, max_pages=10)
    # Fetch order books for a bounded sample; market-list quote fields can be empty.
    return add_orderbook_quotes(markets[:1000])


@st.cache_data(ttl=300, show_spinner=False)
def load_market_history(ticker):
    return get_market_history(ticker, period_interval=60)


def trades_frame():
    rows = get_trades()
    columns = ["id", "ticker", "side", "entry_price", "contracts", "status", "result", "created_at"]
    return pd.DataFrame(rows, columns=columns) if rows else pd.DataFrame(columns=columns)


def money(cents):
    return f"${cents / 100:,.2f}"


with st.sidebar:
    st.title("Navigation")
    page = st.radio("Go to", ["Market Scanner", "Paper Trading", "Performance", "How it works"])
    if st.button("Refresh market data", use_container_width=True):
        load_markets.clear()
        st.rerun()

try:
    raw_markets = load_markets()
    markets = analyze_markets(raw_markets)
except Exception as error:
    raw_markets, markets = [], pd.DataFrame()
    st.error(f"Could not load Kalshi market data: {error}")
    st.info("Check your connection and try Refresh market data. Existing paper-trade records remain local to the app environment.")

if page == "Market Scanner":
    st.header("Market scanner")
    c1, c2, c3 = st.columns(3)
    c1.metric("Markets checked", f"{len(raw_markets):,}")
    c2.metric("Markets with usable quotes", f"{len(markets):,}")
    c3.metric("Research candidates", f"{min(10, len(markets)):,}")

    if markets.empty:
        st.info("No markets with valid YES bid and ask quotes were returned.")
    else:
        search = st.text_input("Search market titles or tickers")
        filtered = markets
        if search.strip():
            mask = (
                markets["title"].astype(str).str.contains(search, case=False, na=False) |
                markets["ticker"].astype(str).str.contains(search, case=False, na=False)
            )
            filtered = markets[mask]

        st.subheader("Ranked research candidates")
        st.caption("Higher scores indicate stronger observable activity, depth and quote quality — not a better chance of winning.")
        shown_columns = [
            "research_score", "title", "ticker", "midpoint_cents",
            "spread_cents", "volume_24h", "open_interest", "research_note"
        ]
        st.dataframe(
            filtered[shown_columns],
            use_container_width=True,
            hide_index=True,
            column_config={
                "research_score": st.column_config.ProgressColumn("Research score", min_value=0, max_value=100, format="%.1f"),
                "midpoint_cents": st.column_config.NumberColumn("YES midpoint", format="%.1f¢"),
                "spread_cents": st.column_config.NumberColumn("Spread", format="%.1f¢"),
                "volume_24h": st.column_config.NumberColumn("24h volume", format="%d"),
                "open_interest": st.column_config.NumberColumn("Open interest", format="%d"),
            },
        )

        if not filtered.empty:
            st.subheader("Market detail")
            ticker = st.selectbox("Choose a market", filtered["ticker"].tolist(), format_func=lambda value: filtered.loc[filtered["ticker"] == value, "title"].iloc[0])
            selected = filtered.loc[filtered["ticker"] == ticker].iloc[0]
            a, b, c, d = st.columns(4)
            a.metric("YES bid", f"{selected['yes_bid_cents']:.0f}¢")
            b.metric("YES ask", f"{selected['yes_ask_cents']:.0f}¢")
            c.metric("YES midpoint", f"{selected['midpoint_cents']:.1f}¢")
            d.metric("Spread", f"{selected['spread_cents']:.1f}¢")
            st.write(f"**Research note:** {selected['research_note']}")
            st.write("**Score components**")
            st.dataframe(pd.DataFrame({
                "Component": ["Activity (35%)", "Depth (25%)", "Quote quality (25%)", "Price balance (15%)"],
                "Score": [selected["activity_score"], selected["depth_score"], selected["quote_quality_score"], selected["price_balance_score"]],
            }), hide_index=True, use_container_width=True)

            st.subheader("Recent price history")
            try:
                history = load_market_history(ticker)
                candles = history.get("candlesticks", [])
                points = []
                for candle in candles:
                    price_data = candle.get("price") or candle.get("yes_bid") or {}
                    close = price_data.get("close_dollars", price_data.get("close"))
                    timestamp = candle.get("end_period_ts")
                    if close is not None and timestamp is not None:
                        points.append({
                            "Time": pd.to_datetime(timestamp, unit="s", utc=True),
                            "Market price (¢)": float(close) * 100,
                        })
                if points:
                    history_df = pd.DataFrame(points).set_index("Time").sort_index()
                    st.line_chart(history_df)
                    if len(history_df) > 1:
                        change = history_df["Market price (¢)"].iloc[-1] - history_df["Market price (¢)"].iloc[0]
                        st.caption(f"Observed 7-day hourly market-price change: {change:+.1f}¢. Historical movement is descriptive, not a forecast.")
                else:
                    st.info("No candlestick history was returned for this market.")
            except Exception as error:
                st.info(f"Historical candles are unavailable for this market: {error}")

elif page == "Paper Trading":
    st.header("Paper trading")
    st.caption("Positions are simulated and stored in a local SQLite database.")
    df = trades_frame()
    exposure = calculate_exposure(df.itertuples(index=False, name=None)) if not df.empty else 0
    available = get_available_balance(df.itertuples(index=False, name=None)) if not df.empty else STARTING_BALANCE_CENTS
    a, b, c = st.columns(3)
    a.metric("Starting paper balance", money(STARTING_BALANCE_CENTS))
    b.metric("Open exposure", money(exposure))
    c.metric("Available paper balance", money(available))
    st.caption("Limits: $50 per trade • $200 total open exposure • 50 contracts maximum.")

    if markets.empty:
        st.info("Market data is unavailable, so a new simulated position cannot be opened.")
    else:
        with st.form("open_paper_trade"):
            ticker = st.selectbox("Market", markets["ticker"].tolist(), format_func=lambda value: markets.loc[markets["ticker"] == value, "title"].iloc[0])
            side = st.radio("Position", ["YES", "NO"], horizontal=True)
            selected = markets.loc[markets["ticker"] == ticker].iloc[0]
            price = int(selected["yes_ask_cents"]) if side == "YES" else 100 - int(selected["yes_bid_cents"])
            contracts = st.number_input("Contracts", min_value=1, max_value=50, value=1, step=1)
            st.write(f"Estimated simulated cost: **{money(price * int(contracts))}** at {price}¢ per contract")
            submitted = st.form_submit_button("Open paper position")
        if submitted:
            current = get_trades()
            allowed, reason = check_trade(price, int(contracts), current)
            if allowed:
                trade_id = open_trade(ticker, side, price, int(contracts))
                st.success(f"Paper position #{trade_id} opened.")
                st.rerun()
            else:
                st.error(reason)

    st.subheader("Positions")
    df = trades_frame()
    if df.empty:
        st.info("No simulated positions yet.")
    else:
        st.dataframe(df, use_container_width=True, hide_index=True)
        open_positions = df[df["status"] == "OPEN"]
        if not open_positions.empty:
            with st.form("settle_paper_trade"):
                trade_id = st.selectbox("Position to settle", open_positions["id"].tolist())
                outcome = st.selectbox("Confirmed market outcome", ["YES", "NO"])
                settle = st.form_submit_button("Settle paper position")
            if settle:
                try:
                    profit = settle_trade(int(trade_id), outcome)
                    st.success(f"Settled. Simulated P/L: {money(profit)}")
                    st.rerun()
                except ValueError as error:
                    st.error(str(error))

elif page == "Performance":
    st.header("Paper-trading performance")
    df = trades_frame()
    settled = df[df["status"] == "SETTLED"].copy()
    opened = df[df["status"] == "OPEN"]
    total = len(settled)
    wins = int((settled["result"] > 0).sum()) if total else 0
    losses = int((settled["result"] < 0).sum()) if total else 0
    net = float(settled["result"].sum()) if total else 0.0
    win_rate = wins / total * 100 if total else 0.0
    a, b, c, d, e = st.columns(5)
    a.metric("Settled", total)
    b.metric("Open", len(opened))
    c.metric("Wins", wins)
    d.metric("Losses", losses)
    e.metric("Win rate", f"{win_rate:.1f}%")
    st.metric("Net simulated P/L", money(net))
    if total:
        chart = settled.sort_values("created_at").copy()
        chart["Cumulative simulated P/L ($)"] = chart["result"].cumsum() / 100
        st.subheader("Cumulative simulated P/L")
        st.line_chart(chart.set_index("created_at")["Cumulative simulated P/L ($)"])
        st.subheader("Settled positions")
        st.dataframe(settled, use_container_width=True, hide_index=True)
    else:
        st.info("Settle simulated positions to build a performance history. Past results do not predict future outcomes.")

else:
    st.header("How the research engine works")
    st.markdown("""
    **Data source:** public Kalshi market data, fetched read-only.

    **Research score:** a 0–100 relative ranking built from:
    - **Activity (35%)** — reported 24-hour and lifetime volume.
    - **Depth (25%)** — reported open interest and liquidity.
    - **Quote quality (25%)** — tighter YES bid/ask spreads score better.
    - **Price balance (15%)** — avoids automatically favoring quotes near 0¢ or 100¢.

    **Important limitations**
    - The score is a market-quality heuristic, not an outcome forecast or calibrated probability.
    - It does not independently verify news, resolve ambiguous event wording, or know future outcomes.
    - Market data can be delayed, incomplete or unavailable; always inspect the official market rules.
    - Paper-trade results are simulations and do not establish a profitable strategy.
    - No private credentials, signing keys or real-money trading endpoints are used.
    """)
