
import streamlit as st
import pandas as pd

from kalshi_client import get_open_markets
from strategy import analyze_markets


st.set_page_config(
    page_title="Kalshi AI Research",
    page_icon="📊",
    layout="wide",
)

st.title("Kalshi AI — Market Research")
st.caption("Live public Kalshi market data · Research rankings")

st.warning(
    "Research tool only. Scores are not predictions or guaranteed "
    "trading edges. No real-money orders are placed."
)


@st.cache_data(ttl=60)
def load_markets():
    return get_open_markets()


if st.button("Refresh market data"):
    load_markets.clear()

try:
    markets = load_markets()
    df = analyze_markets(markets)

    if df.empty:
        st.info("No markets with usable bid and ask prices were returned.")
    else:
        col1, col2, col3 = st.columns(3)

        col1.metric("Open markets received", len(markets))
        col2.metric("Markets analyzed", len(df))
        col3.metric(
            "Average research score",
            f"{df['research_score'].mean():.1f}/100",
        )

        st.subheader("Highest research-priority markets")

        display = df.copy()
        display["implied_yes_probability"] = (
            display["implied_yes_probability"] * 100
        ).round(1).astype(str) + "%"

        st.dataframe(
            display,
            use_container_width=True,
            hide_index=True,
        )

        st.subheader("Market details")

        selected_ticker = st.selectbox(
            "Choose a market",
            df["ticker"].tolist(),
        )

        selected = df[df["ticker"] == selected_ticker].iloc[0]

        st.write(f"**{selected['title']}**")

        a, b, c = st.columns(3)

        a.metric("YES bid", f"{selected['yes_bid_cents']:.0f}¢")
        b.metric("YES ask", f"{selected['yes_ask_cents']:.0f}¢")
        c.metric("Spread", f"{selected['spread_cents']:.0f}¢")

        st.write(
            "Midpoint-implied YES probability: "
            f"**{selected['implied_yes_probability']:.1%}**"
        )

        st.write(
            "Research score: "
            f"**{selected['research_score']:.1f}/100**"
        )

except Exception as error:
    st.error(f"Could not load Kalshi markets: {error}")
