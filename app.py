import base64
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import requests
import streamlit as st

st.set_page_config(
    page_title="عافية لحجز العيادات",
    page_icon="🏥",
    layout="centered",
)

ACTIVE_CLINICS = [
    "الباطنة",
    "الأسنان",
    "العلاج الطبيعي",
    "الجراحة",
    "المعمل (التحاليل الطبية)",
]

COMING_SOON_CLINICS = [
    "الأطفال",
    "النساء والتوليد",
    "العظام",
    "القلب والأوعية الدموية",
    "العيون",
    "الأنف والأذن والحنجرة",
    "الجلدية",
    "المسالك البولية",
    "الأشعة والسونار",
]

ARABIC_DAYS = {
    0: "الاثنين",
    1: "الثلاثاء",
    2: "الأربعاء",
    3: "الخميس",
    4: "الجمعة",
    5: "السبت",
    6: "الأحد",
}

DB_PATH = "clinic_bookings.db"


def get_secret(key: str, default: str = "") -> str:
    try:
        return str(st.secrets.get(key, default))
    except Exception:
        return default


def normalize_digits(text: str) -> str:
    trans = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
    return text.translate(trans).replace(" ", "").replace("-", "").replace("+", "")


def get_cairo_now():
    try:
        return datetime.now(ZoneInfo("Africa/Cairo"))
    except Exception:
        return datetime.now(timezone(timedelta(hours=2)))


def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_date TEXT NOT NULL,
            specialty TEXT NOT NULL,
            turn_number INTEGER NOT NULL,
            patient_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            age TEXT,
            source TEXT DEFAULT 'أونلاين',
            created_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


