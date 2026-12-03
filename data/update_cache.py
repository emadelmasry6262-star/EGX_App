"""
تحديث الـcache اليومي (سحب تدريجي):
 - أول مرة (bootstrap): سحب تاريخ كامل لكل سهم.
 - بعد كده: سحب آخر UPDATE_BARS شمعة فقط ودمجها بالتاريخ (من غير تكرار).
"""
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT))
from config import (SYMBOLS, EXCHANGE, ADJUST_DIVIDENDS, BOOTSTRAP_BARS,
                    UPDATE_BARS, SLEEP_BETWEEN, CACHE_DIR, KEEP_CALENDAR_DAYS,
                    MARKET_CLOSE_HOUR, MARKET_CLOSE_MIN, TZ)
from zoneinfo import ZoneInfo

CACHE = ROOT / CACHE_DIR
CACHE.mkdir(exist_ok=True)


def _get_tv():
    try:
        from tvDatafeed import TvDatafeed, Interval
    except ImportError:
        from tvdatafeed import TvDatafeed, Interval
    user = os.environ.get("TV_USER", "")
    pwd = os.environ.get("TV_PASS", "")
    tv = TvDatafeed(user, pwd) if user else TvDatafeed()
    return tv, Interval


def _fetch(tv, Interval, sym, n_bars):
    for attempt in range(3):
        try:
            raw = tv.get_hist(symbol=sym, exchange=EXCHANGE, interval=Interval.in_daily, n_bars=n_bars)
            if raw is not None and not raw.empty:
                df = raw.reset_index()
                df = df.rename(columns={df.columns[0]: "time"})[["time", "open", "high", "low", "close", "volume"]]
                df["time"] = pd.to_datetime(df["time"]).dt.normalize()
                return df
            return None
        except Exception as e:
            print(f"{sym}: محاولة {attempt + 1} فشلت -> {e}")
            time.sleep(5 * (attempt + 1))
    return None


def clean_series(df):
    """1) يشيل الشمعة الحالية لو البورصة لسه مفتوحة (غير مكتملة).
       2) يحتفظ بآخر KEEP_CALENDAR_DAYS يوم بس."""
    now = datetime.now(ZoneInfo(TZ))
    today = pd.Timestamp(now.date())
    market_closed = (now.hour, now.minute) >= (MARKET_CLOSE_HOUR, MARKET_CLOSE_MIN)
    if not market_closed:
        df = df[df["time"] < today]
    cutoff = today - pd.Timedelta(days=KEEP_CALENDAR_DAYS)
    return df[df["time"] >= cutoff].reset_index(drop=True)


def update_all():
    tv, Interval = _get_tv()
    report = []
    for sym in SYMBOLS:
        path = CACHE / f"{sym}.csv"
        is_new = not path.exists()
        n = BOOTSTRAP_BARS if is_new else UPDATE_BARS
        new = _fetch(tv, Interval, sym, n)
        if new is None:
            status = "no_data" if is_new else "fetch_failed"
            report.append({"symbol": sym, "status": status, "last_date": None, "rows": 0})
            print(f"{sym}: {status}")
        else:
            if is_new:
                merged = new
            else:
                old = pd.read_csv(path, parse_dates=["time"])
                merged = pd.concat([old, new]).drop_duplicates("time", keep="last")
            merged = clean_series(merged.sort_values("time").reset_index(drop=True))
            merged.to_csv(path, index=False)
            if merged.empty:
                report.append({"symbol": sym, "status": "empty_after_clean", "last_date": None, "rows": 0})
                continue
            last = merged["time"].max().date()
            report.append({"symbol": sym, "status": "bootstrap" if is_new else "updated",
                           "last_date": str(last), "rows": len(merged)})
            print(f"{sym}: {len(merged)} شمعة، آخر تاريخ {last}")
        time.sleep(SLEEP_BETWEEN)

    rep = pd.DataFrame(report)
    rep["run_time"] = datetime.now().isoformat(timespec="seconds")
    rep["adjust_dividends_on"] = ADJUST_DIVIDENDS
    rep.to_csv(CACHE / "_last_update_report.csv", index=False)
    counts = rep["status"].value_counts().to_dict()
    print("\n", counts)
    # فشل صريح لو فيه أخطاء كتير: عشان الـworkflow يبان أحمر ومانكملش ببيانات ناقصة
    failed = sum(v for k, v in counts.items() if k in ("fetch_failed", "empty_after_clean"))
    if failed > max(3, 0.1 * len(SYMBOLS)):
        raise SystemExit(f"فشل سحب {failed} سهم - راجع التقرير")
    return rep


if __name__ == "__main__":
    update_all()
