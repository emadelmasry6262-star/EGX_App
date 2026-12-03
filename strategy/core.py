# ============================================================
# Liquidity Sweep Backtest - EGX30 (Daily)
# استرشادي فقط - التنفيذ يدوي
# ============================================================
# قبل التشغيل على Colab:
#   !pip install --upgrade git+https://github.com/rongardF/tvdatafeed.git
# ============================================================

import time
from pathlib import Path

import numpy as np
import pandas as pd

CFG = {
    # ---- التحميل ----
    "download": False,                # الداتا جاهزة في data_clean/                 # False لو الداتا موجودة في data/ بالفعل
    "tv_exchange": "EGX",
    # قائمة تقريبية لأسهم EGX30: راجعها على التشكيلة الحالية
    "tv_symbols": [
        "COMI", "HRHO", "ETEL", "EAST", "SWDY", "ABUK", "TMGH", "ORWE", "EFIH", "ESRS",
        "FWRY", "MNHD", "PHDC", "CCAP", "HELI", "OCDI", "AMOC", "EKHO", "JUFO", "SKPC",
        "ORAS", "EGAL", "AUTO", "BTFH", "ISPH", "ALCN", "EMFD", "CIEB", "DMCR", "EFIC",
    ],
    "tv_user": "",
    "tv_pass": "",
    "n_bars": 3000,
    "data_dir": "data_clean",
    "zip_path": "data_clean.zip",     # لو موجود بيتقري منه مباشرة

    # ---- فترة الاختبار ----
    "data_start": "2018-01-01",
    "split_date": "2023-01-01",       # تدريب قبله، واختبار بعده

    # ---- شروط الاستراتيجية ----
    "pivot_n": 5,                     # تأكيد القاع المتكرر بعد 5 أيام
    "eq_tol": 0.005,                  # فارق القيعان المتكررة 0.5%
    "eq_lookback": 120,               # بحث القيعان المتكررة في آخر 120 يوم
    "vol_len": 5,                     # متوسط حجم آخر 5 شموع غير شمعة السحب
    "vol_mult": 1.0,                  # حجم شمعة السحب أكبر من المتوسط
    "k_atr": 0.5,                     # وقف الخسارة = Low_t - 0.5 × ATR
    "atr_len": 14,

    # ---- التكاليف: 0.5% إجمالي لكل صفقة ----
    "total_cost": 0.005,

    # ---- فلتر اتجاه السهم: فوق EMA200 + تصحيح مؤقت تحت EMA50 ----
    "stock_trend_filter": True,
    "stock_ema_long": 200,
    "stock_ema_mid": 50,
    "use_ema50": False,               # False = فلتر EMA200 بس
    "lookback_21d": 21,               # أدنى Low آخر 21 جلسة
}


# ------------------------------------------------------------
# 1) التحميل من TradingView (مكتبة غير رسمية)
# ------------------------------------------------------------
def download_tradingview(symbols, cfg):
    try:
        from tvDatafeed import TvDatafeed, Interval
    except ImportError:
        raise ImportError("ثبّت المكتبة الأول: !pip install --upgrade git+https://github.com/rongardF/tvdatafeed.git")

    tv = TvDatafeed(cfg["tv_user"], cfg["tv_pass"]) if cfg["tv_user"] else TvDatafeed()
    out_dir = Path(cfg["data_dir"])
    out_dir.mkdir(exist_ok=True)
    start = pd.Timestamp(cfg["data_start"])

    for sym in symbols:
        raw = None
        for attempt in range(3):
            try:
                raw = tv.get_hist(symbol=sym, exchange=cfg["tv_exchange"],
                                  interval=Interval.in_daily, n_bars=cfg["n_bars"])
                break
            except Exception as e:
                print(f"{sym}: محاولة {attempt + 1} فشلت -> {e}")
                time.sleep(5 * (attempt + 1))

        if raw is None or raw.empty:
            print(f"{sym}: مفيش داتا (تأكد من الرمز)")
            continue

        df = raw.reset_index()
        df = df.rename(columns={df.columns[0]: "time"})
        df = df[["time", "open", "high", "low", "close", "volume"]]
        df["time"] = pd.to_datetime(df["time"])
        df = df[df["time"] >= start]
        df.to_csv(out_dir / f"{sym}.csv", index=False)
        print(f"{sym}: {len(df)} شمعة من {df['time'].min().date()} لحد {df['time'].max().date()}")
        time.sleep(2)


