import datetime
import os
import tempfile
from pathlib import Path

import streamlit as st

from montage_engine import (
    BASE_DIR,
    build_official_montage,
    generate_smart_official_copy,
    get_ffmpeg_path,
    probe_media_with_ffmpeg,
)

st.set_page_config(
    page_title="منظومة المونتاج الرسمي — مرور العارضة",
    page_icon="🚓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Full RTL Official Styling
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@500;700;800&display=swap');
    html, body, [class*="css"] {
        font-family: 'Cairo', sans-serif !important;
        direction: rtl;
        text-align: right;
    }
    .stApp {
        direction: rtl;
    }
    .official-header {
        background: linear-gradient(135deg, #083d25 0%, #0d5c3a 100%);
        border: 2px solid #c5a059;
        border-radius: 16px;
        padding: 22px 26px;
        color: #ffffff;
        margin-bottom: 20px;
        box-shadow: 0 6px 20px rgba(8, 61, 37, 0.16);
    }
    .official-header h1 {
        color: #ffffff !important;
        font-size: 1.65rem !important;
        font-weight: 800 !important;
        margin: 0 0 6px 0 !important;
    }
    .official-header p {
        color: #e2c88c !important;
        font-size: 0.98rem !important;
        margin: 0 !important;
        font-weight: 600;
    }
    .section-card {
        background: #ffffff;
        border: 1px solid #dce5df;
        border-right: 5px solid #0b4f32;
        border-radius: 12px;
        padding: 14px 18px;
        margin-bottom: 14px;
    }
    .stButton > button[kind="primary"] {
        background-color: #0b4f32 !important;
        border-color: #c5a059 !important;
        color: #ffffff !important;
        font-weight: 700 !important;
        padding: 0.65rem 1.2rem !important;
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

st.markdown(
    """
    <div class="official-header">
        <p>المملكة العربية السعودية • وزارة الداخلية • الأمن العام • مرور منطقة جازان</p>
        <h1>منظومة المونتاج والتوثيق المرئي الرسمي — قسم مرور محافظة العارضة</h1>
    </div>
    """,
    unsafe_allow_html=True,
)

# Initialize default session state
today_str = datetime.date.today().strftime("%Y/%m/%d")
if "report_title" not in st.session_state:
    st.session_state.report_title = "تقرير ميداني | جهود الضبط والسلامة المرورية بمحافظة العارضة"
if "report_subtitle" not in st.session_state:
    st.session_state.report_subtitle = "قسم مرور محافظة العارضة • المتابعة الميدانية المستمرة"
if "voiceover_script" not in st.session_state:
    st.session_state.voiceover_script = (
        f"توثيق ميداني صادر عن قسم مرور محافظة العارضة بمرور منطقة جازان بتاريخ {today_str}، "
        "يستعرض جهود الفرق الميدانية في تعزيز الانضباط والسلامة المرورية."
    )

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

# Sidebar: Logo & Output Settings
with st.sidebar:
    st.markdown("### ⚙️ إعدادات الهوية والإخراج")
    dept_name = st.text_input("مسمى الجهة في الديباجة", value="قسم مرور محافظة العارضة")
    report_date = st.text_input("تاريخ التقرير", value=today_str)

    st.markdown("#### 🛡️ شعار المرور الرسمي")
    saved_logo = None
    for candidate in ("traffic_logo.png", "traffic_logo.jpg", "traffic_logo.jpeg", "logo.png", "logo.jpeg"):
        p = BASE_DIR / candidate
        if p.exists():
            saved_logo = str(p)
            break

    uploaded_logo = st.file_uploader(
        "ارفع شعار المرور (PNG أو JPG) — اختياري",
        type=["png", "jpg", "jpeg", "webp"],
        key="logo_uploader",
    )
    save_logo_permanently = st.checkbox("حفظ الشعار المرفوع تلقائياً للمرات القادمة", value=True)

    active_logo_path = saved_logo
    if uploaded_logo is not None:
        target_logo = BASE_DIR / "traffic_logo.png"
        if save_logo_permanently:
            target_logo.write_bytes(uploaded_logo.getvalue())
            active_logo_path = str(target_logo)
        else:
            tmp_logo = Path(tempfile.gettempdir()) / f"temp_logo_{uploaded_logo.name}"
            tmp_logo.write_bytes(uploaded_logo.getvalue())
            active_logo_path = str(tmp_logo)

    if active_logo_path and os.path.exists(active_logo_path):
        st.success("تم تفعيل الشعار الرسمي المخصص")
    else:
        st.info("سيتم استخدام الشعار الدرعي الرسمي الافتراضي (يمكنك رفع شعارك أعلاه)")

    st.markdown("#### 📐 مقاس التصدير وعناصر الشاشة")
    orientation_label = st.radio(
        "مقاس الفيديو النهائي",
        options=[
            "طولي رسمي للجوال والواتساب (1080×1920 Full HD)",
            "عرضي رسمي للشاشات والعروض (1920×1080 Full HD)",
        ],
        index=0,
    )
    orientation = "portrait" if "طولي" in orientation_label else "landscape"

    photo_sec = st.slider("مدة عرض كل صورة ثابتة (بالثواني)", min_value=2, max_value=10, value=4)
    st.caption("ملاحظة: مقاطع الفيديو تُدمج بكامل مدتها الأصلية 100% دون أي قص.")

    include_intro = st.checkbox("إضافة ديباجة افتتاحية رسمية (3.5 ثانية)", value=True)
    include_outro = st.checkbox("إضافة شاشة خاتمة رسمية (3 ثوانٍ)", value=True)
    show_logo = st.checkbox("تثبيت شعار المرور في الزاوية طوال العرض", value=True)
    show_lower_third = st.checkbox("إظهار الشريط السفلي الرسمي بالعنوان والتاريخ", value=True)
    show_scene_numbers = st.checkbox("ترقيم المشاهد تلقائياً (مشهد 1 من ...)", value=True)

# Main Area Step 1: Smart Official Phrasing
st.markdown('<div class="section-card"><b>1️⃣ الصياغة الرسمية الذكية للتقرير (بالذكاء الاصطناعي)</b></div>', unsafe_allow_html=True)

col_m1, col_m2 = st.columns([1, 2])
with col_m1:
    mission_type = st.selectbox(
        "نوع المهمة الميدانية",
        options=[
            "حملة ميدانية مرورية",
            "تنظيم وتسهيل حركة السير",
            "مباشرة حادث مروري",
            "رصد وضبط مخالفات",
            "إزالة مركبات مهملة وتالفة",
            "تقرير ميداني عام",
        ],
    )
with col_m2:
    quick_notes = st.text_input(
        "اكتب رؤوس أقلام سريعة عن الموقع أو الحملة (اختياري)",
        placeholder="مثال: ضبط الدراجات النارية المخالفة بمثلث العارضة والشارع العام",
    )

gemini_key = ""
try:
    gemini_key = st.secrets.get("GEMINI_API_KEY", "")
except Exception:
    gemini_key = ""

if st.button("✨ توليد الصياغة الرسمية تلقائياً"):
    generated = generate_smart_official_copy(
        mission_type=mission_type,
        raw_notes=quick_notes,
        date_str=report_date,
        gemini_api_key=gemini_key,
    )
    st.session_state.report_title = generated["title"]
    st.session_state.report_subtitle = generated["subtitle"]
    st.session_state.voiceover_script = generated["voiceover"]
    st.toast("تم تحديث النصوص بالصياغة الرسمية المعتمدة!", icon="✅")

c_txt1, c_txt2 = st.columns(2)
with c_txt1:
    title_val = st.text_input("العنوان الرسمي في الديباجة والشريط السفلي", key="report_title")
with c_txt2:
    subtitle_val = st.text_input("النص الفرعي أسفل الشريط الرسمي", key="report_subtitle")

# Step 2: Audio Mode
st.markdown('<div class="section-card"><b>2️⃣ إعدادات الصوت والتعليق الرسمي</b></div>', unsafe_allow_html=True)
audio_choice = st.radio(
    "اختر طريقة معالجة الصوت في الفيديو الرسمي",
    options=[
        "كتم صوت الشارع والرياح نهائياً (تقرير رسمي صامت)",
        "تعليق صوتي عربي رسمي بالذكاء الاصطناعي (مع كتم ضوضاء الشارع)",
        "الإبقاء على الصوت الأصلي لمقاطع الفيديو",
    ],
    horizontal=True,
)

if "كتم صوت الشارع والرياح" in audio_choice:
    audio_mode = "mute"
elif "تعليق صوتي" in audio_choice:
    audio_mode = "ai_voiceover"
else:
    audio_mode = "original"

voice_name = "ar-SA-HamedNeural"
if audio_mode == "ai_voiceover":
    v_col1, v_col2 = st.columns([3, 1])
    with v_col1:
        st.text_area("نص التعليق الصوتي الرسمي (يمكنك تعديله)", key="voiceover_script", height=85)
    with v_col2:
        voice_label = st.selectbox(
            "نبرة المعلق الرسمي",
            options=["صوت رجالي سعودي رسمي (حامد)", "صوت نسائي سعودي رسمي (زارية)"],
        )
        voice_name = "ar-SA-HamedNeural" if "حامد" in voice_label else "ar-SA-ZariyahNeural"

# Step 3: Upload Videos & Photos
st.markdown(
    '<div class="section-card"><b>3️⃣ رفع مقاطع الفيديو والصور الميدانية (بجودتها ومدتها الكاملة)</b></div>',
    unsafe_allow_html=True,
)

uploaded_media = st.file_uploader(
    "اختر جميع مقاطع الفيديو والصور المراد دمجها في التقرير الرسمي",
    type=["mp4", "mov", "mkv", "avi", "webm", "m4v", "jpg", "jpeg", "png", "webp"],
    accept_multiple_files=True,
)

ordered_uploads = []
if uploaded_media:
    st.info(f"تم إرفاق **{len(uploaded_media)}** ملفات. يمكنك إعادة ترتيب تسلسل ظهورها في الفيديو من القائمة أدناه:")
    labels_map = {}
    default_labels = []
    for i, uf in enumerate(uploaded_media, start=1):
        ext = Path(uf.name).suffix.lower()
        kind_ar = "🎬 فيديو" if ext in VIDEO_EXTS else "🖼️ صورة"
        size_mb = len(uf.getvalue()) / (1024 * 1024)
        lbl = f"{i}. {kind_ar} — {uf.name} ({size_mb:.1f} MB)"
        labels_map[lbl] = uf
        default_labels.append(lbl)

    selected_order = st.multiselect(
        "ترتيب المشاهد (احذف أو أعد الإضافة لتغيير الترتيب)",
        options=default_labels,
        default=default_labels,
    )
    ordered_uploads = [labels_map[k] for k in selected_order]

# Step 4: Render & Download
st.markdown('<div class="section-card"><b>4️⃣ الإنتاج والمعاينة والتحميل المباشر للإدارة</b></div>', unsafe_allow_html=True)

if st.button("🎬 بدء المونتاج الرسمي وإنتاج الفيديو بجودة Full HD", type="primary", disabled=(len(ordered_uploads) == 0)):
    prog_bar = st.progress(0.0, text="جاري تحضير الملفات المؤقتة...")
    status_box = st.empty()

    try:
        out_dir = Path(tempfile.gettempdir()) / "aridah_montage_exports"
        out_dir.mkdir(exist_ok=True)
        safe_date = report_date.replace("/", "-").replace("\\", "-").replace(" ", "_")
        final_filename = f"تقرير_مرور_العارضة_{safe_date}.mp4"
        final_output_path = out_dir / final_filename

        with tempfile.TemporaryDirectory(prefix="aridah_uploads_") as up_tmp:
            media_items = []
            ffmpeg_exe = get_ffmpeg_path()

            for idx, uf in enumerate(ordered_uploads, start=1):
                ext = Path(uf.name).suffix.lower()
                saved_file = Path(up_tmp) / f"input_{idx:03d}{ext}"
                saved_file.write_bytes(uf.getvalue())
                kind = "video" if ext in VIDEO_EXTS else "image"
                media_items.append(
                    {
                        "path": str(saved_file),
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
                department_name=dept_name,
                audio_mode=audio_mode,
                voiceover_text=st.session_state.get("voiceover_script", ""),
                voice_name=voice_name,
                photo_duration=float(photo_sec),
                include_intro=include_intro,
                include_outro=include_outro,
                show_logo=show_logo,
                show_lower_third=show_lower_third,
                show_scene_numbers=show_scene_numbers,
                custom_logo_path=active_logo_path,
                progress_callback=update_ui,
            )

        st.session_state["last_rendered_mp4"] = str(final_output_path)
        st.session_state["last_rendered_name"] = final_filename
        st.session_state["last_rendered_meta"] = result
        st.success(
            f"✅ اكتمل إنتاج التقرير الرسمي بنجاح! إجمالي المدة: {result['duration']:.1f} ثانية — عدد المشاهد: {result['scenes_count']}"
        )
    except Exception as exc:
        st.error(f"حدث خطأ أثناء المعالجة: {exc}")

if "last_rendered_mp4" in st.session_state and os.path.exists(st.session_state["last_rendered_mp4"]):
    mp4_path = st.session_state["last_rendered_mp4"]
    dl_name = st.session_state.get("last_rendered_name", "aridah_report.mp4")

    with open(mp4_path, "rb") as f_vid:
        vid_bytes = f_vid.read()

    st.download_button(
        label="⬇️ تحميل الفيديو الرسمي الجاهز للإرسال للإدارة (MP4)",
        data=vid_bytes,
        file_name=dl_name,
        mime="video/mp4",
        type="primary",
        use_container_width=True,
    )

    prev_col1, prev_col2, prev_col3 = st.columns([1, 2, 1])
    with prev_col2:
        st.video(vid_bytes)
