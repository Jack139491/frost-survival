"""五路財神 15 分 K 波段版: the five-switch strategy on 15-minute bars, held across sessions.

Implements docs/five_switch_swing_spec.md ("§n" refers to its sections). The switches and the A/B/C
state machine are the ones in backtest/five_switch.py, unchanged.
"""
import pandas as pd

from backtest.ema_scalp import COMMISSION, COST_POINTS, POINT_VALUE, SLIPPAGE, load_bars, tax
from backtest.five_switch import add_switches, find_abc

MAX_TRADE_LOSS = 3000  # NT$ (§6)
SETTLE_EXIT_SLOT = 18  # the 13:15 bar of the day session (§5)
DATA = ["data/tx_5min_2021_2024.csv", "data/tx_5min.csv"]


def load_15min(paths=DATA):
    """§1: 15-minute bars counted from each session's open, day and night sessions as one series."""
    df = pd.concat([load_bars(paths, s) for s in ("day", "night")]).sort_values("datetime")
    df["sid"] = df["date"].astype(str) + "_" + df["session"]
    df["slot"] = df["minute"] // 15
    bars = df.groupby(["sid", "slot"], sort=False).agg(
        datetime=("datetime", "first"), open=("open", "first"), high=("high", "max"), low=("low", "min"),
        close=("close", "last"), session=("session", "first"), date=("date", "first"),
        settlement=("settlement", "first")).reset_index()
    bars = bars.sort_values("datetime").reset_index(drop=True)
    bars["first_bar"] = bars["sid"] != bars["sid"].shift()
    bars["settle_day"] = bars["settlement"] & (bars["session"] == "day")
    return find_abc(add_switches(bars))


def simulate(df, exit_mode="slow"):
    """§3-§6: one TMF contract held across sessions.

    exit_mode "slow": exit at the next open once MA3/MA60 or DIF/0 turns against the position;
    "ma": exit once MA3/MA18 crosses back (the control). Returns (trades, skipped-signal counts).
    """
    o, h, l, c = (df[k].to_numpy() for k in ("open", "high", "low", "close"))
    ma3, ma18, ma60, dif = (df[k].to_numpy() for k in ("ma3", "ma18", "ma60", "dif"))
    event, event_dir, c_stop = df["event"].to_numpy(), df["event_dir"].to_numpy(), df["c_stop"].to_numpy()
    sid, slot, first_bar, settle_day = (df[k].to_numpy() for k in ("sid", "slot", "first_bar", "settle_day"))
    times, dates, sessions = df["datetime"].to_numpy(), df["date"].to_numpy(), df["session"].to_numpy()

    trades, skipped = [], {"first_bar": 0, "settlement": 0, "busy": 0, "trade_loss": 0, "gap": 0}
    pos, pending, pend_exit = None, None, False

    def close(i, price, reason):
        nonlocal pos
        d = pos["dir"]
        cost = 2 * COMMISSION + tax(pos["entry"]) + tax(price)
        net = (price - pos["entry"]) * d * POINT_VALUE - cost
        trades.append({**pos, "exit_time": times[i], "exit": price, "reason": reason,
                       "points": (price - pos["entry"]) * d, "cost": cost, "net": net,
                       "r_mult": net / (pos["r"] * POINT_VALUE)})
        pos = None

    def against(i, d):
        if exit_mode == "slow":
            return (ma3[i] < ma60[i] or dif[i] < 0) if d == 1 else (ma3[i] > ma60[i] or dif[i] > 0)
        return ma3[i] < ma18[i] if d == 1 else ma3[i] > ma18[i]

    for i in range(len(df)):
        # a settlement-day session that ended before its 13:15 bar: close at its last close (§5)
        if pos is not None and i > 0 and sid[i] != sid[i - 1] and settle_day[i - 1]:
            close(i - 1, c[i - 1] - pos["dir"] * SLIPPAGE, "settlement")

        # the previous bar's C signal enters at this open (§3)
        if pending is not None:
            d, stop, sig_i = pending
            pending = None
            if settle_day[i]:
                skipped["settlement"] += 1
            elif (o[i] - stop) * d <= 0:
                skipped["gap"] += 1
            else:
                entry = o[i] + d * SLIPPAGE
                pos = {"date": dates[i], "session": sessions[i], "dir": d, "signal_time": times[sig_i],
                       "entry_time": times[i], "entry": entry, "stop": stop, "r": (entry - stop) * d}

        # exits at the open: a switch turned against the position on the previous bar, or settlement (§5)
        if pos is not None and (pend_exit or (settle_day[i] and slot[i] >= SETTLE_EXIT_SLOT)):
            close(i, o[i] - pos["dir"] * SLIPPAGE, "signal" if pend_exit else "settlement")
        pend_exit = False

        # the initial stop, also hit by a gap at the open (§4)
        if pos is not None:
            d = pos["dir"]
            if (l[i] <= pos["stop"]) if d == 1 else (h[i] >= pos["stop"]):
                fill = min(o[i], pos["stop"]) if d == 1 else max(o[i], pos["stop"])
                close(i, fill - d * SLIPPAGE, "stop")

        if pos is not None and against(i, pos["dir"]):
            pend_exit = True

        # a C signal at this close enters at the next open, after the checks (§3, §6)
        if event[i] == "C":
            d, stop = event_dir[i], c_stop[i]
            if first_bar[i]:
                skipped["first_bar"] += 1
            elif settle_day[i]:
                skipped["settlement"] += 1
            elif pos is not None or pending is not None:
                skipped["busy"] += 1
            elif ((c[i] - stop) * d + COST_POINTS) * POINT_VALUE > MAX_TRADE_LOSS:
                skipped["trade_loss"] += 1
            else:
                pending = (d, stop, i)

    if pos is not None:
        close(len(df) - 1, c[-1] - pos["dir"] * SLIPPAGE, "eod")
    return pd.DataFrame(trades), skipped