# ------------------------------------------------------------
# 2) تحميل CSV وتجهيز المؤشرات
# ------------------------------------------------------------
def load_csv(src):
    """يقبل مسار ملف أو ملف داخل zip (file-like)."""
    df = pd.read_csv(src)
    df.columns = [c.strip().lower() for c in df.columns]
    if pd.api.types.is_numeric_dtype(df["time"]):
        df["time"] = pd.to_datetime(df["time"], unit="s")
    else:
        df["time"] = pd.to_datetime(df["time"])
    df = df.sort_values("time").drop_duplicates("time").set_index("time")
    return df[["open", "high", "low", "close", "volume"]].astype(float)


def iter_symbol_files(cfg):
    """يقرأ من data_clean.zip لو ملف zip صالح، وإلا من فولدر data_clean/."""
    import zipfile
    skip = ("manifest", "cleaning_report")
    zp = Path(cfg["zip_path"])
    if zp.exists() and zipfile.is_zipfile(zp):
        print(f"مصدر الداتا: {zp}")
        with zipfile.ZipFile(zp) as z:
            for name in z.namelist():
                base = Path(name).name
                if not base.endswith(".csv") or Path(base).stem in skip:
                    continue
                with z.open(name) as fh:
                    yield Path(base).stem, load_csv(fh)
    elif Path(cfg["data_dir"]).exists():
        if zp.exists():
            print(f"تحذير: {zp} مش ملف zip صالح، هنقرأ من الفولدر {cfg['data_dir']}")
        print(f"مصدر الداتا: فولدر {cfg['data_dir']}")
        for f in Path(cfg["data_dir"]).glob("*.csv"):
            if f.stem in skip:
                continue
            yield f.stem, load_csv(f)
    else:
        raise FileNotFoundError(
            f"مش لاقي {cfg['zip_path']} ولا فولدر {cfg['data_dir']}. ارفع الـzip تاني في نفس فولدر الكود."
        )


def equal_low_levels(low, pivot_n, tol, lookback):
    n = len(low)
    out = np.full(n, np.nan)
    pivots = []
    cur_level, cur_idx = np.nan, -10**9
    for t in range(n):
        i = t - pivot_n
        if i - pivot_n >= 0 and low[i] == low[i - pivot_n: t + 1].min():
            p = low[i]
            for j, q in reversed(pivots):
                if i - j > lookback:
                    break
                if abs(p - q) / q <= tol:
                    cur_level, cur_idx = min(p, q), i
                    break
            pivots.append((i, p))
        out[t] = cur_level if t - cur_idx <= lookback else np.nan
    return pd.Series(out).shift(1).to_numpy()   # قرار يوم t يعتمد على أمس بس


def add_indicators(df, cfg):
    df = df.copy()
    pc = df["close"].shift(1)
    tr = pd.concat([df["high"] - df["low"],
                    (df["high"] - pc).abs(),
                    (df["low"] - pc).abs()], axis=1).max(axis=1)
    df["atr"] = tr.rolling(cfg["atr_len"]).mean()
    df["vol_avg"] = df["volume"].shift(1).rolling(cfg["vol_len"]).mean()

    for name, freq in [("week", "W-THU"), ("year", "Y")]:
        pid = df.index.to_period(freq)
        per_low = df.groupby(pid)["low"].min()
        df[f"prev_{name}_low"] = pid.map(per_low.shift(1))

    # أدنى Low في آخر 21 جلسة (بدون الجلسة الحالية)
    df["prev_21d_low"] = df["low"].shift(1).rolling(cfg["lookback_21d"]).min()

    # المتوسطات محسوبة على الإغلاق حتى t-1 (من غير نظرة للمستقبل)
    df["s_ema200"] = df["close"].ewm(span=cfg["stock_ema_long"], adjust=False).mean().shift(1)
    df["s_ema50"] = df["close"].ewm(span=cfg["stock_ema_mid"], adjust=False).mean().shift(1)

    df["eq_low"] = equal_low_levels(df["low"].to_numpy(), cfg["pivot_n"],
                                    cfg["eq_tol"], cfg["eq_lookback"])
    return df


