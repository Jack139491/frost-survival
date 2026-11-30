"""「5 分鐘當沖五路財神」signals on TX 5-minute bars.

Reference implementation of docs/five_switch_spec.md ("§n" refers to its sections); the TradingView
indicator in tradingview/five_switch_main.pine mirrors this logic bar for bar.
Long and short are symmetric: `d` is +1 for long and -1 for short.
"""
import numpy as np
import pandas as pd

from backtest.ema_scalp import (COMMISSION, COST_POINTS, MAX_CONSEC_LOSSES, MAX_DAY_LOSS, MAX_TRADE_LOSS,
                                POINT_VALUE, SLIPPAGE, load_bars, tax)


def load_all_bars(path="data/tx_5min.csv"):
    """Day and night sessions as one continuous series, as on the source chart (§2)."""
    df = pd.concat([load_bars(path, s) for s in ("day", "night")]).sort_values("datetime").reset_index(drop=True)
    df["sid"] = df["date"].astype(str) + "_" + df["session"]
    return add_switches(df)


def add_switches(df):
    """§1, §3: indicators and the five switches."""
    c, h, l = df["close"], df["high"], df["low"]
    for n in (3, 18, 60):
        df[f"ma{n}"] = c.rolling(n).mean()
    low14, high14 = l.rolling(14).min(), h.rolling(14).max()
    rsv = ((c - low14) / (high14 - low14) * 100).where(high14 > low14, 50.0)
    df["k"] = rsv.ewm(alpha=1 / 2, adjust=False).mean()  # K = K[1] / 2 + RSV / 2
    df["d"] = df["k"].ewm(alpha=1 / 2, adjust=False).mean()
    df["dif"] = c.ewm(span=9, adjust=False).mean() - c.ewm(span=34, adjust=False).mean()
    df["osc"] = df["dif"] - df["dif"].ewm(span=9, adjust=False).mean()

    ma3, ma18, ma60, k, d, dif, osc = (df[x] for x in ("ma3", "ma18", "ma60", "k", "d", "dif", "osc"))
    df["sw1_long"], df["sw1_short"] = ma3 > ma18, ma3 < ma18
    df["sw2_long"], df["sw2_short"] = ma3 > ma60, ma3 < ma60
    df["sw3_long"], df["sw3_short"] = (k > d) & (k > 50), (k < d) & (k < 50)
    df["sw4_long"], df["sw4_short"] = osc > 0, osc < 0
    df["sw5_long"], df["sw5_short"] = dif > 0, dif < 0
    for side in ("long", "short"):
        df[f"all_{side}"] = df[[f"sw{i}_{side}" for i in range(1, 6)]].all(axis=1)
        df[f"slow_{side}"] = df[f"sw2_{side}"] & df[f"sw5_{side}"]  # the trend switches that must hold through B
    return df


def find_abc(df):
    """§4: A when all five switches open; B when any closes while the slow ones hold; C when all five reopen.

    Adds `event` ("A", "B", "C" or ""), `event_dir` and, on C bars, `c_stop` (B extreme -/+ 1 point).
    Only the first B -> C after each A is taken; a new A needs the slow switches to close first.
    """
    n = len(df)
    event, event_dir, c_stop = np.full(n, "", dtype=object), np.zeros(n, dtype=int), np.full(n, np.nan)
    low, high = df["low"].to_numpy(), df["high"].to_numpy()
    for d, side in ((1, "long"), (-1, "short")):
        on, slow = df[f"all_{side}"].to_numpy(), df[f"slow_{side}"].to_numpy()
        phase, extreme = "idle", np.nan
        for i in range(n):
            if not slow[i]:
                phase = "idle"
            elif phase == "idle" and on[i]:
                phase, event[i], event_dir[i] = "A", "A", d
            elif phase == "A" and not on[i]:
                phase, event[i], event_dir[i] = "B", "B", d
                extreme = low[i] if d == 1 else high[i]
            elif phase == "B":
                extreme = min(extreme, low[i]) if d == 1 else max(extreme, high[i])
                if on[i]:
                    phase, event[i], event_dir[i], c_stop[i] = "done", "C", d, extreme - d
    df["event"], df["event_dir"], df["c_stop"] = event, event_dir, c_stop
    return df


