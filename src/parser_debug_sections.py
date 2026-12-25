from pathlib import Path
import warnings

import pandas as pd


# parser.py is stored in <project>/src/, so .parent.parent is the project root.
PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_DIR / "data" / "raw"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

CONFIGURATIONS_PATH = PROCESSED_DIR / "configurations_raw.csv"
RTP_BINS_PATH = PROCESSED_DIR / "rtp_bins.csv"
VOLATILITY_PATH = PROCESSED_DIR / "volatility_table.csv"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

# The reports can trigger this harmless formatting warning. It does not affect
# the values read from the workbook.
warnings.filterwarnings(
    "ignore",
    message="Workbook contains no default style.*",
    category=UserWarning,
)


def normalize_text(value):
    """Return normalized text for matching section names and headers."""
    if pd.isna(value):
        return ""
    return " ".join(str(value).strip().lower().split())


def clean_value(value):
    """Use None instead of pandas NaN in output records."""
    return None if pd.isna(value) else value


def get_row_value(record, *possible_headers):
    """Get the first available value for a list of exact header names."""
    for header in possible_headers:
        if header in record:
            return record[header]
    return None


def find_section_positions(sheet_df, section_name):
    """
    Find section-title cells using tolerant matching.

    This supports merged titles, line breaks, extra spaces, and similar
    formatting variations in Excel reports.
    """
    normalized_section = normalize_text(section_name)
    positions = []

    for row_index in range(sheet_df.shape[0]):
        for column_index in range(sheet_df.shape[1]):
            cell_text = normalize_text(sheet_df.iat[row_index, column_index])

            if not cell_text:
                continue

            if (
                cell_text == normalized_section
                or normalized_section in cell_text
                or cell_text in normalized_section
            ):
                positions.append((row_index, column_index))

    return positions


def is_section_title_row(row_values):
    """Return True if a row begins with one of the known report sections."""
    known_sections = {
        "game configuration",
        "overall game",
        "rtp bins",
        "volatility table",
    }

    for value in row_values:
        normalized_value = normalize_text(value)
        if normalized_value in known_sections:
            return True

    return False


def find_next_header_row(sheet_df, section_row, max_rows=15):
    """
    Find the probable header row below a section title.

    The report uses blank spacer rows and merged title cells. A header row is
    identified as the first nearby row containing at least two non-empty cells.
    """
    end_row = min(len(sheet_df), section_row + max_rows + 1)

    for row_index in range(section_row + 1, end_row):
        row_values = sheet_df.iloc[row_index].tolist()

        if is_section_title_row(row_values):
            break

        nonempty_values = [
            value
            for value in row_values
            if pd.notna(value) and str(value).strip() != ""
        ]

        if len(nonempty_values) >= 2:
            return row_index

    return None


def record_from_header_and_values(sheet_df, header_row, value_row):
    """Build a record from a header row and a corresponding value row."""
    if header_row is None or value_row is None or value_row >= len(sheet_df):
        return {}

    headers = sheet_df.iloc[header_row].tolist()
    values = sheet_df.iloc[value_row].tolist()
    record = {}

    for column_index, header in enumerate(headers):
        if pd.isna(header) or str(header).strip() == "":
            continue

        header_text = str(header).strip()
        value = values[column_index] if column_index < len(values) else None
        record[header_text] = clean_value(value)

    return record


def extract_section_records(sheet_df, section_name):
    """
    Extract every nonblank data row in a section.

    Expected report pattern:
        Section title
        Header row
        Data row(s)
        Blank row(s)
        Next section title
    """
    records = []

    for section_row, _ in find_section_positions(sheet_df, section_name):
        header_row = find_next_header_row(sheet_df, section_row)

        if header_row is None:
            print(f"  Could not find a header row for section: {section_name}")
            continue

        current_row = header_row + 1
        section_records = []

        while current_row < len(sheet_df):
            row_values = sheet_df.iloc[current_row].tolist()

            if is_section_title_row(row_values):
                break

            nonempty_values = [
                value
                for value in row_values
                if pd.notna(value) and str(value).strip() != ""
            ]

            # Blank rows separate report sections.
            if not nonempty_values:
                break

            record = record_from_header_and_values(
                sheet_df,
                header_row,
                current_row,
            )

            if record:
                section_records.append(record)

            current_row += 1

        if section_records:
            records.extend(section_records)
            print(
                f"  Extracted {len(section_records)} record(s) from "
                f"{section_name}."
            )
        else:
            print(f"  No data records found under section: {section_name}")

    return records