# ------------------------------------------------------------
# 3) الإشارات
# ------------------------------------------------------------
def find_signals(df, cfg):
    o = df["open"].to_numpy(); h = df["high"].to_numpy()
    l = df["low"].to_numpy(); c = df["close"].to_numpy()
    v = df["volume"].to_numpy()
    atr = df["atr"].to_numpy(); vol_avg = df["vol_avg"].to_numpy()
    bear = c < o
    s200 = df["s_ema200"].to_numpy(); s50 = df["s_ema50"].to_numpy()

    lvl_names = ["week", "21d", "year", "equal"]
    L = df[["prev_week_low", "prev_21d_low", "prev_year_low", "eq_low"]].to_numpy()

    sigs = []
    for t in range(5, len(df) - 2):
        if np.isnan(atr[t]) or np.isnan(vol_avg[t]):
            continue

        # 1) سحب السيولة: Low تحت المستوى والإغلاق فوقه
        swept = [(L[t, j], lvl_names[j]) for j in range(4)
                 if not np.isnan(L[t, j]) and l[t] < L[t, j] < c[t]]
        if not swept:
            continue
        level, level_name = max(swept, key=lambda x: x[0])

        # 2) حجم شمعة السحب أكبر من متوسط آخر 5 شموع
        if v[t] <= cfg["vol_mult"] * vol_avg[t]:
            continue

        # 2b) فلتر السهم: Close_t فوق EMA200، والسعر الحالي (Close_t) تحت EMA50
        if cfg["stock_trend_filter"]:
            if np.isnan(s200[t]) or np.isnan(s50[t]):
                continue
            if not (c[t] > s200[t]):
                continue
            if cfg["use_ema50"] and not (c[t] < s50[t]):
                continue

        # 3) مستوى الدخول: الأولوية لـ4 شموع هابطة متلاصقة قبل t
        if bear[t - 4:t].all():
            entry = h[t - 4:t].max()
        elif bear[t - 1]:
            entry = h[t - 1]
        else:
            continue
        if c[t] >= entry:
            continue

        # 4) شمعة الانعكاس t+1: صاعدة، إغلاقها أعلى من إغلاق السحب، ولا تكسر قاع السحب
        t1 = t + 1
        if not (c[t1] > o[t1] and c[t1] > c[t] and l[t1] >= l[t]):
            continue

        # 5) وقف الخسارة بالـ ATR
        stop = l[t] - cfg["k_atr"] * atr[t]
        R = entry - stop
        if R <= 0:
            continue

        sigs.append({"date": df.index[t], "t": t, "level": level,
                     "level_name": level_name, "entry": entry,
                     "stop": stop, "R": R})
    return sigs


# ------------------------------------------------------------
# 4) إدارة الصفقة
# ------------------------------------------------------------
def manage(df, d0, fill, stop, cfg):
    o = df["open"].to_numpy(); h = df["high"].to_numpy()
    l = df["low"].to_numpy(); c = df["close"].to_numpy()
    n = len(df)

    R = fill - stop
    targets = [fill + k * R for k in (1, 2, 3)]
    frac, hits, highest, stop_cur, pnl = 1.0, 0, None, stop, 0.0
    exit_day, reason = n - 1, "eod"

    for d in range(d0, n):
        if l[d] <= stop_cur:                       # الوقف أولاً (قاعدة متحفظة)
            px = min(o[d], stop_cur)
            pnl += frac * (px / fill - 1)
            exit_day, reason = d, "stop"
            break

        while hits < 3 and h[d] >= targets[hits]:
            pnl += (1 / 3) * (targets[hits] / fill - 1)
            frac -= 1 / 3
            highest = targets[hits]
            hits += 1

        if hits == 3:
            exit_day, reason = d, "targets"
            break

        if hits > 0:                               # الوقف الجديد يسري من اليوم اللي بعده
            stop_cur = max(stop_cur, fill * 1.01, highest * 0.97)
    else:
        pnl += frac * (c[-1] / fill - 1)

    return {"exit_day": exit_day, "gross_pct": pnl, "hits": hits, "reason": reason}