def simulate(df, exit_mode="ma"):
    """§5-§7: one TMF contract, bar by bar, in the same order as the Pine indicator.

    exit_mode "ma": exit at the next open once MA3 crosses back over MA18; "rr": fixed 1:2 target.
    Returns (trades, skipped-signal counts).
    """
    o, h, l, c = (df[k].to_numpy() for k in ("open", "high", "low", "close"))
    ma3, ma18 = df["ma3"].to_numpy(), df["ma18"].to_numpy()
    event, event_dir, c_stop = df["event"].to_numpy(), df["event_dir"].to_numpy(), df["c_stop"].to_numpy()
    sid, window, time_exit = df["sid"].to_numpy(), df["signal_window"].to_numpy(), df["time_exit"].to_numpy()
    times, dates, sessions = df["datetime"].to_numpy(), df["date"].to_numpy(), df["session"].to_numpy()

    trades, skipped = [], {"window": 0, "busy": 0, "halted": 0, "trade_loss": 0, "day_loss": 0, "gap": 0}
    pos, pending, pend_exit = None, None, False
    sess_pnl, consec, halted = 0.0, 0, False

    def close(i, price, reason):
        nonlocal pos, sess_pnl, consec, halted
        d = pos["dir"]
        cost = 2 * COMMISSION + tax(pos["entry"]) + tax(price)
        net = (price - pos["entry"]) * d * POINT_VALUE - cost
        trades.append({**pos, "exit_time": times[i], "exit": price, "reason": reason,
                       "points": (price - pos["entry"]) * d, "cost": cost, "net": net,
                       "r_mult": net / (pos["r"] * POINT_VALUE)})
        sess_pnl += net
        consec = consec + 1 if net < 0 else 0
        halted = halted or consec >= MAX_CONSEC_LOSSES
        pos = None

    for i in range(len(df)):
        # a new session: close anything left from the last one at its final close, reset the session limits (§7)
        if i == 0 or sid[i] != sid[i - 1]:
            if pos is not None:
                close(i - 1, c[i - 1] - pos["dir"] * SLIPPAGE, "eod")
            sess_pnl, consec, halted, pending, pend_exit = 0.0, 0, False, None, False

        # the previous bar's C signal enters at this open, unless the open is already past the stop (§5)
        if pending is not None:
            d, stop, sig_i = pending
            pending = None
            if (o[i] - stop) * d <= 0:
                skipped["gap"] += 1
            else:
                entry = o[i] + d * SLIPPAGE
                r = (entry - stop) * d
                pos = {"date": dates[i], "session": sessions[i], "dir": d, "signal_time": times[sig_i],
                       "entry_time": times[i], "entry": entry, "stop": stop, "r": r, "target": entry + d * 2 * r}

        # exits at the open: MA3/MA18 crossed back on the previous bar, or the session's time exit (§6)
        if pos is not None and (pend_exit or time_exit[i]):
            close(i, o[i] - pos["dir"] * SLIPPAGE, "ma_cross" if pend_exit else "time")
        pend_exit = False

        # stop and target inside the bar; both hit counts as the stop (§6)
        if pos is not None:
            d = pos["dir"]
            if (l[i] <= pos["stop"]) if d == 1 else (h[i] >= pos["stop"]):
                fill = min(o[i], pos["stop"]) if d == 1 else max(o[i], pos["stop"])
                close(i, fill - d * SLIPPAGE, "stop")
            elif exit_mode == "rr" and ((h[i] >= pos["target"]) if d == 1 else (l[i] <= pos["target"])):
                close(i, max(o[i], pos["target"]) if d == 1 else min(o[i], pos["target"]), "target")

        if pos is not None and exit_mode == "ma" and ((ma3[i] < ma18[i]) if pos["dir"] == 1 else (ma3[i] > ma18[i])):
            pend_exit = True

        # a C signal at this close enters at the next open, after the risk limits (§5, §7)
        if event[i] == "C":
            d, stop = event_dir[i], c_stop[i]
            risk = ((c[i] - stop) * d + COST_POINTS) * POINT_VALUE
            if not window[i]:
                skipped["window"] += 1
            elif pos is not None or pending is not None:
                skipped["busy"] += 1
            elif halted:
                skipped["halted"] += 1
            elif risk > MAX_TRADE_LOSS:
                skipped["trade_loss"] += 1
            elif max(0.0, -sess_pnl) + risk > MAX_DAY_LOSS:
                skipped["day_loss"] += 1
            else:
                pending = (d, stop, i)

    if pos is not None:
        close(len(df) - 1, c[-1] - pos["dir"] * SLIPPAGE, "eod")
    return pd.DataFrame(trades), skipped