def parse_report(file_path):
    """
    Parse Game Configuration report workbooks.

    Returns:
        configurations: records combining Game Configuration and Overall Game
        rtp_bins: individual RTP Bins records
        volatility_rows: individual Volatility Table records
    """
    configurations = []
    rtp_bins = []
    volatility_rows = []

    workbook = pd.ExcelFile(file_path)

    for sheet_name in workbook.sheet_names:
        sheet_df = pd.read_excel(
            file_path,
            sheet_name=sheet_name,
            header=None,
        )

        if sheet_df.empty:
            continue

        print(f"\n  Sheet being checked: {sheet_name}")
        print("  First 30 rows used for parser debugging:")
        print(sheet_df.iloc[:30, :15].to_string(index=True, header=False))

        game_configuration_rows = extract_section_records(
            sheet_df,
            "Game Configuration",
        )
        overall_game_rows = extract_section_records(
            sheet_df,
            "Overall Game",
        )
        rtp_bin_rows = extract_section_records(sheet_df, "RTP Bins")
        volatility_table_rows = extract_section_records(
            sheet_df,
            "Volatility Table",
        )

        configuration_count = max(
            len(game_configuration_rows),
            len(overall_game_rows),
        )

        if configuration_count == 0:
            print(
                "  No Game Configuration or Overall Game records were found "
                f"on sheet: {sheet_name}"
            )
            continue

        for index in range(configuration_count):
            game_configuration = (
                game_configuration_rows[index]
                if index < len(game_configuration_rows)
                else (game_configuration_rows[0] if game_configuration_rows else {})
            )
            overall_game = (
                overall_game_rows[index]
                if index < len(overall_game_rows)
                else (overall_game_rows[0] if overall_game_rows else {})
            )

            configuration_id = get_row_value(overall_game, "Configuration")
            if configuration_id is None:
                configuration_id = get_row_value(game_configuration, "Folder")
            if configuration_id is None:
                configuration_id = f"{file_path.stem}_{sheet_name}_{index + 1}"

            configurations.append(
                {
                    "configuration_id": str(configuration_id),
                    "config_stake": get_row_value(game_configuration, "Stake"),
                    "config_target_rtp": get_row_value(game_configuration, "Target RTP"),
                    "config_contains_gamble": get_row_value(
                        game_configuration,
                        "Contains Gamble",
                    ),
                    "config_folder": get_row_value(game_configuration, "Folder"),
                    "config_additional": get_row_value(game_configuration, "Additional"),
                    "config_revision": get_row_value(game_configuration, "Revision"),
                    "config_lower_bound_around_mean_rtp": get_row_value(
                        game_configuration,
                        "Lower Bound (Around Mean RTP)",
                    ),
                    "config_mean_rtp": get_row_value(game_configuration, "Mean RTP"),
                    "config_upper_bound_around_mean_rtp": get_row_value(
                        game_configuration,
                        "Upper Bound (Around Mean RTP)",
                    ),
                    "config_rtp_result": get_row_value(game_configuration, "RTP Result"),
                    "config_stats_result": get_row_value(game_configuration, "Stats Result"),
                    "config_hit_rate": get_row_value(game_configuration, "Hit Rate"),
                    "overall_bin_size": get_row_value(overall_game, "Bin Size"),
                    "overall_total_games": get_row_value(overall_game, "Total Games"),
                    "overall_total_staked": get_row_value(overall_game, "Total Staked"),
                    "overall_total_won": get_row_value(overall_game, "Total Won"),
                    "overall_standard_deviation_sample_rtp": get_row_value(
                        overall_game,
                        "Standard Deviation (Sample RTP)",
                    ),
                    "overall_standard_deviation_game_estimate": get_row_value(
                        overall_game,
                        "Standard Deviation (Game Estimate)",
                    ),
                    "overall_interval": get_row_value(overall_game, "Interval"),
                    "overall_lower_bound_around_target_rtp": get_row_value(
                        overall_game,
                        "Lower Bound (Around Target RTP)",
                    ),
                    "overall_mean_rtp": get_row_value(overall_game, "Mean RTP"),
                    "overall_upper_bound_around_target_rtp": get_row_value(
                        overall_game,
                        "Upper Bound (Around Target RTP)",
                    ),
                    "overall_status": get_row_value(overall_game, "Status"),
                    "source_file": file_path.name,
                    "source_sheet": sheet_name,
                }
            )

            for rtp_bin in rtp_bin_rows:
                rtp_bins.append(
                    {
                        "configuration_id": str(configuration_id),
                        "source_file": file_path.name,
                        "source_sheet": sheet_name,
                        "bin_number": get_row_value(rtp_bin, "Bin Number"),
                        "total_stake": get_row_value(rtp_bin, "Total Stake"),
                        "total_wins": get_row_value(rtp_bin, "Total Wins"),
                        "games_played": get_row_value(rtp_bin, "Games Played"),
                        "games_won": get_row_value(rtp_bin, "Games Won"),
                        "rtp": get_row_value(rtp_bin, "RTP"),
                    }
                )

            for volatility_row in volatility_table_rows:
                volatility_rows.append(
                    {
                        "configuration_id": str(configuration_id),
                        "source_file": file_path.name,
                        "source_sheet": sheet_name,
                        "games_played": get_row_value(volatility_row, "Games Played"),
                        "range_rtp": get_row_value(
                            volatility_row,
                            "Range (+/-) % RTP",
                        ),
                        "minimum_rtp": get_row_value(
                            volatility_row,
                            "Minimum % RTP",
                        ),
                        "maximum_rtp": get_row_value(
                            volatility_row,
                            "Maximum % RTP",
                        ),
                        "nominal_rtp": get_row_value(
                            volatility_row,
                            "Nominal % RTP",
                        ),
                    }
                )

    return configurations, rtp_bins, volatility_rows