def simulate(df, sig, cfg):
    """
    الصفقة تبدأ من t+2 (بعد شمعة التأكيد).
    سعر التنفيذ = مستوى الدخول بالظبط، بغض النظر عن سعر الفتح.
    الأمر فعال لحد ما السعر يوصل للدخول، أو يكسر الوقف قبل كده (الإشارة تبطل).
    """
    h = df["high"].to_numpy(); l = df["low"].to_numpy(); o = df["open"].to_numpy()
    n = len(df)
    entry = sig["entry"]

    for d in range(sig["t"] + 2, n):
        if l[d] <= sig["stop"]:
            return None                            # كسر الوقف قبل التنفيذ: الإشارة بطلت
        if h[d] >= entry:
            fill = entry                           # سعر التنفيذ = مستوى الدخول بالظبط
            gap = bool(o[d] > entry)               # فتح فوق المستوى: تنفيذ افتراضي (متفائل)
            res = manage(df, d, fill, sig["stop"], cfg)
            R_pct = (fill - sig["stop"]) / fill
            res.update(sig)
            res.update({
                "entry_date": df.index[d],
                "exit_date": df.index[res["exit_day"]],
                "fill": fill,
                "gap_fill": gap,
                "R_pct": R_pct,
                "net_r": (res["gross_pct"] - cfg["total_cost"]) / R_pct,
                "bars": res["exit_day"] - d + 1,
            })
            return res
    return None


def run_backtest(frames, cfg):
    trades = []
    for sym, df in frames.items():
        for sig in find_signals(df, cfg):
            res = simulate(df, sig, cfg)
            if res:
                res["symbol"] = sym
                trades.append(res)
    return trades


# ------------------------------------------------------------
# 5) المقاييس والمقارنة بالعشوائي
# ------------------------------------------------------------
def metrics(trades):
    if not trades:
        return {"trades": 0, "win_rate": np.nan, "avg_R": np.nan,
                "profit_factor": np.nan, "max_dd_R": np.nan, "avg_bars": np.nan,
                "gap_fills": 0}
    tr = sorted(trades, key=lambda x: x["entry_date"])
    r = np.array([t["net_r"] for t in tr])
    gains = r[r > 0].sum()
    losses = -r[r <= 0].sum()
    eq = np.cumsum(r)
    return {
        "trades": len(r),
        "win_rate": round(float((r > 0).mean()), 3),
        "avg_R": round(float(r.mean()), 3),
        "profit_factor": round(float(gains / losses), 2) if losses > 0 else np.nan,
        "max_dd_R": round(float((np.maximum.accumulate(eq) - eq).max()), 2),
        "avg_bars": round(float(np.mean([t["bars"] for t in tr])), 1),
        "gap_fills": int(sum(t["gap_fill"] for t in tr)),
    }


def random_baseline(frames, trades, cfg, split, runs=200, seed=42):
    rng = np.random.default_rng(seed)
    pools = {}
    for sym, df in frames.items():
        idx = np.where(df.index >= split)[0]
        pools[sym] = idx[(idx >= 5) & (idx <= len(df) - 3)]

    out = []
    for _ in range(runs):
        rs = []
        for tr in trades:
            pool = pools[tr["symbol"]]
            if len(pool) == 0:
                continue
            df = frames[tr["symbol"]]
            d = int(rng.choice(pool))
            fill = df["open"].iloc[d]
            stop = fill * (1 - tr["R_pct"])
            res = manage(df, d, fill, stop, cfg)
            rs.append((res["gross_pct"] - cfg["total_cost"]) / tr["R_pct"])
        if rs:
            out.append(np.mean(rs))
    return np.array(out)


