"""Backtest the 15-minute swing version as planned in docs/five_switch_swing_spec.md §8.

    python3 -m backtest.run_five_switch_swing

The validation period (2021-01 to 2024-11) decides; the reference period was seen during earlier work.
Results are written to reports/.
"""
import os

import numpy as np
import pandas as pd

from backtest.ema_scalp import summarize
from backtest.five_switch_swing import load_15min, simulate

PERIODS = {"驗證期 2021-01 ~ 2024-11": ("2021-01-01", "2024-12-01"),
           "參考期 2024-12 ~ 2026-11": ("2024-12-01", "2026-12-01")}
EXIT_MODES = {"slow": "慢開關關閉(主要)", "ma": "3/18 反叉(對照)"}


def t_stat(r):
    return r.mean() / r.std() * np.sqrt(len(r)) if len(r) > 1 else float("nan")


def table(trades, key):
    g = trades.groupby(key)
    return pd.DataFrame({"trades": g.size(), "win_rate": g["net"].apply(lambda s: (s > 0).mean()).round(3),
                         "net_total": g["net"].sum(), "net_per_trade": g["net"].mean().round(0),
                         "avg_r": g["r_mult"].mean().round(3), "t_stat": g["r_mult"].apply(t_stat).round(2)})


def main():
    os.makedirs("reports", exist_ok=True)
    df = load_15min()
    lines = ["# 五路財神 15 分 K 波段版回測報告", "",
             f"資料:{df['datetime'].min():%Y-%m-%d} ~ {df['datetime'].max():%Y-%m-%d},15 分 K {len(df)} 根,"
             f"C 訊號 {(df['event'] == 'C').sum()} 個", ""]
    for mode, mode_name in EXIT_MODES.items():
        trades, skipped = simulate(df, exit_mode=mode)
        trades.to_csv(f"reports/five_switch_swing_trades_{mode}.csv", index=False)
        trades["side"] = trades["dir"].map({1: "long", -1: "short"})
        trades["year"] = pd.to_datetime(trades["entry_time"]).dt.year
        trades["hours_held"] = (pd.to_datetime(trades["exit_time"]) - pd.to_datetime(trades["entry_time"])).dt.total_seconds() / 3600
        lines += [f"## 出場:{mode_name}", "", f"被略過的 C 訊號(全期):`{skipped}`", ""]
        for name, (start, end) in PERIODS.items():
            tr = trades[(trades["entry_time"] >= start) & (trades["entry_time"] < end)]
            summary = {k: round(v, 3) if isinstance(v, float) else v for k, v in summarize(tr).items()}
            summary.update(t_stat=round(t_stat(tr["r_mult"]), 2), median_hours_held=round(tr["hours_held"].median(), 1))
            lines += [f"### {name}", "", "```", pd.Series(summary).to_string(), "```", ""]
            for key in ("year", "side", "reason"):
                lines += [f"依 {key}:", "", "```", table(tr, key).to_string(), "```", ""]
    with open("reports/five_switch_swing_report.md", "w") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
