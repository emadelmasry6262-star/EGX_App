"""إعدادات الرادار. مفيش بيانات حساب هنا (بتتقرأ من st.secrets / متغيرات البيئة)."""

EXCHANGE = "EGX"

# القائمة النهائية (90 سهم) - بدون CIEB وEFIC
SYMBOLS = [
    "TALM", "EGAS", "CAED", "HRHO", "MTIE", "OIH", "MPCO", "TAQA", "ENGC", "ISMQ",
    "MCQE", "ECAP", "ELEC", "ZEOT", "ACAP", "EHDR", "ATLC", "GDWA", "RACC", "ELSH",
    "BINV", "ETRS", "IFAP", "IRON", "RMDA", "ADPC", "DOMT", "SUGR", "ISMA", "EFID",
    "GGCC", "RREI", "ARCC", "AFDI", "SCEM", "PHAR", "KABO", "EGAL", "MFPC", "VLMRA",
    "ALCN", "EFIH", "MEPA", "ICFC", "PHDC", "OLFI", "HELI", "ORAS", "PRCL", "ELKA",
    "DSCW", "JUFO", "COMI", "KRDI", "EGCH", "MPRC", "HDBK", "MENA", "AMER", "CLHO",
    "ORWE", "SWDY", "OCDI", "AIHC", "AMOC", "IEEC", "ZMID", "GBCO", "BTFH", "EGTS",
    "RAYA", "CCAP", "KZPC", "MASR", "SKPC", "ORHD", "ASCM", "FWRY", "ETEL", "EMFD",
    "ABUK", "COSG", "TMGH", "CERA", "ATQA", "ALUM", "ISPH", "POUL", "EAST", "ADIB",
]

# تعديل التوزيعات: True (الأسعار معدلة) - الأنسب للوقف والمستويات عشان ماتتكسرش عند يوم التوزيع
ADJUST_DIVIDENDS = True

# الاستراتيجية: v14 (مجمدة)
STRATEGY_VERSION = "v14"

# سحب
BOOTSTRAP_BARS = 1000     # أول مرة: حوالي 4 سنين (بيتقطع لـ3 سنين)
KEEP_CALENDAR_DAYS = 1095 # نحتفظ بـ3 سنين في الـcache (عشان حساب المتوسطات يستقر)
SIGNAL_WINDOW_DAYS = 730  # الرادار يعرض الإشارات من آخر سنتين بس
MARKET_CLOSE_HOUR = 14    # البورصة بتقفل 14:30 بتوقيت القاهرة
MARKET_CLOSE_MIN = 30
TZ = "Africa/Cairo"
UPDATE_BARS = 30          # كل تحديث يومي: آخر 30 شمعة بس
SLEEP_BETWEEN = 3         # ثواني بين كل سهم

CACHE_DIR = "cache"
STATE_DIR = "state"
