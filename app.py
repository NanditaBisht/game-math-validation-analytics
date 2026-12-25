from datetime import date
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

PROJECT_DIR = Path(__file__).resolve().parent
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

METRICS_PATH = PROCESSED_DIR / "configuration_metrics.csv"
INSIGHTS_PATH = PROCESSED_DIR / "configuration_insights.csv"
BINS_PATH = PROCESSED_DIR / "rtp_bins.csv"
VOLATILITY_PATH = PROCESSED_DIR / "volatility_table.csv"
REVIEW_PATH = PROCESSED_DIR / "review_status.csv"

PRIORITY_COLORS = {"High": "#d62728", "Medium": "#ff9f1c", "Low": "#2ca02c"}
PRIORITY_ORDER = {"High": 0, "Medium": 1, "Low": 2}
REVIEW_OPTIONS = ["Not started", "In progress", "Done"]
KEY_COLUMNS = ["client", "game_id", "configuration_id", "source_sheet"]
REVIEW_COLUMNS = [
    "config_key", "client", "game_id", "game_name", "display_name", "priority",
    "review_status", "reviewer", "review_date", "review_notes",
]

st.set_page_config(page_title="RTP Validation Review", layout="wide")


def to_number(series: pd.Series) -> pd.Series:
    cleaned = series.astype(str).str.replace("%", "", regex=False).str.replace(",", "", regex=False)
    return pd.to_numeric(cleaned, errors="coerce")


@st.cache_data
def load_metrics() -> pd.DataFrame:
    df = pd.read_csv(METRICS_PATH)

    for col in KEY_COLUMNS + ["game_name", "config_label"]:
        if col not in df.columns:
            df[col] = ""
        df[col] = df[col].fillna("").astype(str)

    df["config_key"] = df[KEY_COLUMNS].agg("|".join, axis=1)

    if "config_additional" not in df.columns:
        df["config_additional"] = ""
    df["bet_type"] = df["config_additional"].fillna("").astype(str).replace("", "Not specified")

    if "source_file" not in df.columns:
        df["source_file"] = "Not specified"

    stake = df["config_label"].str.extract(r"Stake ([\d,\.]+)")[0].fillna("n/a")
    df["display_name"] = df["client"] + " | " + df["game_name"] + " | Stake " + stake

    numeric_cols = [
        "config_target_rtp", "overall_mean_rtp", "rtp_deviation", "absolute_rtp_deviation",
        "deviation_to_bound_ratio", "overall_lower_bound_around_target_rtp",
        "overall_upper_bound_around_target_rtp",
        "overall_standard_deviation_sample_rtp", "overall_standard_deviation_game_estimate",
    ]
    for col in numeric_cols:
        df[col] = to_number(df[col]) if col in df.columns else float("nan")

    df["outside_bounds"] = df.get("within_final_rtp_bounds", pd.Series(dtype=object)).astype(str).str.lower().eq("false")

    # configuration_insights.csv is built from the metrics rows in the same order.
    df["automated_insight"] = "Insight not available. Run src/insights.py after src/metrics_multi_client.py."
    if INSIGHTS_PATH.exists():
        insights = pd.read_csv(INSIGHTS_PATH)
        if "automated_insight" in insights.columns and len(insights) == len(df):
            df["automated_insight"] = insights["automated_insight"].fillna("").values

    return df


@st.cache_data
def load_bins() -> pd.DataFrame:
    if not BINS_PATH.exists():
        return pd.DataFrame()
    bins = pd.read_csv(BINS_PATH)
    for col in ["bin_number", "rtp", "games_played"]:
        if col in bins.columns:
            bins[col] = to_number(bins[col])
    bins["config_key"] = bins[KEY_COLUMNS].astype(str).agg("|".join, axis=1)
    return bins


@st.cache_data
def load_volatility() -> pd.DataFrame:
    if not VOLATILITY_PATH.exists():
        return pd.DataFrame()
    vol = pd.read_csv(VOLATILITY_PATH)
    for col in ["games_played", "range_rtp", "minimum_rtp", "maximum_rtp", "nominal_rtp"]:
        if col in vol.columns:
            vol[col] = to_number(vol[col])
    vol["config_key"] = vol[KEY_COLUMNS].astype(str).agg("|".join, axis=1)
    return vol


