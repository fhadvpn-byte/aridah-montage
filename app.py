import datetime
import hashlib
import importlib
import os
import shutil
from pathlib import Path

import streamlit as st

import montage_engine as _me

importlib.reload(_me)

BASE_DIR = _me.BASE_DIR
DEFAULT_MUSIC_PATH = _me.DEFAULT_MUSIC_PATH
WORK_ROOT = _me.WORK_ROOT
build_official_montage = _me.build_official_montage
generate_arabic_voiceover = _me.generate_arabic_voiceover
generate_smart_official_copy = _me.generate_smart_official_copy
master_broadcast_voice_audio = _me.master_broadcast_voice_audio

st.set_page_config(
    page_title="استوديو المونتاج والتوثيق الاحترافي",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@600;700;800&display=swap');
    html, body, [class*="css"] {
        font-family: 'Cairo', sans-serif !important;
        direction: rtl;
        text-align: right;
    }
    .stApp {
        direction: rtl;
    }
    .studio-header {
        border: 2px solid #c5a059;
        border-radius: 16px;
        padding: 20px 26px;
        color: #ffffff;
        margin-bottom: 18px;
        box-shadow: 0 6px 20px rgba(0, 0, 0, 0.14);
    }
    .studio-header h1 {
        color: #ffffff !important;
        font-size: 1.65rem !important;
        font-weight: 800 !important;
        margin: 0 0 6px 0 !important;
    }
    .studio-header p {
        color: #f3d899 !important;
        font-size: 1.02rem !important;
        margin: 0 !important;
        font-weight: 700;
    }
    .section-card {
        background: #ffffff;
        border: 1px solid #dce5df;
        border-right: 6px solid #0b4f32;
        border-radius: 12px;
        padding: 13px 18px;
        margin-bottom: 14px;
        font-size: 1.12rem;
    }
    textarea, input[type="text"] {
        font-family: 'Cairo', sans-serif !important;
        font-size: 1.22rem !important;
        font-weight: 700 !important;
        line-height: 1.85 !important;
        color: #0b2e1d !important;
        direction: rtl !important;
        text-align: right !important;
    }
    label p {
        font-size: 1.05rem !important;
        font-weight: 700 !important;
        color: #143323 !important;
    }
    .stButton > button[kind="primary"] {
        background-color: #0b4f32 !important;
        border-color: #c5a059 !important;
        color: #ffffff !important;
        font-weight: 800 !important;
        font-size: 1.14rem !important;
        padding: 0.7rem 1.2rem !important;
        border-radius: 10px !important;
        width: 100%;
    }
    div[data-testid="stFileUploader"] {
        border: 2px dashed #0b4f32;
        border-radius: 12px;
        padding: 10px;
        background: #ffffff;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

today_str = datetime.date.today().strftime("%Y/%m/%d")

IDENTITY_PRESETS = {
    "🚓 الهوية الرسمية — قسم مرور العارضة": {
        "mode": "traffic",
        "theme": "emerald",
        "banner_bg": "linear-gradient(135deg, #083d25 0%, #0d5c3a 100%)",
        "hdr1": "المملكة العربية السعودية  •  وزارة الداخلية  •  الأمن العام",
        "hdr2": "الإدارة العامة للمرور  •  مرور منطقة جازان",
        "dept": "قسم مرور محافظة العارضة",
        "corner": "قسم مرور العارضة",
        "outro_main": "تم إعداد وتوثيق هذا التقرير الميداني",
        "outro_sub": "بإشراف قسم مرور محافظة العارضة",
        "outro_motto": "أمنكم وسلامتكم غايتنا",
        "emblem_main": "المرور",
        "emblem_sub": "الأمن العام",
        "default_title": "توثيق ميداني | جهود الضبط وتنظيم الحركة المرورية بمحافظة العارضة",
        "default_sub": "مرور منطقة جازان • قسم مرور محافظة العارضة",
        "default_vo": (
            "في إطار الجهود الميدانية المستمرة لمرور منطقة جازان ، باشر قسم مرور محافظة العارضة خطته الميدانية لتنظيم وتسهيل الحركة المرورية.\n"
            "وشملت المهام انتشار الدوريات الرسمية في المحاور والمداخل الرئيسية لضمان انسيابية السير وسلامة مستخدمي الطريق."
        ),
    },
    "⚽ تغطية رياضية — مباريات وبطولات كرة قدم": {
        "mode": "sports",
        "theme": "stadium_navy",
        "banner_bg": "linear-gradient(135deg, #0b1d3a 0%, #163a70 100%)",
        "hdr1": "التغطية الإعلامية الرياضية  •  منافسات كرة القدم",
        "hdr2": "توثيق المباريات والبطولات الكروية",
        "dept": "قناة الحرث الرياضية",
        "corner": "تغطية كروية",
        "outro_main": "شكراً لمتابعتكم التغطية الرياضية",
        "outro_sub": "تصوير ومونتاج إعلامي احترافي",
        "outro_motto": "كرة الحرث",
        "emblem_main": "تغطية",
        "emblem_sub": "رياضية",
        "default_title": "تغطية كروية | ملعب المقطابة — أبرز اللقطات والأهداف",
        "default_sub": "كرة الحرث • تغطية رياضية خاصة",
        "default_vo": (
            "أهلاً بكم في هذه التغطية الرياضية الخاصة التي ترصد أجمل اللحظات واللقطات الحماسية من ملعب المقطابة.\n"
            "حيث حضرت الإثارة والندية والمهارات الكروية الرائعة وسط تفاعل كبير وحضور مميز على أرضية الميدان.\n"
            "مع تمنياتنا لكم بمشاهدة ممتعة."
        ),
    },
    "🎬 إنتاج إعلامي حر — قناة خاصة / مناسبات عامة": {
        "mode": "media",
        "theme": "charcoal_gold",
        "banner_bg": "linear-gradient(135deg, #16191f 0%, #2b313d 100%)",
        "hdr1": "إنتاج وتوثيق إعلامي مرئي",
        "hdr2": "",
        "dept": "إنتاج ومونتاج إعلامي",
        "corner": "تغطية خاصة",
        "outro_main": "تم التصوير والمونتاج الرقمي",
        "outro_sub": "إنتاج إعلامي مرئي",
        "outro_motto": "",
        "emblem_main": "إنتاج",
        "emblem_sub": "إعلامي",
        "default_title": "تغطية إعلامية خاصة",
        "default_sub": "توثيق مرئي احترافي",
        "default_vo": (
            "نصحبكم في هذه التغطية المرئية المميزة لتوثيق أبرز المشاهد واللقطات الجميلة.\n"
            "في أجواء رائعة تجسد التميز وروعة الحضور ، على أمل أن ينال هذا العمل إعجابكم واستحسانكم."
        ),
    },
}


def apply_identity_preset() -> None:
    choice = st.session_state["identity_preset_choice"]
    preset = IDENTITY_PRESETS[choice]
    st.session_state["hdr_line1"] = preset["hdr1"]
    st.session_state["hdr_line2"] = preset["hdr2"]
    st.session_state["dept_name"] = preset["dept"]
    st.session_state["corner_label"] = preset["corner"]
    st.session_state["outro_main"] = preset["outro_main"]
    st.session_state["outro_sub"] = preset["outro_sub"]
    st.session_state["outro_motto"] = preset["outro_motto"]
    st.session_state["emblem_main"] = preset["emblem_main"]
    st.session_state["emblem_sub"] = preset["emblem_sub"]
    st.session_state["theme_choice"] = preset["theme"]
    st.session_state["report_title"] = preset["default_title"]
    st.session_state["report_subtitle"] = preset["default_sub"]
    st.session_state["voiceover_script"] = preset["default_vo"]


if "identity_preset_choice" not in st.session_state:
    st.session_state["identity_preset_choice"] = "🚓 الهوية الرسمية — قسم مرور العارضة"
    apply_identity_preset()

if "report_date_val" not in st.session_state:
    st.session_state["report_date_val"] = today_str


def handle_generate_copy() -> None:
    """Callback executed safely BEFORE widgets instantiate so Streamlit never raises StreamlitWidgetAlreadyInstantiatedError!"""
    active_p = IDENTITY_PRESETS[st.session_state["identity_preset_choice"]]
    m_sel = st.session_state.get("selected_mission_key", "تغطية خاصة")
    if m_sel == "✍️ كتابة مسمى نوع مخصص بحرية":
        eff_m = st.session_state.get("custom_mission_key", "تغطية خاصة")
    else:
        eff_m = m_sel
    notes = st.session_state.get("quick_notes_key", "")
    r_date = st.session_state.get("report_date_val", today_str)
    ent = st.session_state.get("dept_name", "")

    gen = generate_smart_official_copy(
        mission_type=eff_m,
        raw_notes=notes,
        date_str=r_date,
        entity_name=ent,
        identity_mode=active_p["mode"],
    )
    st.session_state["report_title"] = gen["title"]
    st.session_state["report_subtitle"] = gen["subtitle"]
    st.session_state["voiceover_script"] = gen["voiceover"]


def handle_clear_vo() -> None:
    """Callback to clear the voiceover script cleanly before widget instantiation."""
    st.session_state["voiceover_script"] = ""


VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}

VOICES_CATALOG = {
    "عبدالله — مذيع واستوديو إذاعي طبيعي صافي (موصى به)": "ar-OM-AbdullahNeural",
    "فهد — مذيع وثائقي خليجي فخم وسلس": "ar-KW-FahedNeural",
    "معاذ — معلق ومراسل تلفزيوني واضح وحيوي": "ar-QA-MoazNeural",
    "حامد — مذيع رسمي سعودي": "ar-SA-HamedNeural",
    "شاكر — معلق إعلامي ورياضي جهوري": "ar-EG-ShakirNeural",
    "حمدان — مذيع إعلامي هادئ": "ar-AE-HamdanNeural",
    "زارية — معلقة إعلامية رسمية": "ar-SA-ZariyahNeural",
}

SPEECH_RATES = {
    "طبيعي متزن 100% (موصى به)": "+0%",
    "هادئ ورزين (-5%)": "-5%",
    "حماسي وحيوي للرياضة (+6%)": "+6%",
}

THEME_LABELS = {
    "أخضر رسمي وذهبي": "emerald",
    "كحلي ملاعب رياضي وذهبي": "stadium_navy",
    "أسود فحمي سينمائي وذهبي": "charcoal_gold",
}
REVERSE_THEME_LABELS = {v: k for k, v in THEME_LABELS.items()}

# ==============================================================================
# RIGHT SIDEBAR: Restored Exact Identity Switcher & Header Editors (ZERO API Key!)
# ==============================================================================
with st.sidebar:
    st.markdown("### 🎭 1. اختر هوية الفيديو (تبديل فوري)")
    selected_preset_name = st.radio(
        "نوع الهوية (يحذف ترويسة المرور فوراً عند اختيار رياضة أو إنتاج حر)",
        options=list(IDENTITY_PRESETS.keys()),
        key="identity_preset_choice",
        on_change=apply_identity_preset,
    )
    active_preset = IDENTITY_PRESETS[selected_preset_name]
    identity_mode = active_preset["mode"]

    with st.expander("✏️ تعديل نصوص الترويسة والديباجة والخاتمة بحرية", expanded=(identity_mode != "traffic")):
        st.caption("يمكنك تعديل أي سطر أو مسحه تماماً ليختفي من الفيديو:")
        hdr_line1 = st.text_input("السطر العلوي الأول (شاشة البداية)", key="hdr_line1")
        hdr_line2 = st.text_input("السطر العلوي الثاني (شاشة البداية)", key="hdr_line2")
        dept_name = st.text_input("اسم الجهة / القناة / الممنتج (في الشارة الذهبية)", key="dept_name")
        corner_label = st.text_input("الاسم المختصر في الزاوية العلوية طوال الفيديو", key="corner_label")
        outro_main = st.text_input("عبارة الخاتمة الرئيسية", key="outro_main")
        outro_sub = st.text_input("عبارة الخاتمة الفرعية (مثل اسم المعد/الممنتج)", key="outro_sub")
        outro_motto = st.text_input("شعار ختامي أسفل الخاتمة (اختياري)", key="outro_motto")

    report_date = st.text_input("التاريخ الظاهر على الفيديو (امسحه لإخفائه)", key="report_date_val")

    current_theme_label = REVERSE_THEME_LABELS.get(st.session_state.get("theme_choice", "emerald"), "أخضر رسمي وذهبي")
    chosen_theme_label = st.selectbox(
        "🎨 ثيم ألوان الفيديو والشريط السفلي",
        options=list(THEME_LABELS.keys()),
        index=list(THEME_LABELS.keys()).index(current_theme_label),
    )
    theme_key = THEME_LABELS[chosen_theme_label]

    st.markdown("#### 🛡️ الشعار في الزاوية والبداية")
    saved_traffic_logo = None
    for candidate in ("traffic_logo.png", "traffic_logo.jpg", "traffic_logo.jpeg", "logo.png", "logo.jpeg"):
        p = BASE_DIR / candidate
        if p.exists():
            saved_traffic_logo = str(p)
            break

    if identity_mode == "traffic":
        logo_mode_options = ["شعار المرور المحفوظ", "رفع شعار آخر", "بدون شعار"]
    else:
        logo_mode_options = ["شعار نصي/رياضي أنيق (بدون شعار المرور)", "رفع شعار خاص للقناة أو البطولة", "بدون شعار"]

    logo_mode = st.radio("خيار الشعار لهذا الفيديو", options=logo_mode_options, index=0)

    active_logo_path = None
    use_saved_traffic = False
    show_logo = True

    if logo_mode == "بدون شعار":
        show_logo = False
    elif logo_mode == "شعار المرور المحفوظ":
        use_saved_traffic = True
        active_logo_path = saved_traffic_logo
        up_tr = st.file_uploader("تحديث شعار المرور المحفوظ (اختياري)", type=["png", "jpg", "jpeg", "webp"], key="tr_logo_up")
        if up_tr is not None:
            t_path = BASE_DIR / "traffic_logo.png"
            t_path.write_bytes(up_tr.getbuffer())
            active_logo_path = str(t_path)
    elif "رفع شعار" in logo_mode:
        up_custom = st.file_uploader("ارفع شعار البطولة أو القناة (PNG / JPG)", type=["png", "jpg", "jpeg", "webp"], key="custom_logo_up")
        if up_custom is not None:
            c_path = WORK_ROOT / "custom_project_logo.png"
            c_path.parent.mkdir(parents=True, exist_ok=True)
            c_path.write_bytes(up_custom.getbuffer())
            active_logo_path = str(c_path)
            st.success("تم تفعيل الشعار المرفوع لهذا الفيديو")
    else:
        col_em1, col_em2 = st.columns(2)
        with col_em1:
            st.text_input("كلمة الشعار 1", key="emblem_main")
        with col_em2:
            st.text_input("كلمة الشعار 2", key="emblem_sub")

    st.markdown("#### 📐 المقاس والعناصر")
    orientation_label = st.radio(
        "مقاس الفيديو النهائي",
        options=[
            "طولي للجوال والواتساب (1080×1920 Full HD)",
            "عرضي للشاشات واليوتيوب (1920×1080 Full HD)",
        ],
        index=0,
    )
    orientation = "portrait" if "طولي" in orientation_label else "landscape"

    font_size_choice = st.select_slider(
        "حجم الخط والعناوين على الفيديو",
        options=["متوسط", "كبير وواضح (موصى به)", "ضخم جداً للجوال"],
        value="كبير وواضح (موصى به)",
    )
    font_scale = {"متوسط": 1.10, "كبير وواضح (موصى به)": 1.35, "ضخم جداً للجوال": 1.52}[font_size_choice]

    photo_sec = st.slider("مدة عرض كل صورة ثابتة (بالثواني)", min_value=2, max_value=10, value=4)
    enable_transitions = st.checkbox("تفعيل المؤثرات البصرية والصوتية الانتقالية", value=True)
    dedup_enabled = st.checkbox("استبعاد النسخ المكررة (- Copy) تلقائياً", value=True)
    include_intro = st.checkbox("إضافة شاشة بداية (3.5 ثانية)", value=True)
    include_outro = st.checkbox("إضافة شاشة خاتمة (3 ثوانٍ)", value=True)
    show_lower_third = st.checkbox("إظهار الشريط السفلي بالعنوان", value=True)
    show_scene_numbers = st.checkbox("ترقيم المشاهد تلقائياً (مشهد 1 من ...)", value=(identity_mode == "traffic"))

# Dynamic Top Banner
header_sub_display = " • ".join([x for x in [st.session_state.get("hdr_line1", ""), st.session_state.get("hdr_line2", "")] if x.strip()]) or "استوديو المونتاج المرئي الاحترافي"
header_main_display = st.session_state.get("dept_name", "") or "منظومة المونتاج والتوثيق المرئي"
st.markdown(
    f"""
    <div class="studio-header" style="background: {active_preset['banner_bg']};">
        <p>{header_sub_display}</p>
        <h1>🎬 استوديو المونتاج الاحترافي — {header_main_display}</h1>
    </div>
    """,
    unsafe_allow_html=True,
)

# ==============================================================================
# MAIN STEP 1: Topic & Titles (Callback-safe — ZERO state errors!)
# ==============================================================================
st.markdown('<div class="section-card"><b>1️⃣ موضوع الفيديو والعناوين (قابلة للتعديل الكامل لأي مجال)</b></div>', unsafe_allow_html=True)

if identity_mode == "sports":
    mission_options = [
        "تغطية مباراة أو بطولة كرة قدم",
        "ملخص أهداف ولقطات كروية",
        "مونتاج إعلامي حر",
        "✍️ كتابة مسمى نوع مخصص بحرية",
    ]
elif identity_mode == "media":
    mission_options = [
        "مونتاج إعلامي حر",
        "تغطية حفل أو مناسبة",
        "تغطية مباراة أو بطولة كرة قدم",
        "✍️ كتابة مسمى نوع مخصص بحرية",
    ]
else:
    mission_options = [
        "تغطية مشاركة مرورية في فعالية أو افتتاح رسمي",
        "حملة ميدانية مرورية",
        "تنظيم وتسهيل حركة السير",
        "مباشرة حادث مروري",
        "رصد وضبط مخالفات",
        "تغطية مباراة أو بطولة كرة قدم",
        "مونتاج إعلامي حر",
        "✍️ كتابة مسمى نوع مخصص بحرية",
    ]

col_m1, col_m2 = st.columns([1, 2])
with col_m1:
    selected_mission = st.selectbox("نوع التغطية أو المونتاج", options=mission_options, key="selected_mission_key")
    if selected_mission == "✍️ كتابة مسمى نوع مخصص بحرية":
        st.text_input("اكتب نوع المونتاج المخصص", value="تغطية خاصة", key="custom_mission_key")

with col_m2:
    placeholder_txt = (
        "مثال: بطولة ملعب المقطابة - الجيل الأول والجيل الثاني - مونتاج فهد أبو عقيلة"
        if identity_mode == "sports"
        else "مثال: حفل افتتاح منتزه مطل العارضة"
    )
    st.text_input("اكتب تفاصيل الموضوع أو المباراة أو المناسبة", placeholder=placeholder_txt, key="quick_notes_key")

st.button(
    "✨ توليد العناوين ونص التعليق تلقائياً حسب الهوية المختارة",
    on_click=handle_generate_copy,
)

c_txt1, c_txt2 = st.columns([3, 2])
with c_txt1:
    title_val = st.text_input("العنوان الرئيسي الكبير في البداية والشريط السفلي (حر التعديل)", key="report_title")
with c_txt2:
    subtitle_val = st.text_input("النص الفرعي أسفل الشريط (حر التعديل)", key="report_subtitle")

# ==============================================================================
# MAIN STEP 2: Write Custom Text for Announcer + Music (ZERO API Keys!)
# ==============================================================================
st.markdown('<div class="section-card"><b>2️⃣ كتابة النص ليقرأه المذيع بالصوت + الموسيقى والمؤثرات</b></div>', unsafe_allow_html=True)

audio_choice = st.radio(
    "اختر نمط الصوت في الفيديو:",
    options=[
        "🎙️ قراءة النص المكتوب بصوت المذيع + موسيقى خلفية ومؤثرات",
        "🎙️ قراءة النص المكتوب بصوت المذيع فقط (بدون موسيقى)",
        "🎵 موسيقى خلفية فخمة + مؤثرات انتقال فقط (بدون مذيع)",
        "🎤 رفع تسجيل صوتي بصوتك من الجوال + موسيقى خلفية",
        "🔊 الصوت الأصلي للمقاطع (صوت الملعب/الجمهور) + موسيقى خفيفة",
        "🔊 الصوت الأصلي للمقاطع فقط",
        "🔇 صامت تماماً",
    ],
    index=0,
)

if "قراءة النص المكتوب بصوت المذيع + موسيقى" in audio_choice:
    audio_mode = "vo_with_music"
elif "قراءة النص المكتوب بصوت المذيع فقط" in audio_choice:
    audio_mode = "vo_only"
elif "موسيقى خلفية فخمة + مؤثرات انتقال فقط" in audio_choice:
    audio_mode = "music_only"
elif "رفع تسجيل صوتي بصوتك" in audio_choice:
    audio_mode = "custom_vo_with_music"
elif "صوت الملعب/الجمهور" in audio_choice:
    audio_mode = "original_with_music"
elif "الصوت الأصلي للمقاطع فقط" in audio_choice:
    audio_mode = "original"
else:
    audio_mode = "mute"

voice_name = "ar-OM-AbdullahNeural"
speech_rate_val = "+0%"
approved_vo_path = None

if audio_mode in ("vo_with_music", "vo_only"):
    v_col1, v_col2 = st.columns([3, 2])
    with v_col1:
        top_bar_c1, top_bar_c2 = st.columns([3, 1])
        with top_bar_c1:
            st.markdown("**✍️ اكتب هنا أي نص تريده وسيقرأه المذيع بالصوت (كل سطر جديد يأخذ فيه نفساً طبيعياً):**")
        with top_bar_c2:
            st.button("🧹 مسح النص للكتابة من الصفر", on_click=handle_clear_vo, use_container_width=True)

        script_val = st.text_area(
            "مربع كتابة نص التعليق الصوتي",
            key="voiceover_script",
            height=180,
            label_visibility="collapsed",
            placeholder="اكتب هنا النص الذي تريد من المذيع قراءته بالصوت...",
        )

    with v_col2:
        voice_label = st.selectbox(
            "🎙️ اختر صوت المذيع",
            options=list(VOICES_CATALOG.keys()),
            index=0,
        )
        voice_name = VOICES_CATALOG[voice_label]

        rate_label = st.selectbox(
            "سرعة ونبرة القراءة",
            options=list(SPEECH_RATES.keys()),
            index=2 if identity_mode == "sports" else 0,
        )
        speech_rate_val = SPEECH_RATES[rate_label]

        current_sig = hashlib.md5(f"{voice_name}|{speech_rate_val}|{script_val}".encode("utf-8")).hexdigest()[:12]
        preview_dir = WORK_ROOT / "vo_previews"
        preview_dir.mkdir(parents=True, exist_ok=True)
        preview_mp3 = preview_dir / f"vo_clean_{current_sig}.mp3"

        just_clicked_preview = False
        if st.button("🔊 اضغط هنا لسماع قراءة النص بصوت المذيع الآن", type="primary", use_container_width=True):
            if not script_val.strip():
                st.warning("اكتب النص أولاً في المربع ثم اضغط سماع الصوت.")
            else:
                with st.spinner("جاري قراءة النص المكتوب بصوت المذيع..."):
                    ok = generate_arabic_voiceover(
                        text=script_val,
                        out_mp3=str(preview_mp3),
                        voice=voice_name,
                        speech_rate=speech_rate_val,
                    )
                    if ok:
                        just_clicked_preview = True
                    else:
                        st.error("تعذر توليد الصوت — تأكد من اتصال الإنترنت.")

        if script_val.strip() and preview_mp3.exists() and preview_mp3.stat().st_size > 800:
            approved_vo_path = str(preview_mp3)
            st.success("🎧 استمع للتسجيل الجاهز (سيُدمج هذا الصوت في الفيديو):")
            st.audio(str(preview_mp3), format="audio/mp3", autoplay=just_clicked_preview)

elif audio_mode == "custom_vo_with_music":
    up_vo_rec = st.file_uploader(
        "🎤 ارفع تسجيلك الصوتي من الجوال أو الواتساب (MP3 / M4A / WAV / OGG)",
        type=["mp3", "m4a", "wav", "ogg", "aac"],
        key="user_voice_rec",
    )
    if up_vo_rec is not None:
        raw_rec = WORK_ROOT / f"raw_user_vo_{up_vo_rec.name}"
        mastered_rec = WORK_ROOT / "mastered_user_vo.mp3"
        raw_rec.write_bytes(up_vo_rec.getbuffer())
        if master_broadcast_voice_audio(str(raw_rec), str(mastered_rec)):
            approved_vo_path = str(mastered_rec)
            st.success("🎧 تم تصفية وتفخيم تسجيلك الصوتي بنجاح:")
            st.audio(str(mastered_rec))

custom_music_path = None
music_vol = 0.32
if audio_mode in ("music_only", "vo_with_music", "original_with_music", "custom_vo_with_music"):
    with st.expander("🎼 التحكم بمستوى الموسيقى الخلفية أو رفع موسيقى / شيلة خاصة بك", expanded=False):
        m_col1, m_col2 = st.columns([1, 2])
        with m_col1:
            music_vol_pct = st.slider("مستوى صوت الموسيقى الخلفية (%)", min_value=8, max_value=80, value=32, step=2)
            music_vol = music_vol_pct / 100.0
            if DEFAULT_MUSIC_PATH.exists():
                st.audio(str(DEFAULT_MUSIC_PATH))
        with m_col2:
            uploaded_music = st.file_uploader(
                "ارفع ملف موسيقى أو شيلة خاصة بك (MP3 / WAV / M4A) — اختياري",
                type=["mp3", "wav", "m4a", "aac", "ogg"],
                key="custom_music_uploader",
            )
            if uploaded_music is not None:
                ext_m = Path(uploaded_music.name).suffix.lower() or ".mp3"
                saved_m = WORK_ROOT / f"custom_music{ext_m}"
                saved_m.parent.mkdir(parents=True, exist_ok=True)
                saved_m.write_bytes(uploaded_music.getbuffer())
                custom_music_path = str(saved_m)
                st.success(f"تم تفعيل الملف الصوتي: {uploaded_music.name}")

# ==============================================================================
# MAIN STEP 3: Upload Videos & Photos
# ==============================================================================
st.markdown(
    '<div class="section-card"><b>3️⃣ رفع مقاطع الفيديو والصور (بكامل جودتها ومدتها 100%)</b></div>',
    unsafe_allow_html=True,
)

uploaded_media = st.file_uploader(
    "اختر مقاطع الفيديو والصور المراد دمجها",
    type=["mp4", "mov", "mkv", "avi", "webm", "m4v", "jpg", "jpeg", "png", "webp"],
    accept_multiple_files=True,
)

ordered_uploads = []
if uploaded_media:
    unique_files = []
    skipped_dups = 0
    seen_hashes = set()

    for uf in uploaded_media:
        if dedup_enabled:
            digest = hashlib.md5(uf.getbuffer()).hexdigest()
            if digest in seen_hashes:
                skipped_dups += 1
                continue
            seen_hashes.add(digest)
        unique_files.append(uf)

    if skipped_dups > 0:
        st.warning(f"تم استبعاد **{skipped_dups}** ملف مكرر (`Copy`) تلقائياً! الصافي: **{len(unique_files)}** مشهد.")
    else:
        st.info(f"تم إرفاق **{len(unique_files)}** مشهد جاهز للدمج.")

    labels_map = {}
    default_labels = []
    for i, uf in enumerate(unique_files, start=1):
        ext = Path(uf.name).suffix.lower()
        kind_ar = "🎬 فيديو" if ext in VIDEO_EXTS else "🖼️ صورة"
        size_mb = uf.size / (1024 * 1024)
        lbl = f"{i}. {kind_ar} — {uf.name} ({size_mb:.1f} MB)"
        labels_map[lbl] = uf
        default_labels.append(lbl)

    selected_order = st.multiselect(
        "ترتيب المشاهد (احذف أو أعد الإضافة لتغيير الترتيب)",
        options=default_labels,
        default=default_labels,
    )
    ordered_uploads = [labels_map[k] for k in selected_order]

# ==============================================================================
# MAIN STEP 4: Render & Download
# ==============================================================================
st.markdown('<div class="section-card"><b>4️⃣ بدء المونتاج والتحميل المباشر بجودة Full HD</b></div>', unsafe_allow_html=True)

if st.button("🎬 بدء المونتاج وإنتاج الفيديو النهائي بجودة Full HD", type="primary", disabled=(len(ordered_uploads) == 0)):
    prog_bar = st.progress(0.0, text="جاري بدء المحرك السريع...")

    try:
        exports_dir = WORK_ROOT / "exports"
        exports_dir.mkdir(parents=True, exist_ok=True)
        for old_f in exports_dir.glob("*.mp4"):
            try:
                old_f.unlink()
            except Exception:
                pass

        safe_date = (report_date or today_str).replace("/", "-").replace("\\", "-").replace(" ", "_")
        ts_suffix = datetime.datetime.now().strftime("%H%M%S")
        prefix_name = "مونتاج_رياضي" if identity_mode == "sports" else ("مونتاج_إعلامي" if identity_mode == "media" else "تقرير_مرور_العارضة")
        final_filename = f"{prefix_name}_{safe_date}_{ts_suffix}.mp4"
        final_output_path = exports_dir / final_filename

        media_items = []
        for uf in ordered_uploads:
            ext = Path(uf.name).suffix.lower()
            kind = "video" if ext in VIDEO_EXTS else "image"

            def make_materializer(uploaded_obj, extension):
                def _materialize(tmp_dir: Path, scene_idx: int) -> Path:
                    dst = tmp_dir / f"raw_{scene_idx:03d}{extension}"
                    uploaded_obj.seek(0)
                    with open(dst, "wb") as out_f:
                        shutil.copyfileobj(uploaded_obj, out_f, length=1024 * 1024)
                    return dst
                return _materialize

            media_items.append(
                {
                    "materialize": make_materializer(uf, ext),
                    "kind": kind,
                    "name": uf.name,
                    "duration": float(photo_sec),
                }
            )

        def update_ui(pct: float, message: str) -> None:
            prog_bar.progress(pct, text=message)

        result = build_official_montage(
            media_items=media_items,
            output_mp4_path=str(final_output_path),
            orientation=orientation,
            title=title_val,
            subtitle=subtitle_val,
            date_str=report_date,
            department_name=st.session_state.get("dept_name", ""),
            corner_label=st.session_state.get("corner_label", ""),
            top_header_line1=st.session_state.get("hdr_line1", ""),
            top_header_line2=st.session_state.get("hdr_line2", ""),
            outro_main_text=st.session_state.get("outro_main", ""),
            outro_sub_text=st.session_state.get("outro_sub", ""),
            outro_footer_motto=st.session_state.get("outro_motto", ""),
            use_saved_traffic_logo=use_saved_traffic,
            emblem_main_text=st.session_state.get("emblem_main", "تغطية"),
            emblem_sub_text=st.session_state.get("emblem_sub", "إعلامية"),
            theme_key=theme_key,
            audio_mode=audio_mode,
            voiceover_text=st.session_state.get("voiceover_script", ""),
            voice_name=voice_name,
            speech_rate=speech_rate_val,
            pregenerated_vo_path=approved_vo_path,
            music_volume=music_vol,
            custom_music_path=custom_music_path,
            enable_transitions=enable_transitions,
            font_scale=font_scale,
            photo_duration=float(photo_sec),
            include_intro=include_intro,
            include_outro=include_outro,
            show_logo=show_logo,
            show_lower_third=show_lower_third,
            show_scene_numbers=show_scene_numbers,
            custom_logo_path=active_logo_path,
            delete_inputs_after_encode=True,
            progress_callback=update_ui,
        )

        desktop_saved_path = ""
        if os.name == "nt":
            desktop_dir = Path.home() / "Desktop" / "مخرجات_استوديو_المونتاج"
            try:
                desktop_dir.mkdir(parents=True, exist_ok=True)
                dst_desktop = desktop_dir / final_filename
                shutil.copyfile(str(final_output_path), str(dst_desktop))
                desktop_saved_path = str(dst_desktop)
            except Exception:
                desktop_saved_path = ""

        st.session_state["last_rendered_mp4"] = str(final_output_path)
        st.session_state["last_rendered_name"] = final_filename
        st.session_state["last_desktop_copy"] = desktop_saved_path
        st.session_state["last_rendered_meta"] = result
    except Exception as exc:
        st.error(f"حدث خطأ أثناء المعالجة: {exc}")

if "last_rendered_mp4" in st.session_state and os.path.exists(st.session_state["last_rendered_mp4"]):
    mp4_path = st.session_state["last_rendered_mp4"]
    dl_name = st.session_state.get("last_rendered_name", "montage_output.mp4")
    meta = st.session_state.get("last_rendered_meta", {})
    file_size_mb = os.path.getsize(mp4_path) / (1024 * 1024)

    st.success(
        f"✅ اكتمل إنتاج الفيديو بنجاح! (المشاهد: {meta.get('scenes_count', '-')} • المدة الكاملة: {meta.get('duration', 0):.1f} ثانية • الحجم: {file_size_mb:.1f} MB)"
    )

    if st.session_state.get("last_desktop_copy"):
        st.info(f"💻 تم حفظ نسخة مباشرة على سطح المكتب تلقائياً في:\n`{st.session_state['last_desktop_copy']}`")

    with open(mp4_path, "rb") as f_stream:
        st.download_button(
            label=f"⬇️ تحميل الفيديو النهائي الجاهز ({file_size_mb:.1f} MB)",
            data=f_stream,
            file_name=dl_name,
            mime="video/mp4",
            type="primary",
            use_container_width=True,
        )

    if file_size_mb <= 90:
        prev_col1, prev_col2, prev_col3 = st.columns([1, 2, 1])
        with prev_col2:
            st.video(mp4_path)
    else:
        st.caption("تم إيقاف المعاينة المصغرة تلقائياً لحجم الملف الكبير — اضغط زر التحميل أعلاه مباشرة.")