def get_client_and_game_metadata(report_file):
    """
    Extract client/game metadata from the path below data/raw.

    Supported layouts:
        data/raw/Client/report.xlsx
        data/raw/Client/GameID_GameName/report.xlsx
    """
    relative_parts = report_file.relative_to(RAW_DIR).parts

    client = relative_parts[0] if relative_parts else "Unknown Client"

    if len(relative_parts) >= 3:
        game_folder = relative_parts[-2]
    else:
        game_folder = report_file.stem

    game_parts = game_folder.split("_", 1)
    if len(game_parts) == 2:
        game_id, game_name = game_parts
    else:
        game_id = game_folder
        game_name = game_folder

    return client, game_id, game_name


def add_metadata(records, client, game_id, game_name):
    """Add client and game identity values to a list of records."""
    for record in records:
        record["client"] = client
        record["game_id"] = game_id
        record["game_name"] = game_name
    return records


def main():
    if not RAW_DIR.exists():
        raise FileNotFoundError(f"Raw directory not found: {RAW_DIR}")

    report_files = sorted(
        list(RAW_DIR.rglob("*.xlsx"))
        + list(RAW_DIR.rglob("*.xls"))
    )
    report_files = [
        report_file
        for report_file in report_files
        if not report_file.name.startswith("~$")
    ]

    if not report_files:
        print(f"No Excel files found under: {RAW_DIR}")
        return

    all_configurations = []
    all_rtp_bins = []
    all_volatility_rows = []

    for report_file in report_files:
        client, game_id, game_name = get_client_and_game_metadata(report_file)
        print(f"\nParsing: {report_file}")
        print(f"  Client: {client}")
        print(f"  Game ID: {game_id}")
        print(f"  Game Name: {game_name}")

        try:
            configurations, rtp_bins, volatility_rows = parse_report(report_file)
        except Exception as error:
            print(f"  Could not parse {report_file.name}: {error}")
            continue

        add_metadata(configurations, client, game_id, game_name)
        add_metadata(rtp_bins, client, game_id, game_name)
        add_metadata(volatility_rows, client, game_id, game_name)

        all_configurations.extend(configurations)
        all_rtp_bins.extend(rtp_bins)
        all_volatility_rows.extend(volatility_rows)

    if not all_configurations:
        print(
            "\nNo configurations were parsed. Check the printed worksheet "
            "rows above and verify that section titles and header rows match "
            "the expected report layout."
        )
        return

    configurations_df = pd.DataFrame(all_configurations)
    identifier_columns = [
        "client",
        "game_id",
        "game_name",
        "configuration_id",
        "source_file",
        "source_sheet",
    ]
    remaining_columns = [
        column
        for column in configurations_df.columns
        if column not in identifier_columns
    ]
    configurations_df = configurations_df[
        [column for column in identifier_columns if column in configurations_df.columns]
        + remaining_columns
    ]
    configurations_df.to_csv(CONFIGURATIONS_PATH, index=False)

    rtp_bins_columns = [
        "client",
        "game_id",
        "game_name",
        "configuration_id",
        "source_file",
        "source_sheet",
        "bin_number",
        "total_stake",
        "total_wins",
        "games_played",
        "games_won",
        "rtp",
    ]
    rtp_bins_df = pd.DataFrame(all_rtp_bins, columns=rtp_bins_columns)
    rtp_bins_df.to_csv(RTP_BINS_PATH, index=False)

    volatility_columns = [
        "client",
        "game_id",
        "game_name",
        "configuration_id",
        "source_file",
        "source_sheet",
        "games_played",
        "range_rtp",
        "minimum_rtp",
        "maximum_rtp",
        "nominal_rtp",
    ]
    volatility_df = pd.DataFrame(all_volatility_rows, columns=volatility_columns)
    volatility_df.to_csv(VOLATILITY_PATH, index=False)

    print("\nParser completed successfully.")
    print(f"Wrote {len(configurations_df)} configuration row(s):")
    print(f"  {CONFIGURATIONS_PATH}")
    print(f"Wrote {len(rtp_bins_df)} RTP-bin row(s):")
    print(f"  {RTP_BINS_PATH}")
    print(f"Wrote {len(volatility_df)} volatility row(s):")
    print(f"  {VOLATILITY_PATH}")


if __name__ == "__main__":
    main()
