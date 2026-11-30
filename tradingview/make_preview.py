"""Draw a preview of the TradingView layout from backtest/five_switch.py (the Pine indicator's twin).

    python3 tradingview/make_preview.py [START] [END] [OUT]

Defaults to the session on the source chart, 2026-11-23 21:00 to 2026-11-24 09:45.
"""
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

from backtest.five_switch import find_abc, load_all_bars, simulate

BG, GRID, TEXT, MUTED = "#131722", "#2a2e39", "#d1d4dc", "#787b86"
UP, DOWN = "#ef5350", "#26a69a"  # Taiwan convention: red up, green down
MA_COLORS = {"ma3": "#d1d4dc", "ma18": "#e76624", "ma60": "#338ced"}  # validated against BG
plt.rcParams["font.family"] = ["WenQuanYi Zen Hei", "DejaVu Sans"]


def main(start="2026-11-23 21:00", end="2026-11-24 09:45", out="tradingview/preview.png"):
    df = find_abc(load_all_bars())
    trades, _ = simulate(df[df["datetime"] >= df["datetime"].iloc[0]])  # whole history, so state at `start` is real
    w = df[(df["datetime"] >= start) & (df["datetime"] <= end)].reset_index(drop=True)
    x = range(len(w))

    fig = plt.figure(figsize=(16, 11), dpi=100, facecolor=BG)
    gs = fig.add_gridspec(3, 1, height_ratios=[3.2, 1, 1], hspace=0.04, left=0.04, right=0.93, top=0.95, bottom=0.05)
    ax, kd, macd = (fig.add_subplot(gs[i]) for i in range(3))
    for a in (ax, kd, macd):
        a.set_facecolor(BG)
        a.grid(color=GRID, linewidth=0.6)
        a.tick_params(colors=MUTED, labelsize=9)
        a.yaxis.tick_right()
        for s in a.spines.values():
            s.set_color(GRID)
        a.set_xlim(-1, len(w) + 62)  # room on the right for the dashboard

    # main pane: background where all five switches are open, candles, moving averages
    for i, r in w.iterrows():
        if r["all_long"] or r["all_short"]:
            for a in (ax, kd, macd):
                a.axvspan(i - 0.5, i + 0.5, color=UP if r["all_long"] else DOWN, alpha=0.08, linewidth=0)
        color = UP if r["close"] >= r["open"] else DOWN
        ax.vlines(i, r["low"], r["high"], color=color, linewidth=1)
        ax.add_patch(Rectangle((i - 0.3, min(r["open"], r["close"])), 0.6, max(abs(r["close"] - r["open"]), 1),
                               color=color, linewidth=0))
    for col, color in MA_COLORS.items():
        ax.plot(x, w[col], color=color, linewidth=1 if col == "ma3" else 2)
        ax.text(len(w) + 0.5, w[col].iloc[-1], col.upper().replace("MA", "MA "), color=color, fontsize=9, va="center")

    # A / B / C labels, as the indicator draws them
    span = w["high"].max() - w["low"].min()
    for i, r in w[w["event"] != ""].iterrows():
        d = r["event_dir"]
        below = (d == 1) != (r["event"] == "B")  # A and C on the trend side, B (the pullback) opposite
        y = r["low"] - span * 0.03 if below else r["high"] + span * 0.03
        if r["event"] in ("A", "B"):
            ax.annotate(r["event"], (i, y), ha="center", va="top" if below else "bottom", fontsize=9, color="white",
                        bbox=dict(boxstyle="round,pad=0.25", fc=UP if d == 1 else DOWN, ec="none", alpha=0.6))
        else:
            risk = ((r["close"] - r["c_stop"]) * d + 7) * 10
            txt = f"C {'多' if d == 1 else '空'}\n損 {r['c_stop']:.0f}" + (f"\n略過:風險過大\n({risk:,.0f} 元)" if risk > 1500 else "")
            ax.annotate(txt, (i, y), ha="center", va="top" if d == 1 else "bottom", fontsize=9, color="white",
                        bbox=dict(boxstyle="round,pad=0.3", fc="#5d606b" if risk > 1500 else (UP if d == 1 else DOWN), ec="none"))
    ax.set_ylim(w["low"].min() - span * 0.12, w["high"].max() + span * 0.12)

    # dashboard: state at the last bar, as the indicator's table shows it
    last = w.iloc[-1]
    names = ["(1) 3/18", "(2) 3/60", "(3) KD 50", "(4) MACD 柱", "(5) MACD 0 軸", "全開"]
    rows = [("五路財神", "多", "空")] + [
        (n, "●" if last[f"{c}_long"] else "○", "●" if last[f"{c}_short"] else "○")
        for n, c in zip(names, ["sw1", "sw2", "sw3", "sw4", "sw5", "all"])]
    in_window = trades[(trades["entry_time"] >= w["datetime"].iloc[0]) & (trades["entry_time"] <= w["datetime"].iloc[-1])]
    rows += [("部位", "空手", ""), ("本時段", f"{in_window['net'].sum():+,.0f} 元 / {len(in_window)} 筆", "")]
    for j, (a_, b_, c_) in enumerate(rows):
        yy = 0.97 - j * 0.055
        ax.text(0.835, yy, a_, transform=ax.transAxes, color=TEXT if j == 0 else MUTED, fontsize=9.5, va="top",
                bbox=dict(fc=BG, ec=GRID, alpha=0.9) if j == 0 else None)
        ax.text(0.925, yy, b_, transform=ax.transAxes, color=UP if b_ == "●" or j == 0 else TEXT, fontsize=9.5, va="top")
        ax.text(0.965, yy, c_, transform=ax.transAxes, color=DOWN if c_ == "●" or j == 0 else TEXT, fontsize=9.5, va="top")

    # KD pane
    kd.plot(x, w["k"], color=UP, linewidth=1.6)
    kd.plot(x, w["d"], color="#338ced", linewidth=1)
    for lvl, ls in ((80, ":"), (50, "-"), (20, ":")):
        kd.axhline(lvl, color=MUTED, linewidth=0.8, linestyle=ls)
    up = (w["k"] > w["d"]) & (w["k"].shift() <= w["d"].shift()) & (w["k"] > 50)
    dn = (w["k"] < w["d"]) & (w["k"].shift() >= w["d"].shift()) & (w["k"] < 50)
    kd.scatter(w.index[up], [3] * up.sum(), marker="^", color=UP, s=28, zorder=3)
    kd.scatter(w.index[dn], [97] * dn.sum(), marker="v", color=DOWN, s=28, zorder=3)
    kd.set_ylim(0, 100)

    # MACD pane
    macd.bar(x, w["osc"], width=0.7, color=[UP if v >= 0 else DOWN for v in w["osc"]], alpha=0.65)
    macd.plot(x, w["dif"], color="#e76624", linewidth=1.6)
    macd.plot(x, w["dif"] - w["osc"], color="#338ced", linewidth=1)
    macd.axhline(0, color=MUTED, linewidth=0.8)

    # time axis: one tick per hour, labelled like the chart (bar open time)
    ticks = [i for i, t in enumerate(w["datetime"]) if t.minute == 0]
    for a in (ax, kd):
        a.set_xticks(ticks)
        a.tick_params(labelbottom=False)
    macd.set_xticks(ticks)
    macd.set_xticklabels([w["datetime"][i].strftime("%H:%M") for i in ticks])

    fig.text(0.04, 0.965, f"TXF1! · 5 分 · 台北時間    {w['datetime'].iloc[0]:%Y-%m-%d %H:%M} ~ {w['datetime'].iloc[-1]:%m-%d %H:%M}",
             color=TEXT, fontsize=12)
    ax.legend(handles=[Line2D([], [], color=c, linewidth=2, label=k.upper()) for k, c in MA_COLORS.items()],
              loc="upper left", facecolor=BG, edgecolor=GRID, labelcolor=TEXT, fontsize=9,
              title="五路財神 主圖", title_fontsize=9).get_title().set_color(TEXT)
    kd.text(0.005, 0.92, "五路財神 KD(14,2,2)   K   D", transform=kd.transAxes, color=TEXT, fontsize=9, va="top")
    macd.text(0.005, 0.92, "五路財神 MACD(9,34,9)   DIF   訊號線   柱狀體", transform=macd.transAxes, color=TEXT, fontsize=9, va="top")
    fig.savefig(out, facecolor=BG)
    print("saved", out)


if __name__ == "__main__":
    main(*sys.argv[1:])
