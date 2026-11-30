import numpy as np
import pandas as pd
import pytest

from backtest import ema_scalp as es
from backtest.ema_scalp import Params, find_signals, simulate


def make_bars(ohlc, start="2025-03-03 09:00", atr=100.0, avg_body=20.0, settlement=False):
    times = pd.date_range(start, periods=len(ohlc), freq="5min")
    df = pd.DataFrame(ohlc, columns=["open", "high", "low", "close"], dtype=float)
    df["datetime"] = times
    df["settlement"] = settlement
    es.add_session_columns(df, "day")
    df["atr"] = atr
    df["avg_body"] = avg_body
    df["body"] = (df["close"] - df["open"]).abs()
    df["rng"] = df["high"] - df["low"]
    df["upper"] = df["high"] - np.maximum(df["open"], df["close"])
    df["lower"] = np.minimum(df["open"], df["close"]) - df["low"]
    return df


def run(ohlc, p=Params(), signal_bars=(0,), d=1, **kw):
    """Simulate with signals injected at `signal_bars`, bypassing the entry rules."""
    df = make_bars(ohlc, **kw)
    sig = pd.DataFrame({"dir": 0, "kind": "", "position": ""}, index=df.index)
    for i in signal_bars:
        sig.loc[i, ["dir", "kind", "position"]] = [d, "pin", "touch"]
    return simulate(df, p, sig)


# signal bar low 9950 -> stop 9949; entry at next open 10000 + 2 slippage -> R = 53, target 10108
SIGNAL = (9960, 10000, 9950, 10000)
QUIET = (10000, 10010, 9990, 10005)


def test_long_target_pays_two_r_minus_costs():
    trades, _ = run([SIGNAL, QUIET, (10005, 10110, 10000, 10100)])
    t = trades.iloc[0]
    assert (t.entry, t.stop, t.r, t.target) == (10002, 9949, 53, 10108)
    assert t.reason == "target" and t.exit == 10108
    assert t.net == 106 * es.POINT_VALUE - 2 * es.COMMISSION - 2 * 2  # tax is NT$2 per side at 10,000 points


def test_stop_and_target_in_same_bar_counts_as_stop():
    trades, _ = run([SIGNAL, (10000, 10200, 9900, 10000)])
    assert trades.iloc[0].reason == "stop" and trades.iloc[0].exit == 9949 - es.SLIPPAGE


def test_gap_through_stop_after_entry_fills_at_open():
    trades, _ = run([SIGNAL, QUIET, (9900, 9910, 9890, 9900)])
    assert trades.iloc[0].exit == 9900 - es.SLIPPAGE


def test_open_beyond_stop_skips_entry():
    trades, skipped = run([SIGNAL, (9940, 9960, 9930, 9950)])
    assert trades.empty and skipped["gap"] == 1


def test_short_is_mirrored():
    trades, _ = run([(10040, 10050, 10000, 10000), (10000, 10010, 9890, 9900)], d=-1)
    t = trades.iloc[0]
    assert (t.entry, t.stop, t.r, t.target) == (9998, 10051, 53, 9892)
    assert t.reason == "target"


@pytest.mark.parametrize("signal, atr, reason", [
    ((9980, 10000, 9970, 10000), 100, "min_stop"),        # R_est 31 < 5 x 7
    ((9710, 10000, 9700, 10000), 100, "max_stop_atr"),    # R_est 301 > 2 ATR
    ((9860, 10000, 9850, 10000), 200, "max_trade_loss"),  # (151 + 7) x 10 > 1,500
])
def test_stop_size_filters(signal, atr, reason):
    trades, skipped = run([signal, QUIET], atr=atr)
    assert trades.empty and skipped[reason] == 1


def test_day_loss_cap_blocks_entry():
    # each signal risks (141 + 7) x 10 = 1,480 and loses 1,484; a third trade would exceed 4,000
    pair = [(9870, 10000, 9860, 10000), (10000, 10000, 9800, 9800)]
    trades, skipped = run(pair * 4, signal_bars=(0, 2, 4, 6))
    assert len(trades) == 2 and skipped["day_loss"] == 2
    assert -trades["net"].sum() <= es.MAX_DAY_LOSS


def test_three_losses_halt_the_day():
    pair = [SIGNAL, (10000, 10000, 9900, 9900)]
    trades, skipped = run(pair * 4, signal_bars=(0, 2, 4, 6))
    assert len(trades) == 3 and skipped["halted"] == 1


