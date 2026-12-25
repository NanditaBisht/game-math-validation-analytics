from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DATA_PATH = Path(__file__).resolve().parent / "data" / "processed" / "configuration_metrics.csv"
PRIORITY_COLORS = {"High": "#d62728", "Medium": "#ff9f1c", "Low": "#2ca02c"}

st.set_page_config(page_title="RTP Validation Review", layout="wide")


@st.cache_data
def load_data() -> pd.DataFrame:
    df = pd.read_csv(DATA_PATH)
    stake = df["config_label"].str.extract(r"Stake ([\d,\.]+)")[0].fillna("n/a")
    df["chart_label"] = df["client"] + " | Stake " + stake
    return df


df = load_data()

st.title("RTP Validation Review Queue")
st.caption(
    "Synthetic data generated for demonstration. No real client or lab data is used. "
    "The Medium/High priority rule is an illustrative portfolio rule, not an industry standard."
)

# Sidebar filters
all_clients = sorted(df["client"].unique())
clients = st.sidebar.multiselect("Client", all_clients, default=all_clients)
priorities = st.sidebar.multiselect(
    "Priority", ["High", "Medium", "Low"], default=["High", "Medium", "Low"]
)
view = df[df["client"].isin(clients) & df["priority"].isin(priorities)]

# KPI cards
total = len(view)
high = int((view["priority"] == "High").sum())
medium = int((view["priority"] == "Medium").sum())
clean = (view["priority"] == "Low").mean() * 100 if total else 0

c1, c2, c3, c4 = st.columns(4)
c1.metric("Configurations", total, border=True)
c2.metric("High priority", high, border=True)
c3.metric("Medium priority", medium, border=True)
c4.metric("Clean rate (Low only)", f"{clean:.0f}%", border=True)

# Ratio chart
st.subheader("How much of the allowed RTP range each configuration uses")
st.caption("1.0 = mean RTP is exactly at a report bound. Above 1.0 is outside the bounds.")

if view.empty:
    st.info("No configurations match the selected filters.")
else:
    bars = (
        alt.Chart(view)
        .mark_bar()
        .encode(
            x=alt.X("deviation_to_bound_ratio:Q", title="Deviation / half-width of bounds"),
            y=alt.Y("chart_label:N", sort=alt.EncodingSortField(field="deviation_to_bound_ratio", order="descending"), title=None, axis=alt.Axis(labelLimit=300)),
            color=alt.Color(
                "priority:N",
                scale=alt.Scale(
                    domain=list(PRIORITY_COLORS), range=list(PRIORITY_COLORS.values())
                ),
            ),
            tooltip=[
                "client",
                "config_label",
                "rtp_deviation",
                "deviation_to_bound_ratio",
                "overall_status",
                "priority",
            ],
        )
    )
    labels = bars.mark_text(align="left", dx=4).encode(
        text=alt.Text("deviation_to_bound_ratio:Q", format=".2f"),
        color=alt.value("black"),
    )
    rules = (
        alt.Chart(pd.DataFrame({"x": [0.8, 1.0]}))
        .mark_rule(strokeDash=[4, 4], color="gray")
        .encode(x="x:Q")
    )
    st.altair_chart(bars + labels + rules, use_container_width=True)

# Review queue table
st.subheader("Review queue")
order = {"High": 0, "Medium": 1, "Low": 2}
table = (
    view.assign(_o=view["priority"].map(order))
    .sort_values(["_o", "deviation_to_bound_ratio"], ascending=[True, False])[
        [
            "client",
            "config_label",
            "overall_status",
            "priority",
            "deviation_to_bound_ratio",
            "review_reason",
        ]
    ]
)


def color_priority(value):
    return f"background-color: {PRIORITY_COLORS.get(value, 'white')}; color: white"


styler = table.style.format({"deviation_to_bound_ratio": "{:.2f}"})
apply_cells = getattr(styler, "map", None) or styler.applymap
styler = apply_cells(color_priority, subset=["priority"])
st.dataframe(styler, hide_index=True, use_container_width=True)