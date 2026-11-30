"""Download TX (台指期) tick data from FinMind and aggregate it into 5-minute bars.

Usage:
    python3 tools/finmind_tx_5min.py START_DATE END_DATE [--parts DIR] [--out CSV]

The FinMind token is not read from this script: in the cloud session it is injected
into requests to api.finmindtrade.com by the network proxy. To run elsewhere, set
FINMIND_TOKEN and it is sent as a Bearer header.

FinMind returns ticks per calendar date (00:00-23:59), which spans three segments:
the tail of the previous evening's night session (00:00-05:00), the day session
(08:45-13:45) and the head of this evening's night session (15:00-23:59).
In each segment only the most traded single-month contract is kept (spreads such as
"202612/202701" are dropped), so the series follows the near month and rolls on its own.
Bars are labelled by their start time; the closing ticks at exactly 13:45:00 and
05:00:00 are folded into the last bar of their session.
"""
import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.request

import pandas as pd

API = "https://api.finmindtrade.com/api/v4/data"
COLUMNS = ["datetime", "session", "contract", "open", "high", "low", "close", "volume", "ticks"]


def fetch_ticks(day):
    url = f"{API}?dataset=TaiwanFuturesTick&data_id=TX&start_date={day}"
    headers = {}
    if os.environ.get("FINMIND_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['FINMIND_TOKEN']}"
    for attempt in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=180) as r:
                payload = json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (402, 429):  # FinMind request quota reached
                print(f"{day}: quota reached (HTTP {e.code}), waiting 10 min", flush=True)
                time.sleep(600)
                continue
            raise
        except (urllib.error.URLError, TimeoutError) as e:
            print(f"{day}: {e}, retrying", flush=True)
            time.sleep(10 * (attempt + 1))
            continue
        if payload.get("status") == 200:
            return payload.get("data") or []
        print(f"{day}: {payload.get('msg')}, waiting 10 min", flush=True)
        time.sleep(600)
    raise RuntimeError(f"{day}: giving up after retries")


def to_bars(rows):
    if not rows:
        return pd.DataFrame(columns=COLUMNS)
    df = pd.DataFrame(rows)
    df = df[~df["contract_date"].str.contains("/")]
    df["ts"] = pd.to_datetime(df["date"])
    tod = df["ts"].dt.strftime("%H:%M:%S")
    df["segment"] = "night_head"
    df.loc[tod <= "05:00:00", "segment"] = "night_tail"
    df.loc[(tod >= "08:45:00") & (tod <= "13:45:00"), "segment"] = "day"
    df = df[(tod <= "05:00:00") | ((tod >= "08:45:00") & (tod <= "13:45:00")) | (tod >= "15:00:00")]

    # keep the most traded contract of each segment
    top = df.groupby(["segment", "contract_date"]).size().reset_index(name="n")
    top = top.sort_values("n").groupby("segment").tail(1)
    df = df.merge(top[["segment", "contract_date"]], on=["segment", "contract_date"])
    df = df.sort_values("ts", kind="stable")

    tod = df["ts"].dt.strftime("%H:%M:%S")
    edge = tod.isin(["13:45:00", "05:00:00"])
    df["bar"] = (df["ts"] - pd.to_timedelta(edge.astype(int), unit="s")).dt.floor("5min")
    bars = df.groupby(["bar", "segment", "contract_date"], sort=True).agg(
        open=("price", "first"), high=("price", "max"), low=("price", "min"),
        close=("price", "last"), volume=("volume", "sum"), ticks=("price", "size"),
    ).reset_index()
    bars["session"] = bars["segment"].map({"day": "day", "night_tail": "night", "night_head": "night"})
    bars = bars.rename(columns={"bar": "datetime", "contract_date": "contract"})
    return bars[COLUMNS].sort_values("datetime")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("start")
    p.add_argument("end")
    p.add_argument("--parts", default="data/parts")
    p.add_argument("--out", default="data/tx_5min.csv")
    a = p.parse_args()
    os.makedirs(a.parts, exist_ok=True)

    day, end = dt.date.fromisoformat(a.start), dt.date.fromisoformat(a.end)
    while day <= end:
        part = os.path.join(a.parts, f"{day}.csv")
        if not os.path.exists(part):
            bars = to_bars(fetch_ticks(day.isoformat()))
            bars.to_csv(part + ".tmp", index=False)
            os.replace(part + ".tmp", part)
            print(f"{day}: {len(bars)} bars", flush=True)
        day += dt.timedelta(days=1)

    parts = sorted(f for f in os.listdir(a.parts) if f.endswith(".csv"))
    frames = [pd.read_csv(os.path.join(a.parts, f)) for f in parts]
    frames = [f for f in frames if not f.empty]
    out = pd.concat(frames).sort_values("datetime")
    out.to_csv(a.out, index=False)
    print(f"wrote {len(out)} bars to {a.out}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
