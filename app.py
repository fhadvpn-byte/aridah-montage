import base64
import datetime
import hashlib
import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import streamlit as st
import streamlit.components.v1 as components

import montage_engine as _me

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
get_ffmpeg_path = _me.get_ffmpeg_path
inspect_mobile_or_pc_media = _me.inspect_mobile_or_pc_media
master_broadcast_voice_audio = _me.master_broadcast_voice_audio

_MOBILE_UPLOADER_DIR = BASE_DIR / "mobile_uploader"
_mobile_uploader = components.declare_component("mobile_uploader", path=str(_MOBILE_UPLOADER_DIR))

st.set_page_config(
    page_title="استوديو المونتاج الملكي الفاخر",
    page_icon="👑",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Mobile-First + Foldable + Desktop RTL CSS (Zero Sidebar, Safe Icons/Emojis, Full Touch Support)
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@600;700;800&display=swap');

    section[data-testid="stSidebar"],
    div[data-testid="collapsedControl"],
    button[data-testid="stBaseButton-headerNoPadding"] {
        display: none !important;
    }

    html, body, .stApp {
        direction: rtl;
        text-align: right;
        background-color: #f4f6f5;
    }

    .stApp p, .stApp h1, .stApp h2, .stApp h3, .stApp h4,
    .stApp label, .stApp input, .stApp textarea, .stApp button,
    .stMarkdown, div[data-baseweb="select"] {
        font-family: 'Cairo', 'Apple Color Emoji', 'Segoe UI Emoji', 'Noto Color Emoji', sans-serif !important;
    }

    .block-container {
        max-width: 1040px !important;
        padding-top: 1.0rem !important;
        padding-bottom: 3.5rem !important;
        padding-left: 1.0rem !important;
        padding-right: 1.0rem !important;
    }

    .studio-header {
        border: 2px solid #d4af37;
        border-radius: 16px;
        padding: 18px 22px;
        color: #ffffff;
        margin-bottom: 16px;
        box-shadow: 0 6px 20px rgba(0, 0, 0, 0.16);
    }
    .studio-header h1 {
        color: #ffffff !important;
        font-size: 1.55rem !important;
        font-weight: 800 !important;
        line-height: 1.45 !important;
        margin: 0 !important;
    }
    .studio-header p {
        color: #f6df9e !important;
        font-size: 0.95rem !important;
        margin: 0 0 6px 0 !important;
        font-weight: 700;
    }

    .section-card {
        background: #ffffff;
        border: 1px solid #d5e2da;
        border-right: 6px solid #0b4f32;
        border-radius: 14px;
        padding: 12px 16px;
        margin-top: 14px;
        margin-bottom: 12px;
        font-size: 1.08rem;
        font-weight: 800;
        color: #0b3522;
        display: flex;
        align-items: center;
        gap: 10px;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
    }

    .step-badge {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        min-width: 30px;
        height: 30px;
        border-radius: 50%;
        background: linear-gradient(135deg, #0b4f32 0%, #146b46 100%);
        border: 2px solid #d4af37;
        color: #ffffff;
        font-size: 0.95rem;
        font-weight: 800;
        flex-shrink: 0;
    }

    textarea, input[type="text"] {
        font-size: 1.08rem !important;
        font-weight: 700 !important;
        line-height: 1.75 !important;
        color: #0b2e1d !important;
        direction: rtl !important;
        text-align: right !important;
    }

    label p {
        font-size: 1.0rem !important;
        font-weight: 700 !important;
        color: #143323 !important;
    }

    .stButton > button[kind="primary"],
    .stDownloadButton > button[kind="primary"] {
        background: linear-gradient(135deg, #0b4f32 0%, #126842 100%) !important;
        border: 2px solid #d4af37 !important;
        color: #ffffff !important;
        font-weight: 800 !important;
        font-size: 1.12rem !important;
        min-height: 3.3rem !important;
        padding: 0.7rem 1.1rem !important;
        border-radius: 14px !important;
        width: 100% !important;
        box-shadow: 0 4px 14px rgba(11, 79, 50, 0.22) !important;
    }

    .stButton > button[kind="secondary"] {
        min-height: 2.85rem !important;
        border-radius: 12px !important;
        font-weight: 700 !important;
    }

    @media (max-width: 900px) {
        .block-container {
            padding-top: 0.65rem !important;
            padding-left: 0.65rem !important;
            padding-right: 0.65rem !important;
        }
        .studio-header {
            padding: 14px 15px !important;
            border-radius: 14px !important;
        }
        .studio-header h1 {
            font-size: 1.18rem !important;
        }
        .studio-header p {
            font-size: 0.85rem !important;
        }
        .section-card {
            font-size: 0.98rem !important;
            padding: 10px 12px !important;
        }
        div[data-testid="stHorizontalBlock"] {
            flex-direction: column !important;
            gap: 0.55rem !important;
        }
        div[data-testid="stHorizontalBlock"] > div[data-testid="column"],
        div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {
            width: 100% !important;
            flex: 1 1 100% !important;
            min-width: 100% !important;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _cleanup_old_baskets(max_age_sec: int = 10800) -> None:
    baskets_root = WORK_ROOT / "baskets"
    if not baskets_root.exists():
        return
    now = time.time()
    for d in baskets_root.iterdir():
        if d.is_dir():
            try:
                if now - d.stat().st_mtime > max_age_sec:
                    shutil.rmtree(d, ignore_errors=True)
            except Exception:
                pass


def _fast_disk_fingerprint(file_path: Path) -> str:
    size = file_path.stat().st_size
    h = hashlib.md5()
    h.update(str(size).encode("utf-8"))
    with open(file_path, "rb") as f:
        if size <= 196608:
            h.update(f.read())
        else:
            h.update(f.read(65536))
            f.seek(size // 2)
            h.update(f.read(65536))
            f.seek(max(0, size - 65536))
            h.update(f.read(65536))
    return h.hexdigest()


def _extract_audio_to_mp3(src_media_path: str, dst_mp3_path: str) -> bool:
    try:
        ff = get_ffmpeg_path()
        res = subprocess.run(
            [
                ff, "-y", "-i", src_media_path,
                "-vn", "-c:a", "libmp3lame", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                dst_mp3_path,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        return res.returncode == 0 and os.path.exists(dst_mp3_path) and os.path.getsize(dst_mp3_path) > 800
    except Exception:
        return False


def _ingest_chunked_media_payload(payload: object, dedup_enabled: bool = True) -> bool:
    """Assemble 2MB chunks from mobile_uploader component on disk (immune to mobile gallery WebSocket reconnects)."""
    if not isinstance(payload, dict) or "upload_id" not in payload or "data_b64" not in payload:
        return False

    upload_id = str(payload.get("upload_id", ""))
    chunk_idx = int(payload.get("chunk_index", 0))
    total_chunks = max(1, int(payload.get("total_chunks", 1)))
    chunk_key = f"{upload_id}:{chunk_idx}"

    if st.session_state.get("media_ack_token") == chunk_key:
        return False

    basket_dir = WORK_ROOT / "baskets" / st.session_state["basket_id"]
    basket_dir.mkdir(parents=True, exist_ok=True)
    part_file = basket_dir / f"part_{upload_id}.bin"

    if chunk_key not in st.session_state["media_written_chunks"]:
        raw_bytes = base64.b64decode(payload.get("data_b64", ""))
        mode = "wb" if chunk_idx == 0 else "ab"
        with open(part_file, mode) as out_f:
            out_f.write(raw_bytes)
        st.session_state["media_written_chunks"].add(chunk_key)

        if chunk_idx >= total_chunks - 1 and part_file.exists():
            raw_name = str(payload.get("file_name", "") or "mobile_video")
            mime_str = str(payload.get("mime_type", "") or "")
            f_size = part_file.stat().st_size

            fp = _fast_disk_fingerprint(part_file)
            if dedup_enabled and fp in st.session_state["basket_fingerprints"]:
                part_file.unlink(missing_ok=True)
                st.session_state["last_upload_notice"] = ("dup", raw_name)
            else:
                seq = len(st.session_state["scene_basket"]) + 1
                orig_ext = Path(raw_name).suffix.lower()
                staged_raw = basket_dir / f"item_{seq:03d}_{uuid.uuid4().hex[:6]}{orig_ext}"
                os.replace(part_file, staged_raw)

                kind, final_staged_path = inspect_mobile_or_pc_media(
                    str(staged_raw), orig_name=raw_name, mime_type=mime_str
                )
                if kind is None:
                    try:
                        os.remove(final_staged_path)
                    except Exception:
                        pass
                    st.session_state["last_upload_notice"] = ("unsupported", raw_name)
                else:
                    st.session_state["basket_fingerprints"].add(fp if dedup_enabled else f"{fp}_{uuid.uuid4().hex[:6]}")
                    clean_disp_name = raw_name if Path(raw_name).suffix else f"{raw_name}{Path(final_staged_path).suffix}"
                    st.session_state["scene_basket"].append(
                        {
                            "id": uuid.uuid4().hex[:8],
                            "path": final_staged_path,
                            "kind": kind,
                            "name": clean_disp_name,
                            "size_mb": f_size / (1024 * 1024),
                        }
                    )
                    st.session_state["last_upload_notice"] = ("ok", clean_disp_name)

    st.session_state["media_ack_token"] = chunk_key
    return True


def _ingest_chunked_audio_payload(payload: object, slot: str) -> bool:
    """Assemble custom music or custom voiceover uploaded via mobile_uploader (even extracts audio from MP4 videos!)."""
    if not isinstance(payload, dict) or "upload_id" not in payload or "data_b64" not in payload:
        return False

    upload_id = str(payload.get("upload_id", ""))
    chunk_idx = int(payload.get("chunk_index", 0))
    total_chunks = max(1, int(payload.get("total_chunks", 1)))
    chunk_key = f"{upload_id}:{chunk_idx}"
    ack_state_key = f"{slot}_ack_token"
    written_key = f"{slot}_written_chunks"

    if st.session_state.get(ack_state_key) == chunk_key:
        return False

    basket_dir = WORK_ROOT / "baskets" / st.session_state["basket_id"]
    basket_dir.mkdir(parents=True, exist_ok=True)
    part_file = basket_dir / f"audpart_{slot}_{upload_id}.bin"

    if chunk_key not in st.session_state[written_key]:
        raw_bytes = base64.b64decode(payload.get("data_b64", ""))
        mode = "wb" if chunk_idx == 0 else "ab"
        with open(part_file, mode) as out_f:
            out_f.write(raw_bytes)
        st.session_state[written_key].add(chunk_key)

        if chunk_idx >= total_chunks - 1 and part_file.exists():
            raw_name = str(payload.get("file_name", "") or "custom_audio")
            orig_ext = Path(raw_name).suffix.lower() or ".m4a"
            raw_saved = basket_dir / f"raw_{slot}{orig_ext}"
            os.replace(part_file, raw_saved)

            out_mp3 = basket_dir / f"ready_{slot}.mp3"
            if slot == "vo":
                ok = master_broadcast_voice_audio(str(raw_saved), str(out_mp3))
            else:
                ok = _extract_audio_to_mp3(str(raw_saved), str(out_mp3))
            raw_saved.unlink(missing_ok=True)

            if ok:
                st.session_state[f"{slot}_ready_path"] = str(out_mp3)
                st.session_state[f"{slot}_ready_name"] = raw_name

    st.session_state[ack_state_key] = chunk_key
    return True


@st.cache_data(max_entries=20, show_spinner=False)
def _cached_live_preview(
    orientation: str,
    title: str,
    subtitle: str,
    date_str: str,
    department_name: str,
    corner_label: str,
    top_header_line1: str,
    top_header_line2: str,
    custom_logo_path: Optional[str],
    use_saved_traffic_logo: bool,
    emblem_main_text: str,
    emblem_sub_text: str,
    theme_key: str,
    layout_style: str,
    color_grade_key: str,
    show_logo: bool,
    show_lower_third: bool,
    font_scale: float,
    font_family_key: str,
    custom_font_path: Optional[str],
    sample_image_path: Optional[str],
) -> Tuple[bytes, bytes]:
    import io

    sample_bytes = None
    if sample_image_path and os.path.exists(sample_image_path):
        try:
            sample_bytes = Path(sample_image_path).read_bytes()
        except Exception:
            sample_bytes = None

    pv_intro, pv_scene = generate_live_studio_preview(
        orientation=orientation,
        title=title,
        subtitle=subtitle,
        date_str=date_str,
        department_name=department_name,
        corner_label=corner_label,
        top_header_line1=top_header_line1,
        top_header_line2=top_header_line2,
        custom_logo_path=custom_logo_path,
        use_saved_traffic_logo=use_saved_traffic_logo,
        emblem_main_text=emblem_main_text,
        emblem_sub_text=emblem_sub_text,
        theme_key=theme_key,
        layout_style=layout_style,
        color_grade_key=color_grade_key,
        show_logo=show_logo,
        show_lower_third=show_lower_third,
        font_scale=font_scale,
        font_family_key=font_family_key,
        custom_font_path=custom_font_path,
        sample_image_bytes=sample_bytes,
    )
    b1, b2 = io.BytesIO(), io.BytesIO()
    pv_intro.save(b1, format="JPEG", quality=90)
    pv_scene.save(b2, format="JPEG", quality=90)
    return b1.getvalue(), b2.getvalue()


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
    "📱 طولي للجوال والواتساب والسناب (9:16)",
    "🖥️ عرضي للشاشات واليوتيوب والعروض (16:9)",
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


if "basket_id" not in st.session_state:
    _cleanup_old_baskets()
    st.session_state["basket_id"] = uuid.uuid4().hex[:12]
if "scene_basket" not in st.session_state:
    st.session_state["scene_basket"] = []
if "basket_fingerprints" not in st.session_state:
    st.session_state["basket_fingerprints"] = set()
if "uploader_gen" not in st.session_state:
    st.session_state["uploader_gen"] = 1
if "media_ack_token" not in st.session_state:
    st.session_state["media_ack_token"] = ""
if "media_written_chunks" not in st.session_state:
    st.session_state["media_written_chunks"] = set()
if "mus_ack_token" not in st.session_state:
    st.session_state["mus_ack_token"] = ""
if "mus_written_chunks" not in st.session_state:
    st.session_state["mus_written_chunks"] = set()
if "vo_ack_token" not in st.session_state:
    st.session_state["vo_ack_token"] = ""
if "vo_written_chunks" not in st.session_state:
    st.session_state["vo_written_chunks"] = set()

if "identity_preset_choice" not in st.session_state:
    st.session_state["identity_preset_choice"] = "🏞️ طبيعة وأمطار — جبال ومتنزهات الحُرَّث وجازان"
    apply_identity_preset()

if "report_date_val" not in st.session_state:
    st.session_state["report_date_val"] = today_str

if "res_main_key" not in st.session_state:
    st.session_state["res_main_key"] = RES_LABEL_LIST[1]


def handle_clear_basket() -> None:
    b_dir = WORK_ROOT / "baskets" / st.session_state["basket_id"]
    if b_dir.exists():
        for f in b_dir.glob("item_*"):
            f.unlink(missing_ok=True)
    st.session_state["scene_basket"] = []
    st.session_state["basket_fingerprints"] = set()
    st.session_state["uploader_gen"] += 1
    st.session_state["last_upload_notice"] = None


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
# Dynamic Royal Studio Header Banner
# ==============================================================================
active_preset = IDENTITY_PRESETS[st.session_state["identity_preset_choice"]]
identity_mode = active_preset["mode"]

header_sub_display = " • ".join(
    [x for x in [st.session_state.get("hdr_line1", ""), st.session_state.get("hdr_line2", "")] if x.strip()]
) or "الإصدار الملكي الفاخر للجوال والكمبيوتر"
header_main_display = st.session_state.get("dept_name", "") or "استوديو المونتاج الملكي"

st.markdown(
    f"""
    <div class="studio-header" style="background: {active_preset['banner_bg']};">
        <p>{header_sub_display}</p>
        <h1>👑 استوديو المونتاج الملكي — {header_main_display}</h1>
    </div>
    """,
    unsafe_allow_html=True,
)

# ==============================================================================
# STEP 1: Template, Orientation, Video Quality (Up to 8K) & Optional Design Drawer
# ==============================================================================
st.markdown(
    '<div class="section-card"><span class="step-badge">1</span><span>القالب والهوية وجودة الفيديو (من 720p حتى 8K Ultra HD)</span></div>',
    unsafe_allow_html=True,
)

st.selectbox(
    "🎭 اختر القالب المناسب لموضوعك (يضبط الألوان والخط والموسيقى تلقائياً):",
    options=list(IDENTITY_PRESETS.keys()),
    key="identity_preset_choice",
    on_change=apply_identity_preset,
)
active_preset = IDENTITY_PRESETS[st.session_state["identity_preset_choice"]]
identity_mode = active_preset["mode"]

top_c1, top_c2 = st.columns(2)
with top_c1:
    orientation_label = st.selectbox(
        "📐 اتجاه أبعاد الشاشة",
        options=ORIENTATION_OPTIONS,
        index=0,
    )
    orientation = "portrait" if "طولي" in orientation_label else "landscape"

with top_c2:
    chosen_res_main = st.selectbox(
        "🎞️ جودة ودقة الفيديو النهائية",
        options=RES_LABEL_LIST,
        key="res_main_key",
    )
    resolution_key = RESOLUTION_LABELS[chosen_res_main]

target_w, target_h = RESOLUTION_PROFILES[resolution_key][orientation]
if resolution_key in ("uhd_4k", "uhd_8k"):
    if os.path.exists("/mount/src"):
        st.warning("💡 لإنتاج 4K و 8K الفعليين شغّل البرنامج على جهازك الكمبيوتر؛ في الرابط السحابي المجاني يتم التصدير بدقة 2K QHD لحماية الذاكرة.")
    else:
        st.info(f"👑 وضع الدقة الفائقة مفعّل ({target_w}×{target_h}) — للشاشات العملاقة والكمبيوتر (وللواتساب والجوال اختر Full HD 1080p).")

with st.expander("🎨 تخصيص الخط العربي الفاخر • الألوان • الفلتر السينمائي • الشعار • الترويسة والخاتمة", expanded=False):
    d_c1, d_c2 = st.columns(2)
    with d_c1:
        chosen_font_label = st.selectbox(
            "🖋️ نوع الخط العربي الفاخر على الفيديو",
            options=list(FONT_FAMILY_LABELS.keys()),
            key="font_label_key",
        )
        font_family_key = FONT_FAMILY_LABELS[chosen_font_label]

        chosen_layout_label = st.selectbox(
            "📺 ستايل الشريط السفلي والبطاقة",
            options=list(LAYOUT_STYLES.keys()),
            key="layout_label_key",
        )
        layout_style = LAYOUT_STYLES[chosen_layout_label]

    with d_c2:
        chosen_theme_label = st.selectbox(
            "🎨 ثيم الألوان الملكية",
            options=list(THEME_LABELS.keys()),
            key="theme_label_key",
        )
        theme_key = THEME_LABELS[chosen_theme_label]

        chosen_grade_label = st.selectbox(
            "🎬 الفلتر اللوني لتحسين تصوير الجوال",
            options=list(COLOR_GRADE_LABELS.keys()),
            key="grade_label_key",
        )
        color_grade_key = COLOR_GRADE_LABELS[chosen_grade_label]

    custom_font_file_path = None
    up_font = st.file_uploader(
        "اختياري: ارفع خطاً عربياً خاصاً من جهازك (TTF / OTF)",
        type=None,
        key="custom_font_uploader",
    )
    if up_font is not None and Path(up_font.name).suffix.lower() in (".ttf", ".otf"):
        saved_font = WORK_ROOT / f"user_font_{up_font.name}"
        saved_font.parent.mkdir(parents=True, exist_ok=True)
        saved_font.write_bytes(up_font.getbuffer())
        custom_font_file_path = str(saved_font)
        st.success(f"تم تفعيل خطك الخاص: {up_font.name}")

    d_c3, d_c4 = st.columns(2)
    with d_c3:
        lt_behavior = st.selectbox(
            "حركة ظهور الشريط السفلي على المشاهد",
            options=[
                "📌 ثابت طوال الفيديو (توثيق مستمر)",
                "✨ ظهور سينمائي ذكي (يظهر بنعومة ثم يفسح الشاشة للمشهد)",
            ],
            key="lt_behavior_key",
        )
        auto_hide_lt = "ظهور سينمائي ذكي" in lt_behavior

        font_size_choice = st.selectbox(
            "حجم الخط والعناوين على الفيديو",
            options=["متوسط", "كبير وواضح (موصى به)", "ضخم جداً للجوال"],
            index=1,
        )
        font_scale = {"متوسط": 1.10, "كبير وواضح (موصى به)": 1.35, "ضخم جداً للجوال": 1.52}[font_size_choice]

    with d_c4:
        photo_sec = st.slider("مدة عرض كل صورة ثابتة (ثوانٍ)", min_value=2, max_value=10, value=4)
        report_date = st.text_input("التاريخ الظاهر على الفيديو (امسحه لإخفائه)", key="report_date_val")

    chk1, chk2 = st.columns(2)
    with chk1:
        include_intro = st.checkbox("شاشة بداية ملكية بهالة إضاءة وزخارف (3.5 ثانية)", value=True)
        include_outro = st.checkbox("شاشة خاتمة ملكية ببرواز توقيع فخم (3 ثوانٍ)", value=True)
        show_lower_third = st.checkbox("إظهار الشريط السفلي بالعنوان", value=True)
    with chk2:
        show_progress_bar = st.checkbox("شريط التقدم الذهبي المتحرك أسفل الفيديو", value=True)
        enable_transitions = st.checkbox("حركة كاميرا رباعية ومؤثرات انتقالية", value=True)
        show_scene_numbers = st.checkbox("ترقيم المشاهد تلقائياً", value=(identity_mode == "traffic"))

    st.markdown("**🛡️ خيارات الشعار والترويسة والخاتمة:**")
    saved_traffic_logo = None
    for candidate in ("traffic_logo.png", "traffic_logo.jpg", "traffic_logo.jpeg", "logo.png", "logo.jpeg"):
        p = BASE_DIR / candidate
        if p.exists():
            saved_traffic_logo = str(p)
            break

    logo_mode_options = (
        ["شعار المرور المحفوظ", "رفع شعار آخر", "بدون شعار"]
        if identity_mode == "traffic"
        else ["شعار نصي أنيق (بدون شعار المرور)", "رفع شعار خاص للقناة أو المناسبة", "بدون شعار"]
    )
    logo_mode = st.selectbox("خيار الشعار في الزاوية والبداية", options=logo_mode_options, index=0)

    active_logo_path = None
    use_saved_traffic = False
    show_logo = True

    if logo_mode == "بدون شعار":
        show_logo = False
    elif logo_mode == "شعار المرور المحفوظ":
        use_saved_traffic = True
        active_logo_path = saved_traffic_logo
        up_tr = st.file_uploader("تحديث شعار المرور (اختياري)", type=None, key="tr_logo_up")
        if up_tr is not None:
            t_path = BASE_DIR / "traffic_logo.png"
            t_path.write_bytes(up_tr.getbuffer())
            active_logo_path = str(t_path)
    elif "رفع شعار" in logo_mode:
        up_custom = st.file_uploader("ارفع شعار القناة أو المناسبة (صورة PNG / JPG)", type=None, key="custom_logo_up")
        if up_custom is not None:
            c_path = WORK_ROOT / "custom_project_logo.png"
            c_path.parent.mkdir(parents=True, exist_ok=True)
            c_path.write_bytes(up_custom.getbuffer())
            active_logo_path = str(c_path)
            st.success("تم تفعيل الشعار المرفوع")
    else:
        em_c1, em_c2 = st.columns(2)
        with em_c1:
            st.text_input("كلمة الشعار 1", key="emblem_main")
        with em_c2:
            st.text_input("كلمة الشعار 2", key="emblem_sub")

    tx_c1, tx_c2 = st.columns(2)
    with tx_c1:
        st.text_input("السطر العلوي الأول (شاشة البداية)", key="hdr_line1")
        st.text_input("السطر العلوي الثاني (شاشة البداية)", key="hdr_line2")
        st.text_input("اسم الجهة / القناة (في الشارة الذهبية)", key="dept_name")
        st.text_input("الاسم المختصر في الزاوية العلوية", key="corner_label")
    with tx_c2:
        st.text_input("عبارة الخاتمة الرئيسية", key="outro_main")
        st.text_input("توقيع المعد / الممنتج في برواز الخاتمة", key="outro_sub")
        st.text_input("عبارة ختامية سفلية (اختياري)", key="outro_motto")

# ==============================================================================
# STEP 2: Reconnect-Proof Mobile Chunked Video & Photo Uploader + Scene Basket
# ==============================================================================
st.markdown(
    '<div class="section-card"><span class="step-badge">2</span><span>رفع مقاطع الفيديو والصور للمونتاج (متوافق 100% مع معرض الجوال)</span></div>',
    unsafe_allow_html=True,
)

dedup_enabled = st.checkbox("استبعاد المقاطع والصور المكررة تلقائياً", value=True)

# Pre-ingest chunk from session_state before rendering component so ack_token returns in a single round-trip!
_ingest_chunked_media_payload(st.session_state.get("mob_media_uploader_key"), dedup_enabled=dedup_enabled)

mob_media_val = _mobile_uploader(
    mode="media",
    title="🎬 إرفاق مقاطع الفيديو والصور للمونتاج",
    subtitle="يعمل بثبات تام على جوالات هونر وسامسونج وآيفون حتى لو انقطع الاتصال لحظة فتح المعرض",
    btn_label="📱 اضغط هنا لاختيار الفيديو والصور من استوديو الجوال",
    ack_token=st.session_state["media_ack_token"],
    reset_counter=st.session_state["uploader_gen"],
    key="mob_media_uploader_key",
)

if _ingest_chunked_media_payload(mob_media_val, dedup_enabled=dedup_enabled):
    st.rerun()

notice = st.session_state.get("last_upload_notice")
if notice:
    n_kind, n_name = notice
    if n_kind == "dup":
        st.info(f"ℹ️ تم تجاهل الملف المكرر تلقائياً: {n_name}")
    elif n_kind == "unsupported":
        st.warning(f"⚠️ الملف غير مدعوم كمشهد فيديو أو صورة: {n_name}")

st.session_state["scene_basket"] = [
    it for it in st.session_state["scene_basket"] if os.path.exists(str(it["path"]))
]
basket_items: List[Dict[str, object]] = st.session_state["scene_basket"]

ordered_basket_items: List[Dict[str, object]] = []
first_photo_path: Optional[str] = None

if basket_items:
    vid_cnt = sum(1 for x in basket_items if x["kind"] == "video")
    img_cnt = sum(1 for x in basket_items if x["kind"] == "image")
    st.success(
        f"✅ المشاهد الجاهزة الآن في سلة المونتاج: **{len(basket_items)}** مشهد ({vid_cnt} فيديو • {img_cnt} صورة)"
    )

    labels_map: Dict[str, Dict[str, object]] = {}
    default_labels: List[str] = []
    for idx_b, item_b in enumerate(basket_items, start=1):
        icon_b = "🎬 فيديو" if item_b["kind"] == "video" else "🖼️ صورة"
        lbl_b = f"{idx_b}. {icon_b} — {item_b['name']} ({item_b['size_mb']:.1f} MB)"
        labels_map[lbl_b] = item_b
        default_labels.append(lbl_b)
        if first_photo_path is None and item_b["kind"] == "image":
            first_photo_path = str(item_b["path"])

    selected_order = st.multiselect(
        "ترتيب المشاهد المعتمدة (احذف أي مشهد بعلامة × أو أعد ترتيبه):",
        options=default_labels,
        default=default_labels,
    )
    ordered_basket_items = [labels_map[k] for k in selected_order if k in labels_map]

    st.button("🗑️ مسح جميع المشاهد والبدء بقائمة جديدة", on_click=handle_clear_basket, use_container_width=True)

# ==============================================================================
# STEP 3: Titles, Calm Music Library & Custom Broadcaster Voiceover
# ==============================================================================
st.markdown(
    '<div class="section-card"><span class="step-badge">3</span><span>العنوان والموسيقى الهادئة وصوت المذيع</span></div>',
    unsafe_allow_html=True,
)

c_txt1, c_txt2 = st.columns([3, 2])
with c_txt1:
    title_val = st.text_input("العنوان الرئيسي الكبير في البداية والشريط السفلي (حر التعديل)", key="report_title")
with c_txt2:
    subtitle_val = st.text_input("النص الفرعي أسفل الشريط (حر التعديل)", key="report_subtitle")

with st.expander("✨ صياغة تلقائية سريعة للعنوان ونص المذيع حسب موضوعك (اختياري)", expanded=False):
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

    col_m1, col_m2 = st.columns(2)
    with col_m1:
        selected_mission = st.selectbox("نوع التغطية أو المونتاج", options=mission_options, key="selected_mission_key")
        if selected_mission == "✍️ كتابة مسمى نوع مخصص بحرية":
            st.text_input("اكتب نوع المونتاج المخصص", value="تغطية خاصة", key="custom_mission_key")
    with col_m2:
        st.text_input("اكتب اسم المناسبة أو الموقع أو البطولة", placeholder="مثال: أمطار جبال الحُرَّث / بطولة المقطابة...", key="quick_notes_key")

    st.button("✨ توليد العنوان ونص التعليق تلقائياً", on_click=handle_generate_copy, use_container_width=True)

audio_choice = st.selectbox(
    "🎙️ اختر نمط الصوت والموسيقى للفيديو:",
    options=[
        "🎵 موسيقى هادئة من المكتبة المدمجة فقط (بدون مذيع — فخم للطبيعة والمناسبات)",
        "🎙️ مكساج تلفزيوني ذكي: قراءة المذيع + موسيقى خلفية ترتفع بنعومة بعد الكلام",
        "🎙️ قراءة النص المكتوب بصوت المذيع فقط (بدون موسيقى)",
        "🎤 رفع تسجيل صوتي بصوتك من الجوال أو الواتساب + موسيقى خلفية",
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
music_vol = 0.38

if audio_mode in ("music_only", "vo_with_music", "original_with_music", "custom_vo_with_music"):
    mus_c1, mus_c2 = st.columns([2, 1])
    with mus_c1:
        selected_track_label = st.selectbox(
            "🎼 اختر الموسيقى الهادئة من المكتبة (5 مقطوعات استوديو جاهزة):",
            options=MUSIC_TRACK_NAMES,
            key="selected_music_key",
        )
        lib_track_path = MUSIC_LIBRARY[selected_track_label]
        if lib_track_path.exists():
            chosen_music_path = str(lib_track_path)
    with mus_c2:
        music_vol_pct = st.slider("مستوى صوت الموسيقى (%)", min_value=8, max_value=85, value=38, step=2)
        music_vol = music_vol_pct / 100.0

    if chosen_music_path and st.checkbox("🎧 استماع للموسيقى المختارة قبل الدمج", value=False):
        st.audio(chosen_music_path, format="audio/mp3")

    with st.expander("🎵 اختياري: رفع شيلة أو موسيقى خلفية خاصة من جوالك (بدلاً من المكتبة)", expanded=False):
        _ingest_chunked_audio_payload(st.session_state.get("mob_custom_mus_key"), slot="mus")
        mob_mus_val = _mobile_uploader(
            mode="audio",
            title="🎵 رفع شيلة أو موسيقى خلفية فقط (لرفع مشاهد الفيديو استخدم الخطوة 2 أعلاه)",
            subtitle="يقبل ملفات الصوت MP3 / M4A أو يستخرج الصوت تلقائياً من أي مقطع فيديو تختاره",
            btn_label="🎵 اضغط لاختيار ملف الشيلة أو الموسيقى من جوالك",
            ack_token=st.session_state["mus_ack_token"],
            reset_counter=st.session_state["uploader_gen"],
            key="mob_custom_mus_key",
        )
        if _ingest_chunked_audio_payload(mob_mus_val, slot="mus"):
            st.rerun()

        if st.session_state.get("mus_ready_path") and os.path.exists(st.session_state["mus_ready_path"]):
            chosen_music_path = st.session_state["mus_ready_path"]
            st.success(f"✅ تم تفعيل الخلفية الصوتية الخاصة: {st.session_state.get('mus_ready_name', '')}")
            st.audio(chosen_music_path, format="audio/mp3")

voice_name = "ar-OM-AbdullahNeural"
speech_rate_val = "+0%"
approved_vo_path = None

if audio_mode in ("vo_with_music", "vo_only"):
    v_col1, v_col2 = st.columns([3, 2])
    with v_col1:
        st.markdown("**✍️ اكتب النص الذي سيقرأه المذيع بالصوت:**")
        script_val = st.text_area(
            "مربع كتابة نص التعليق الصوتي",
            key="voiceover_script",
            height=145,
            label_visibility="collapsed",
            placeholder="اكتب هنا النص الذي تريد من المذيع قراءته بالصوت...",
        )
        st.button("🧹 مسح النص للكتابة من الصفر", on_click=handle_clear_vo, use_container_width=True)

    with v_col2:
        voice_label = st.selectbox("اختر صوت المذيع", options=list(VOICES_CATALOG.keys()), index=0)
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
        if st.button("🔊 سماع قراءة النص بصوت المذيع الآن", use_container_width=True):
            if not script_val.strip():
                st.warning("اكتب النص أولاً في المربع ثم اضغط سماع الصوت.")
            else:
                with st.spinner("جاري توليد صوت المذيع..."):
                    if generate_arabic_voiceover(
                        text=script_val,
                        out_mp3=str(preview_mp3),
                        voice=voice_name,
                        speech_rate=speech_rate_val,
                    ):
                        just_clicked_preview = True
                    else:
                        st.error("تعذر توليد الصوت — تأكد من اتصال الإنترنت.")

        if script_val.strip() and preview_mp3.exists() and preview_mp3.stat().st_size > 800:
            approved_vo_path = str(preview_mp3)
            st.success("🎧 التسجيل الصوتي جاهز ومعتمد للفيديو:")
            st.audio(str(preview_mp3), format="audio/mp3", autoplay=just_clicked_preview)

elif audio_mode == "custom_vo_with_music":
    _ingest_chunked_audio_payload(st.session_state.get("mob_custom_vo_key"), slot="vo")
    mob_vo_val = _mobile_uploader(
        mode="audio",
        title="🎤 ارفع تسجيلك الصوتي من الجوال أو الواتساب",
        subtitle="يدعم جميع صيغ التسجيل الصوتي ومقاطع الفيديو ويقوم بتصفيتها وتفخيمها إذاعياً",
        btn_label="🎤 اضغط لاختيار التسجيل الصوتي من جوالك",
        ack_token=st.session_state["vo_ack_token"],
        reset_counter=st.session_state["uploader_gen"],
        key="mob_custom_vo_key",
    )
    if _ingest_chunked_audio_payload(mob_vo_val, slot="vo"):
        st.rerun()

    if st.session_state.get("vo_ready_path") and os.path.exists(st.session_state["vo_ready_path"]):
        approved_vo_path = st.session_state["vo_ready_path"]
        st.success(f"🎧 تم تصفية وتفخيم تسجيلك الصوتي بنجاح ({st.session_state.get('vo_ready_name', '')}):")
        st.audio(approved_vo_path, format="audio/mp3")

# ==============================================================================
# STEP 4: Fast Cached Preview + Render & Save to Mobile / PC
# ==============================================================================
st.markdown(
    '<div class="section-card"><span class="step-badge">4</span><span>معاينة التصميم وإنتاج وحفظ الفيديو للجوال أو الكمبيوتر</span></div>',
    unsafe_allow_html=True,
)

with st.expander("👁️ اضغط لمعاينة شكل شاشة البداية والشريط والخط قبل بدء الإنتاج", expanded=False):
    pv_intro_bytes, pv_scene_bytes = _cached_live_preview(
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
        sample_image_path=first_photo_path,
    )
    pcol1, pcol2 = st.columns(2)
    with pcol1:
        st.caption("👑 شاشة البداية الملكية:")
        st.image(pv_intro_bytes, use_container_width=True)
    with pcol2:
        st.caption("🎬 شكل الشريط والفلتر على المشهد:")
        st.image(pv_scene_bytes, use_container_width=True)

if len(ordered_basket_items) == 0:
    st.info("⬆️ ارفع مقطع فيديو واحداً أو صورة واحدة على الأقل في الخطوة (2) أعلاه لتفعيل زر إنتاج الفيديو.")

if st.button(
    f"👑 بدء الإخراج السينمائي وإنتاج الفيديو الآن ({target_w}×{target_h})",
    type="primary",
    disabled=(len(ordered_basket_items) == 0),
    use_container_width=True,
):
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
        res_tag = (
            resolution_key.replace("fhd_whatsapp", "1080p")
            .replace("fhd_pro", "1080p_pro")
            .replace("uhd_", "")
            .replace("qhd_", "")
            .replace("hd_", "")
        )
        final_filename = f"luxury_montage_{res_tag}_{safe_date}_{ts_suffix}.mp4"
        final_output_path = exports_dir / final_filename

        media_items = [
            {
                "path": str(item["path"]),
                "kind": str(item["kind"]),
                "name": str(item["name"]),
                "duration": float(photo_sec),
            }
            for item in ordered_basket_items
        ]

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
            delete_inputs_after_encode=False,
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
        f"✅ اكتمل إنتاج الفيديو بنجاح بدقة ({meta.get('width', '')}×{meta.get('height', '')})! "
        f"(المشاهد: {meta.get('scenes_count', '-')} • المدة: {meta.get('duration', 0):.1f} ثانية • الحجم: {file_size_mb:.1f} MB)"
    )

    if st.session_state.get("last_desktop_copy"):
        st.info(f"💻 تم حفظ نسخة تلقائياً على سطح المكتب:\n`{st.session_state['last_desktop_copy']}`")

    with open(mp4_path, "rb") as f_stream:
        st.download_button(
            label=f"⬇️ حفظ وتحميل الفيديو للجوال والواتساب ({file_size_mb:.1f} MB)",
            data=f_stream,
            file_name=dl_name,
            mime="video/mp4",
            type="primary",
            use_container_width=True,
        )

    if file_size_mb <= 90 and int(meta.get("width", 1080)) <= 2560 and int(meta.get("height", 1920)) <= 2560:
        st.video(mp4_path)
    else:
        st.caption("تم إنتاج الفيديو بدقة فائقة — اضغط زر الحفظ والتحميل أعلاه لتنزيله مباشرة إلى جهازك.")
