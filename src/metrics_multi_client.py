"""
Metrics computation for multi-client game configurations.

Reads:
  data/processed/configurations_raw.csv

Writes:
  data/processed/configuration_metrics.csv
"""

from pathlib import Path
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

RAW_METRICS_PATH = PROCESSED_DIR / "configurations_raw.csv"
METRICS_PATH = PROCESSED_DIR / "configuration_metrics.csv"

# Illustrative rule: flag Medium when the mean RTP uses 80% or more
# of the allowed range around the target RTP. Replace with your own rule.
MEDIUM_RATIO_THRESHOLD = 0.8

PASS_WORDS = {"pass", "passed", "ok", "within"}

NUMERIC_COLUMNS = [
    "config_stake",
    "config_target_rtp",
    "config_lower_bound_around_mean_rtp",
    "config_mean_rtp",
    "config_upper_bound_around_mean_rtp",
    "config_hit_rate",
    "overall_bin_size",
    "overall_total_games",
    "overall_total_staked",
    "overall_total_won",
    "overall_standard_deviation_sample_rtp",
    "overall_standard_deviation_game_estimate",
    "overall_interval",
    "overall_lower_bound_around_target_rtp",
    "overall_mean_rtp",
    "overall_upper_bound_around_target_rtp",
]


def to_number(series: pd.Series) -> pd.Series:
    cleaned = (
        series.astype(str)
        .str.replace("%", "", regex=False)
        .str.replace(",", "", regex=False)
        .str.strip()
        .replace({"": None, "nan": None, "None": None})
    )
    return pd.to_numeric(cleaned, errors="coerce")


def build_label(df: pd.DataFrame) -> pd.Series:
    def fmt_stake(v):
        if pd.isna(v):
            return "n/a"
        return f"{v:,.0f}" if float(v).is_integer() else f"{v:,.2f}"

    stake = df["config_stake"].map(fmt_stake)
    rtp = df["config_target_rtp"].map(
        lambda v: "n/a" if pd.isna(v) else f"{v:.2f}"
    )
    label = "Stake " + stake + " | Target RTP " + rtp + "%"

    if "config_additional" in df.columns:
        extra = df["config_additional"].fillna("").astype(str).str.strip()
        has_extra = extra != ""
        label[has_extra] = label[has_extra] + " | " + extra[has_extra]

    return label


def report_status_failed(value) -> bool:
    if pd.isna(value):
        return False
    return str(value).strip().lower() not in PASS_WORDS


def is_outside_bounds(value) -> bool:
    """True only when the bounds check ran and the result was False."""
    if pd.isna(value):
        return False
    return not bool(value)


def compute_metrics(df: pd.DataFrame) -> pd.DataFrame:
    # Numeric conversion; missing columns become empty numeric columns.
    for col in NUMERIC_COLUMNS:
        if col in df.columns:
            df[col] = to_number(df[col])
        else:
            df[col] = pd.Series([float("nan")] * len(df), dtype="float64")

    # Remove duplicate rows (e.g. the same workbook downloaded twice).
    rows_before = len(df)
    dedupe_cols = [
        c for c in [
            "client", "game_id", "configuration_id", "source_sheet",
            "config_stake", "config_target_rtp",
            "overall_total_games", "overall_total_staked", "overall_total_won",
        ] if c in df.columns
    ]
    df = df.drop_duplicates(subset=dedupe_cols, keep="first").reset_index(drop=True)
    print(f"Removed {rows_before - len(df)} duplicate row(s).")

    # Readable label; source_sheet is kept only for traceability.
    df["config_label"] = build_label(df)

    # Keep the report's own status before computing ours.
    if "overall_status" in df.columns:
        df["report_overall_status"] = df["overall_status"]
    else:
        df["report_overall_status"] = pd.NA

    # RTP deviation
    df["rtp_deviation"] = df["overall_mean_rtp"] - df["config_target_rtp"]
    df["absolute_rtp_deviation"] = df["rtp_deviation"].abs()

    # Bounds come from the report. They are NOT recalculated here.
    lower = df["overall_lower_bound_around_target_rtp"]
    upper = df["overall_upper_bound_around_target_rtp"]
    has_data = df["overall_mean_rtp"].notna() & lower.notna() & upper.notna()

    within = (df["overall_mean_rtp"] >= lower) & (df["overall_mean_rtp"] <= upper)
    df["within_final_rtp_bounds"] = within.where(has_data, other=pd.NA)

    # How much of the allowed range the mean RTP uses (1.0 = at the bound).
    half_width = (upper - lower) / 2
    df["deviation_to_bound_ratio"] = (
        df["absolute_rtp_deviation"] / half_width.where(half_width > 0)
    )

    def assign_status(row):
        if (
            pd.isna(row["overall_mean_rtp"])
            or pd.isna(row["overall_lower_bound_around_target_rtp"])
            or pd.isna(row["overall_upper_bound_around_target_rtp"])
        ):
            return "Incomplete"
        if is_outside_bounds(row["within_final_rtp_bounds"]) or report_status_failed(
            row["report_overall_status"]
        ):
            return "Fail"
        return "Pass"

    df["overall_status"] = df.apply(assign_status, axis=1)

    def assign_priority(row):
        if row["overall_status"] in {"Fail", "Incomplete"}:
            return "High"
        if (
            pd.notna(row["deviation_to_bound_ratio"])
            and row["deviation_to_bound_ratio"] >= MEDIUM_RATIO_THRESHOLD
        ):
            return "Medium"
        return "Low"

    df["priority"] = df.apply(assign_priority, axis=1)

    df["review_required"] = df["priority"].isin(["High", "Medium"]).map(
        {True: "Yes", False: "No"}
    )

    def assign_review_reason(row):
        reasons = []
        if row["overall_status"] == "Incomplete":
            reasons.append("Missing RTP or bounds data")
        if is_outside_bounds(row["within_final_rtp_bounds"]):
            reasons.append("RTP outside report bounds")
        if report_status_failed(row["report_overall_status"]):
            reasons.append(f"Report status: {row['report_overall_status']}")
        if row["priority"] == "Medium":
            reasons.append(
                f"Mean RTP uses {row['deviation_to_bound_ratio']:.0%} "
                "of allowed range"
            )
        return "; ".join(reasons) if reasons else "No issues flagged"

    df["review_reason"] = df.apply(assign_review_reason, axis=1)

    return df


def main():
    if not RAW_METRICS_PATH.exists():
        raise FileNotFoundError(f"Raw configurations not found: {RAW_METRICS_PATH}")

    df = pd.read_csv(RAW_METRICS_PATH)

    required = ["client", "game_id", "game_name", "configuration_id"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns in raw metrics: {missing}")

    metrics_df = compute_metrics(df)

    first_cols = ["client", "game_id", "game_name", "configuration_id", "config_label"]
    other_cols = [c for c in metrics_df.columns if c not in first_cols]
    metrics_df = metrics_df[first_cols + other_cols]

    metrics_df.to_csv(METRICS_PATH, index=False)
    print(f"Wrote metrics for {len(metrics_df)} configurations to {METRICS_PATH}")
    print(metrics_df["priority"].value_counts().to_string())


if __name__ == "__main__":
    main()