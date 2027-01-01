
import streamlit as st
import pandas as pd

from kalshi_client import get_open_markets
from strategy import analyze_markets
from paper_trader import open_trade, settle_trade, get_trades
from risk_manager import check_trade, calculate_exposure, get_available_balance


st.set_page_config(
    page_title="Kalshi AI",
    page_icon="📊",
    layout="wide",
)

st.title("Kalshi AI Research & Trading")
st.caption("Independent market research and simulated trading")

st.warning(
    "Paper trading only. No real-money orders are placed. "
    "Research scores are not guaranteed predictions."
)


@st.cache_data(ttl=60)
def load_markets():
    return get_open_markets()


st.sidebar.title("Navigation")

page = st.sidebar.radio(
    "Select section",
    ["Market Scanner", "Paper Trading", "Performance"]
)


if page == "Market Scanner":

    st.header("Live Kalshi Market Scanner")

    if st.button("Refresh markets"):
        load_markets.clear()

    try:
        markets = load_markets()
        df = analyze_markets(markets)

        st.metric("Markets received", len(markets))
        st.metric("Markets analyzed", len(df))

        if df.empty:
            st.info("No markets currently have usable prices.")
        else:
            st.subheader("Research rankings")

            st.dataframe(
                df,
                use_container_width=True,
                hide_index=True
            )

            st.subheader("Market details")

            ticker = st.selectbox(
                "Choose a market",
                df["ticker"].tolist()
            )

            selected = df[df["ticker"] == ticker].iloc[0]

            st.write(f"**{selected['title']}**")

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "YES bid",
                f"{selected['yes_bid_cents']:.0f}¢"
            )

            col2.metric(
                "YES ask",
                f"{selected['yes_ask_cents']:.0f}¢"
            )

            col3.metric(
                "Research score",
                f"{selected['research_score']:.1f}/100"
            )

            st.caption(
                "Research score measures market activity and spread "
                "quality, not the probability of winning."
            )

    except Exception as error:
        st.error(f"Market data error: {error}")


elif page == "Paper Trading":

    st.header("Simulated Trading")

    st.write(
        "Practice entering and settling positions without risking "
        "real money."
    )

    try:
        markets = load_markets()
        df = analyze_markets(markets)

        if df.empty:
            st.warning("No markets available for trading.")
        else:
            ticker = st.selectbox(
                "Select market",
                df["ticker"].tolist()
            )

            selected = df[df["ticker"] == ticker].iloc[0]

            st.write(f"**{selected['title']}**")

            side = st.radio(
                "Choose position",
                ["YES", "NO"],
                horizontal=True
            )

            if side == "YES":
                price = int(selected["yes_ask_cents"])
            else:
                price = 100 - int(selected["yes_bid_cents"])

            st.metric("Estimated entry price", f"{price}¢")

            contracts = st.number_input(
                "Number of contracts",
                min_value=1,
                max_value=100,
                value=1,
                step=1
            )

            st.write(
                f"Simulated position cost: "
                f"${price * contracts / 100:.2f}"
            )

            current_trades = get_trades()
            current_exposure = calculate_exposure(current_trades)
            available_balance = get_available_balance(current_trades)

            risk_col1, risk_col2 = st.columns(2)
            risk_col1.metric("Open exposure", f"${current_exposure / 100:.2f}")
            risk_col2.metric("Available paper balance", f"${available_balance / 100:.2f}")
            st.caption("Risk limits: $50 maximum per trade, $200 maximum total open exposure, and 50 contracts.")

            if st.button("Open paper trade"):
                allowed, reason = check_trade(
                    price,
                    int(contracts),
                    current_trades
                )

                if not allowed:
                    st.error(reason)
                else:
                    trade_id = open_trade(
                        ticker,
                        side,
                        price,
                        int(contracts)
                    )

                    st.success(
                        f"Paper trade #{trade_id} opened!"
                    )

    except Exception as error:
        st.error(f"Trading error: {error}")

    st.subheader("Open positions")

    trades = get_trades()

    if trades:
        columns = [
            "id",
            "ticker",
            "side",
            "entry_price",
            "contracts",
            "status",
            "result",
            "created_at"
        ]

        trade_df = pd.DataFrame(trades, columns=columns)

        open_positions = trade_df[
            trade_df["status"] == "OPEN"
        ]

        st.dataframe(
            open_positions,
            use_container_width=True,
            hide_index=True
        )

        if not open_positions.empty:

            trade_id = st.selectbox(
                "Select position to settle",
                open_positions["id"].tolist()
            )

            outcome = st.selectbox(
                "Actual market outcome",
                ["YES", "NO"]
            )

            if st.button("Settle simulated trade"):
                profit = settle_trade(
                    int(trade_id),
                    outcome
                )

                st.success(
                    f"Trade settled. Simulated P/L: "
                    f"${profit / 100:.2f}"
                )

    else:
        st.info("No paper trades yet.")


elif page == "Performance":

    st.header("Trading Performance")

    trades = get_trades()

    if not trades:
        st.info("Performance statistics will appear after trading.")
    else:
        columns = [
            "id",
            "ticker",
            "side",
            "entry_price",
            "contracts",
            "status",
            "result",
            "created_at"
        ]

        df = pd.DataFrame(trades, columns=columns)

        settled = df[df["status"] == "SETTLED"]

        total = len(settled)
        wins = len(settled[settled["result"] > 0])
        losses = len(settled[settled["result"] < 0])

        profit = settled["result"].sum() / 100

        win_rate = (wins / total * 100) if total else 0

        col1, col2, col3, col4 = st.columns(4)

        col1.metric("Settled trades", total)
        col2.metric("Wins", wins)
        col3.metric("Losses", losses)
        col4.metric("Win rate", f"{win_rate:.1f}%")

        st.metric(
            "Simulated net profit",
            f"${profit:.2f}"
        )

        st.subheader("Trade history")

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )
