import datetime
import hashlib
import os
import shutil
from pathlib import Path

import streamlit as st

from montage_engine import (
    BASE_DIR,
    DEFAULT_MUSIC_PATH,
    WORK_ROOT,
    build_official_montage,
    generate_arabic_voiceover,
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
    @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@600;700;800&display=swap');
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
        font-size: 1.7rem !important;
        font-weight: 800 !important;
        margin: 0 0 6px 0 !important;
    }
    .official-header p {
        color: #e2c88c !important;
        font-size: 1.02rem !important;
        margin: 0 !important;
        font-weight: 700;
    }
    .section-card {
        background: #ffffff;
        border: 1px solid #dce5df;
        border-right: 6px solid #0b4f32;
        border-radius: 12px;
        padding: 14px 18px;
        margin-bottom: 14px;
        font-size: 1.12rem;
    }
    textarea, input[type="text"] {
        font-family: 'Cairo', sans-serif !important;
        font-size: 1.22rem !important;
        font-weight: 700 !important;
        line-height: 1.8 !important;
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
        font-size: 1.12rem !important;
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
    st.session_state.report_title = "توثيق ميداني | جهود الضبط وتنظيم الحركة المرورية بمحافظة العارضة"
if "report_subtitle" not in st.session_state:
    st.session_state.report_subtitle = "مرور منطقة جازان • قسم مرور محافظة العارضة"
if "voiceover_script" not in st.session_state:
    st.session_state.voiceover_script = (
        "في إطار الجهود الميدانية المستمرة لمرور منطقة جازان، باشر قسم مرور محافظة العارضة خطته الميدانية لتنظيم وتسهيل الحركة المرورية. "
        "وشملت المهام انتشار الدوريات الرسمية في المحاور والمداخل الرئيسية لضمان انسيابية السير وسلامة مستخدمي الطريق. "
        "ويأتي ذلك امتداداً لحرص الإدارة العامة للمرور على تحقيق أعلى معايير السلامة المرورية في المحافظة."
    )

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}

VOICES_CATALOG = {
    "فهد — مذيع وثائقي فخم وسلس جداً (موصى به)": "ar-KW-FahedNeural",
    "عبدالله — مذيع إخباري رسمي رزين": "ar-OM-AbdullahNeural",
    "حامد — مذيع رسمي سعودي": "ar-SA-HamedNeural",
    "معاذ — مذيع تقارير تلفزيونية واضح": "ar-QA-MoazNeural",
    "حمدان — مذيع إعلامي هادئ": "ar-AE-HamdanNeural",
    "زارية — معلقة إخبارية رسمية": "ar-SA-ZariyahNeural",
}

SPEECH_RATES = {
    "طبيعي متزن (موصى به)": "+0%",
    "هادئ ورزين (-6%)": "-6%",
    "حيوي وسريع (+6%)": "+6%",
}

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

    st.markdown("#### 📐 مقاس الفيديو وحجم الخط")
    orientation_label = st.radio(
        "مقاس الفيديو النهائي",
        options=[
            "طولي رسمي للجوال والواتساب (1080×1920 Full HD)",
            "عرضي رسمي للشاشات والعروض (1920×1080 Full HD)",
        ],
        index=0,
    )
    orientation = "portrait" if "طولي" in orientation_label else "landscape"

    font_size_choice = st.select_slider(
        "حجم الخط والعناوين على الفيديو",
        options=["متوسط", "كبير وواضح (موصى به)", "ضخم جداً للجوال"],
        value="كبير وواضح (موصى به)",
    )
    font_scale_map = {
        "متوسط": 1.10,
        "كبير وواضح (موصى به)": 1.35,
        "ضخم جداً للجوال": 1.52,
    }
    font_scale = font_scale_map[font_size_choice]

    photo_sec = st.slider("مدة عرض كل صورة ثابتة (بالثواني)", min_value=2, max_value=10, value=4)

    enable_transitions = st.checkbox("تفعيل المؤثرات البصرية والصوتية الانتقالية بين المشاهد", value=True)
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
            "تغطية مشاركة مرورية في فعالية أو افتتاح رسمي",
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
        "اكتب موضوع التقرير أو اسم الموقع / الفعالية",
        placeholder="مثال: حفل افتتاح منتزه مطل العارضة",
    )

gemini_key = ""
try:
    gemini_key = st.secrets.get("GEMINI_API_KEY", "")
except Exception:
    gemini_key = ""

if st.button("✨ توليد الصياغة الرسمية المتكاملة تلقائياً"):
    generated = generate_smart_official_copy(
        mission_type=mission_type,
        raw_notes=quick_notes,
        date_str=report_date,
        gemini_api_key=gemini_key,
    )
    st.session_state.report_title = generated["title"]
    st.session_state.report_subtitle = generated["subtitle"]
    st.session_state.voiceover_script = generated["voiceover"]
    st.toast("تم توليد العناوين والنص الإعلامي الرسمي المتكامل!", icon="✅")

c_txt1, c_txt2 = st.columns([3, 2])
with c_txt1:
    title_val = st.text_input("العنوان الرسمي الكبير في الديباجة والشريط السفلي", key="report_title")
with c_txt2:
    subtitle_val = st.text_input("النص الفرعي أسفل الشريط الرسمي", key="report_subtitle")

# Step 2: Music, Sound Effects & Broadcast Voiceover with Instant Voice Preview!
st.markdown('<div class="section-card"><b>2️⃣ الموسيقى الرسمية والمؤثرات وتجربة صوت المذيع</b></div>', unsafe_allow_html=True)

