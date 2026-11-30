"""9/15 EMA scalping strategy on TX 5-minute bars, simulated as one TMF contract.

Implements docs/strategy_spec.md (v1, plus §14-§15 experiments); "§n" in comments refers to its sections.
Long and short are symmetric: `d` is +1 for long and -1 for short throughout.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

POINT_VALUE = 10        # TMF: NT$10 per point
COMMISSION = 15         # NT$ per contract per side
TAX_RATE = 0.00002      # futures transaction tax per side, on contract value
SLIPPAGE = 2            # points on market and stop orders; target limit orders fill exactly
COST_POINTS = 7         # round-trip cost in points for the minimum-stop filter (§6)
MAX_TRADE_LOSS = 1500   # NT$ (§8)
MAX_DAY_LOSS = 4000     # NT$ (§8)
MAX_CONSEC_LOSSES = 3   # (§8)
WARMUP_DAYS = 2         # indicator warm-up: no trades on the first days of the data
HTF_MIN_BARS = 15       # §14: 60-minute bars needed before the 60-minute EMAs are used


@dataclass(frozen=True)
class Params:
    k_slope: float = 0.5    # §2: E15 rise over 5 bars, in ATRs
    min_r_mult: float = 5   # §6: minimum stop, in multiples of COST_POINTS
    max_r_atr: float = 2.0  # §6: maximum stop, in ATRs
    exit_mode: str = "0"    # §7: "0" none, "A" big opposite candle, "B" breakeven after 1R
    htf_filter: bool = False  # §14: trade only in the direction of the 60-minute 9/15 EMA


@dataclass(frozen=True)
class Session:
    """Trading windows in minutes after the session open (§5, §7; night session §15)."""
    open: str               # HH:MM
    first_signal: int       # first signal bar
    last_signal: int        # last signal bar
    time_exit: int          # positions are closed at this bar's open
    settle_last_signal: int
    settle_time_exit: int


SESSIONS = {
    "day": Session("08:45", 20, 270, 295, 250, 280),    # signals 09:05-13:15, exit 13:40; settlement 12:55 / 13:25
    "night": Session("15:00", 20, 810, 835, 810, 835),  # signals 15:20-04:30, exit 04:55
}


def load_bars(path="data/tx_5min.csv", session="day"):
    """Bars of one session from a CSV, or from several CSVs covering consecutive periods."""
    paths = [path] if isinstance(path, str) else path
    df = pd.concat([pd.read_csv(p, parse_dates=["datetime"]) for p in paths]).drop_duplicates("datetime", keep="last")
    df = df[df["session"] == session].sort_values("datetime").reset_index(drop=True)
    df["settlement"] = False
    if session == "day":
        # §5: a contract's last day session is its settlement day, unless it is still trading at the end of the data
        day = df["datetime"].dt.date
        last_day = day.groupby(df["contract"]).max()
        newest = df["contract"].max()
        df["settlement"] = day.isin({d for contract, d in last_day.items() if contract != newest})
    return add_htf_trend(add_indicators(add_session_columns(df, session)), session)


def add_session_columns(df, session):
    """Session date (the day the session opened), minutes since the open, and the trading windows."""
    s = SESSIONS[session]
    since_open = df["datetime"] - pd.Timedelta(s.open + ":00")
    df["date"] = since_open.dt.date
    df["minute"] = (since_open - since_open.dt.normalize()) // pd.Timedelta("1min")
    df["hhmm"] = df["datetime"].dt.strftime("%H:%M")
    settle = df["settlement"].to_numpy(dtype=bool)
    last_signal = np.where(settle, s.settle_last_signal, s.last_signal)
    df["signal_window"] = (df["minute"] >= s.first_signal) & (df["minute"] <= last_signal)
    df["time_exit"] = df["minute"] == np.where(settle, s.settle_time_exit, s.time_exit)
    return df


def add_indicators(df):
    o, h, l, c = df["open"], df["high"], df["low"], df["close"]
    df["e9"] = c.ewm(span=9, adjust=False).mean()
    df["e15"] = c.ewm(span=15, adjust=False).mean()
    prev_c = c.shift(1)
    tr = pd.concat([h - l, (h - prev_c).abs(), (l - prev_c).abs()], axis=1).max(axis=1)
    first_bar = df["date"] != df["date"].shift(1)
    tr[first_bar] = (h - l)[first_bar]  # §1: no overnight gap in the first bar's true range
    df["atr"] = tr.ewm(alpha=1 / 14, adjust=False).mean()
    df["body"] = (c - o).abs()
    df["rng"] = h - l
    df["upper"] = h - np.maximum(o, c)
    df["lower"] = np.minimum(o, c) - l
    df["avg_body"] = df["body"].rolling(10).mean().shift(1)
    side = np.sign(df["e9"] - df["e15"])
    df["crosses12"] = (side != side.shift(1)).astype(int).rolling(12).sum()
    df["e15_rise5"] = df["e15"] - df["e15"].shift(5)
    return df


def add_htf_trend(df, session="day"):
    """§14: sign of E9 - E15 on 60-minute bars of the session, as known when each 5-minute bar closes.

    Hours run from the session open (day: 08:45-09:45 ... 12:45-13:45); only completed hours are used.
    """
    times = df["datetime"].astype("datetime64[ns]")
    session_open = pd.to_datetime(df["date"].astype(str) + " " + SESSIONS[session].open).astype("datetime64[ns]")
    hour_end = session_open + ((times - session_open) // pd.Timedelta("60min") + 1) * pd.Timedelta("60min")
    last_close = df["close"].groupby(hour_end).last()
    hourly = pd.DataFrame({"end": last_close.index, "close": last_close.to_numpy()})
    e9 = hourly["close"].ewm(span=9, adjust=False).mean()
    e15 = hourly["close"].ewm(span=15, adjust=False).mean()
    hourly["htf_dir"] = np.where(np.arange(1, len(hourly) + 1) >= HTF_MIN_BARS, np.sign(e9 - e15), 0)
    known = pd.merge_asof(pd.DataFrame({"t": times + pd.Timedelta("5min")}), hourly[["end", "htf_dir"]],
                          left_on="t", right_on="end", direction="backward")
    df["htf_dir"] = known["htf_dir"].fillna(0).to_numpy()
    return df


def find_signals(df, p):
    """Signal direction, candle kind and position for every bar, judged at its close (§2-§5)."""
    o, h, l, c = df["open"], df["high"], df["low"], df["close"]
    e9, e15, atr = df["e9"], df["e15"], df["atr"]
    body, rng, upper, lower = df["body"], df["rng"], df["upper"], df["lower"]
    hi_ema, lo_ema = np.maximum(e9, e15), np.minimum(e9, e15)

    first_dates = sorted(df["date"].unique())[:WARMUP_DAYS]
    tradable = df["signal_window"] & ~df["date"].isin(first_dates)

    not_tangled = df["crosses12"] <= 1
    env_long = (e9 > e15) & (df["e15_rise5"] >= p.k_slope * atr) & not_tangled
    env_short = (e9 < e15) & (-df["e15_rise5"] >= p.k_slope * atr) & not_tangled

    touch_long = (l <= e9) & (c > hi_ema)
    cross_long = (c.shift(1) < lo_ema.shift(1)) & (c > hi_ema)
    touch_short = (h >= e9) & (c < lo_ema)
    cross_short = (c.shift(1) > hi_ema.shift(1)) & (c < lo_ema)

    bull, bear = c > o, c < o
    pin_long = (rng > 0) & (lower >= 2 * body) & (lower >= 0.5 * rng) & (upper <= 0.25 * rng)
    pin_short = (rng > 0) & (upper >= 2 * body) & (upper >= 0.5 * rng) & (lower <= 0.25 * rng)
    engulf_long = bull & bear.shift(1, fill_value=False) & (o <= c.shift(1)) & (c >= o.shift(1)) & (lower <= 0.2 * rng)
    engulf_short = bear & bull.shift(1, fill_value=False) & (o >= c.shift(1)) & (c <= o.shift(1)) & (upper <= 0.2 * rng)
    big_long = bull & (body >= 2 * df["avg_body"]) & (upper <= 0.25 * rng)
    big_short = bear & (body >= 2 * df["avg_body"]) & (lower <= 0.25 * rng)

    kinds = ["pin", "engulf", "big"]
    kind_long = np.select([pin_long, engulf_long, big_long], kinds, "")
    kind_short = np.select([pin_short, engulf_short, big_short], kinds, "")
    # a bar crossing back from beyond both EMAs always touches E9 too, so "cross" is checked first
    pos_long = np.where(cross_long, "cross", np.where(touch_long, "touch", ""))
    pos_short = np.where(cross_short, "cross", np.where(touch_short, "touch", ""))

    is_long = tradable & env_long & (pos_long != "") & (kind_long != "")
    is_short = tradable & env_short & (pos_short != "") & (kind_short != "")
    if p.htf_filter:
        is_long &= df["htf_dir"] == 1
        is_short &= df["htf_dir"] == -1
    return pd.DataFrame({
        "dir": np.where(is_long, 1, np.where(is_short, -1, 0)),
        "kind": np.where(is_long, kind_long, np.where(is_short, kind_short, "")),
        "position": np.where(is_long, pos_long, np.where(is_short, pos_short, "")),
    }, index=df.index)


def tax(price):
    return np.floor(price * POINT_VALUE * TAX_RATE + 0.5)


def simulate(df, p, signals=None):
    """Run the strategy bar by bar. Returns (trades, skipped-signal counts)."""
    sig = find_signals(df, p) if signals is None else signals
    o, h, l, c = (df[k].to_numpy() for k in ("open", "high", "low", "close"))
    atr, body, avg_body = df["atr"].to_numpy(), df["body"].to_numpy(), df["avg_body"].to_numpy()
    dates, time_exit = df["date"].to_numpy(), df["time_exit"].to_numpy()
    sig_dir, sig_kind, sig_pos = sig["dir"].to_numpy(), sig["kind"].to_numpy(), sig["position"].to_numpy()
    times = df["datetime"].to_numpy()

    trades, skipped = [], {"min_stop": 0, "max_stop_atr": 0, "max_trade_loss": 0, "day_loss": 0, "halted": 0, "gap": 0}
    day_starts = np.flatnonzero(np.r_[True, dates[1:] != dates[:-1]])
    for start, end in zip(day_starts, list(day_starts[1:]) + [len(df)]):
        day_pnl, consec_losses, halted = 0.0, 0, False
        pos, pending, exit_at_open = None, None, False

        def close(i, price, reason):
            nonlocal pos, day_pnl, consec_losses, halted
            d = pos["dir"]
            cost = 2 * COMMISSION + tax(pos["entry"]) + tax(price)
            net = (price - pos["entry"]) * d * POINT_VALUE - cost
            trades.append({**pos, "exit_time": times[i], "exit": price, "reason": reason,
                           "points": (price - pos["entry"]) * d, "cost": cost, "net": net,
                           "r_mult": net / (pos["r"] * POINT_VALUE)})
            day_pnl += net
            consec_losses = consec_losses + 1 if net < 0 else 0
            halted = halted or consec_losses >= MAX_CONSEC_LOSSES
            pos = None

        for i in range(start, end):
            # orders at the open (§5, §7)
            if pending is not None:
                d, stop, kind, position, sig_i = pending
                pending = None
                if (o[i] - stop) * d <= 0:
                    skipped["gap"] += 1
                else:
                    entry = o[i] + d * SLIPPAGE
                    r = (entry - stop) * d
                    pos = {"date": dates[i], "dir": d, "kind": kind, "position": position,
                           "signal_time": times[sig_i], "entry_time": times[i], "entry": entry,
                           "stop": stop, "initial_stop": stop, "r": r, "target": entry + d * 2 * r,
                           "breakeven": False}
            if pos is not None and (exit_at_open or time_exit[i]):
                close(i, o[i] - pos["dir"] * SLIPPAGE, "early" if exit_at_open else "time")
                exit_at_open = False

            # stop and target inside the bar; both hit counts as the stop (§7)
            if pos is not None:
                d = pos["dir"]
                if (l[i] - pos["stop"] if d == 1 else pos["stop"] - h[i]) <= 0:
                    fill = min(o[i], pos["stop"]) if d == 1 else max(o[i], pos["stop"])
                    close(i, fill - d * SLIPPAGE, "breakeven" if pos["breakeven"] else "stop")
                elif (h[i] - pos["target"] if d == 1 else pos["target"] - l[i]) >= 0:
                    fill = max(o[i], pos["target"]) if d == 1 else min(o[i], pos["target"])
                    close(i, fill, "target")
                else:
                    best = h[i] if d == 1 else l[i]
                    if p.exit_mode == "B" and (best - pos["entry"]) * d >= pos["r"]:
                        pos["stop"], pos["breakeven"] = pos["entry"], True
                    if p.exit_mode == "A" and (c[i] - o[i]) * d < 0 and body[i] >= 2 * avg_body[i]:
                        exit_at_open = True

            # new signal at the close (§5, §6, §8)
            if pos is None and pending is None and sig_dir[i] != 0:
                d = sig_dir[i]
                stop = l[i] - 1 if d == 1 else h[i] + 1
                r_est = (c[i] - stop) * d
                risk = (r_est + COST_POINTS) * POINT_VALUE
                if halted:
                    skipped["halted"] += 1
                elif r_est < p.min_r_mult * COST_POINTS:
                    skipped["min_stop"] += 1
                elif r_est > p.max_r_atr * atr[i]:
                    skipped["max_stop_atr"] += 1
                elif risk > MAX_TRADE_LOSS:
                    skipped["max_trade_loss"] += 1
                elif max(0.0, -day_pnl) + risk > MAX_DAY_LOSS:
                    skipped["day_loss"] += 1
                else:
                    pending = (d, stop, sig_kind[i], sig_pos[i], i)

        if pos is not None:  # time-exit bar missing from the data
            close(end - 1, c[end - 1] - pos["dir"] * SLIPPAGE, "eod")

    return pd.DataFrame(trades), skipped


def summarize(trades):
    if trades.empty:
        return {"trades": 0}
    net = trades["net"]
    equity = net.cumsum()
    wins, losses = net[net > 0].sum(), -net[net < 0].sum()
    daily = trades.groupby("date")["net"].sum()
    return {
        "trades": len(trades),
        "win_rate": (net > 0).mean(),
        "net_total": net.sum(),
        "net_per_trade": net.mean(),
        "avg_r": trades["r_mult"].mean(),
        "profit_factor": wins / losses if losses else np.inf,
        "max_drawdown": (equity.cummax().clip(lower=0) - equity).max(),
        "avg_stop_pts": trades["r"].mean(),
        "trade_days": len(daily),
        "worst_day": daily.min(),
    }