def load_review() -> pd.DataFrame:
    if REVIEW_PATH.exists():
        review = pd.read_csv(REVIEW_PATH, dtype=str).fillna("")
        for col in REVIEW_COLUMNS:
            if col not in review.columns:
                review[col] = ""
        return review[REVIEW_COLUMNS]
    return pd.DataFrame(columns=REVIEW_COLUMNS)


def save_review(row: dict) -> bool:
    review = load_review()
    review = review[review["config_key"] != row["config_key"]]
    review = pd.concat([review, pd.DataFrame([row])], ignore_index=True)
    try:
        review.to_csv(REVIEW_PATH, index=False)
        return True
    except OSError:
        return False


def color_priority(value):
    return f"background-color: {PRIORITY_COLORS.get(value, 'white')}; color: white"


def style_table(table: pd.DataFrame):
    formats = {c: "{:.2f}" for c in ["deviation_to_bound_ratio"] if c in table.columns}
    styler = table.style.format(formats)
    if "priority" in table.columns:
        apply_cells = getattr(styler, "map", None) or styler.applymap
        styler = apply_cells(color_priority, subset=["priority"])
    return styler


def csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


if not METRICS_PATH.exists():
    st.error(f"Missing {METRICS_PATH.name}. Run the pipeline in src/ first (see README).")
    st.stop()

metrics = load_metrics()
review = load_review()
df = metrics.merge(
    review[["config_key", "review_status", "reviewer", "review_date", "review_notes"]],
    on="config_key", how="left",
)
df["review_status"] = df["review_status"].replace("", pd.NA).fillna("Not started")
for col in ["reviewer", "review_date", "review_notes"]:
    df[col] = df[col].fillna("")

st.title("RTP Validation Review Dashboard")
st.caption(
    "Synthetic data generated for demonstration. No real client or lab data is used. "
    "The Medium/High priority rule is an illustrative portfolio rule, not an industry standard. "
    "Review notes are saved to a local CSV and reset on hosted deployments."
)

# ---------------- Sidebar filters ----------------
st.sidebar.header("Filters")


def sidebar_filter(label, column, options=None):
    options = options if options is not None else sorted(df[column].dropna().unique())
    return st.sidebar.multiselect(label, options, default=options)


f_clients = sidebar_filter("Client", "client")
f_games = sidebar_filter("Game", "game_name")
f_priority = sidebar_filter("Priority", "priority", ["High", "Medium", "Low"])
f_bet = sidebar_filter("Bet type", "bet_type")
f_files = sidebar_filter("Source file", "source_file")
f_review = sidebar_filter("Review status", "review_status", REVIEW_OPTIONS)

view = df[
    df["client"].isin(f_clients)
    & df["game_name"].isin(f_games)
    & df["priority"].isin(f_priority)
    & df["bet_type"].isin(f_bet)
    & df["source_file"].isin(f_files)
    & df["review_status"].isin(f_review)
].copy()

if view.empty:
    st.info("No configurations match the selected filters.")
    st.stop()

# ---------------- KPI cards ----------------
needs_review = view[view["review_required"] == "Yes"]
pass_rate = (view["overall_status"] == "Pass").mean() * 100
k = st.columns(6)
k[0].metric("Configurations", len(view), border=True)
k[1].metric("Pass rate (report + bounds)", f"{pass_rate:.0f}%", border=True)
k[2].metric("Requiring review", len(needs_review), border=True)
k[3].metric("Reviews done", int((needs_review["review_status"] == "Done").sum()), border=True)
k[4].metric("Reviews in progress", int((needs_review["review_status"] == "In progress").sum()), border=True)
k[5].metric("Avg abs RTP deviation", f"{view['absolute_rtp_deviation'].mean():.3f}", border=True)