audio_choice = st.radio(
    "اختر نمط الإخراج الصوتي للتقرير الرسمي",
    options=[
        "🎵 موسيقى رسمية فخمة + مؤثرات انتقال فقط (بدون تعليق صوتي — موصى به)",
        "🎙️ تعليق إخباري طبيعي سلس + موسيقى خلفية رسمية هادئة ومؤثرات",
        "🎙️ تعليق إخباري طبيعي سلس فقط (بدون موسيقى)",
        "🔊 الصوت الأصلي للمقاطع + موسيقى خلفية رسمية خفيفة",
        "🔇 صامت رسمي (كتم ضوضاء الشارع تماماً)",
    ],
    index=0,
)

if "موسيقى رسمية فخمة + مؤثرات انتقال فقط" in audio_choice:
    audio_mode = "music_only"
elif "تعليق إخباري طبيعي سلس + موسيقى" in audio_choice:
    audio_mode = "vo_with_music"
elif "تعليق إخباري طبيعي سلس فقط" in audio_choice:
    audio_mode = "vo_only"
elif "الصوت الأصلي للمقاطع" in audio_choice:
    audio_mode = "original_with_music"
else:
    audio_mode = "mute"

custom_music_path = None
music_vol = 0.35

if audio_mode in ("music_only", "vo_with_music", "original_with_music"):
    m_col1, m_col2 = st.columns([1, 2])
    with m_col1:
        music_vol_pct = st.slider("مستوى صوت الموسيقى الرسمية (%)", min_value=10, max_value=80, value=38, step=2)
        music_vol = music_vol_pct / 100.0
        if DEFAULT_MUSIC_PATH.exists():
            st.caption("🎼 استماع للموسيقى الرسمية المدمجة:")
            st.audio(str(DEFAULT_MUSIC_PATH))
    with m_col2:
        uploaded_music = st.file_uploader(
            "اختياري: ارفع ملف موسيقى أو شيلة رسمية خاصة بك (MP3 / WAV / M4A) لاستبدال الموسيقى الافتراضية",
            type=["mp3", "wav", "m4a", "aac", "ogg"],
            key="custom_music_uploader",
        )
        if uploaded_music is not None:
            ext_m = Path(uploaded_music.name).suffix.lower() or ".mp3"
            saved_m = WORK_ROOT / f"custom_music{ext_m}"
            saved_m.parent.mkdir(parents=True, exist_ok=True)
            saved_m.write_bytes(uploaded_music.getbuffer())
            custom_music_path = str(saved_m)
            st.success(f"تم تفعيل الملف الصوتي المرفوع: {uploaded_music.name}")

voice_name = "ar-KW-FahedNeural"
speech_rate_val = "+0%"
approved_vo_path = None

if audio_mode in ("vo_with_music", "vo_only"):
    v_col1, v_col2 = st.columns([3, 2])
    with v_col1:
        script_val = st.text_area(
            "نص التعليق الإخباري الرسمي (بخط كبير وواضح — يمكنك التعديل أو الإضافة بحرية)",
            key="voiceover_script",
            height=175,
        )
    with v_col2:
        voice_label = st.selectbox(
            "اختر صوت المذيع الإخباري",
            options=list(VOICES_CATALOG.keys()),
        )
        voice_name = VOICES_CATALOG[voice_label]

        rate_label = st.selectbox(
            "سرعة ونبرة الإلقاء",
            options=list(SPEECH_RATES.keys()),
        )
        speech_rate_val = SPEECH_RATES[rate_label]

        current_sig = hashlib.md5(f"{voice_name}|{speech_rate_val}|{script_val}".encode("utf-8")).hexdigest()[:12]
        preview_dir = WORK_ROOT / "vo_previews"
        preview_dir.mkdir(parents=True, exist_ok=True)
        preview_mp3 = preview_dir / f"vo_preview_{current_sig}.mp3"

        just_clicked_preview = False
        if st.button("🔊 سماع وتجربة صوت المذيع الآن قبل الاعتماد", use_container_width=True):
            with st.spinner("جاري تحضير صوت المذيع للمعاينة..."):
                ok = generate_arabic_voiceover(
                    text=script_val,
                    out_mp3=str(preview_mp3),
                    voice=voice_name,
                    speech_rate=speech_rate_val,
                )
                if ok:
                    st.session_state["last_vo_preview_sig"] = current_sig
                    st.session_state["last_vo_preview_path"] = str(preview_mp3)
                    just_clicked_preview = True
                else:
                    st.error("تعذر توليد الصوت حالياً — تأكد من وجود نص مكتوب واتصال الجهاز بالإنترنت.")

        if preview_mp3.exists() and preview_mp3.stat().st_size > 800:
            approved_vo_path = str(preview_mp3)
            st.success(f"🎧 عينة صوت ({voice_label.split('—')[0].strip()}) جاهزة — سيُعتمد هذا التسجيل في الفيديو:")
            st.audio(str(preview_mp3), format="audio/mp3", autoplay=just_clicked_preview)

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
            f"تم اكتشاف واستبعاد **{skipped_dups}** ملف مكرر (`Copy`) تلقائياً لمنع تكرار المشاهد! الصافي الفعلي: **{len(unique_files)}** مشهد."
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

# Step 4: Render & Download
st.markdown('<div class="section-card"><b>4️⃣ الإنتاج والمعاينة والتحميل المباشر للإدارة</b></div>', unsafe_allow_html=True)

if st.button("🎬 بدء المونتاج الرسمي بالموسيقى والمؤثرات بجودة Full HD", type="primary", disabled=(len(ordered_uploads) == 0)):
    prog_bar = st.progress(0.0, text="جاري بدء المحرك السريع...")

    try:
        exports_dir = WORK_ROOT / "exports"
        exports_dir.mkdir(parents=True, exist_ok=True)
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
