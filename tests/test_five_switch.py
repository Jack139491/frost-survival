import numpy as np
import pandas as pd

from backtest import ema_scalp as es
from backtest.five_switch import add_switches, find_abc, simulate


def test_taiwan_kd_and_macd_formulas():
    df = pd.DataFrame({"close": np.linspace(100, 160, 80)})
    df["high"], df["low"] = df["close"] + 1, df["close"] - 1
    df = add_switches(df)
    # a steady rise gives a constant RSV, which K and D (halving the gap every bar) converge on
    last14 = df.iloc[-14:]
    rsv = (160 - last14["low"].min()) / (last14["high"].max() - last14["low"].min()) * 100
    assert abs(df["k"].iloc[-1] - rsv) < 1e-6 and abs(df["d"].iloc[-1] - rsv) < 1e-6
    assert df["dif"].iloc[-1] > 0 and df["sw5_long"].iloc[-1]
    assert df["ma3"].iloc[-1] == np.mean(df["close"].iloc[-3:])


def abc(all_long, slow_long=None, lows=None):
    n = len(all_long)
    df = pd.DataFrame({"all_long": all_long, "slow_long": slow_long or [True] * n,
                       "all_short": [False] * n, "slow_short": [False] * n,
                       "low": lows or [100.0] * n, "high": [200.0] * n})
    return find_abc(df)


def test_a_then_b_then_c_once():
    df = abc([False, True, True, False, False, True, True, False, True],
             lows=[100, 100, 100, 95, 90, 92, 100, 80, 100])
    assert list(df["event"]) == ["", "A", "", "B", "", "C", "", "", ""]
    assert df["c_stop"].iloc[5] == 89  # lowest low through B and the C bar, minus 1 point


def test_slow_switches_closing_resets_to_a_new_a():
    df = abc([True, False, False, True, True, False, True],
             slow_long=[True, True, False, True, True, True, True])
    assert list(df["event"]) == ["A", "B", "", "A", "", "B", "C"]


def bars(ohlc, events=(), ma_cross_at=(), start="2025-03-03 09:05", session="day"):
    """Bars with injected C events: (index, dir, stop). MA3 is above MA18 except at `ma_cross_at`."""
    times = pd.date_range(start, periods=len(ohlc), freq="5min")
    df = pd.DataFrame(ohlc, columns=["open", "high", "low", "close"], dtype=float)
    df["datetime"], df["settlement"], df["session"] = times, False, session
    es.add_session_columns(df, session)
    df["sid"] = df["date"].astype(str) + "_" + session
    df["ma3"], df["ma18"] = 101.0, 100.0
    df.loc[list(ma_cross_at), "ma3"] = 99.0
    df["event"], df["event_dir"], df["c_stop"] = "", 0, np.nan
    for i, d, stop in events:
        df.loc[i, ["event", "event_dir", "c_stop"]] = ["C", d, stop]
    return df


SIG = (10000, 10010, 9990, 10000)


def test_entry_next_open_and_ma_cross_exit():
    df = bars([SIG, (10000, 10050, 9995, 10040), (10040, 10080, 10030, 10070), (10070, 10075, 10050, 10060)],
              events=[(0, 1, 9949)], ma_cross_at=[2])
    trades, _ = simulate(df)
    t = trades.iloc[0]
    assert (t.entry, t.stop, t.r) == (10002, 9949, 53)
    assert t.reason == "ma_cross" and t.exit == 10070 - es.SLIPPAGE  # crossed at bar 2's close, out at bar 3's open


def test_rr_mode_takes_the_two_r_target_and_ignores_ma_cross():
    df = bars([SIG, (10000, 10050, 9995, 10040), (10040, 10110, 10030, 10100)],
              events=[(0, 1, 9949)], ma_cross_at=[1])
    trades, _ = simulate(df, exit_mode="rr")
    assert trades.iloc[0].reason == "target" and trades.iloc[0].exit == 10108


def test_stop_and_risk_cap():
    df = bars([SIG, (10000, 10010, 9900, 9950)], events=[(0, 1, 9949)])
    assert simulate(df)[0].iloc[0].reason == "stop"
    wide = bars([SIG, (10000, 10010, 9990, 10000)], events=[(0, 1, 9800)])  # (200 + 7) x 10 > 1,500
    trades, skipped = simulate(wide)
    assert trades.empty and skipped["trade_loss"] == 1


def test_position_closes_at_the_session_end():
    night = bars([SIG] + [(10000, 10010, 9990, 10005)] * 5, events=[(0, 1, 9949)],
                 start="2025-03-04 04:30", session="night")  # 04:30 is the last night signal bar
    trades, _ = simulate(night)
    assert trades.iloc[0].reason == "time" and pd.Timestamp(trades.iloc[0].exit_time).strftime("%H:%M") == "04:55"