tab_overview, tab_queue, tab_detail, tab_qa = st.tabs(
    ["Overview", "Review queue", "Configuration detail", "Ask the data"]
)

# ---------------- Overview ----------------
client_summary = (
    view.groupby("client")
    .agg(
        configurations=("configuration_id", "size"),
        avg_target_rtp=("config_target_rtp", "mean"),
        avg_observed_rtp=("overall_mean_rtp", "mean"),
        avg_abs_deviation=("absolute_rtp_deviation", "mean"),
        high_priority=("priority", lambda s: int((s == "High").sum())),
        medium_priority=("priority", lambda s: int((s == "Medium").sum())),
    )
    .reset_index()
    .round(3)
)

with tab_overview:
    left, right = st.columns(2)

    with left:
        st.subheader("Average target vs observed RTP by client")
        st.caption("Portfolio view only. Averages can hide individual outliers.")
        melted = client_summary.melt(
            id_vars="client", value_vars=["avg_target_rtp", "avg_observed_rtp"],
            var_name="measure", value_name="rtp",
        )
        melted["measure"] = melted["measure"].map(
            {"avg_target_rtp": "Target RTP", "avg_observed_rtp": "Observed RTP"}
        )
        chart = (
            alt.Chart(melted)
            .mark_point(filled=True, size=160)
            .encode(
                x=alt.X("client:N", title=None, axis=alt.Axis(labelAngle=0)),
                xOffset="measure:N",
                y=alt.Y("rtp:Q", title="RTP %", scale=alt.Scale(zero=False)),
                color=alt.Color("measure:N", title=None),
                tooltip=["client", "measure", alt.Tooltip("rtp:Q", format=".3f")],
            )
        )
        st.altair_chart(chart, use_container_width=True)

    with right:
        st.subheader("Priority distribution")
        counts = view["priority"].value_counts().reindex(list(PRIORITY_COLORS), fill_value=0).reset_index()
        counts.columns = ["priority", "configurations"]
        pchart = (
            alt.Chart(counts)
            .mark_bar()
            .encode(
                x=alt.X(
                    "priority:N",
                    sort=list(PRIORITY_COLORS),
                    title=None,
                    axis=alt.Axis(labelAngle=0),
                ),
                y=alt.Y("configurations:Q", axis=alt.Axis(tickMinStep=1)),
                color=alt.Color(
                    "priority:N",
                    scale=alt.Scale(domain=list(PRIORITY_COLORS), range=list(PRIORITY_COLORS.values())),
                    legend=None,
                ),
                tooltip=["priority", "configurations"],
            )
        )
        st.altair_chart(pchart, use_container_width=True)

    st.subheader("How much of the allowed RTP range each configuration uses")
    st.caption("1.0 = mean RTP is exactly at a report bound. Above 1.0 is outside the bounds.")
    bars = (
        alt.Chart(view)
        .mark_bar()
        .encode(
            x=alt.X("deviation_to_bound_ratio:Q", title="Deviation / half-width of bounds"),
            y=alt.Y(
                "display_name:N",
                sort=alt.EncodingSortField(field="deviation_to_bound_ratio", order="descending"),
                title=None, axis=alt.Axis(labelLimit=300),
            ),
            color=alt.Color(
                "priority:N",
                scale=alt.Scale(domain=list(PRIORITY_COLORS), range=list(PRIORITY_COLORS.values())),
            ),
            tooltip=["display_name", "rtp_deviation", "deviation_to_bound_ratio", "overall_status", "priority"],
        )
    )
    labels = bars.mark_text(align="left", dx=4).encode(
        text=alt.Text("deviation_to_bound_ratio:Q", format=".2f"), color=alt.value("black")
    )
    rules = (
        alt.Chart(pd.DataFrame({"x": [0.8, 1.0]}))
        .mark_rule(strokeDash=[4, 4], color="gray")
        .encode(x="x:Q")
    )
    st.altair_chart(bars + labels + rules, use_container_width=True)

    st.subheader("Client RTP summary")
    st.dataframe(client_summary, hide_index=True, use_container_width=True)

