"""Backtest the five-switch strategy as planned in docs/five_switch_spec.md §10.

    python3 -m backtest.run_five_switch

All indicator settings come from the source chart, so nothing is tuned: the whole 2024-12 to 2026-11
day and night history is the test, for the two exit modes. Results are written to reports/.
"""
import os

import numpy as np
import pandas as pd

from backtest.ema_scalp import summarize
from backtest.five_switch import find_abc, load_all_bars, simulate

EXIT_MODES = {"ma": "3/18 反叉(主要)", "rr": "1:2 停利(對照)"}


def table(trades, key):
    g = trades.groupby(key)["net"]
    return pd.DataFrame({"trades": g.size(), "win_rate": g.apply(lambda s: (s > 0).mean()).round(3),
                         "net_total": g.sum(), "net_per_trade": g.mean().round(0),
                         "avg_r": trades.groupby(key)["r_mult"].mean().round(3)})


def main():
    os.makedirs("reports", exist_ok=True)
    df = find_abc(load_all_bars())
    c = df[df["event"] == "C"]
    lines = ["# 五路財神回測報告", "", f"C 訊號總數:{len(c)}(多 {(c.event_dir == 1).sum()}、空 {(c.event_dir == -1).sum()})", ""]
    for mode, name in EXIT_MODES.items():
        trades, skipped = simulate(df, exit_mode=mode)
        trades.to_csv(f"reports/five_switch_trades_{mode}.csv", index=False)
        r = trades["r_mult"]
        t_stat = r.mean() / r.std() * np.sqrt(len(r)) if len(r) > 1 else float("nan")
        summary = {k: round(v, 3) if isinstance(v, float) else v for k, v in summarize(trades).items()}
        lines += [f"## 出場:{name}", "", "```", pd.Series({**summary, "t_stat": round(t_stat, 2)}).to_string(), "```", "",
                  f"被略過的 C 訊號:`{skipped}`", ""]
        if trades.empty:
            continue
        trades["side"] = trades["dir"].map({1: "long", -1: "short"})
        trades["year"] = pd.to_datetime(trades["entry_time"]).dt.year.where(lambda y: y == 2026, "2024-12~2025")
        trades["month"] = pd.to_datetime(trades["entry_time"]).dt.strftime("%Y-%m")
        for key in (["session"], ["year"], ["session", "year"], ["side"], ["reason"], ["month"]):
            lines += [f"### 依 {' × '.join(key)}", "", "```", table(trades, key).to_string(), "```", ""]
    with open("reports/five_switch_report.md", "w") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
