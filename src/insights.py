from pathlib import Path
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

METRICS_PATH = PROCESSED_DIR / "configuration_metrics.csv"
INSIGHTS_PATH = PROCESSED_DIR / "configuration_insights.csv"


def format_number(value, decimals=2):
    """
    Format a numeric value safely.
    """
    if pd.isna(value):
        return "not available"

    return f"{value:.{decimals}f}"


def get_text(value):
    """
    Convert missing text safely into a readable value.
    """
    if pd.isna(value):
        return "Not available"

    text = str(value).strip()

    if text == "":
        return "Not available"

    return text


def get_configuration_name(row):
    """
    Choose the most readable available configuration name.
    """
    if "configuration_display_name" in row.index:
        display_name = get_text(
            row["configuration_display_name"]
        )

        if display_name != "Not available":
            return display_name

    if "base_configuration_id" in row.index:
        return get_text(row["base_configuration_id"])

    return get_text(row["configuration_id"])


def build_status_sentence(row):
    """
    Describe report-level status fields.
    """
    rtp_result = get_text(row.get("config_rtp_result"))
    stats_result = get_text(row.get("config_stats_result"))
    overall_status = get_text(row.get("overall_status"))

    return (
        f"Report checks: RTP Result = {rtp_result}; "
        f"Statistics Result = {stats_result}; "
        f"Overall Status = {overall_status}."
    )


def build_bounds_sentence(row):
    """
    Explain whether observed RTP lies inside the report-provided final bounds.
    """
    observed_rtp = row.get("overall_mean_rtp")
    lower_bound = row.get(
        "overall_lower_bound_around_target_rtp"
    )
    upper_bound = row.get(
        "overall_upper_bound_around_target_rtp"
    )
    within_bounds = row.get("within_final_rtp_bounds")

    if (
        pd.isna(observed_rtp)
        or pd.isna(lower_bound)
        or pd.isna(upper_bound)
    ):
        return (
            "The final RTP-bounds check could not be completed "
            "because one or more required values are unavailable."
        )

    if within_bounds:
        return (
            f"Observed RTP is within the report-provided final range "
            f"of {format_number(lower_bound)}% to "
            f"{format_number(upper_bound)}%."
        )

    return (
        f"Observed RTP is outside the report-provided final range "
        f"of {format_number(lower_bound)}% to "
        f"{format_number(upper_bound)}%."
    )


def build_priority_sentence(row):
    """
    Translate priority and review decision into an action statement.
    """
    priority = get_text(row.get("priority"))
    review_required = get_text(row.get("review_required"))
    review_reason = get_text(row.get("review_reason"))

    if priority == "High":
        return (
            f"Priority: High. Review is required. "
            f"Reason: {review_reason}"
        )

    if priority == "Medium":
        return (
            f"Priority: Medium. Data-quality or completeness review "
            f"is required. Reason: {review_reason}"
        )

    if review_required.lower() == "yes":
        return (
            f"Priority: {priority}. Review is required. "
            f"Reason: {review_reason}"
        )

    return (
        f"Priority: Low. No review is currently required. "
        f"Reason: {review_reason}"
    )


def generate_automated_insight(row):
    """
    Generate one full, readable assessment per configuration.
    """
    configuration_name = get_configuration_name(row)

    stake = row.get("config_stake")
    bet_type = get_text(row.get("config_additional"))

    target_rtp = row.get("config_target_rtp")
    observed_rtp = row.get("overall_mean_rtp")
    deviation = row.get("rtp_deviation")

    if pd.notna(deviation):
        deviation_text = (
            f"{deviation:+.2f} percentage points"
        )
    else:
        deviation_text = "not available"

    intro = (
        f"Configuration: {configuration_name}. "
    )

    configuration_details = (
        f"Stake: {format_number(stake, 0)}; "
        f"bet type: {bet_type}. "
    )

    rtp_summary = (
        f"Target RTP: {format_number(target_rtp)}%; "
        f"observed RTP: {format_number(observed_rtp)}%; "
        f"deviation: {deviation_text}. "
    )

    bounds_summary = build_bounds_sentence(row)
    status_summary = build_status_sentence(row)
    priority_summary = build_priority_sentence(row)

    return " ".join(
        [
            intro,
            configuration_details,
            rtp_summary,
            bounds_summary,
            status_summary,
            priority_summary,
        ]
    )


def main():
    if not METRICS_PATH.exists():
        raise FileNotFoundError(
            f"Missing file: {METRICS_PATH}\n\n"
            "Run this command first:\n"
            "python metrics.py"
        )

    metrics_df = pd.read_csv(METRICS_PATH)

    required_columns = [
        "configuration_id",
        "config_target_rtp",
        "overall_mean_rtp",
        "rtp_deviation",
        "overall_lower_bound_around_target_rtp",
        "overall_upper_bound_around_target_rtp",
        "within_final_rtp_bounds",
        "config_rtp_result",
        "config_stats_result",
        "overall_status",
        "priority",
        "review_required",
        "review_reason",
    ]

    missing_columns = [
        column
        for column in required_columns
        if column not in metrics_df.columns
    ]

    if missing_columns:
        missing_text = "\n".join(
            f"- {column}"
            for column in missing_columns
        )

        raise ValueError(
            "configuration_metrics.csv is missing columns:\n"
            f"{missing_text}\n\n"
            "Check that you ran the updated metrics.py file."
        )

    insights_df = metrics_df.copy()

    insights_df["automated_insight"] = insights_df.apply(
        generate_automated_insight,
        axis=1,
    )

    output_columns = [
        "source_file",
        "sheet_name",
        "configuration_id",
        "base_configuration_id",
        "configuration_display_name",
        "config_stake",
        "config_additional",
        "config_target_rtp",
        "overall_mean_rtp",
        "rtp_deviation",
        "overall_lower_bound_around_target_rtp",
        "overall_upper_bound_around_target_rtp",
        "within_final_rtp_bounds",
        "config_rtp_result",
        "config_stats_result",
        "overall_status",
        "priority",
        "review_required",
        "review_reason",
        "automated_insight",
    ]

    output_columns = [
        column
        for column in output_columns
        if column in insights_df.columns
    ]

    insights_df = insights_df[output_columns]

    INSIGHTS_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    insights_df.to_csv(
        INSIGHTS_PATH,
        index=False,
    )

    print("\nInsights file created successfully:")
    print(f"  {INSIGHTS_PATH}")

    print("\nAutomated configuration insights:")

    for index, row in insights_df.iterrows():
        print("\n" + "=" * 100)
        print(f"Configuration {index + 1}")
        print(row["automated_insight"])


if __name__ == "__main__":
    main()