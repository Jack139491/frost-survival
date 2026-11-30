import numpy as np
import pandas as pd

from backtest import ema_scalp as es
from backtest.five_switch_swing import simulate


def swing_bars(rows, settle_sids=()):
    """rows: (sid, slot, open, high, low, close). MA3 110 > MA18 105 > MA60 100 and DIF > 0 unless changed."""
    df = pd.DataFrame(rows, columns=["sid", "slot", "open", "high", "low", "close"])
    df["datetime"] = pd.date_range("2025-03-03 09:00", periods=len(df), freq="15min")
    df["date"], df["session"] = df["datetime"].dt.date, "day"
    df["first_bar"] = df["slot"] == 0
    df["settle_day"] = df["sid"].isin(settle_sids)
    df["ma3"], df["ma18"], df["ma60"], df["dif"] = 110.0, 105.0, 100.0, 5.0
    df["event"], df["event_dir"], df["c_stop"] = "", 0, np.nan
    return df


def signal(df, i, d=1, stop=9949):
    df.loc[i, ["event", "event_dir", "c_stop"]] = ["C", d, stop]
    return df


QUIET = (10000, 10010, 9990, 10005)


def test_holds_across_sessions_until_a_slow_switch_closes():
    df = signal(swing_bars([("s1", 1, 10000, 10010, 9990, 10000), ("s1", 2, *QUIET),
                            ("s2", 0, 10100, 10120, 10090, 10110), ("s2", 1, 10110, 10130, 10100, 10120),
                            ("s2", 2, 10150, 10160, 10140, 10150)]), 0)
    df.loc[3, "ma3"] = 99.0  # MA3 under MA60 at bar 3's close
    trades, _ = simulate(df)
    t = trades.iloc[0]
    assert t.entry == 10002 and t.reason == "signal" and t.exit == 10150 - es.SLIPPAGE
    assert pd.Timestamp(t.exit_time) == df["datetime"][4]  # held through the session change


def test_dif_below_zero_also_exits():
    df = signal(swing_bars([("s1", 1, 10000, 10010, 9990, 10000), ("s1", 2, *QUIET), ("s1", 3, *QUIET)]), 0)
    df.loc[1, "dif"] = -1.0
    assert simulate(df)[0].iloc[0].exit_time == df["datetime"][2]


def test_ma_mode_uses_the_3_18_cross():
    bars = [("s1", 1, 10000, 10010, 9990, 10000), ("s1", 2, *QUIET), ("s1", 3, *QUIET), ("s1", 4, *QUIET)]
    df = signal(swing_bars(bars), 0)
    df.loc[1, "ma3"] = 104.0  # under MA18, still over MA60
    assert simulate(df, exit_mode="ma")[0].iloc[0].exit_time == df["datetime"][2]
    assert simulate(df, exit_mode="slow")[0].iloc[0].reason == "eod"


def test_settlement_day_closes_at_1315_and_takes_no_new_entries():
    df = signal(swing_bars([("s1", 1, 10000, 10010, 9990, 10000), ("s1", 2, *QUIET),
                            ("settle", 17, *QUIET), ("settle", 18, 10020, 10030, 10010, 10020), ("settle", 19, *QUIET)],
                           settle_sids=["settle"]), 0)
    signal(df, 3)
    trades, skipped = simulate(df)
    assert len(trades) == 1 and trades.iloc[0].reason == "settlement" and trades.iloc[0].exit == 10020 - es.SLIPPAGE
    assert skipped["settlement"] == 1


def test_gap_through_the_stop_at_a_session_open_fills_at_the_open():
    df = signal(swing_bars([("s1", 1, 10000, 10010, 9990, 10000), ("s1", 2, *QUIET), ("s2", 0, 9800, 9820, 9790, 9810)]), 0)
    t = simulate(df)[0].iloc[0]
    assert t.reason == "stop" and t.exit == 9800 - es.SLIPPAGE


def test_first_bar_signals_and_the_risk_cap_are_skipped():
    df = signal(swing_bars([("s1", 0, 10000, 10010, 9990, 10000), ("s1", 1, *QUIET), ("s1", 2, *QUIET)]), 0)
    signal(df, 1, stop=9700)  # (305 + 7) x 10 > 3,000
    trades, skipped = simulate(df)
    assert trades.empty and skipped["first_bar"] == 1 and skipped["trade_loss"] == 1