# ---------------- Review queue ----------------
queue_columns = [
    "client", "game_name", "config_label", "bet_type", "overall_status", "priority",
    "deviation_to_bound_ratio", "review_status", "review_reason",
]
queue_columns = [c for c in queue_columns if c in view.columns]
worklist = (
    view.assign(_order=view["priority"].map(PRIORITY_ORDER))
    .sort_values(["_order", "absolute_rtp_deviation"], ascending=[True, False])
    [queue_columns]
)

with tab_queue:
    st.subheader("Review queue")
    st.caption("High first, then Medium, then Low. Within each priority, the largest deviation comes first.")
    st.dataframe(style_table(worklist), hide_index=True, use_container_width=True)
    c1, c2 = st.columns(2)
    c1.download_button("Download review queue (CSV)", csv_bytes(worklist), "review_queue.csv", "text/csv")
    c2.download_button(
        "Download filtered metrics (CSV)",
        csv_bytes(view.drop(columns=["config_key"], errors="ignore")),
        "filtered_metrics.csv", "text/csv",
    )

# ---------------- Configuration detail ----------------
name_by_key = dict(zip(view["config_key"], view["display_name"]))

with tab_detail:
    st.subheader("Configuration detail")
    selected_key = st.selectbox(
        "Configuration", list(name_by_key), format_func=lambda key: name_by_key[key]
    )
    row = view[view["config_key"] == selected_key].iloc[0]

    m = st.columns(5)
    m[0].metric("Target RTP", f"{row['config_target_rtp']:.2f}%", border=True)
    m[1].metric("Observed RTP", f"{row['overall_mean_rtp']:.2f}%", border=True)
    m[2].metric("Deviation (pp)", f"{row['rtp_deviation']:+.2f}", border=True)
    m[3].metric(
        "Report bounds",
        f"{row['overall_lower_bound_around_target_rtp']:.2f} to {row['overall_upper_bound_around_target_rtp']:.2f}",
        border=True,
    )
    m[4].metric("Priority", row["priority"], border=True)

    st.info(row["automated_insight"])
    st.write(f"**Review reason:** {row['review_reason']}")

    bins = load_bins()
    volatility = load_volatility()
    cb, cv = st.columns(2)

    with cb:
        st.markdown("**RTP-bin behavior**")
        sel_bins = bins[bins["config_key"] == selected_key] if not bins.empty else pd.DataFrame()
        if sel_bins.empty:
            st.caption("No RTP-bin data for this configuration.")
        else:
            line = (
                alt.Chart(sel_bins.dropna(subset=["bin_number", "rtp"]))
                .mark_line()
                .encode(
                    x=alt.X("bin_number:Q", title="Bin number"),
                    y=alt.Y("rtp:Q", title="RTP", scale=alt.Scale(zero=False)),
                    tooltip=["bin_number", "rtp"],
                )
            )
            target_rule = (
                alt.Chart(pd.DataFrame({"y": [row["config_target_rtp"]]}))
                .mark_rule(strokeDash=[4, 4], color="red")
                .encode(y="y:Q")
            )
            st.altair_chart(line + target_rule, use_container_width=True)
            st.caption("Red dashed line = target RTP. Bin RTP values are shown as read from the report.")

    with cv:
        st.markdown("**Volatility tolerance**")
        sel_vol = volatility[volatility["config_key"] == selected_key] if not volatility.empty else pd.DataFrame()
        if sel_vol.empty:
            st.caption("No volatility-table data for this configuration.")
        else:
            band = (
                alt.Chart(sel_vol)
                .mark_area(opacity=0.3)
                .encode(
                    x=alt.X("games_played:Q", scale=alt.Scale(type="log"), title="Games played (log scale)"),
                    y=alt.Y("minimum_rtp:Q", title="RTP %", scale=alt.Scale(zero=False)),
                    y2="maximum_rtp:Q",
                )
            )
            nominal = (
                alt.Chart(sel_vol)
                .mark_line(color="black")
                .encode(x="games_played:Q", y="nominal_rtp:Q", tooltip=["games_played", "minimum_rtp", "maximum_rtp", "nominal_rtp"])
            )
            st.altair_chart(band + nominal, use_container_width=True)
            st.caption("Shaded band = minimum to maximum expected RTP; line = nominal RTP.")

    st.markdown("**Review tracker**")
    if "saved_message" in st.session_state:
        st.success(st.session_state.pop("saved_message"))

    with st.form(f"review_form_{selected_key}"):
        current_status = row["review_status"] if row["review_status"] in REVIEW_OPTIONS else "Not started"
        status = st.selectbox("Status", REVIEW_OPTIONS, index=REVIEW_OPTIONS.index(current_status))
        reviewer = st.text_input("Reviewer", value=row["reviewer"])
        notes = st.text_area("Notes", value=row["review_notes"])
        submitted = st.form_submit_button("Save review")

    if submitted:
        saved = save_review({
            "config_key": selected_key,
            "client": row["client"], "game_id": row["game_id"], "game_name": row["game_name"],
            "display_name": row["display_name"], "priority": row["priority"],
            "review_status": status, "reviewer": reviewer,
            "review_date": date.today().isoformat(), "review_notes": notes,
        })
        if saved:
            st.session_state["saved_message"] = "Review saved."
            st.rerun()
        else:
            st.error("Could not write review_status.csv in this environment.")

