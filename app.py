"""واجهة الرادار (Streamlit): الجاهزة، الواعدة، الصفقات المفتوحة، وتسجيل صفقة جديدة."""
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.append(str(ROOT))
import scanner as S  # noqa: E402
from config import STATE_DIR, CACHE_DIR  # noqa: E402

STATE = ROOT / STATE_DIR
STATE.mkdir(exist_ok=True)
OPEN_FILE = STATE / "open_trades.csv"
LOG_FILE = STATE / "signal_log.csv"

st.set_page_config(page_title="رادار EGX", layout="wide")
st.title("رادار صفقات EGX (v14)")
st.caption("الإشارات بتتحسب على الشموع المكتملة بس. التنفيذ يدوي، والتطبيق استرشادي.")


@st.cache_data(ttl=600)
def run_scan():
    ready = S.scan()
    promising = S.LAST_PROMISING.copy()
    return ready, promising


def load_open():
    if OPEN_FILE.exists():
        return pd.read_csv(OPEN_FILE)
    return pd.DataFrame(columns=["symbol", "entry_date", "fill", "stop", "note"])


col_a, col_b = st.columns([1, 3])
with col_a:
    if st.button("تحديث التحليل"):
        run_scan.clear()
with col_b:
    st.info("سكان لحظي (الشمعة الحالية غير المكتملة) مش متفعّل. الإشارات بتتحسب بعد إغلاق الجلسة.")

def data_status():
    rep_file = ROOT / CACHE_DIR / "_last_update_report.csv"
    if not rep_file.exists():
        return None, "مفيش تقرير تحديث. الداتا مش متحدّثة."
    rep = pd.read_csv(rep_file)
    last = pd.to_datetime(rep["last_date"], errors="coerce").max()
    run_time = rep["run_time"].iloc[0] if "run_time" in rep else "?"
    return last, f"آخر شمعة مكتملة: {last.date()} | آخر تحديث للداتا: {run_time}"


last_bar, status_msg = data_status()
today = pd.Timestamp.now(tz="Africa/Cairo").tz_localize(None).normalize()
expected = today - pd.offsets.BDay(1) if today.weekday() in (4, 5) else today
if last_bar is None or last_bar < expected - pd.offsets.BDay(1):
    st.error("⚠️ الداتا قديمة. الإشارات دي مش موثوقة لحد ما التحديث يشتغل.")
else:
    st.success(status_msg)

ready, promising = run_scan()
tab1, tab2, tab3, tab4 = st.tabs(["✅ إشارات جاهزة", "⏳ صفقات واعدة", "📂 صفقات مفتوحة", "🧾 سجل وتسجيل صفقة"])

with tab1:
    st.subheader("إشارات جاهزة للشراء")
    if ready.empty:
        st.write("مفيش إشارات جاهزة النهارده.")
    else:
        st.dataframe(ready, use_container_width=True, hide_index=True)
        st.caption("الشراء بالسعر المحدد (Buy Stop)، والوقف والأهداف بالـR. الوسيط الأيام للوصول لـ1R تقدير تاريخي.")

with tab2:
    st.subheader("سحب حصل والتأكيد لسه")
    if promising.empty:
        st.write("مفيش صفقات واعدة.")
    else:
        view = promising.drop(columns=["R"], errors="ignore")
        st.dataframe(view, use_container_width=True, hide_index=True)
        st.caption("لو شمعة التأكيد اتقفلت صاعدة فوق إغلاق السحب ومكسرتش القاع، السعر اللي فوقه هيبقى سعر الشراء.")

with tab3:
    st.subheader("الصفقات المفتوحة")
    trades = load_open()
    if trades.empty:
        st.write("مفيش صفقات مفتوحة مسجلة.")
    else:
        st.dataframe(S.status_open_trades(trades), use_container_width=True, hide_index=True)
    st.caption("الحالة بتتحسب على آخر إغلاق متاح في الكاش.")

with tab4:
    st.subheader("تسجيل صفقة نفذتها")
    with st.form("add_trade", clear_on_submit=True):
        sym = st.text_input("رمز السهم", placeholder="مثلاً COMI").upper().strip()
        d = st.date_input("تاريخ التنفيذ", value=date.today())
        fill = st.number_input("سعر التنفيذ الفعلي", min_value=0.0, step=0.01, format="%.4f")
        stop = st.number_input("الوقف", min_value=0.0, step=0.01, format="%.4f")
        note = st.text_input("ملاحظة (اختياري)")
        submitted = st.form_submit_button("حفظ الصفقة")
    if submitted:
        if not sym or fill <= 0 or stop <= 0 or stop >= fill:
            st.error("تأكد من الرمز، وإن الوقف أقل من سعر التنفيذ.")
        else:
            new = pd.DataFrame([{"symbol": sym, "entry_date": str(d), "fill": fill, "stop": stop, "note": note}])
            pd.concat([load_open(), new], ignore_index=True).to_csv(OPEN_FILE, index=False)
            st.success("اتسجلت الصفقة.")

    st.divider()
    st.subheader("آخر الإشارات المسجلة")
    if LOG_FILE.exists():
        st.dataframe(pd.read_csv(LOG_FILE).tail(50), use_container_width=True, hide_index=True)
    else:
        st.write("لسه مفيش سجل إشارات.")
