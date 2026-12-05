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
COLOR_GRADES = _me.COLOR_GRADES
VIDEO_FONTS_CATALOG = _me.VIDEO_FONTS_CATALOG
RESOLUTION_PROFILES = _me.RESOLUTION_PROFILES
MUSIC_LIBRARY = _me.MUSIC_LIBRARY
WORK_ROOT = _me.WORK_ROOT
build_official_montage = _me.build_official_montage
generate_arabic_voiceover = _me.generate_arabic_voiceover
generate_live_studio_preview = _me.generate_live_studio_preview
generate_smart_official_copy = _me.generate_smart_official_copy
master_broadcast_voice_audio = _me.master_broadcast_voice_audio

st.set_page_config(
    page_title="استوديو المونتاج الملكي الفاخر (8K)",
    page_icon="👑",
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
        border: 2px solid #d4af37;
        border-radius: 18px;
        padding: 20px 26px;
        color: #ffffff;
        margin-bottom: 18px;
        box-shadow: 0 8px 26px rgba(0, 0, 0, 0.18);
    }
    .studio-header h1 {
        color: #ffffff !important;
        font-size: 1.7rem !important;
        font-weight: 800 !important;
        margin: 0 0 6px 0 !important;
    }
    .studio-header p {
        color: #f6df9e !important;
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
        border: 2px solid #d4af37 !important;
        color: #ffffff !important;
        font-weight: 800 !important;
        font-size: 1.15rem !important;
        padding: 0.72rem 1.2rem !important;
        border-radius: 12px !important;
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

LAYOUT_STYLES = {
    "📺 القالب الإخباري الكلاسيكي (شريط سفلي كامل بإطار ذهبي)": "classic_news",
    "✨ القالب العصري العائم (كبسولة جانبية أنيقة تظهر كامل المشهد)": "modern_floating",
    "🏆 القالب الرياضي التلفزيوني (شريط ملاعب مائل الزوايا)": "sports_broadcast",
    "🌿 القالب السينمائي الهادئ (تدرج ناعم بدون صندوق — للطبيعة والمناسبات)": "cinematic_minimal",
}
REVERSE_LAYOUT_STYLES = {v: k for k, v in LAYOUT_STYLES.items()}

THEME_LABELS = {
    "أخضر ملكي رسمي وذهبي": "emerald",
    "كحلي ملاعب رياضي وذهبي": "stadium_navy",
    "عنابي تراثي فخم وذهبي (للمناسبات والتكريم)": "royal_burgundy",
    "فيروزي حكومي حديث وذهبي": "royal_teal",
    "بني رملي دافئ وذهبي (للتراث والمبادرات)": "desert_sand",
    "أسود فحمي سينمائي وذهبي": "charcoal_gold",
}
REVERSE_THEME_LABELS = {v: k for k, v in THEME_LABELS.items()}

COLOR_GRADE_LABELS = {v["label"]: k for k, v in COLOR_GRADES.items()}
REVERSE_GRADE_LABELS = {k: v["label"] for k, v in COLOR_GRADES.items()}
FONT_FAMILY_LABELS = {v["label"]: k for k, v in VIDEO_FONTS_CATALOG.items()}
REVERSE_FONT_LABELS = {k: v["label"] for k, v in VIDEO_FONTS_CATALOG.items()}
RESOLUTION_LABELS = {v["label"]: k for k, v in RESOLUTION_PROFILES.items()}
RES_LABEL_LIST = list(RESOLUTION_LABELS.keys())

ORIENTATION_OPTIONS = [
    "طولي للجوال والواتساب والسناب (9:16)",
    "عرضي للشاشات واليوتيوب والعروض (16:9)",
]

MUSIC_TRACK_NAMES = list(MUSIC_LIBRARY.keys())

IDENTITY_PRESETS = {
    "🏞️ طبيعة وأمطار — جبال ومتنزهات الحُرَّث وجازان": {
        "mode": "tourism",
        "theme": "emerald",
        "layout": "cinematic_minimal",
        "grade": "cool_rain",
        "font": "naskh_royal",
        "music_idx": 0,
        "auto_hide_lt": True,
        "banner_bg": "linear-gradient(135deg, #0d4a38 0%, #1b7a5c 100%)",
        "hdr1": "جمال الطبيعة والأجواء الماطرة",
        "hdr2": "محافظة الحُرَّث  •  منطقة جازان",
        "dept": "عدسة وتوثيق محافظة الحُرَّث",
        "corner": "أجواء الحُرَّث",
        "outro_main": "مشاهدة ممتعة لأجمل اللقطات الطبيعية",
        "outro_sub": "تصوير ومونتاج رقمي — محافظة الحُرَّث",
        "outro_motto": "طبيعة الحُرَّث الساحرة",
        "emblem_main": "أجواء",
        "emblem_sub": "الحُرَّث",
        "default_title": "أجواء خيالية وإطلالة ساحرة من جبال محافظة الحُرَّث",
        "default_sub": "أمطار وضباب محافظة الحُرَّث",
        "default_vo": (
            "مشاهد ساحرة تأخذكم في جولة هادئة لرصد الأجواء الماطرة والمناظر الخلابة من محافظة الحُرَّث.\n"
            "حيث تتعانق السحب مع قمم الجبال والطبيعة الخضراء في لوحة تبعث على الراحة والجمال."
        ),
    },
    "⚽ رياضي — مباريات وبطولات الحُرَّث": {
        "mode": "sports",
        "theme": "stadium_navy",
        "layout": "sports_broadcast",
        "grade": "cinema_hdr",
        "font": "kufi_royal",
        "music_idx": 4,
        "auto_hide_lt": True,
        "banner_bg": "linear-gradient(135deg, #0b1d3a 0%, #163a70 100%)",
        "hdr1": "التغطية الإعلامية الرياضية  •  منافسات كرة القدم",
        "hdr2": "محافظة الحُرَّث  •  توثيق البطولات والمباريات",
        "dept": "قناة الحُرَّث الرياضية",
        "corner": "تغطية كروية",
        "outro_main": "شكراً لمتابعتكم التغطية الرياضية",
        "outro_sub": "تصوير ومونتاج إعلامي احترافي",
        "outro_motto": "كرة الحُرَّث",
        "emblem_main": "تغطية",
        "emblem_sub": "رياضية",
        "default_title": "تغطية كروية | ملعب المقطابة بمحافظة الحُرَّث",
        "default_sub": "كرة الحُرَّث • تغطية رياضية خاصة",
        "default_vo": (
            "أهلاً بكم في هذه التغطية الرياضية الخاصة التي ترصد أجمل اللحظات واللقطات الحماسية من محافظة الحُرَّث.\n"
            "حيث حضرت الإثارة والندية والمهارات الكروية الرائعة وسط تفاعل كبير وحضور مميز على أرضية الميدان.\n"
            "مع تمنياتنا لكم بمشاهدة ممتعة."
        ),
    },
    "🌴 مناسبات وتكريم — أهالي محافظة الحُرَّث": {
        "mode": "celebration",
        "theme": "royal_burgundy",
        "layout": "modern_floating",
        "grade": "warm_royal",
        "font": "naskh_royal",
        "music_idx": 2,
        "auto_hide_lt": True,
        "banner_bg": "linear-gradient(135deg, #3a0c1b 0%, #681832 100%)",
        "hdr1": "تغطية إعلامية خاصة  •  مناسبات واحتفالات",
        "hdr2": "محافظة الحُرَّث  •  منطقة جازان",
        "dept": "تغطية مناسبات الحُرَّث",
        "corner": "مناسبات الحُرَّث",
        "outro_main": "دامت أفراحكم ومناسباتكم السعيدة",
        "outro_sub": "تصوير ومونتاج إعلامي",
        "outro_motto": "محافظة الحُرَّث",
        "emblem_main": "مناسبات",
        "emblem_sub": "الحُرَّث",
        "default_title": "تغطية حفل تكريم واحتفاء بمحافظة الحُرَّث",
        "default_sub": "محافظة الحُرَّث • توثيق إعلامي مميز",
        "default_vo": (
            "في ليلة عامرة بالود والوفاء في محافظة الحُرَّث ، نصحبكم في هذه التغطية المميزة لتوثيق أجمل مشاهد الحفل والتكريم.\n"
            "وسط حضور كريم ومشاعر صادقة تجسد روح الإخاء والتقدير ، سائلين الله دوام الأفراح والمسرات."
        ),
    },
    "🚓 رسمي — قسم مرور محافظة الحُرَّث": {
        "mode": "traffic",
        "theme": "emerald",
        "layout": "classic_news",
        "grade": "cinema_hdr",
        "font": "kufi_royal",
        "music_idx": 3,
        "auto_hide_lt": False,
        "banner_bg": "linear-gradient(135deg, #083d25 0%, #0d5c3a 100%)",
        "hdr1": "المملكة العربية السعودية  •  وزارة الداخلية  •  الأمن العام",
        "hdr2": "الإدارة العامة للمرور  •  مرور منطقة جازان",
        "dept": "قسم مرور محافظة الحُرَّث",
        "corner": "مرور الحُرَّث",
        "outro_main": "تم إعداد وتوثيق هذا التقرير الميداني",
        "outro_sub": "بإشراف قسم مرور محافظة الحُرَّث",
        "outro_motto": "أمنكم وسلامتكم غايتنا",
        "emblem_main": "المرور",
        "emblem_sub": "الأمن العام",
        "default_title": "توثيق ميداني | جهود الضبط وتنظيم الحركة المرورية بمحافظة الحُرَّث",
        "default_sub": "مرور منطقة جازان • قسم مرور محافظة الحُرَّث",
        "default_vo": (
            "في إطار الجهود الميدانية المستمرة لمرور منطقة جازان ، باشر قسم مرور محافظة الحُرَّث خطته الميدانية لتنظيم وتسهيل الحركة المرورية.\n"
            "وشملت المهام انتشار الدوريات الرسمية في المحاور والمداخل الرئيسية لضمان انسيابية السير وسلامة مستخدمي الطريق."
        ),
    },
    "🚓 رسمي — قسم مرور محافظة العارضة": {
        "mode": "traffic",
        "theme": "emerald",
        "layout": "classic_news",
        "grade": "cinema_hdr",
        "font": "kufi_royal",
        "music_idx": 3,
        "auto_hide_lt": False,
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
    "🏛️ حكومي / تعليمي / بلدي — محافظة الحُرَّث": {
        "mode": "gov",
        "theme": "royal_teal",
        "layout": "classic_news",
        "grade": "cinema_hdr",
        "font": "kufi_royal",
        "music_idx": 2,
        "auto_hide_lt": False,
        "banner_bg": "linear-gradient(135deg, #07242e 0%, #0e4454 100%)",
        "hdr1": "المملكة العربية السعودية  •  منطقة جازان",
        "hdr2": "محافظة الحُرَّث  •  توثيق إعلامي مرئي",
        "dept": "العلاقات العامة والإعلام — الحُرَّث",
        "corner": "محافظة الحُرَّث",
        "outro_main": "شكراً لمتابعتكم هذا التقرير المرئي",
        "outro_sub": "إعداد العلاقات العامة والإعلام بمحافظة الحُرَّث",
        "outro_motto": "",
        "emblem_main": "محافظة",
        "emblem_sub": "الحُرَّث",
        "default_title": "تقرير مرئي | توثيق البرامج والمنجزات الميدانية بمحافظة الحُرَّث",
        "default_sub": "محافظة الحُرَّث • توثيق إعلامي رسمي",
        "default_vo": (
            "يستعرض هذا التقرير المرئي أبرز البرامج والمبادرات المنفذة في محافظة الحُرَّث.\n"
            "حيث تتكامل الجهود المخلصة لتقديم خدمات نوعية وتحقيق التميز المستدام."
        ),
    },
    "🎬 إنتاج إعلامي حر — قناة خاصة": {
        "mode": "media",
        "theme": "charcoal_gold",
        "layout": "modern_floating",
        "grade": "cinema_hdr",
        "font": "kufi_royal",
        "music_idx": 0,
        "auto_hide_lt": True,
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
    st.session_state["theme_label_key"] = REVERSE_THEME_LABELS[preset["theme"]]
    st.session_state["layout_label_key"] = REVERSE_LAYOUT_STYLES[preset["layout"]]
    st.session_state["grade_label_key"] = REVERSE_GRADE_LABELS[preset["grade"]]
    st.session_state["font_label_key"] = REVERSE_FONT_LABELS[preset["font"]]
    st.session_state["lt_behavior_key"] = (
        "✨ ظهور سينمائي ذكي (يظهر بنعومة ثم يفسح الشاشة للمشهد)"
        if preset["auto_hide_lt"]
        else "📌 ثابت طوال الفيديو (توثيق مستمر)"
    )
    st.session_state["selected_music_key"] = MUSIC_TRACK_NAMES[min(preset["music_idx"], len(MUSIC_TRACK_NAMES) - 1)]
    st.session_state["report_title"] = preset["default_title"]
    st.session_state["report_subtitle"] = preset["default_sub"]
    st.session_state["voiceover_script"] = preset["default_vo"]


if "identity_preset_choice" not in st.session_state:
    st.session_state["identity_preset_choice"] = "🏞️ طبيعة وأمطار — جبال ومتنزهات الحُرَّث وجازان"
    apply_identity_preset()

if "report_date_val" not in st.session_state:
    st.session_state["report_date_val"] = today_str

if "res_sb_key" not in st.session_state:
    st.session_state["res_sb_key"] = RES_LABEL_LIST[1]
if "res_main_key" not in st.session_state:
    st.session_state["res_main_key"] = RES_LABEL_LIST[1]


def _sync_res_from_sb() -> None:
    st.session_state["res_main_key"] = st.session_state["res_sb_key"]


def _sync_res_from_main() -> None:
    st.session_state["res_sb_key"] = st.session_state["res_main_key"]


def handle_generate_copy() -> None:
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
    st.session_state["voiceover_script"] = ""


VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}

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

# ==============================================================================
# RIGHT SIDEBAR: Royal Studio Controls
# ==============================================================================
with st.sidebar:
    st.markdown("### 🎭 1. قوالب المناسبات والهوية (7 قوالب)")
    selected_preset_name = st.radio(
        "اختر القالب المناسب لموضوعك:",
        options=list(IDENTITY_PRESETS.keys()),
        key="identity_preset_choice",
        on_change=apply_identity_preset,
    )
    active_preset = IDENTITY_PRESETS[selected_preset_name]
    identity_mode = active_preset["mode"]

    st.markdown("### 👑 2. الخط العربي وجودة الفيديو (حتى 8K)")
    chosen_font_label = st.selectbox(
        "🖋️ نوع الخط العربي الفاخر على الفيديو",
        options=list(FONT_FAMILY_LABELS.keys()),
        key="font_label_key",
    )
    font_family_key = FONT_FAMILY_LABELS[chosen_font_label]

    custom_font_file_path = None
    up_font = st.file_uploader(
        "اختياري: ارفع خطاً عربياً خاصاً من جهازك (TTF / OTF)",
        type=["ttf", "otf"],
        key="custom_font_uploader",
    )
    if up_font is not None:
        saved_font = WORK_ROOT / f"user_font_{up_font.name}"
        saved_font.parent.mkdir(parents=True, exist_ok=True)
        saved_font.write_bytes(up_font.getbuffer())
        custom_font_file_path = str(saved_font)
        st.success(f"تم تفعيل خطك الخاص: {up_font.name}")

    orientation_label = st.radio(
        "📐 اتجاه أبعاد الشاشة",
        options=ORIENTATION_OPTIONS,
        index=0,
    )
    orientation = "portrait" if "طولي" in orientation_label else "landscape"

    st.selectbox(
        "🎞️ جودة ودقة الفيديو النهائية (من 720p حتى 8K Ultra HD)",
        options=RES_LABEL_LIST,
        key="res_sb_key",
        on_change=_sync_res_from_sb,
    )

    chosen_layout_label = st.selectbox(
        "ستايل الشريط والبطاقة",
        options=list(LAYOUT_STYLES.keys()),
        key="layout_label_key",
    )
    layout_style = LAYOUT_STYLES[chosen_layout_label]

    chosen_theme_label = st.selectbox(
        "🎨 ثيم الألوان الملكية",
        options=list(THEME_LABELS.keys()),
        key="theme_label_key",
    )
    theme_key = THEME_LABELS[chosen_theme_label]

    chosen_grade_label = st.selectbox(
        "🎬 الفلتر اللوني السينمائي لتحسين تصوير الجوال",
        options=list(COLOR_GRADE_LABELS.keys()),
        key="grade_label_key",
    )
    color_grade_key = COLOR_GRADE_LABELS[chosen_grade_label]

    lt_behavior = st.radio(
        "حركة ظهور الشريط السفلي على المشاهد",
        options=[
            "📌 ثابت طوال الفيديو (توثيق مستمر)",
            "✨ ظهور سينمائي ذكي (يظهر بنعومة ثم يفسح الشاشة للمشهد)",
        ],
        key="lt_behavior_key",
    )
    auto_hide_lt = "ظهور سينمائي ذكي" in lt_behavior

    with st.expander("✏️ تعديل نصوص الترويسة والتوقيع في الخاتمة بحرية", expanded=(identity_mode != "traffic")):
        hdr_line1 = st.text_input("السطر العلوي الأول (شاشة البداية)", key="hdr_line1")
        hdr_line2 = st.text_input("السطر العلوي الثاني (شاشة البداية)", key="hdr_line2")
        dept_name = st.text_input("اسم الجهة / القناة / الممنتج (في الشارة)", key="dept_name")
        corner_label = st.text_input("الاسم المختصر في الزاوية العلوية", key="corner_label")
        outro_main = st.text_input("عبارة الخاتمة الرئيسية", key="outro_main")
        outro_sub = st.text_input("توقيع المعد / الممنتج في برواز الخاتمة الفخم", key="outro_sub")
        outro_motto = st.text_input("عبارة ختامية سفلية (اختياري)", key="outro_motto")

    report_date = st.text_input("التاريخ الظاهر على الفيديو (امسحه لإخفائه)", key="report_date_val")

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
        logo_mode_options = ["شعار نصي أنيق (بدون شعار المرور)", "رفع شعار خاص للقناة أو المناسبة", "بدون شعار"]

    logo_mode = st.radio("خيار الشعار", options=logo_mode_options, index=0)

    active_logo_path = None
    use_saved_traffic = False
    show_logo = True

    if logo_mode == "بدون شعار":
        show_logo = False
    elif logo_mode == "شعار المرور المحفوظ":
        use_saved_traffic = True
        active_logo_path = saved_traffic_logo
        up_tr = st.file_uploader("تحديث شعار المرور (اختياري)", type=["png", "jpg", "jpeg", "webp"], key="tr_logo_up")
        if up_tr is not None:
            t_path = BASE_DIR / "traffic_logo.png"
            t_path.write_bytes(up_tr.getbuffer())
            active_logo_path = str(t_path)
    elif "رفع شعار" in logo_mode:
        up_custom = st.file_uploader("ارفع شعار القناة أو المناسبة (PNG / JPG)", type=["png", "jpg", "jpeg", "webp"], key="custom_logo_up")
        if up_custom is not None:
            c_path = WORK_ROOT / "custom_project_logo.png"
            c_path.parent.mkdir(parents=True, exist_ok=True)
            c_path.write_bytes(up_custom.getbuffer())
            active_logo_path = str(c_path)
            st.success("تم تفعيل الشعار المرفوع")
    else:
        col_em1, col_em2 = st.columns(2)
        with col_em1:
            st.text_input("كلمة الشعار 1", key="emblem_main")
        with col_em2:
            st.text_input("كلمة الشعار 2", key="emblem_sub")

    st.markdown("#### ⚙️ إعدادات الحركة والمؤثرات")
    show_progress_bar = st.checkbox("شريط التقدم الذهبي المتحرك أسفل الفيديو", value=True)

    font_size_choice = st.select_slider(
        "حجم الخط والعناوين على الفيديو",
        options=["متوسط", "كبير وواضح (موصى به)", "ضخم جداً للجوال"],
        value="كبير وواضح (موصى به)",
    )
    font_scale = {"متوسط": 1.10, "كبير وواضح (موصى به)": 1.35, "ضخم جداً للجوال": 1.52}[font_size_choice]

    photo_sec = st.slider("مدة عرض كل صورة ثابتة (بالثواني)", min_value=2, max_value=10, value=4)
    enable_transitions = st.checkbox("حركة كاميرا رباعية سينمائية ومؤثرات انتقالية", value=True)
    dedup_enabled = st.checkbox("استبعاد النسخ المكررة (- Copy) تلقائياً", value=True)
    include_intro = st.checkbox("شاشة بداية ملكية بهالة إضاءة وزخارف زوايا (3.5 ثانية)", value=True)
    include_outro = st.checkbox("شاشة خاتمة ملكية ببرواز توقيع فخم (3 ثوانٍ)", value=True)
    show_lower_third = st.checkbox("إظهار الشريط السفلي بالعنوان", value=True)
    show_scene_numbers = st.checkbox("ترقيم المشاهد تلقائياً", value=(identity_mode == "traffic"))

# Dynamic Header Banner
header_sub_display = " • ".join([x for x in [st.session_state.get("hdr_line1", ""), st.session_state.get("hdr_line2", "")] if x.strip()]) or "الإصدار الملكي الفاخر للإخراج المرئي"
header_main_display = st.session_state.get("dept_name", "") or "استوديو المونتاج الملكي"
st.markdown(
    f"""
    <div class="studio-header" style="background: {active_preset['banner_bg']};">
        <p>{header_sub_display}</p>
        <h1>👑 استوديو المونتاج الملكي الفاخر — {header_main_display}</h1>
    </div>
    """,
    unsafe_allow_html=True,
)

# ==============================================================================
# MAIN STEP 1: Topic & Titles
# ==============================================================================
st.markdown('<div class="section-card"><b>1️⃣ موضوع الفيديو والعناوين (مع شاشة معاينة فورية للتصميم قبل الإنتاج)</b></div>', unsafe_allow_html=True)

if identity_mode == "sports":
    mission_options = ["تغطية مباراة أو بطولة كرة قدم", "ملخص أهداف ولقطات كروية", "✍️ كتابة مسمى نوع مخصص بحرية"]
elif identity_mode == "tourism":
    mission_options = ["أجواء أمطار وطبيعة خلابة", "جولة سياحية ومناظر طبيعية", "✍️ كتابة مسمى نوع مخصص بحرية"]
elif identity_mode == "celebration":
    mission_options = ["حفل تكريم واحتفاء", "مناسبة اجتماعية وأفراح", "✍️ كتابة مسمى نوع مخصص بحرية"]
elif identity_mode in ("gov", "charity", "media"):
    mission_options = ["تغطية إعلامية وتوثيق مرئي", "مبادرة وبرنامج ميداني", "حفل أو افتتاح", "✍️ كتابة مسمى نوع مخصص بحرية"]
else:
    mission_options = [
        "تغطية مشاركة مرورية في فعالية أو افتتاح رسمي",
        "حملة ميدانية مرورية",
        "تنظيم وتسهيل حركة السير",
        "مباشرة حادث مروري",
        "رصد وضبط مخالفات",
        "✍️ كتابة مسمى نوع مخصص بحرية",
    ]

col_m1, col_m2 = st.columns([1, 2])
with col_m1:
    selected_mission = st.selectbox("نوع التغطية أو المونتاج", options=mission_options, key="selected_mission_key")
    if selected_mission == "✍️ كتابة مسمى نوع مخصص بحرية":
        st.text_input("اكتب نوع المونتاج المخصص", value="تغطية خاصة", key="custom_mission_key")

with col_m2:
    st.text_input("اكتب تفاصيل الموضوع أو المناسبة", placeholder="اكتب اسم المناسبة أو الموقع أو البطولة...", key="quick_notes_key")

st.button("✨ توليد العناوين ونص التعليق تلقائياً حسب القالب المختار", on_click=handle_generate_copy)

c_txt1, c_txt2 = st.columns([3, 2])
with c_txt1:
    title_val = st.text_input("العنوان الرئيسي الكبير في البداية والشريط السفلي (حر التعديل)", key="report_title")
with c_txt2:
    subtitle_val = st.text_input("النص الفرعي أسفل الشريط (حر التعديل)", key="report_subtitle")

# ==============================================================================
# MAIN STEP 2: Diverse Calm Music Library + Dynamic TV Mixer + Custom Voiceover
# ==============================================================================
st.markdown('<div class="section-card"><b>2️⃣ المكساج الصوتي التلفزيوني الذكي + الموسيقى الهادئة + نص المذيع</b></div>', unsafe_allow_html=True)

audio_choice = st.radio(
    "اختر نمط الصوت والمكساج (في وضع المذيع + الموسيقى تنخفض الموسيقى وقت القراءة وترتفع بنعومة بعدها تلقائياً):",
    options=[
        "🎵 موسيقى هادئة من المكتبة المدمجة فقط (بدون مذيع — فخم للطبيعة والمناسبات)",
        "🎙️ مكساج تلفزيوني ذكي: قراءة المذيع + موسيقى خلفية ترتفع بنعومة بعد انتهاء الكلام",
        "🎙️ قراءة النص المكتوب بصوت المذيع فقط (بدون موسيقى)",
        "🎤 رفع تسجيل صوتي بصوتك من الجوال + مكساج موسيقى خلفية ذكي",
        "🔊 الصوت الأصلي للمقاطع + موسيقى خلفية هادئة خفيفة",
        "🔊 الصوت الأصلي للمقاطع فقط",
        "🔇 صامت تماماً",
    ],
    index=0 if identity_mode in ("tourism", "celebration") else 1,
)

if "موسيقى هادئة من المكتبة المدمجة فقط" in audio_choice:
    audio_mode = "music_only"
elif "مكساج تلفزيوني ذكي: قراءة المذيع" in audio_choice:
    audio_mode = "vo_with_music"
elif "قراءة النص المكتوب بصوت المذيع فقط" in audio_choice:
    audio_mode = "vo_only"
elif "رفع تسجيل صوتي بصوتك" in audio_choice:
    audio_mode = "custom_vo_with_music"
elif "الصوت الأصلي للمقاطع + موسيقى" in audio_choice:
    audio_mode = "original_with_music"
elif "الصوت الأصلي للمقاطع فقط" in audio_choice:
    audio_mode = "original"
else:
    audio_mode = "mute"

chosen_music_path = None
music_vol = 0.36

if audio_mode in ("music_only", "vo_with_music", "original_with_music", "custom_vo_with_music"):
    st.markdown("#### 🎼 اختر الموسيقى الهادئة واستمع إليها فوراً:")
    mus_c1, mus_c2, mus_c3 = st.columns([2, 1, 2])
    with mus_c1:
        selected_track_label = st.selectbox(
            "مكتبة الموسيقى المدمجة (5 مقطوعات استوديو جاهزة)",
            options=MUSIC_TRACK_NAMES,
            key="selected_music_key",
        )
        lib_track_path = MUSIC_LIBRARY[selected_track_label]
        if lib_track_path.exists():
            st.audio(str(lib_track_path), format="audio/mp3")
            chosen_music_path = str(lib_track_path)

    with mus_c2:
        music_vol_pct = st.slider("مستوى صوت الموسيقى (%)", min_value=8, max_value=85, value=38, step=2)
        music_vol = music_vol_pct / 100.0

    with mus_c3:
        uploaded_music = st.file_uploader(
            "أو ارفع موسيقى / شيلة خاصة من جهازك (MP3 / WAV / M4A) — اختياري",
            type=["mp3", "wav", "m4a", "aac", "ogg"],
            key="custom_music_uploader",
        )
        if uploaded_music is not None:
            ext_m = Path(uploaded_music.name).suffix.lower() or ".mp3"
            saved_m = WORK_ROOT / f"custom_music{ext_m}"
            saved_m.parent.mkdir(parents=True, exist_ok=True)
            saved_m.write_bytes(uploaded_music.getbuffer())
            chosen_music_path = str(saved_m)
            st.success(f"تم اختيار ملفك الصوتي: {uploaded_music.name}")

voice_name = "ar-OM-AbdullahNeural"
speech_rate_val = "+0%"
approved_vo_path = None

if audio_mode in ("vo_with_music", "vo_only"):
    st.markdown("#### 🎙️ كتابة النص الصوتي وتجربة صوت المذيع:")
    v_col1, v_col2 = st.columns([3, 2])
    with v_col1:
        top_bar_c1, top_bar_c2 = st.columns([3, 1])
        with top_bar_c1:
            st.markdown("**✍️ اكتب هنا أي نص تريده وسيقرأه المذيع بالصوت:**")
        with top_bar_c2:
            st.button("🧹 مسح النص للكتابة من الصفر", on_click=handle_clear_vo, use_container_width=True)

        script_val = st.text_area(
            "مربع كتابة نص التعليق الصوتي",
            key="voiceover_script",
            height=175,
            label_visibility="collapsed",
            placeholder="اكتب هنا النص الذي تريد من المذيع قراءته بالصوت...",
        )

    with v_col2:
        voice_label = st.selectbox(
            "اختر صوت المذيع",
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
        if st.button("🔊 سماع قراءة النص بصوت المذيع الآن", type="primary", use_container_width=True):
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
            st.success("🎧 استمع للتسجيل الجاهز (معتمد للفيديو):")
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

# ==============================================================================
# MAIN STEP 3: Upload Videos & Photos + Instant Live Studio Monitor Preview!
# ==============================================================================
st.markdown(
    '<div class="section-card"><b>3️⃣ رفع مقاطع الفيديو والصور + شاشة المعاينة الفورية للقالب والخط والفلتر</b></div>',
    unsafe_allow_html=True,
)

uploaded_media = st.file_uploader(
    "اختر مقاطع الفيديو والصور المراد دمجها",
    type=["mp4", "mov", "mkv", "avi", "webm", "m4v", "jpg", "jpeg", "png", "webp"],
    accept_multiple_files=True,
)

ordered_uploads = []
first_photo_bytes = None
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
        if first_photo_bytes is None and Path(uf.name).suffix.lower() in IMAGE_EXTS:
            first_photo_bytes = bytes(uf.getbuffer())

    if skipped_dups > 0:
        st.warning(f"تم استبعاد **{skipped_dups}** ملف مكرر (`Copy`) تلقائياً! الصافي: **{len(unique_files)}** مشهد.")
    else:
        st.info(f"تم إرفاق **{len(unique_files)}** مشهد جاهز للإخراج السينمائي.")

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

with st.expander("👁️ معاينة حية فورية لشكل شاشة البداية الملكية والخط المتصل والفلتر قبل بدء المونتاج", expanded=True):
    pv_intro, pv_scene = generate_live_studio_preview(
        orientation=orientation,
        title=title_val,
        subtitle=subtitle_val,
        date_str=report_date,
        department_name=st.session_state.get("dept_name", ""),
        corner_label=st.session_state.get("corner_label", ""),
        top_header_line1=st.session_state.get("hdr_line1", ""),
        top_header_line2=st.session_state.get("hdr_line2", ""),
        custom_logo_path=active_logo_path,
        use_saved_traffic_logo=use_saved_traffic,
        emblem_main_text=st.session_state.get("emblem_main", "تغطية"),
        emblem_sub_text=st.session_state.get("emblem_sub", "إعلامية"),
        theme_key=theme_key,
        layout_style=layout_style,
        color_grade_key=color_grade_key,
        show_logo=show_logo,
        show_lower_third=show_lower_third,
        font_scale=font_scale,
        font_family_key=font_family_key,
        custom_font_path=custom_font_file_path,
        sample_image_bytes=first_photo_bytes,
    )
    pcol1, pcol2 = st.columns(2)
    with pcol1:
        st.caption("👑 معاينة شاشة البداية الملكية (زخارف الزوايا وهالة الإضاءة والخط المتصل):")
        st.image(pv_intro, use_container_width=True)
    with pcol2:
        st.caption("🎬 معاينة شكل الشريط والفلتر السينمائي وشريط التقدم الذهبي على المشهد:")
        st.image(pv_scene, use_container_width=True)

# ==============================================================================
# MAIN STEP 4: Resolution Selection (Up to 8K Ultra HD) & Render / Download
# ==============================================================================
st.markdown('<div class="section-card"><b>4️⃣ اختيار جودة ودقة الفيديو (حتى 8K Ultra HD) وبدء الإخراج والتحميل المباشر</b></div>', unsafe_allow_html=True)

chosen_res_main = st.selectbox(
    "🎞️ اختر جودة ودقة الفيديو النهائية قبل الإنتاج (من HD 720p حتى 8K Ultra HD):",
    options=RES_LABEL_LIST,
    key="res_main_key",
    on_change=_sync_res_from_main,
)
resolution_key = RESOLUTION_LABELS[chosen_res_main]
target_w, target_h = RESOLUTION_PROFILES[resolution_key][orientation]

if resolution_key in ("uhd_4k", "uhd_8k"):
    if os.path.exists("/mount/src"):
        st.warning("💡 لإنتاج 4K و 8K الفعليين استخدم البرنامج على جهازك الكمبيوتر (localhost:8501)؛ في الرابط السحابي المجاني سيتم التصدير بدقة 2K QHD لحماية ذاكرة السيرفر.")
    else:
        st.info(
            f"👑 وضع الدقة الفائقة مفعّل على جهازك ({target_w}×{target_h} بكسل) — مثالي للشاشات العملاقة والكمبيوتر واليوتيوب والأرشفة (ملاحظة: لإرسال المقطع عبر الواتساب يُنصح باختيار Full HD 1080p)."
        )

if st.button(f"👑 بدء الإخراج السينمائي الفاخر وإنتاج الفيديو الآن ({target_w}×{target_h})", type="primary", disabled=(len(ordered_uploads) == 0)):
    prog_bar = st.progress(0.0, text="جاري تشغيل الاستوديو الملكي...")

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
        res_tag = resolution_key.replace("fhd_whatsapp", "1080p").replace("fhd_pro", "1080p_pro").replace("uhd_", "").replace("qhd_", "").replace("hd_", "")
        final_filename = f"luxury_montage_{res_tag}_{safe_date}_{ts_suffix}.mp4"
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
            layout_style=layout_style,
            color_grade_key=color_grade_key,
            auto_hide_lower_third=auto_hide_lt,
            show_progress_bar=show_progress_bar,
            resolution_key=resolution_key,
            audio_mode=audio_mode,
            voiceover_text=st.session_state.get("voiceover_script", ""),
            voice_name=voice_name,
            speech_rate=speech_rate_val,
            pregenerated_vo_path=approved_vo_path,
            music_volume=music_vol,
            selected_music_path=chosen_music_path,
            enable_transitions=enable_transitions,
            font_scale=font_scale,
            font_family_key=font_family_key,
            custom_font_path=custom_font_file_path,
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
    dl_name = st.session_state.get("last_rendered_name", "luxury_montage.mp4")
    meta = st.session_state.get("last_rendered_meta", {})
    file_size_mb = os.path.getsize(mp4_path) / (1024 * 1024)

    st.success(
        f"✅ اكتمل الإخراج السينمائي الفاخر بدقة ({meta.get('width', '')}×{meta.get('height', '')})! (المشاهد: {meta.get('scenes_count', '-')} • المدة: {meta.get('duration', 0):.1f} ثانية • الحجم: {file_size_mb:.1f} MB)"
    )

    if st.session_state.get("last_desktop_copy"):
        st.info(f"💻 تم حفظ نسخة مباشرة على سطح المكتب تلقائياً في:\n`{st.session_state['last_desktop_copy']}`")

    with open(mp4_path, "rb") as f_stream:
        st.download_button(
            label=f"⬇️ تحميل الفيديو الفاخر ({meta.get('width', '')}×{meta.get('height', '')} — {file_size_mb:.1f} MB)",
            data=f_stream,
            file_name=dl_name,
            mime="video/mp4",
            type="primary",
            use_container_width=True,
        )

    if file_size_mb <= 90 and int(meta.get("width", 1080)) <= 2560 and int(meta.get("height", 1920)) <= 2560:
        prev_col1, prev_col2, prev_col3 = st.columns([1, 2, 1])
        with prev_col2:
            st.video(mp4_path)
    else:
        st.caption("تم إنتاج الفيديو بدقة فائقة — اضغط زر التحميل أعلاه لحفظه مباشرة في جهازك أو مشاهدته بمشغل سطح المكتب.")