# ---------------- Ask the data ----------------
QUESTIONS = [
    "Which configurations need review?",
    "How many configurations are there?",
    "What is the pass rate?",
    "Show average RTP by client.",
    "Which configuration has the largest standard deviation?",
    "Which configuration has the largest game estimate standard deviation?",
    "Are any configurations outside final bounds?",
    "Show target RTP and observed RTP.",
    "Explain the selected configuration.",
    "Show configurations sorted by priority.",
]


def largest(column, label):
    valid = view.dropna(subset=[column])
    if valid.empty:
        return f"No {label} values are available.", None
    top = valid.loc[valid[column].idxmax()]
    return f"{top['display_name']} has the largest {label}: {top[column]:.4f}.", None


def answer(question):
    if question == QUESTIONS[0]:
        return f"{len(needs_review)} configuration(s) need review.", worklist[worklist["priority"].isin(["High", "Medium"])]
    if question == QUESTIONS[1]:
        return f"There are {len(view)} configuration(s) in the current filter.", None
    if question == QUESTIONS[2]:
        passed = int((view["overall_status"] == "Pass").sum())
        return f"{passed} of {len(view)} configurations pass ({pass_rate:.0f}%).", None
    if question == QUESTIONS[3]:
        return "Average target and observed RTP by client:", client_summary
    if question == QUESTIONS[4]:
        return largest("overall_standard_deviation_sample_rtp", "sample-RTP standard deviation")
    if question == QUESTIONS[5]:
        return largest("overall_standard_deviation_game_estimate", "game-estimate standard deviation")
    if question == QUESTIONS[6]:
        outside = view[view["outside_bounds"]]
        if outside.empty:
            return "No configurations are outside their final bounds.", None
        return f"{len(outside)} configuration(s) are outside their final bounds.", outside[
            ["display_name", "config_target_rtp", "overall_mean_rtp", "rtp_deviation", "priority"]
        ]
    if question == QUESTIONS[7]:
        return "Target and observed RTP:", view[
            ["display_name", "config_target_rtp", "overall_mean_rtp", "rtp_deviation"]
        ]
    if question == QUESTIONS[8]:
        return row["automated_insight"], None
    return "Configurations sorted by priority:", worklist


with tab_qa:
    st.subheader("Ask the data")
    st.caption("Rule-based answers. Each question maps to a fixed calculation on the filtered data.")
    question = st.selectbox("Question", QUESTIONS)
    text, table = answer(question)
    st.write(text)
    if table is not None:
        st.dataframe(style_table(table), hide_index=True, use_container_width=True)
        st.download_button("Download answer table (CSV)", csv_bytes(table), "answer.csv", "text/csv")