def send_telegram(message: str) -> bool:
    token = get_secret("TELEGRAM_BOT_TOKEN")
    chat_id = get_secret("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        return False
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        res = requests.post(
            url,
            json={"chat_id": chat_id, "text": message},
            timeout=10,
        )
        return res.status_code == 200
    except Exception:
        return False


def create_booking(booking_date: str, specialty: str, patient_name: str, phone: str, age: str, source: str = "أونلاين"):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute(
        """
        SELECT turn_number FROM bookings
        WHERE booking_date = ? AND specialty = ? AND patient_name = ? AND phone = ?
        """,
        (booking_date, specialty, patient_name, phone),
    )
    existing = c.fetchone()
    if existing:
        conn.close()
        return existing[0], True

    webhook_url = get_secret("SHEET_WEBHOOK_URL")
    turn_number = None
    if webhook_url:
        try:
            r = requests.post(
                webhook_url,
                json={
                    "action": "book",
                    "booking_date": booking_date,
                    "specialty": specialty,
                    "patient_name": patient_name,
                    "phone": phone,
                    "age": age,
                    "source": source,
                },
                timeout=10,
            )
            if r.status_code == 200:
                data = r.json()
                if "turn_number" in data:
                    turn_number = int(data["turn_number"])
        except Exception:
            turn_number = None

    if turn_number is None:
        c.execute(
            "SELECT COALESCE(MAX(turn_number), 0) FROM bookings WHERE booking_date = ? AND specialty = ?",
            (booking_date, specialty),
        )
        turn_number = c.fetchone()[0] + 1

    created_at = get_cairo_now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute(
        """
        INSERT INTO bookings (booking_date, specialty, turn_number, patient_name, phone, age, source, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (booking_date, specialty, turn_number, patient_name, phone, age, source, created_at),
    )
    conn.commit()
    conn.close()
    return turn_number, False


def get_bookings_by_date(booking_date: str):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        """
        SELECT specialty, turn_number, patient_name, phone, age, source
        FROM bookings
        WHERE booking_date = ?
        ORDER BY specialty, turn_number ASC
        """,
        (booking_date,),
    )
    rows = c.fetchall()
    conn.close()
    return rows


init_db()

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800;900&display=swap');
    :root {
        color-scheme: light !important;
    }
    html, body, [class*="css"] {
        font-family: 'Cairo', sans-serif !important;
        direction: rtl;
        color-scheme: light !important;
    }
    .block-container {
        padding-top: 1.5rem !important;
    }
    [data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"] {
        background-color: #f4f8f9 !important;
        color: #102a43 !important;
    }
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
        background-color: #f4f8f9 !important;
        color: #102a43 !important;
    }
    [data-testid="stForm"], [data-testid="stExpander"], details {
        background-color: #ffffff !important;
        color: #102a43 !important;
        border-color: #cbd5e1 !important;
    }
    details summary, [data-testid="stExpander"] summary {
        background-color: #ffffff !important;
        color: #102a43 !important;
    }
    .stTextInput label, .stSelectbox label, .stMarkdown, p, span, label {
        color: #102a43 !important;
    }
    .stTextInput label, .stSelectbox label, .stMarkdown, p {
        text-align: right;
    }
    .stTextInput input, .stSelectbox div[data-baseweb="select"] > div, [data-baseweb="input"] > div {
        background-color: #ffffff !important;
        color: #102a43 !important;
        border-color: #cbd5e1 !important;
    }
    [data-baseweb="popover"], [data-baseweb="menu"], ul[role="listbox"], li[role="option"] {
        background-color: #ffffff !important;
        color: #102a43 !important;
    }
    li[role="option"]:hover, li[role="option"][aria-selected="true"] {
        background-color: #e6f4f4 !important;
        color: #0f2942 !important;
    }
    .hero-wrap {
        text-align: center;
        padding: 0 0 14px 0;
    }
    .hero-img {
        width: 100%;
        max-width: 480px;
        border-radius: 22px;
        box-shadow: 0 10px 28px rgba(15, 41, 66, 0.16);
        display: block;
        margin: 0 auto;
    }
    .hero-title {
        margin: 18px 0 4px 0;
        font-size: 40px;
        font-weight: 900;
        color: #0f2942 !important;
        text-align: center !important;
        line-height: 1.3;
    }
    .afya-bubble {
        background-color: #ffffff;
        border-right: 5px solid #0d7377;
        border-left: 5px solid #0d7377;
        padding: 16px 20px;
        border-radius: 12px;
        box-shadow: 0 2px 8px rgba(15, 41, 66, 0.06);
        margin-bottom: 18px;
        font-size: 16px;
        color: #102a43 !important;
        line-height: 1.8;
        text-align: center !important;
        direction: rtl;
    }
    .hours-bar {
        background-color: #e6f4f4;
        color: #0f2942 !important;
        padding: 10px 14px;
        border-radius: 10px;
        text-align: center !important;
        font-weight: 700;
        margin-bottom: 18px;
        font-size: 15px;
    }
    .ticket-card {
        background-color: #ffffff;
        border: 2px solid #0d7377;
        border-radius: 16px;
        padding: 22px;
        text-align: center;
        margin: 18px 0;
        box-shadow: 0 4px 14px rgba(13, 115, 119, 0.12);
    }
    .turn-badge {
        display: inline-block;
        background-color: #0d7377;
        color: white !important;
        font-size: 36px;
        font-weight: 800;
        padding: 10px 34px;
        border-radius: 50px;
        margin: 12px 0;
    }
    .soon-section {
        background-color: #ffffff;
        border-radius: 14px;
        padding: 18px;
        margin-top: 24px;
        border: 1px solid #d9e6e8;
    }
    .soon-title {
        font-size: 17px;
        font-weight: 700;
        color: #0f2942;
        margin-bottom: 12px;
        text-align: center;
    }
    .soon-grid {
        display: flex;
        flex-wrap: wrap;
        justify-content: center;
        gap: 8px;
    }
    .soon-pill {
        background-color: #f1f5f7;
        color: #486581;
        padding: 7px 12px;
        border-radius: 20px;
        font-size: 13px;
        font-weight: 600;
        border: 1px solid #dce6ea;
    }
    .soon-tag {
        background-color: #0d7377;
        color: white !important;
        font-size: 11px;
        padding: 2px 7px;
        border-radius: 10px;
        margin-right: 6px;
    }
    div.stButton > button, [data-testid="stFormSubmitButton"] > button {
        width: 100%;
        background-color: #0d7377 !important;
        color: #ffffff !important;
        font-weight: 700;
        font-size: 17px;
        padding: 10px;
        border-radius: 10px;
        border: none;
    }
    div.stButton > button:hover, [data-testid="stFormSubmitButton"] > button:hover {
        background-color: #0f2942 !important;
        color: #ffffff !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

avatar_file = None
for fname in [
    "afya.jpg",
    "afya.png",
    "afya.jpeg",
    "WhatsApp Image 2026-12-26 at 8.19.29 AM.jpg",
    "logo.jpg",
    "afya.jpg.webp",
    "wanas.png",
    "wanas.jpg",
    "wanas.jpeg",
]:
    if os.path.exists(fname):
        avatar_file = fname
        break

img_html = ""
if avatar_file:
    lower_name = avatar_file.lower()
    if lower_name.endswith(".png"):
        mime = "image/png"
    elif lower_name.endswith(".webp"):
        mime = "image/webp"
    else:
        mime = "image/jpeg"
    with open(avatar_file, "rb") as f:
        b64_img = base64.b64encode(f.read()).decode()
    img_html = f'<img class="hero-img" src="data:{mime};base64,{b64_img}" alt="عافية مساعد الحجز الطبي">'

st.markdown(
    f"""
    <div class="hero-wrap">
        {img_html}
        <div class="hero-title">حجز العيادات</div>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="afya-bubble">
        أهلاً بيك في خدمة حجز العيادات معاك <strong>عافية</strong> مساعد الحجز الطبي<br>
        اكتب بياناتك واختار العيادة واليوم المناسب وهطلعلك رقم دورك فوراً على الشاشة
    </div>
    <div class="hours-bar">
        مواعيد العمل بالعيادات من الساعة 7:00 مساءً إلى الساعة 12:00 مساءً
    </div>
    """,
    unsafe_allow_html=True,
)

now_cairo = get_cairo_now()
date_options = {}
for i in range(7):
    d = now_cairo + timedelta(days=i)
    day_name = ARABIC_DAYS[d.weekday()]
    label = f"{day_name} {d.strftime('%d/%m/%Y')}"
    if i == 0:
        label = f"اليوم ({label})"
    elif i == 1:
        label = f"غداً ({label})"
    date_options[label] = d.strftime("%Y-%m-%d")

with st.form("booking_form", clear_on_submit=False):
    patient_name = st.text_input("الاسم ثلاثي")
    phone = st.text_input("رقم الموبايل", max_chars=20)
    age = st.text_input("السن (اختياري)", max_chars=5)
    specialty = st.selectbox("اختر العيادة المتاحة حالياً", ACTIVE_CLINICS)
    selected_date_label = st.selectbox("اختر يوم الحجز", list(date_options.keys()))
    submitted = st.form_submit_button("تأكيد الحجز ومعرفة رقم الدور")

if submitted:
    clean_name = patient_name.strip()
    clean_phone = normalize_digits(phone.strip())
    clean_age = normalize_digits(age.strip())
    booking_date = date_options[selected_date_label]

    if len(clean_name) < 3:
        st.error("من فضلك اكتب الاسم بشكل صحيح")
    elif len(clean_phone) < 10 or not clean_phone.isdigit():
        st.error("من فضلك اكتب رقم موبايل صحيح")
    else:
        turn_num, is_duplicate = create_booking(
            booking_date=booking_date,
            specialty=specialty,
            patient_name=clean_name,
            phone=clean_phone,
            age=clean_age,
            source="أونلاين",
        )

        st.markdown(
            f"""
            <div class="ticket-card">
                <div style="font-size:19px; font-weight:800; color:#0f2942;">تم تأكيد حجزك بنجاح</div>
                <div style="font-size:15px; color:#486581; margin-top:6px;">رقم دورك في عيادة {specialty}</div>
                <div class="turn-badge">{turn_num}</div>
                <div style="font-size:15px; color:#102a43; line-height:1.9;">
                    <strong>الاسم:</strong> {clean_name}<br>
                    <strong>اليوم:</strong> {selected_date_label}<br>
                    <strong>المواعيد:</strong> من 7:00 مساءً إلى 12:00 مساءً
                </div>
                <div style="margin-top:12px; padding:10px; background:#fff8e6; border-radius:8px; color:#7c4a03; font-size:14px; font-weight:700;">
                    يرجى أخذ لقطة شاشة لهذا الرقم والتوجه للشباك لقطع التذكرة الرسمية قبل الدخول
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if not is_duplicate:
            age_line = f"\nالسن: {clean_age}" if clean_age else ""
            tg_msg = (
                f"حجز جديد عبر عافية\n"
                f"العيادة: {specialty}\n"
                f"رقم الدور: {turn_num}\n"
                f"اليوم: {selected_date_label}\n"
                f"الاسم: {clean_name}\n"
                f"الموبايل: {clean_phone}"
                f"{age_line}\n"
                f"الطريقة: أونلاين"
            )
            send_telegram(tg_msg)

pills_html = "".join(
    [f'<div class="soon-pill">{c}<span class="soon-tag">قريباً</span></div>' for c in COMING_SOON_CLINICS]
)
st.markdown(
    f"""
    <div class="soon-section">
        <div class="soon-title">تخصصات وعيادات ستُفتتح قريباً بالمركز</div>
        <div class="soon-grid">{pills_html}</div>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown("<br>", unsafe_allow_html=True)
with st.expander("دخول الإدارة"):
    admin_pass = st.text_input("كلمة السر", type="password", key="admin_pw")
    correct_pass = get_secret("ADMIN_PASSWORD", "2026")

    if admin_pass:
        if admin_pass == correct_pass:
            st.success("أهلاً بك في لوحة التحكم")
            report_date_label = st.selectbox("اختر اليوم لعرض الكشوفات", list(date_options.keys()), key="rep_date")
            report_date = date_options[report_date_label]

            rows = get_bookings_by_date(report_date)
            if not rows:
                st.info("لا توجد حجوزات مسجلة لهذا اليوم حتى الآن")
            else:
                grouped = {}
                for spec, tnum, pname, pphone, page, psrc in rows:
                    grouped.setdefault(spec, []).append((tnum, pname, pphone, page, psrc))

                for spec, items in grouped.items():
                    st.write(f"عيادة {spec} إجمالي الحالات {len(items)}")
                    for tnum, pname, pphone, page, psrc in items:
                        st.write(f"رقم {tnum} | {pname} | {pphone} ({psrc})")

                if st.button("إرسال كشف كل عيادة منفصل على تليجرام"):
                    sent_count = 0
                    for spec, items in grouped.items():
                        lines = [f"كشف عيادة {spec}", f"اليوم: {report_date_label}", f"إجمالي الحالات: {len(items)}", ""]
                        for tnum, pname, pphone, page, psrc in items:
                            lines.append(f"{tnum} - {pname} ({pphone})")
                        if send_telegram("\n".join(lines)):
                            sent_count += 1
                    if sent_count > 0:
                        st.success(f"تم إرسال {sent_count} كشف على تليجرام جاهزين للتحويل للأطباء")
                    else:
                        st.warning("تأكد من إعداد بيانات تليجرام في Secrets")

            st.markdown("---")
            st.write("إضافة حجز رسالة نصية (SMS) بنفس الترقيم")
            with st.form("sms_add_form", clear_on_submit=True):
                sms_name = st.text_input("اسم المريض")
                sms_phone = st.text_input("رقم الموبايل")
                sms_spec = st.selectbox("العيادة", ACTIVE_CLINICS, key="sms_spec")
                sms_day_label = st.selectbox("اليوم", list(date_options.keys()), key="sms_day")
                sms_submit = st.form_submit_button("تسجيل وإصدار رقم الدور")

            if sms_submit and sms_name.strip():
                sms_date = date_options[sms_day_label]
                tnum, _ = create_booking(
                    booking_date=sms_date,
                    specialty=sms_spec,
                    patient_name=sms_name.strip(),
                    phone=normalize_digits(sms_phone.strip()) or "غير مسجل",
                    age="",
                    source="رسالة نصية",
                )
                st.success(f"تم التسجيل بنجاح رقم الدور هو {tnum} تقدري تردي على المريض بالرقم ده")
                send_telegram(
                    f"حجز رسالة نصية\nالعيادة: {sms_spec}\nرقم الدور: {tnum}\nاليوم: {sms_day_label}\nالاسم: {sms_name.strip()}\nالموبايل: {sms_phone.strip()}"
                )
        else:
            st.error("كلمة السر غير صحيحة")
