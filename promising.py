"""
الصفقات الواعدة: سحب السيولة حصل على آخر شمعة، والتأكيد لسه ما اتحققش.
ده فصل منفصل عن strategy/core.py (اللي فيها v14 بالحرف).
الشروط هنا = نفس شروط v14 بالترتيب (1) سحب السيولة (2) الحجم (3) مستوى الدخول + فلتر السهم EMA200،
من غير شرط التأكيد (t+1). ولو شرط الدخول/السعر اتحقق والتأكيد لسه، الشمعة دي تطلع واعدة.
"""
import numpy as np
import pandas as pd


def promising_on_last_bar(f, cfg):
    """f: DataFrame بعد core.add_indicators. بيقيّم آخر شمعة كشمعة سحب."""
    n = len(f)
    if n < 10:
        return None
    t = n - 1
    o = f["open"].to_numpy(); h = f["high"].to_numpy(); l = f["low"].to_numpy()
    c = f["close"].to_numpy(); v = f["volume"].to_numpy()
    atr = f["atr"].to_numpy(); vol_avg = f["vol_avg"].to_numpy(); s200 = f["s_ema200"].to_numpy()
    if np.isnan(atr[t]) or np.isnan(vol_avg[t]) or np.isnan(s200[t]):
        return None

    # 1) سحب السيولة
    names = ["week", "21d", "year", "equal"]
    cols = ["prev_week_low", "prev_21d_low", "prev_year_low", "eq_low"]
    swept = []
    for nm, col in zip(names, cols):
        lv = f[col].iloc[t]
        if not np.isnan(lv) and l[t] < lv < c[t]:
            swept.append((lv, nm))
    if not swept:
        return None
    level, level_name = max(swept, key=lambda x: x[0])

    # 2) الحجم
    if v[t] <= cfg["vol_mult"] * vol_avg[t]:
        return None

    # 3) فلتر السهم (زي v14)
    if not (c[t] > s200[t]):
        return None

    # 4) مستوى الدخول
    bear = c < o
    if t >= 5 and bear[t - 4:t].all():
        entry = h[t - 4:t].max()
    elif bear[t - 1]:
        entry = h[t - 1]
    else:
        return None
    if c[t] >= entry:
        return None

    stop = l[t] - cfg["k_atr"] * atr[t]
    R = entry - stop
    if R <= 0:
        return None
    return {
        "sweep_date": str(f.index[t].date()),
        "level_name": level_name,
        "level_price": round(float(level), 4),
        "wait_price_above": round(float(entry), 4),   # السعر اللي لازم يتكسر بعد التأكيد
        "stop_if_confirmed": round(float(stop), 4),
        "pending": "شمعة تأكيد صاعدة تقفل فوق إغلاق السحب ومانكسرش القاع",
        "last_close": round(float(c[t]), 4),
        "R": float(R),
    }


def scan_promising(frames, cfg):
    rows = []
    for sym, f in frames.items():
        r = promising_on_last_bar(f, cfg)
        if r:
            r["symbol"] = sym
            rows.append(r)
    return pd.DataFrame(rows)
