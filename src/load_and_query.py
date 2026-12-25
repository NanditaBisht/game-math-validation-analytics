from pathlib import Path
import sqlite3
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
DB_PATH = PROCESSED_DIR / "game_analytics.db"

QUERIES = {
    "1. Priority count by client": """
        SELECT client, priority, COUNT(*) AS configurations
        FROM configuration_metrics
        GROUP BY client, priority
        ORDER BY client,
                 CASE priority WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END
    """,
    "2. Review queue (worst first)": """
        SELECT client, config_label, overall_status, priority,
               ROUND(deviation_to_bound_ratio, 2) AS ratio, review_reason
        FROM configuration_metrics
        WHERE review_required = 'Yes'
        ORDER BY CASE priority WHEN 'High' THEN 1 ELSE 2 END,
                 deviation_to_bound_ratio DESC
    """,
    "3. Pass rate by client": """
        SELECT client,
               COUNT(*) AS configurations,
               SUM(overall_status = 'Pass') AS passed,
               ROUND(100.0 * SUM(overall_status = 'Pass') / COUNT(*), 1) AS pass_rate_pct
        FROM configuration_metrics
        GROUP BY client
    """,
    "4. Average deviation by client": """
        SELECT client,
               ROUND(AVG(absolute_rtp_deviation), 3) AS avg_abs_deviation,
               ROUND(MAX(absolute_rtp_deviation), 3) AS max_abs_deviation,
               ROUND(AVG(deviation_to_bound_ratio), 2) AS avg_ratio
        FROM configuration_metrics
        GROUP BY client
    """,
    "5. Report vs calculated status mismatch": """
        SELECT client, config_label, report_overall_status, overall_status
        FROM configuration_metrics
        WHERE LOWER(TRIM(report_overall_status)) <> LOWER(TRIM(overall_status))
    """,
}


def load_tables(conn):
    for csv_path in sorted(PROCESSED_DIR.glob("*.csv")):
        df = pd.read_csv(csv_path)
        df.to_sql(csv_path.stem, conn, if_exists="replace", index=False)
        print(f"Loaded {csv_path.name} -> table {csv_path.stem} ({len(df)} rows)")


def main():
    with sqlite3.connect(DB_PATH) as conn:
        load_tables(conn)
        for title, sql in QUERIES.items():
            print(f"\n=== {title} ===")
            result = pd.read_sql_query(sql, conn)
            print(result.to_string(index=False) if not result.empty else "(no rows)")


if __name__ == "__main__":
    main()