"""
الرادار: بيحلل الـcache ويطلع:
 1) إشارات جاهزة: شمعة السحب + التأكيد اتقفلوا، وسعر الدخول لسه ماتحققش.
 2) الصفقات المفتوحة اللي المستخدم سجلها (من state/open_trades.csv) وحالتها.
الاستراتيجية: strategy/core.py (نسخة v14 بالحرف).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.append(str(ROOT))
from config import SYMBOLS, CACHE_DIR, STATE_DIR, SIGNAL_WINDOW_DAYS
from strategy import core
from strategy.promising import scan_promising

CFG = dict(core.CFG)
CFG["stock_trend_filter"] = True
CFG["use_ema50"] = False


LAST_PROMISING = pd.DataFrame()


def load_cache(asof=None):
    frames = {}
    for sym in SYMBOLS:
        f = ROOT / CACHE_DIR / f"{sym}.csv"
        if not f.exists():
            continue
        df = pd.read_csv(f, parse_dates=["time"])
        df = df.drop_duplicates("time").sort_values("time").set_index("time")
        if asof is not None:
            df = df[df.index <= pd.Timestamp(asof)]
        if len(df) >= 250:
            frames[sym] = df
    return frames


def _with_dummy_row(df):
    """يضيف صف وهمي بعد آخر شمعة عشان شمعة التأكيد على آخر شمعة تتحسب (find_signals بتقف قبل آخر صف)."""
    last = df.iloc[[-1]].copy()
    last.index = [df.index[-1] + pd.offsets.BDay(1)]
    return pd.concat([df, last])


def expected_days_to_1r(frames):
    """الوسيط لعدد الأيام من التنفيذ للوصول لـ1R، من الصفقات التاريخية المتاحة."""
    days = []
    for sym, df in frames.items():
        f = core.add_indicators(df, CFG)
        for sg in core.find_signals(_with_dummy_row(f), CFG):
            res = core.simulate(f, sg, CFG)
            if not res:
                continue
            idx = f.index.get_loc(res["entry_date"])
            h = f["high"].to_numpy()
            target = sg["entry"] + sg["R"]
            for k in range(idx, len(f)):
                if h[k] >= target:
                    days.append(k - idx + 1)
                    break
    return float(np.median(days)) if days else None


def scan(asof=None):
    frames = load_cache(asof)
    ready, days_med = [], None
    for sym, df in frames.items():
        f = core.add_indicators(df, CFG)
        f2 = _with_dummy_row(f)
        n = len(f)                       # عدد الشموع الحقيقية (الصف الوهمي هو الأخير)
        o = f["open"].to_numpy(); h = f["high"].to_numpy(); l = f["low"].to_numpy()
        for sg in core.find_signals(f2, CFG):
            t = sg["t"]
            if t + 1 > n - 1:            # التأكيد لازم يكون شمعة حقيقية
                continue
            d_start = t + 2
            triggered, invalid = False, False
            for k in range(d_start, n):
                if l[k] <= sg["stop"]:
                    invalid = True; break
                if h[k] >= sg["entry"]:
                    triggered = True; break
            if invalid or triggered:
                continue
            last_close = f["close"].iloc[-1]
            R = sg["R"]
            ready.append({
                "symbol": sym,
                "sweep_date": str(f.index[t].date()),
                "confirm_date": str(f.index[t + 1].date()),
                "level": sg["level_name"],
                "entry_buy": round(sg["entry"], 4),
                "stop": round(sg["stop"], 4),
                "target_1R": round(sg["entry"] + R, 4),
                "target_2R": round(sg["entry"] + 2 * R, 4),
                "target_3R": round(sg["entry"] + 3 * R, 4),
                "last_close": round(last_close, 4),
                "distance_to_entry_pct": round((sg["entry"] / last_close - 1) * 100, 2),
                "last_bar": str(f.index[-1].date()),
            })
    out = pd.DataFrame(ready)
    global LAST_PROMISING
    LAST_PROMISING = scan_promising({k: core.add_indicators(v, CFG) for k, v in frames.items()}, CFG)
    if len(out):
        med = expected_days_to_1r(frames)
        out["expected_days_to_1R_median"] = round(med, 1) if med else None
    return out


def load_open_trades():
    f = ROOT / STATE_DIR / "open_trades.csv"
    if not f.exists():
        return pd.DataFrame(columns=["symbol", "entry_date", "fill", "stop", "note"])
    return pd.read_csv(f)


def status_open_trades(trades):
    rows = []
    frames = load_cache()
    for _, tr in trades.iterrows():
        df = frames.get(tr["symbol"])
        if df is None:
            rows.append({**tr.to_dict(), "status": "لا توجد داتا"}); continue
        last = df["close"].iloc[-1]
        R = tr["fill"] - tr["stop"]
        rows.append({**tr.to_dict(), "last_close": round(last, 4),
                     "pnl_R": round((last - tr["fill"]) / R, 2) if R > 0 else None,
                     "pnl_pct": round((last / tr["fill"] - 1) * 100, 2),
                     "to_stop_pct": round((last / tr["stop"] - 1) * 100, 2)})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    out = scan()
    out_dir = ROOT / STATE_DIR
    if len(LAST_PROMISING):
        LAST_PROMISING.to_csv(out_dir / "radar_promising.csv", index=False)
        print("\nصفقات واعدة (سحب حصل، التأكيد لسه):")
        print(LAST_PROMISING.drop(columns=["R"]).to_string(index=False))
    else:
        print("\nصفقات واعدة: مفيش")
    out_dir.mkdir(exist_ok=True)
    out.to_csv(out_dir / "radar_ready.csv", index=False)
    print("إشارات جاهزة:", len(out))
    if len(out):
        print(out.to_string(index=False))
    tr = status_open_trades(load_open_trades())
    if len(tr):
        print("\nصفقات مفتوحة:"); print(tr.to_string(index=False))
