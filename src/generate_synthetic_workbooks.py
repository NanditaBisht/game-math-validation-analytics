from pathlib import Path
import numpy as np
from openpyxl import Workbook

PROJECT_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = PROJECT_DIR / "data" / "raw"
N_BINS = 1000
rng = np.random.default_rng(42)

# stake, target RTP (%), game std dev (in stakes), total games, scenario
GAMES = [
    ("ClientA", "SYN-001_Dragon-Fortune", [
        (2000, 98.02, 13.1, 10**9, "normal"),
        (12000000, 98.02, 1.49, 10**8, "normal"),
        (200000, 98.02, 4.7, 10**8, "marginal"),
    ]),
    ("ClientB", "SYN-002_Lucky-Harbor", [
        (1000, 96.00, 9.8, 10**9, "normal"),
        (5000, 96.00, 9.8, 10**8, "fail"),
        (25000, 94.00, 6.2, 10**8, "normal"),
    ]),
    ("ClientC", "SYN-003_Neon-Reels", [
        (500, 97.50, 15.2, 10**9, "marginal"),
        (10000, 97.50, 15.2, 10**8, "normal"),
        (50000, 92.00, 5.1, 10**8, "fail"),
    ]),
]

CONFIG_HEADERS = [
    "Stake", "Target RTP", "Contains Gamble", "Folder", "Additional", "Revision",
    "Lower Bound (Around Mean RTP)", "Mean RTP", "Upper Bound (Around Mean RTP)",
    "RTP Result", "Stats Result", "Hit Rate",
]
OVERALL_HEADERS = [
    "Configuration", "Bin Size", "Total Games", "Total Staked", "Total Won",
    "Standard Deviation (Sample RTP)", "Standard Deviation (Game Estimate)",
    "Interval", "Lower Bound (Around Target RTP)", "Mean RTP",
    "Upper Bound (Around Target RTP)", "Status",
]
BIN_HEADERS = ["Bin Number", "Total Stake", "Total Wins", "Games Played", "Games Won", "RTP"]
VOL_HEADERS = ["Games Played", "Range (+/-) % RTP", "Minimum % RTP", "Maximum % RTP", "Nominal % RTP"]


def make_config(stake, target, sd_game, total_games, scenario):
    bin_size = total_games // N_BINS
    theory_sd = sd_game / np.sqrt(bin_size) * 100
    theory_interval = 1.96 * theory_sd / np.sqrt(N_BINS)

    offsets = {
        "normal": rng.uniform(-0.5, 0.5),
        "marginal": rng.choice([-1, 1]) * 0.95,
        "fail": rng.choice([-1, 1]) * 2.5,
    }
    mean = target + offsets[scenario] * theory_interval

    bins = rng.normal(mean, theory_sd, N_BINS)
    bins = bins - bins.mean() + mean
    sample_sd = float(bins.std(ddof=1))
    interval = 1.96 * sample_sd / np.sqrt(N_BINS)
    result = "Pass" if abs(mean - target) <= interval else "Fail"

    return {
        "stake": stake, "target": target, "sd_game": sd_game,
        "total_games": total_games, "bin_size": bin_size, "bins": bins,
        "mean": mean, "sample_sd": sample_sd, "interval": interval,
        "result": result, "hit": rng.uniform(18, 35),
    }


def put_section(ws, row, title, headers, records):
    ws.cell(row, 1, title)
    row += 1
    for col, header in enumerate(headers, 1):
        ws.cell(row, col, header)
    row += 1
    for record in records:
        for col, value in enumerate(record, 1):
            ws.cell(row, col, value)
        row += 1
    return row + 1


def write_sheet(ws, c):
    stake, target = c["stake"], c["target"]
    folder = f"stake-{stake}_rtp-{target}_betType-standard"
    mean, interval = c["mean"], c["interval"]
    total_staked = stake * c["total_games"]
    total_won = int(round(mean / 100 * total_staked))

    config_row = [
        stake, target, False, folder, "betType-standard", 0,
        round(mean - interval, 2), round(mean, 2), round(mean + interval, 2),
        c["result"], "Pass", round(c["hit"], 2),
    ]
    overall_row = [
        folder, c["bin_size"], c["total_games"], total_staked, total_won,
        round(c["sample_sd"], 4), round(c["sd_game"], 4), round(interval, 4),
        round(target - interval, 2), round(mean, 2),
        round(target + interval, 2), c["result"],
    ]

    stake_per_bin = stake * c["bin_size"]
    bin_rows = []
    for number, rtp in enumerate(c["bins"], 1):
        wins = int(round(rtp / 100 * stake_per_bin))
        games_won = int(c["bin_size"] * c["hit"] / 100)
        bin_rows.append([number, stake_per_bin, wins, c["bin_size"], games_won, round(float(rtp), 4)])

    vol_rows = []
    for k in range(4, 10):
        games = 10**k
        if games > c["total_games"]:
            break
        rng_pct = 1.96 * c["sd_game"] / np.sqrt(games) * 100
        vol_rows.append([
            games, round(rng_pct, 4),
            round(target - rng_pct, 4), round(target + rng_pct, 4), target,
        ])

    row = 1
    row = put_section(ws, row, "Game Configuration", CONFIG_HEADERS, [config_row])
    row = put_section(ws, row, "Overall Game", OVERALL_HEADERS, [overall_row])
    row = put_section(ws, row, "RTP Bins", BIN_HEADERS, bin_rows)
    put_section(ws, row, "Volatility Table", VOL_HEADERS, vol_rows)


def main():
    for client, game_folder, configs in GAMES:
        folder = OUT_DIR / client / game_folder
        folder.mkdir(parents=True, exist_ok=True)

        wb = Workbook()
        wb.remove(wb.active)
        for index, spec in enumerate(configs, 1):
            c = make_config(*spec)
            name = f"{index}. stake-{c['stake']}_rtp-{c['target']:.2f}"[:31]
            write_sheet(wb.create_sheet(title=name), c)
            print(f"{client} | {game_folder} | {name} -> {c['result']}")

        path = folder / "GameConfigurations.xlsx"
        wb.save(path)
        print(f"Saved {path}")


if __name__ == "__main__":
    main()