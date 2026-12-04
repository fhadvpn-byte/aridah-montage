import datetime
import hashlib
import os
import shutil
from pathlib import Path

import streamlit as st

from montage_engine import (
    BASE_DIR,
    WORK_ROOT,
    build_official_montage,
    generate_smart_official_copy,
)

st.set_page_config(
    page_title="منظومة المونتاج الرسمي — مرور العارضة",
    page_icon="🚓",
    layout="wide",
    initial_sidebar_state="expanded",
)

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
        target_logo = BASE_DIR / "traffic_logo.png" if save_logo_permanently else WORK_ROOT / "temp_logo.png"
        target_logo.parent.mkdir(parents=True, exist_ok=True)
        target_logo.write_bytes(uploaded_logo.getbuffer())
        active_logo_path = str(target_logo)

    if active_logo_path and os.path.exists(active_logo_path):
        st.success("تم تفعيل الشعار الرسمي المخصص")
    else:
        st.info("سيتم استخدام الشعار الدرعي الرسمي الافتراضي")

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
    st.caption("مقاطع الفيديو تُدمج بكامل مدتها الأصلية 100% دون أي قص.")

    dedup_enabled = st.checkbox("استبعاد النسخ المكررة (- Copy) تلقائياً", value=True)
    include_intro = st.checkbox("إضافة ديباجة افتتاحية رسمية (3.5 ثانية)", value=True)
    include_outro = st.checkbox("إضافة شاشة خاتمة رسمية (3 ثوانٍ)", value=True)
    show_logo = st.checkbox("تثبيت شعار المرور في الزاوية طوال العرض", value=True)
    show_lower_third = st.checkbox("إظهار الشريط السفلي الرسمي بالعنوان والتاريخ", value=True)
    show_scene_numbers = st.checkbox("ترقيم المشاهد تلقائياً (مشهد 1 من ...)", value=True)

# Step 1: Smart Official Phrasing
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

# Step 3: Upload Videos & Photos (with Zero-Copy Deduplication!)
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
        st.warning(
            f"تم اكتشاف واستبعاد **{skipped_dups}** ملف مكرر (`Copy`) تلقائياً لمنع تكرار المشاهد وتسريع الإنتاج! الصافي الفعلي: **{len(unique_files)}** مشهد."
        )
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

# Step 4: Render & Download (RAM-Safe File Streaming + Automatic Desktop Copy on Windows!)
st.markdown('<div class="section-card"><b>4️⃣ الإنتاج والمعاينة والتحميل المباشر للإدارة</b></div>', unsafe_allow_html=True)

if st.button("🎬 بدء المونتاج الرسمي وإنتاج الفيديو بجودة Full HD", type="primary", disabled=(len(ordered_uploads) == 0)):
    prog_bar = st.progress(0.0, text="جاري بدء المحرك السريع...")

    try:
        exports_dir = WORK_ROOT / "exports"
        exports_dir.mkdir(parents=True, exist_ok=True)
        # Clean previous exports to keep container disk lean
        for old_f in exports_dir.glob("*.mp4"):
            try:
                old_f.unlink()
            except Exception:
                pass

        safe_date = report_date.replace("/", "-").replace("\\", "-").replace(" ", "_")
        ts_suffix = datetime.datetime.now().strftime("%H%M%S")
        final_filename = f"تقرير_مرور_العارضة_{safe_date}_{ts_suffix}.mp4"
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
            delete_inputs_after_encode=True,
            progress_callback=update_ui,
        )

        # If running locally on Windows PC, automatically save a copy directly on the user's Desktop!
        desktop_saved_path = ""
        if os.name == "nt":
            desktop_dir = Path.home() / "Desktop" / "تقارير_مرور_العارضة"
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
    dl_name = st.session_state.get("last_rendered_name", "aridah_report.mp4")
    meta = st.session_state.get("last_rendered_meta", {})
    file_size_mb = os.path.getsize(mp4_path) / (1024 * 1024)

    st.success(
        f"✅ اكتمل التقرير الرسمي بنجاح! (عدد المشاهد: {meta.get('scenes_count', '-')} • المدة الكاملة: {meta.get('duration', 0):.1f} ثانية • الحجم: {file_size_mb:.1f} MB)"
    )

    if st.session_state.get("last_desktop_copy"):
        st.info(f"💻 تم أيضاً حفظ نسخة مباشرة على سطح المكتب تلقائياً في:\n`{st.session_state['last_desktop_copy']}`")

    # Stream file handle directly to st.download_button (ZERO giant bytes allocation in Python RAM!)
    with open(mp4_path, "rb") as f_stream:
        st.download_button(
            label=f"⬇️ تحميل الفيديو الرسمي الجاهز للإرسال للإدارة ({file_size_mb:.1f} MB)",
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
        st.caption("تم إيقاف المعاينة المصغرة تلقائياً لأن حجم الفيديو كبير لحماية الذاكرة — اضغط زر التحميل أعلاه مباشرة.")