def test_breakeven_mode_moves_stop_to_entry():
    bars = [SIGNAL, (10000, 10060, 9995, 10050), (10050, 10055, 9990, 9995)]
    plain, _ = run(bars)
    be, _ = run(bars, p=Params(exit_mode="B"))
    assert plain.iloc[0].reason == "eod"
    assert be.iloc[0].reason == "breakeven" and be.iloc[0].exit == 10002 - es.SLIPPAGE


def test_big_opposite_candle_exits_next_open():
    bars = [SIGNAL, QUIET, (10050, 10055, 9990, 9995), (9990, 10000, 9980, 9990)]
    trades, _ = run(bars, p=Params(exit_mode="A"))
    assert trades.iloc[0].reason == "early" and trades.iloc[0].exit == 9990 - es.SLIPPAGE


def test_time_exit_at_1340():
    trades, _ = run([SIGNAL, QUIET, (10010, 10020, 10000, 10010)], start="2025-03-03 13:30")
    t = trades.iloc[0]
    assert t.reason == "time" and pd.Timestamp(t.exit_time).strftime("%H:%M") == "13:40"


def uptrend(ohlc, start="2025-03-05 09:05"):
    """Bars inside a long environment: E9 10010 above E15 10000, E15 rising 60 points (0.6 ATR)."""
    df = make_bars(ohlc, start=start)
    df["e9"], df["e15"], df["crosses12"], df["e15_rise5"] = 10010.0, 10000.0, 0, 60.0
    return df


@pytest.fixture(autouse=True)
def no_warmup(monkeypatch):
    monkeypatch.setattr(es, "WARMUP_DAYS", 0)


def test_candle_kinds_and_positions():
    sig = find_signals(uptrend([
        (10050, 10055, 10000, 10005),  # bearish, closes under E9: nothing
        (10000, 10070, 9998, 10060),   # engulfs the previous bar after touching E9
        (9955, 9960, 9945, 9950),      # closes below both EMAs: nothing
        (9960, 10070, 9958, 10068),    # big bullish bar crossing back above both EMAs
        (10055, 10060, 9990, 10058),   # pin bar touching E9
    ]), Params())
    assert list(sig["kind"]) == ["", "engulf", "", "big", "pin"]
    assert list(sig["position"]) == ["", "touch", "", "cross", "touch"]
    assert list(sig["dir"]) == [0, 1, 0, 1, 1]


def test_no_signal_when_e15_too_flat():
    df = uptrend([(10055, 10060, 9990, 10058)])
    df["e15_rise5"] = 40.0  # 0.4 ATR < k_slope 0.5
    assert find_signals(df, Params())["dir"].iloc[0] == 0


def test_htf_trend_uses_only_completed_hours(monkeypatch):
    monkeypatch.setattr(es, "HTF_MIN_BARS", 1)
    hour_closes = [100, 200, 0, 0, 0]  # 08:45, 09:45, 10:45, 11:45, 12:45 hours
    df = es.add_htf_trend(make_bars([(c, c, c, c) for c in hour_closes for _ in range(12)], start="2025-03-03 08:45"))
    htf = dict(zip(df["hhmm"], df["htf_dir"]))
    assert htf["09:35"] == 0 and htf["09:40"] == 0  # first hour done at 09:45, both EMAs equal
    assert htf["10:35"] == 0 and htf["10:40"] == 1  # second hour closes higher at 10:45
    assert htf["11:35"] == 1 and htf["11:40"] == -1  # third hour's drop counts only from 11:45


@pytest.mark.parametrize("htf_dir, expected", [(1, 1), (-1, 0), (0, 0)])
def test_htf_filter_blocks_counter_trend_signals(htf_dir, expected):
    df = uptrend([(10055, 10060, 9990, 10058)])
    df["htf_dir"] = htf_dir
    assert find_signals(df, Params(htf_filter=True))["dir"].iloc[0] == expected
    assert find_signals(df, Params(htf_filter=False))["dir"].iloc[0] == 1


def test_no_signal_before_0905():
    df = uptrend([(10055, 10060, 9990, 10058)] * 2, start="2025-03-05 09:00")
    assert list(find_signals(df, Params())["dir"]) == [0, 1]


def test_night_session_windows():
    times = pd.to_datetime(["2025-03-05 15:15", "2025-03-05 15:20", "2025-03-06 04:30",
                            "2025-03-06 04:35", "2025-03-06 04:55"])
    df = es.add_session_columns(pd.DataFrame({"datetime": times, "settlement": False}), "night")
    assert list(df["signal_window"]) == [False, True, True, False, False]
    assert list(df["time_exit"]) == [False, False, False, False, True]
    assert set(df["date"].astype(str)) == {"2025-03-05"}  # the whole night belongs to the session that opened at 15:00
