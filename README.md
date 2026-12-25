# RTP & Volatility Monitoring Dashboard

A multi-client Streamlit dashboard for monitoring game-configuration RTP results, report-provided bounds, volatility indicators, and review progress.

The project converts semi-structured Excel game-configuration reports into structured datasets, calculates validation metrics, and presents a portfolio-level review workflow for clients, games, and configurations.

> This repository is a portfolio and monitoring prototype. It is not a formal certification or compliance decisioning tool.

---

## Contents

- [Business problem](#business-problem)
- [Key capabilities](#key-capabilities)
- [Architecture](#architecture)
- [Project structure](#project-structure)
- [Data flow](#data-flow)
- [Metrics and validation](#metrics-and-validation)
- [Dashboard features](#dashboard-features)
- [Installation](#installation)
- [How to run](#how-to-run)
- [Raw data structure](#raw-data-structure)
- [Processed outputs](#processed-outputs)
- [Supported dashboard questions](#supported-dashboard-questions)
- [Exports](#exports)
- [Review-status tracker](#review-status-tracker)
- [Technical decisions](#technical-decisions)
- [Limitations](#limitations)
- [Future improvements](#future-improvements)
- [Author](#author)

---

## Business problem

Game-configuration validation reports are often reviewed one file at a time. That makes it difficult to compare configurations across clients, identify potential exceptions quickly, and maintain a consistent review workflow.

This project provides a portfolio-level monitoring view that helps reviewers:

- Compare target RTP with observed RTP.
- Check whether observed RTP falls within report-provided final RTP bounds.
- Identify configurations requiring review and understand why.
- Compare average target and observed RTP across clients.
- Review configurations in a clear risk-based order.
- Track manual review progress, reviewer details, dates, and notes.
- Export filtered tables and worklists to CSV.

---

## Key capabilities

### Multi-client report ingestion

- Reads Excel reports recursively from `data/raw/`.
- Supports client and optional game-level folders.
- Captures `client`, `game_id`, `game_name`, and `configuration_id` for each record.

### Structured extraction

The parser extracts the following sections from supported report layouts:

- Game Configuration
- Overall Game
- RTP Bins
- Volatility Table

### Validation metrics

- Target RTP.
- Observed / mean RTP.
- RTP deviation.
- Absolute RTP deviation.
- Report-provided lower and upper RTP bounds.
- Within-final-bounds check.
- Overall report status.
- Priority and review-required flags.

### Interactive dashboard

- Sidebar filters for client, game, priority, source file, bet type, and review status.
- Portfolio KPI cards.
- Average Target RTP versus Average Observed RTP by client.
- Priority-distribution chart.
- Client RTP summary table.
- Configuration review table.
- Configuration detail view.
- RTP-bin behavior chart.
- Volatility-tolerance chart.
- Rule-based dashboard Q&A.
- CSV exports.
- Review-status tracker.

---

## Architecture

```text
Excel configuration reports
          │
          ▼
     src/parser.py
          │
          ├── data/processed/configurations_raw.csv
          ├── data/processed/rtp_bins.csv
          └── data/processed/volatility_table.csv
          │
          ▼
     src/metrics.py
          │
          └── data/processed/configuration_metrics.csv
          │
          ▼
     src/insights.py
          │
          └── data/processed/configuration_insights.csv
          │
          ▼
        app.py
          │
          ├── Streamlit dashboard
          ├── CSV exports
          └── data/processed/review_status.csv
```

---

## Project structure

```text
rtp-volatility-monitor/
│
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
│
├── data/
│   ├── raw/
│   │   ├── ClientA/
│   │   │   └── GameID_GameName/
│   │   │       └── report.xlsx
│   │   └── ClientB/
│   │       └── GameID_GameName/
│   │           └── report.xlsx
│   │
│   └── processed/
│       ├── configurations_raw.csv
│       ├── rtp_bins.csv
│       ├── volatility_table.csv
│       ├── configuration_metrics.csv
│       ├── configuration_insights.csv
│       └── review_status.csv
│
└── src/
    ├── parser.py
    ├── metrics.py
    └── insights.py
```

Do not commit confidential production reports. The `.gitignore` file should exclude raw and processed data by default.

---

## Data flow

1. Add Excel reports to `data/raw/`.
2. Run `parser.py` to extract report sections into structured CSVs.
3. Run `metrics.py` to calculate validation metrics and review flags.
4. Run `insights.py` to generate configuration-level insight text.
5. Run `app.py` with Streamlit to explore the dashboard.
6. Update manual review status in the dashboard; the aClientBication stores it in `review_status.csv`.

---

## Metrics and validation

### RTP deviation

The dashboard calculates signed RTP deviation as:

\[
\text{RTP Deviation} = \text{Observed RTP} - \text{Target RTP}
\]

It also calculates absolute deviation:

\[
\text{Absolute RTP Deviation} = |\text{Observed RTP} - \text{Target RTP}|
\]

- Signed deviation shows whether observed RTP is above or below the target.
- Absolute deviation is useful for ranking configurations by distance from target RTP.

### Final RTP bounds

The project uses lower and upper final RTP bounds provided by the source report. The `within_final_rtp_bounds` field indicates whether observed RTP is within those report-provided limits.

### Priority logic

Priority is intended as a triage mechanism, not a certification decision:

| Priority | Typical reason |
|---|---|
| High | Report failure, observed RTP outside final bounds, or missing critical validation fields |
| Medium | Warning or elevated deviation condition requiring attention |
| Low | Passed configuration within expected bounds and without material review flags |

The exact rules are implemented in `src/metrics.py` and can be adjusted for the organization’s review policy.

---

## Dashboard features

### Filters

The sidebar supports filtering by:

- Client
- Game
- Priority
- Source file
- Bet type
- Review status

### Portfolio overview

The dashboard displays:

- Number of configurations
- Pass rate
- Number requiring review
- Review progress / completed reviews
- Number of in-progress reviews
- Average absolute RTP deviation

### Client-level comparison

The primary RTP chart compares:

- Average Target RTP by client
- Average Observed RTP by client

This chart is intended for portfolio comparison. Individual configuration validation must still be checked using report status and report-provided final bounds.

### Configuration detail

Users can select a configuration to view:

- Client, game, and configuration identity
- Target and observed RTP
- RTP deviation and final bounds
- Review priority and reason
- Automated insight
- RTP-bin behavior
- Volatility tolerance
- Review tracker form

### Priority worklist

The dashboard includes the question:

```text
Show configurations sorted by priority.
```

It creates an actionable worklist ordered by:

1. High priority
2. Medium priority
3. Low priority

Within each priority, configurations with the largest absolute RTP deviation are listed first.

---

## Installation

### Prerequisites

- Python 3.10 or newer recommended.
- Windows, macOS, or Linux.
- A supported Excel reader engine such as `openpyxl`.

### Create and activate a virtual environment

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Windows Command Prompt:

```bat
python -m venv .venv
.venv\Scripts\activate
```

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Install dependencies

```bash
pip install -r requirements.txt
```

If you do not yet have a `requirements.txt`, use this initial list:

```text
streamlit
pandas
plotly
openpyxl
```

---

## How to run

From the repository root:

```bash
python src/parser.py
python src/metrics.py
python src/insights.py
streamlit run app.py
```

The dashboard will open in a browser, usually at:

```text
http://localhost:8501
```

### Correct path configuration

Because processing scripts are inside `src/`, they should use:

```python
PROJECT_DIR = Path(__file__).resolve().parent.parent
```

Because `app.py` is in the repository root, it should use:

```python
PROJECT_DIR = Path(__file__).resolve().parent
```

This ensures every component uses the same `data/processed/` directory.

---

## Raw data structure

Recommended multi-client layout:

```text
data/raw/
├── ClientA/
│   └── SYN-001_Dragon-Fortune/
│       └── 	GameConfigurations.xlsx
└── ClientB/
    └── SYN-001_Dragon-Fortune/
        └── 	GameConfigurations.xlsx
```

The parser also supports a direct-client layout:

```text
data/raw/
├── ClientA/
│   └── report.xlsx
└── ClientB/
    └── report.xlsx
```

For the nested layout, the game folder should ideally follow this convention:

```text
GameID_GameName
```

For example:

```text
SYN-001_Dragon-Fortune
```

The parser derives:

```text
client    = ClientA
game_id   = SYN-001
game_name = GameConfigurations
```

---

## Processed outputs

| File | Description |
|---|---|
| `configurations_raw.csv` | Raw extracted configuration and overall-game fields |
| `rtp_bins.csv` | RTP bin-level observations |
| `volatility_table.csv` | Expected RTP tolerance data by games played |
| `configuration_metrics.csv` | Calculated validation metrics, priority, and review flags |
| `configuration_insights.csv` | Automated configuration-level insight text |
| `review_status.csv` | User-maintained workflow data: status, reviewer, date, and notes |

---

## Supported dashboard questions

The dashboard includes a rule-based Q&A feature. Supported examples include:

```text
Which configurations need review?
How many configurations are there?
What is the pass rate?
Show average RTP by client.
Which configuration has the largest standard deviation?
Which configuration has the largest game estimate standard deviation?
Are any configurations outside final bounds?
Show target RTP and observed RTP.
Explain the selected configuration.
Show configurations sorted by priority.
```

The Q&A design is intentionally rule-based so answers remain deterministic, explainable, and tied to available dashboard fields.

---

## Exports

The dashboard supports CSV exports for:

- Filtered metrics data
- Configuration review table
- Dashboard Q&A answer tables
- Priority worklist

These exports can be opened in Excel or used in downstream analysis.

---

## Review-status tracker

The review tracker stores workflow information separately from source-report metrics:

| Field | Purpose |
|---|---|
| `configuration_id` | Configuration identifier |
| `client` | Client name |
| `game_id` | Game identifier |
| `game_name` | Game name |
| `display_name` | Human-readable configuration name |
| `priority` | Current review priority |
| `review_status` | Not started, In progress, or Done |
| `reviewer` | Reviewer name |
| `review_date` | Date of review update |
| `review_notes` | Reviewer notes |

This separation prevents manual review information from being overwritten when report metrics are refreshed.

---

## Technical decisions

### Why Streamlit?

Streamlit makes it possible to build an interactive analytics tool rapidly in Python while using the same language and libraries as the parsing and metric-processing pipeline.

### Why CSV for the prototype?

CSV files are transparent, easy to inspect, portable, and appropriate for a portfolio prototype. A production implementation should use a database for scalability and concurrent review updates.

### Why separate granularities?

Configuration records, RTP bins, and volatility-table rows have different levels of detail. Separate tables avoid duplicated configuration values and allow each chart to use the correct grain of data.

### Why use report-provided bounds?

Observed RTP may differ from target RTP because of sampling variation. Report-provided final bounds provide the relevant validation context for the tested result and should be used alongside status fields.

---

## Limitations

- This is a monitoring and triage prototype, not a formal certification engine.
- The parser is designed for the supported report section layout and may need adjustment for substantially different report templates.
- The local CSV review tracker is not designed for concurrent multi-user editing.
- Client-level average RTP can hide individual configuration outliers; individual validation should always be checked through the detail table, final bounds, and report status.
- Historical trend analysis requires retaining dated snapshots of processed metrics.

---

## Future improvements

- Move processed data and review tracking to a relational database.
- Add authentication and role-based access control.
- Add a complete audit log for review-status updates.
- Add automated report ingestion or scheduled pipeline execution.
- Add notifications for newly detected High-priority configurations.
- Add historical trend analysis by client, game, and configuration.
- Add unit tests for parser and metrics logic.
- Add CI/CD and containerized deployment.
- Add report-template versioning and schema validation.
- Add data-quality monitoring for missing or unexpected fields.

---

## Author

Built as a portfolio project combining game-maths domain analysis, Python data processing, validation logic, and interactive dashboard design.

---

## License and confidentiality

Do not upload confidential reports, client data, proprietary game data, or internal documentation to a public repository.

For a public GitHub portfolio version, use anonymized, synthetic, or redacted sample data only.
