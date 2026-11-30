"""Run the backtest described in docs/strategy_spec.md §11.

    python3 -m backtest.run grid [--htf]               # 36-combination grid on the in-sample period
    python3 -m backtest.run report --k-slope 0.5 --min-r-mult 5 --max-r-atr 2 --exit A [--htf]
                                                       # one parameter set, in-sample and out-of-sample

--htf adds the 60-minute trend filter (§14).

Results are written to reports/.
"""
import argparse
import itertools
import os

import pandas as pd

from backtest.ema_scalp import Params, find_signals, load_day_bars, simulate, summarize

IN_SAMPLE = ("2024-12-01", "2025-12-31")
OUT_OF_SAMPLE = ("2026-01-01", "2026-12-31")
GRID = {"k_slope": [0.3, 0.5, 0.8], "min_r_mult": [3, 5], "max_r_atr": [1.5, 2.0], "exit_mode": ["0", "A", "B"]}


def run_period(df, p, period):
    sig = find_signals(df, p)  # on the full series, so indicators and warm-up do not restart at the split
    mask = (df["datetime"] >= period[0]) & (df["datetime"] < pd.Timestamp(period[1]) + pd.Timedelta(days=1))
    return simulate(df[mask], p, sig[mask])


def fmt(summary):
    return {k: round(v, 3) if isinstance(v, float) else v for k, v in summary.items()}


def grid(df, htf):
    rows = []
    for values in itertools.product(*GRID.values()):
        p = Params(**dict(zip(GRID, values)), htf_filter=htf)
        trades, _ = run_period(df, p, IN_SAMPLE)
        rows.append({**dict(zip(GRID, values)), **fmt(summarize(trades))})
    out = pd.DataFrame(rows)
    out.to_csv(f"reports/grid_in_sample{'_htf' if htf else ''}.csv", index=False)
    print(out.to_string(index=False))


def breakdown(trades, key):
    g = trades.groupby(key)["net"]
    return pd.DataFrame({"trades": g.size(), "win_rate": g.apply(lambda s: (s > 0).mean()).round(3),
                         "net_total": g.sum(), "net_per_trade": g.mean().round(0)})


def report(df, p):
    tag = f"k{p.k_slope}_m{p.min_r_mult}_x{p.max_r_atr}_{p.exit_mode}{'_htf' if p.htf_filter else ''}"
    lines = [f"# 回測報告 {tag}", "", f"參數:`{p}`", ""]
    for name, period in (("樣本內", IN_SAMPLE), ("樣本外", OUT_OF_SAMPLE)):
        trades, skipped = run_period(df, p, period)
        trades.to_csv(f"reports/trades_{tag}_{'is' if period == IN_SAMPLE else 'oos'}.csv", index=False)
        lines += [f"## {name} {period[0]} ~ {period[1]}", "", "```", pd.Series(fmt(summarize(trades))).to_string(), "```",
                  "", f"被篩掉的訊號:`{skipped}`", ""]
        if trades.empty:
            continue
        trades["side"] = trades["dir"].map({1: "long", -1: "short"})
        trades["hour"] = pd.to_datetime(trades["entry_time"]).dt.hour
        trades["month"] = pd.to_datetime(trades["entry_time"]).dt.strftime("%Y-%m")
        for key in ("side", "kind", "position", "reason", "hour", "month"):
            lines += [f"### 依 {key}", "", "```", breakdown(trades, key).to_string(), "```", ""]
    path = f"reports/report_{tag}.md"
    with open(path, "w") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))
    print(f"\nwritten to {path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["grid", "report"])
    ap.add_argument("--data", default="data/tx_5min.csv")
    ap.add_argument("--k-slope", type=float, default=Params.k_slope)
    ap.add_argument("--min-r-mult", type=float, default=Params.min_r_mult)
    ap.add_argument("--max-r-atr", type=float, default=Params.max_r_atr)
    ap.add_argument("--exit", default=Params.exit_mode, choices=["0", "A", "B"])
    ap.add_argument("--htf", action="store_true", help="add the 60-minute trend filter (§14)")
    a = ap.parse_args()
    os.makedirs("reports", exist_ok=True)
    df = load_day_bars(a.data)
    if a.command == "grid":
        grid(df, a.htf)
    else:
        report(df, Params(a.k_slope, a.min_r_mult, a.max_r_atr, a.exit, a.htf))


if __name__ == "__main__":
    main()
