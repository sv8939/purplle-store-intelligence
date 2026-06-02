import streamlit as st
import requests
import pandas as pd
import plotly.express as px

import os

BASE_URL = os.getenv(
    "API_URL",
    "https://purplle-store-api.onrender.com"
)
DEFAULT_STORE = "STORE_BLR_002"

st.set_page_config(
    page_title="Store Intelligence Dashboard",
    page_icon="🏪",
    layout="wide"
)

st.title("🏪 Store Intelligence Dashboard")
st.caption("Purplle Retail Analytics Platform")

# ---------------------------
# Sidebar
# ---------------------------

store_id = st.sidebar.text_input(
    "Store ID",
    DEFAULT_STORE
)

# ---------------------------
# API Calls
# ---------------------------

try:
    metrics = requests.get(
        f"{BASE_URL}/stores/{store_id}/metrics",
        timeout=10
    ).json()

    funnel = requests.get(
        f"{BASE_URL}/stores/{store_id}/funnel",
        timeout=10
    ).json()

    heatmap = requests.get(
        f"{BASE_URL}/stores/{store_id}/heatmap",
        timeout=10
    ).json()

    anomalies = requests.get(
        f"{BASE_URL}/stores/{store_id}/anomalies",
        timeout=10
    ).json()

except Exception as e:
    st.error(f"Cannot connect to FastAPI server: {e}")
    st.stop()

# ---------------------------
# KPI CARDS
# ---------------------------

st.subheader("Key Performance Indicators")

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Visitors",
    metrics["unique_visitors"]
)

c2.metric(
    "Purchases",
    metrics["converted_visitors"]
)

c3.metric(
    "Conversion Rate",
    f"{metrics['conversion_rate'] * 100:.1f}%"
)

c4.metric(
    "Queue Depth",
    metrics["queue_depth"]
)

st.divider()

# ---------------------------
# FUNNEL
# ---------------------------

left, right = st.columns([2, 1])

with left:
    st.subheader("Customer Funnel")

    funnel_df = pd.DataFrame(funnel["stages"])

    fig = px.funnel(
        funnel_df,
        x="count",
        y="stage"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

with right:
    st.subheader("Executive Summary")

    st.info(
        f"""
        Total Visitors: {metrics['unique_visitors']}

        Purchases: {metrics['converted_visitors']}

        Conversion Rate:
        {metrics['conversion_rate'] * 100:.1f}%

        Queue Depth:
        {metrics['queue_depth']}
        """
    )

st.divider()

# ---------------------------
# ZONE ANALYTICS
# ---------------------------

st.subheader("Zone Analytics")

zone_df = pd.DataFrame(
    heatmap["zones"]
)

fig2 = px.bar(
    zone_df,
    x="zone_id",
    y="visit_frequency",
    title="Zone Visit Frequency (%)"
)

st.plotly_chart(
    fig2,
    use_container_width=True
)

# ---------------------------
# DWELL TIME
# ---------------------------

if "avg_dwell_ms" in zone_df.columns:

    fig3 = px.bar(
        zone_df,
        x="zone_id",
        y="avg_dwell_ms",
        title="Average Dwell Time (ms)"
    )

    st.plotly_chart(
        fig3,
        use_container_width=True
    )

# ---------------------------
# ALERTS
# ---------------------------

st.subheader("Anomaly Alerts")

if len(anomalies["anomalies"]) == 0:
    st.success("No anomalies detected")

else:
    for item in anomalies["anomalies"]:

        st.warning(
            f"""
            {item['type']}

            {item['message']}

            Suggested Action:
            {item['suggested_action']}
            """
        )

# ---------------------------
# RAW TABLE
# ---------------------------

with st.expander("View Zone Data"):
    st.dataframe(zone_df)