# ------------------------------------------------------------
# 6) التشغيل والملخص
# ------------------------------------------------------------
def print_conditions(cfg):
    print("=" * 60)
    print("الشروط المطبقة في الكود:")
    print("1) سحب السيولة: Low_t < المستوى < Close_t")
    print("   المستويات: قاع الأسبوع/الشهر/السنة السابقة المكتمل، أو قاع متكرر (فارق 0.5%)")
    print("2) حجم شمعة السحب > متوسط حجم آخر 5 شموع (غير شمعة السحب)")
    print("3) الدخول: أعلى High لـ4 شموع هابطة متلاصقة قبل t، أو High_{t-1} لو t-1 هابطة")
    print("   ولو Close_t >= مستوى الدخول الإشارة تتلغي")
    print("4) شمعة t+1 صاعدة، Close_{t+1} > Close_t، و Low_{t+1} >= Low_t")
    print("5) وقف الخسارة = Low_t − 0.5 × ATR_14")
    print("6) الصفقة تبدأ من t+2، وسعر التنفيذ = مستوى الدخول بالظبط (بغض النظر عن الفتح)")
    print("   الأمر فعال لحد ما يتنفذ، أو يكسر السعر الوقف قبل التنفيذ (الإشارة تبطل)")
    print("7) الأهداف: الثلث عند 1R و2R و3R، الوقف يرتفع لـ1% فوق الدخول بعد 1R،")
    print("   وبعدين الوقف = أعلى هدف × 0.97")
    print(f"8) التكاليف: {cfg['total_cost']:.2%} إجمالي لكل صفقة")
    print("=" * 60)


if __name__ == "__main__":
    print_conditions(CFG)

    if CFG["download"]:
        download_tradingview(CFG["tv_symbols"], CFG)

    frames = {}
    for sym, df in iter_symbol_files(CFG):
        if len(df) < 300:
            print(f"{sym}: داتا قليلة ({len(df)})، اتستبعد")
            continue
        frames[sym] = add_indicators(df, CFG)

    print(f"\nعدد الأسهم المختبرة: {len(frames)}")
    trades = run_backtest(frames, CFG)
    pd.DataFrame(trades).to_csv("trades_log.csv", index=False)

    split = pd.Timestamp(CFG["split_date"])
    train = [t for t in trades if t["entry_date"] < split]
    test = [t for t in trades if t["entry_date"] >= split]

    summary = pd.DataFrame({
        "تدريب": metrics(train),
        "اختبار": metrics(test),
        "كل الفترة": metrics(trades),
    })
    print("\n===== الملخص الكلي =====")
    print(summary.to_string())

    rows = []
    for name in ["week", "month", "year", "equal"]:
        m = metrics([t for t in trades if t["level_name"] == name])
        m["level"] = name
        rows.append(m)
    print("\n===== حسب نوع المستوى (كل الفترة) =====")
    print(pd.DataFrame(rows).set_index("level").to_string())

    rows = []
    for sym in sorted(frames):
        m = metrics([t for t in trades if t["symbol"] == sym])
        m["symbol"] = sym
        rows.append(m)
    per_sym = pd.DataFrame(rows).set_index("symbol")
    print("\n===== حسب السهم (كل الفترة) =====")
    print(per_sym.to_string())
    per_sym.to_csv("summary_by_symbol.csv")
    summary.to_csv("summary_overall.csv")

    if test:
        strat = np.mean([t["net_r"] for t in test])
        base = random_baseline(frames, test, CFG, split)
        print(f"\nمتوسط R للاستراتيجية (اختبار): {strat:.3f}")
        print(f"متوسط R للعشوائي (اختبار): {base.mean():.3f}")
        print(f"نسبة تشغيلات العشوائي اللي أحسن: {(base >= strat).mean():.1%}")
    else:
        print("\nمفيش صفقات في فترة الاختبار للمقارنة.")

    print("\nتم حفظ: trades_log.csv, summary_overall.csv, summary_by_symbol.csv")
