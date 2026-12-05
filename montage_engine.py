import asyncio
import math
import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import requests
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps, features

HAS_RAQM = bool(features.check("raqm"))

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
ASSETS_DIR.mkdir(exist_ok=True)

DEFAULT_MUSIC_PATH = ASSETS_DIR / "calm_acoustic.mp3"
DEFAULT_SFX_PATH = ASSETS_DIR / "transition_whoosh.mp3"

MUSIC_LIBRARY = {
    "🌿 هدوء الصباح والطبيعة (جيتار أكوستيك وبيانو ناعم — هادئ جداً)": ASSETS_DIR / "calm_acoustic.mp3",
    "🌙 بيانو تأملي صافي (بدون إيقاع — مثالي مع صوت المذيع)": ASSETS_DIR / "calm_dream_piano.mp3",
    "🎻 أوتار سينمائية دافئة (راقي للمناسبات والافتتاحات والتكريم)": ASSETS_DIR / "calm_strings.mp3",
    "📡 نبض وثائقي هادئ (خلفية إعلامية متزنة للتقارير)": ASSETS_DIR / "calm_documentary.mp3",
    "🏛️ إيقاع رسمي وحماسي (للحملات الميدانية والمباريات الرياضية)": ASSETS_DIR / "official_music.mp3",
}

COLOR_GRADES = {
    "cinema_hdr": {
        "label": "✨ إشراقة سينمائية فخمة (Cinema HDR — يبرز جمال الألوان والوضوح)",
        "ffmpeg": "eq=contrast=1.06:saturation=1.14:brightness=0.01",
        "pil": (1.07, 1.15, 1.01),
    },
    "warm_royal": {
        "label": "🌅 دفء ملكي ذهبي (فخم للمناسبات والتكريم والحفلات)",
        "ffmpeg": "colorbalance=rs=0.04:gs=0.01:bs=-0.04,eq=contrast=1.05:saturation=1.10",
        "pil": (1.06, 1.12, 1.02),
    },
    "cool_rain": {
        "label": "🌧️ ضباب وأمطار درامية (رائع للجبال والسيول والأجواء الماطرة)",
        "ffmpeg": "colorbalance=rs=-0.03:gs=0.02:bs=0.05,eq=contrast=1.08:saturation=1.12",
        "pil": (1.08, 1.12, 0.99),
    },
    "natural": {
        "label": "📷 الألوان الأصلية للكاميرا (بدون فلتر لوني)",
        "ffmpeg": "",
        "pil": (1.0, 1.0, 1.0),
    },
}

RESOLUTION_PROFILES = {
    "hd_720": {
        "label": "⚡ HD 720p — خفيف وسريع جداً للإنترنت الضعيف (1280×720)",
        "portrait": (720, 1280),
        "landscape": (1280, 720),
        "flags": ["-c:v", "libx264", "-preset", "superfast", "-profile:v", "main", "-level", "3.1", "-crf", "22", "-maxrate", "2500k", "-bufsize", "5000k", "-pix_fmt", "yuv420p", "-r", "30"],
    },
    "fhd_whatsapp": {
        "label": "📱 Full HD 1080p — متوافق مع الواتساب والجوال (1920×1080 — موصى به)",
        "portrait": (1080, 1920),
        "landscape": (1920, 1080),
        "flags": ["-c:v", "libx264", "-preset", "superfast", "-profile:v", "main", "-level", "4.0", "-crf", "21", "-maxrate", "3800k", "-bufsize", "7600k", "-pix_fmt", "yuv420p", "-r", "30"],
    },
    "fhd_pro": {
        "label": "💎 Full HD+ 1080p Pro — نقاء أرشيفي فائق بدون ضغط (1920×1080)",
        "portrait": (1080, 1920),
        "landscape": (1920, 1080),
        "flags": ["-c:v", "libx264", "-preset", "superfast", "-profile:v", "high", "-level", "4.2", "-crf", "17", "-pix_fmt", "yuv420p", "-r", "30"],
    },
    "qhd_2k": {
        "label": "🖥️ 2K QHD (1440p) — فائق الوضوح للشاشات الحديثة (2560×1440)",
        "portrait": (1440, 2560),
        "landscape": (2560, 1440),
        "flags": ["-c:v", "libx264", "-preset", "superfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "30"],
    },
    "uhd_4k": {
        "label": "🎬 4K Ultra HD (2160p) — دقة سينمائية فائقة (3840×2160)",
        "portrait": (2160, 3840),
        "landscape": (3840, 2160),
        "flags": ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "30"],
    },
    "uhd_8k": {
        "label": "👑 8K Ultra HD (4320p) — أقصى دقة خرافية (7680×4320)",
        "portrait": (4320, 7680),
        "landscape": (7680, 4320),
        "flags": ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30"],
    },
}

WORK_ROOT = BASE_DIR / "temp_work"
WORK_ROOT.mkdir(exist_ok=True)

ARABIC_MONTHS = {
    1: "يناير", 2: "فبراير", 3: "مارس", 4: "أبريل",
    5: "مايو", 6: "يونيو", 7: "يوليو", 8: "أغسطس",
    9: "سبتمبر", 10: "أكتوبر", 11: "نوفمبر", 12: "ديسمبر",
}

THEME_PALETTES = {
    "emerald": {
        "bg_top": (5, 36, 22),
        "bg_mid": (14, 72, 44),
        "bar_fill": (7, 44, 28, 236),
        "tag_fill": (8, 48, 30, 225),
        "accent": (205, 168, 92),
        "accent_hex": "0xCDA85C",
        "accent_light": (240, 214, 150),
        "pill_text": (8, 42, 26),
    },
    "stadium_navy": {
        "bg_top": (7, 20, 44),
        "bg_mid": (18, 48, 96),
        "bar_fill": (10, 26, 56, 238),
        "tag_fill": (12, 30, 64, 228),
        "accent": (234, 179, 8),
        "accent_hex": "0xEAB308",
        "accent_light": (253, 224, 71),
        "pill_text": (10, 24, 52),
    },
    "royal_burgundy": {
        "bg_top": (44, 9, 20),
        "bg_mid": (86, 19, 39),
        "bar_fill": (52, 12, 25, 236),
        "tag_fill": (58, 14, 28, 226),
        "accent": (218, 178, 92),
        "accent_hex": "0xDAB25C",
        "accent_light": (246, 220, 155),
        "pill_text": (48, 10, 22),
    },
    "royal_teal": {
        "bg_top": (6, 33, 43),
        "bg_mid": (14, 68, 84),
        "bar_fill": (8, 40, 52, 236),
        "tag_fill": (10, 46, 58, 226),
        "accent": (195, 166, 100),
        "accent_hex": "0xC3A664",
        "accent_light": (234, 214, 165),
        "pill_text": (7, 36, 46),
    },
    "desert_sand": {
        "bg_top": (38, 27, 16),
        "bg_mid": (74, 52, 32),
        "bar_fill": (44, 32, 20, 236),
        "tag_fill": (50, 36, 22, 226),
        "accent": (214, 174, 96),
        "accent_hex": "0xD6AE60",
        "accent_light": (244, 218, 164),
        "pill_text": (40, 28, 16),
    },
    "charcoal_gold": {
        "bg_top": (15, 17, 21),
        "bg_mid": (36, 40, 48),
        "bar_fill": (20, 22, 27, 238),
        "tag_fill": (24, 27, 33, 228),
        "accent": (212, 175, 55),
        "accent_hex": "0xD4AF37",
        "accent_light": (243, 216, 125),
        "pill_text": (18, 20, 24),
    },
}


def get_ffmpeg_path() -> str:
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.exists(exe):
            return exe
    except Exception:
        pass
    sys_ffmpeg = shutil.which("ffmpeg")
    if sys_ffmpeg:
        return sys_ffmpeg
    raise RuntimeError("لم يتم العثور على محرك FFmpeg.")


VIDEO_FONTS_CATALOG = {
    "kufi_royal": {
        "label": "🏛️ الخط الكوفي الهندسي الفاخر (تلفزيوني فخم — موصى به)",
        "local": "Kufi-Royal.ttf",
        "url": "",
    },
    "naskh_royal": {
        "label": "📜 خط النسخ الملكي الأصيل (فخم للتراث والتشكيل مثل الحُرَّث)",
        "local": "Naskh-Royal.ttf",
        "url": "",
    },
    "aref_ruqaa": {
        "label": "✒️ خط الرقعة الديواني المزخرف (فني فاخر للمناسبات والطبيعة)",
        "local": "ArefRuqaa-Bold.ttf",
        "url": "https://raw.githubusercontent.com/google/fonts/main/ofl/arefruqaa/ArefRuqaa-Bold.ttf",
    },
    "amiri_classic": {
        "label": "✨ الخط الأميري الكلاسيكي الفاخر (أدبي ووقور)",
        "local": "Amiri-Bold.ttf",
        "url": "https://raw.githubusercontent.com/google/fonts/main/ofl/amiri/Amiri-Bold.ttf",
    },
    "almarai_tv": {
        "label": "📺 خط المراعي التلفزيوني السعودي العريض (قوي وبارز)",
        "local": "Almarai-ExtraBold.ttf",
        "url": "https://raw.githubusercontent.com/google/fonts/main/ofl/almarai/Almarai-ExtraBold.ttf",
    },
    "tajawal_modern": {
        "label": "💎 خط تجول العصري الناعم",
        "local": "Tajawal-Bold.ttf",
        "url": "https://raw.githubusercontent.com/google/fonts/main/ofl/tajawal/Tajawal-Bold.ttf",
    },
}

_ACTIVE_FONT_CHOICE = "kufi_royal"
_CUSTOM_FONT_FILE: Optional[str] = None


def set_active_video_font(font_key: str = "kufi_royal", custom_font_path: Optional[str] = None) -> None:
    global _ACTIVE_FONT_CHOICE, _CUSTOM_FONT_FILE
    _ACTIVE_FONT_CHOICE = font_key or "kufi_royal"
    _CUSTOM_FONT_FILE = custom_font_path if (custom_font_path and os.path.exists(custom_font_path)) else None


def patch_font_arabic_cmap_if_needed(ttf_path: str) -> None:
    """Ensure any downloaded/uploaded OpenType Arabic font has full U+FE70..U+FEFC cmap entries for Windows Pillow!"""
    marker = Path(f"{ttf_path}.cmap_ok")
    if marker.exists():
        return
    try:
        from fontTools.ttLib import TTFont
        tt = TTFont(ttf_path)
        best_cmap = tt.getBestCmap() or {}
        if 0xFE97 in best_cmap and 0xFEE3 in best_cmap and 0xFEFB in best_cmap:
            marker.write_text("ok", encoding="utf-8")
            return
        glyph_set = set(tt.getGlyphOrder())
        subst_maps: Dict[str, Dict[str, str]] = {"<initial>": {}, "<medial>": {}, "<final>": {}}
        lig_maps: Dict[Tuple[str, str], str] = {}
        if "GSUB" in tt:
            gsub = tt["GSUB"].table
            tag_to_form = {"init": "<initial>", "medi": "<medial>", "fina": "<final>"}
            for frec in gsub.FeatureList.FeatureRecord:
                tag = frec.FeatureTag
                if tag in tag_to_form:
                    for lidx in frec.Feature.LookupListIndex:
                        lk = gsub.LookupList.Lookup[lidx]
                        for st in lk.SubTable:
                            s = st.ExtSubTable if lk.LookupType == 7 else st
                            if hasattr(s, "mapping"):
                                for k, v in s.mapping.items():
                                    subst_maps[tag_to_form[tag]].setdefault(k, v)
            for lk in gsub.LookupList.Lookup:
                for st in lk.SubTable:
                    s = st.ExtSubTable if lk.LookupType == 7 else st
                    if hasattr(s, "ligatures"):
                        for first_g, lig_list in s.ligatures.items():
                            for lig in lig_list:
                                if len(lig.Component) == 1:
                                    lig_maps.setdefault((first_g, lig.Component[0]), lig.LigGlyph)
        for gname in glyph_set:
            m = re.match(r"^uni([0-9A-Fa-f]{4})$", gname)
            if m:
                cp = int(m.group(1), 16)
                if 0xFB50 <= cp <= 0xFEFF:
                    for table in tt["cmap"].tables:
                        if table.isUnicode() and (table.format != 4 or cp <= 0xFFFF):
                            table.cmap[cp] = gname
        for cp in range(0xFE70, 0xFEFD):
            dec = unicodedata.decomposition(chr(cp))
            if not dec.startswith("<"):
                continue
            tag_part, rest = dec.split(">", 1)
            tag_part += ">"
            hex_codes = [int(x, 16) for x in rest.strip().split()]
            target_glyph = None
            if len(hex_codes) == 1:
                base_g = best_cmap.get(hex_codes[0])
                if base_g:
                    target_glyph = base_g if tag_part == "<isolated>" else subst_maps.get(tag_part, {}).get(base_g, base_g)
            elif len(hex_codes) == 2 and hex_codes[0] == 0x0644:
                lam_base = best_cmap.get(hex_codes[0])
                alef_base = best_cmap.get(hex_codes[1])
                if lam_base and alef_base:
                    lam_init = subst_maps["<initial>"].get(lam_base, lam_base)
                    lam_med = subst_maps["<medial>"].get(lam_base, lam_base)
                    alef_fin = subst_maps["<final>"].get(alef_base, alef_base)
                    if tag_part == "<final>":
                        target_glyph = lig_maps.get((lam_med, alef_fin)) or lig_maps.get((lam_med, alef_base)) or lig_maps.get((lam_init, alef_fin))
                    else:
                        target_glyph = lig_maps.get((lam_init, alef_fin)) or lig_maps.get((lam_init, alef_base))
            if target_glyph:
                for table in tt["cmap"].tables:
                    if table.isUnicode() and (table.format != 4 or cp <= 0xFFFF):
                        table.cmap[cp] = target_glyph
        tt.save(ttf_path)
        marker.write_text("patched", encoding="utf-8")
    except Exception:
        pass


def ensure_arabic_font(bold: bool = True) -> str:
    if _CUSTOM_FONT_FILE and os.path.exists(_CUSTOM_FONT_FILE):
        if not HAS_RAQM:
            patch_font_arabic_cmap_if_needed(_CUSTOM_FONT_FILE)
        return _CUSTOM_FONT_FILE

    spec = VIDEO_FONTS_CATALOG.get(_ACTIVE_FONT_CHOICE, VIDEO_FONTS_CATALOG["kufi_royal"])
    cached_font = ASSETS_DIR / spec["local"]
    if cached_font.exists() and cached_font.stat().st_size > 20_000:
        if not HAS_RAQM:
            patch_font_arabic_cmap_if_needed(str(cached_font))
        return str(cached_font)

    if spec.get("url"):
        try:
            resp = requests.get(spec["url"], timeout=7)
            if resp.status_code == 200 and len(resp.content) > 20_000:
                cached_font.write_bytes(resp.content)
                if not HAS_RAQM:
                    patch_font_arabic_cmap_if_needed(str(cached_font))
                return str(cached_font)
        except Exception:
            pass

    fallback_paths = [
        str(ASSETS_DIR / "Kufi-Royal.ttf"),
        str(ASSETS_DIR / "Naskh-Royal.ttf"),
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/tahomabd.ttf",
        str(ASSETS_DIR / "DejaVuSans-Bold.ttf"),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for path in fallback_paths:
        if os.path.exists(path):
            return path
    return ""


def load_backup_font(size: int) -> ImageFont.FreeTypeFont:
    backup_candidates = [
        str(ASSETS_DIR / "Kufi-Royal.ttf"),
        str(ASSETS_DIR / "Naskh-Royal.ttf"),
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/tahomabd.ttf",
        str(ASSETS_DIR / "DejaVuSans-Bold.ttf"),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for bp in backup_candidates:
        if os.path.exists(bp):
            try:
                return ImageFont.truetype(bp, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    font_path = ensure_arabic_font(bold=bold)
    if font_path:
        try:
            return ImageFont.truetype(font_path, size=size)
        except Exception:
            pass
    return load_backup_font(size)


# Pure-Python Arabic presentation-form lookup (built dynamically from Unicode tables for 100% zero-fail fallback)
_AR_FORMS_MAP: Dict[int, Dict[str, int]] = {}
_LAM_ALEF_MAP: Dict[int, Tuple[int, int]] = {
    0x0622: (0xFEF5, 0xFEF6),
    0x0623: (0xFEF7, 0xFEF8),
    0x0625: (0xFEF9, 0xFEFA),
    0x0627: (0xFEFB, 0xFEFC),
}
for _cp in range(0xFE80, 0xFEFD):
    _dec = unicodedata.decomposition(chr(_cp))
    if _dec.startswith("<"):
        _t, _r = _dec.split(">", 1)
        _t += ">"
        _codes = [int(x, 16) for x in _r.strip().split()]
        if len(_codes) == 1:
            _AR_FORMS_MAP.setdefault(_codes[0], {})[_t] = _cp

_RIGHT_ONLY_JOINERS = {
    0x0621, 0x0622, 0x0623, 0x0624, 0x0625, 0x0627, 0x0629,
    0x062F, 0x0630, 0x0631, 0x0632, 0x0648, 0x0649,
}


def _is_harakat(ch: str) -> bool:
    o = ord(ch)
    return (0x064B <= o <= 0x065F) or o == 0x0670


def _builtin_shape_and_bidi_arabic(text: str) -> str:
    """Zero-dependency Arabic presentation-form shaper + RTL visual ordering fallback."""
    clean = [ch for ch in text if not _is_harakat(ch)]
    shaped: List[str] = []
    i = 0
    n = len(clean)

    def _joins_left(c: str) -> bool:
        o = ord(c)
        return (o == 0x0640) or (o in _AR_FORMS_MAP and o not in _RIGHT_ONLY_JOINERS)

    def _joins_right(c: str) -> bool:
        o = ord(c)
        return (o == 0x0640) or (o in _AR_FORMS_MAP and o != 0x0621)

    while i < n:
        ch = clean[i]
        o = ord(ch)
        prev_joins = i > 0 and _joins_left(clean[i - 1])
        # Lam-Alef ligature
        if o == 0x0644 and i + 1 < n and ord(clean[i + 1]) in _LAM_ALEF_MAP:
            iso_la, fin_la = _LAM_ALEF_MAP[ord(clean[i + 1])]
            shaped.append(chr(fin_la if prev_joins else iso_la))
            i += 2
            continue
        forms = _AR_FORMS_MAP.get(o)
        if not forms:
            shaped.append(ch)
            i += 1
            continue
        next_joins = (i + 1 < n) and _joins_left(ch) and _joins_right(clean[i + 1])
        prev_ok = prev_joins and _joins_right(ch)
        if prev_ok and next_joins and "<medial>" in forms:
            shaped.append(chr(forms["<medial>"]))
        elif prev_ok and "<final>" in forms:
            shaped.append(chr(forms["<final>"]))
        elif next_joins and "<initial>" in forms:
            shaped.append(chr(forms["<initial>"]))
        else:
            shaped.append(ch)
        i += 1

    s_str = "".join(shaped)
    # Visual RTL reordering preserving LTR digit/Latin runs and mirrored brackets
    mirror = {"(": ")", ")": "(", "[": "]", "]": "[", "{": "}", "}": "{"}
    tokens = re.findall(r"[A-Za-z0-9]+(?:[/:\-.][A-Za-z0-9]+)*|.", s_str)
    out_vis = []
    for tok in reversed(tokens):
        out_vis.append(mirror.get(tok, tok))
    return "".join(out_vis)


def _fix_isolated_presentation_forms(shaped: str) -> str:
    out = []
    for ch in shaped:
        cp = ord(ch)
        if 0xFE80 <= cp <= 0xFEF4 and unicodedata.decomposition(ch).startswith("<isolated>"):
            norm = unicodedata.normalize("NFKC", ch)
            if len(norm) == 1:
                out.append(norm)
                continue
        out.append(ch)
    return "".join(out)


def _shape_for_non_raqm(text: str) -> str:
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display

        reshaped_raw = arabic_reshaper.reshape(text)
        reshaped_clean = _fix_isolated_presentation_forms(reshaped_raw)
        return get_display(reshaped_clean)
    except Exception:
        return _builtin_shape_and_bidi_arabic(text)


def prepare_text_and_font(
    text: str, font: ImageFont.FreeTypeFont
) -> Tuple[str, ImageFont.FreeTypeFont]:
    if not text:
        return "", font

    rendered = text if HAS_RAQM else _shape_for_non_raqm(text)

    try:
        notdef = bytes(font.getmask("\uffff"))
        missing_chars = [c for c in rendered if (not c.isspace()) and bytes(font.getmask(c)) == notdef]
        if missing_chars:
            # NEVER normalize connected Arabic presentation forms (0xFE70..0xFEFC) to isolated NFKC!
            # If the chosen font lacks connected Arabic glyphs on Windows, switch cleanly to Kufi-Royal backup font!
            if any(0xFE70 <= ord(c) <= 0xFEFC for c in missing_chars):
                bfont = load_backup_font(getattr(font, "size", 32))
                return rendered, bfont

            repaired_chars = [
                unicodedata.normalize("NFKC", c) if (not c.isspace()) and bytes(font.getmask(c)) == notdef else c
                for c in rendered
            ]
            repaired = "".join(repaired_chars)
            if any((not c.isspace()) and bytes(font.getmask(c)) == notdef for c in repaired):
                bfont = load_backup_font(getattr(font, "size", 32))
                return rendered, bfont
            return repaired, font
    except Exception:
        pass

    return rendered, font


def measure_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont) -> Tuple[int, int]:
    if not text:
        return (0, 0)
    rendered, active_font = prepare_text_and_font(text, font)
    kwargs = {"direction": "rtl", "language": "ar"} if HAS_RAQM else {}
    try:
        bbox = draw.textbbox((0, 0), rendered, font=active_font, **kwargs)
    except Exception:
        bbox = draw.textbbox((0, 0), rendered, font=active_font)
    return (bbox[2] - bbox[0], bbox[3] - bbox[1])


def draw_ar_text(
    draw: ImageDraw.ImageDraw,
    xy: Tuple[float, float],
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: Tuple[int, ...],
    anchor: str = "mm",
    stroke_width: int = 0,
    stroke_fill: Optional[Tuple[int, ...]] = None,
) -> None:
    if not text:
        return
    rendered, active_font = prepare_text_and_font(text, font)
    kwargs = {}
    if HAS_RAQM:
        kwargs["direction"] = "rtl"
        kwargs["language"] = "ar"
    if stroke_width > 0 and stroke_fill is not None:
        kwargs["stroke_width"] = stroke_width
        kwargs["stroke_fill"] = stroke_fill
    try:
        draw.text(xy, rendered, font=active_font, fill=fill, anchor=anchor, **kwargs)
    except Exception:
        kwargs.pop("direction", None)
        kwargs.pop("language", None)
        draw.text(xy, rendered, font=active_font, fill=fill, anchor=anchor, **kwargs)


def wrap_arabic_lines(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    max_width: int,
    max_lines: int = 3,
) -> List[str]:
    words = text.strip().split()
    if not words:
        return []
    lines: List[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        w, _ = measure_text(draw, candidate, font)
        if w <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    if len(lines) > max_lines:
        kept = lines[: max_lines - 1]
        tail = " ".join(lines[max_lines - 1 :])
        while tail and measure_text(draw, tail, font)[0] > max_width and " " in tail:
            tail = tail.rsplit(" ", 1)[0] + "..."
        kept.append(tail)
        return kept
    return lines


def clean_tts_arabic_script(raw_text: str) -> str:
    if not raw_text:
        return ""
    txt = raw_text.strip()
    txt = re.sub(r"([بلكفو])ـ+\s+", r"\1", txt)
    txt = txt.replace("ـ", "")

    def _spoken_date(m: re.Match) -> str:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            return f"{d} {ARABIC_MONTHS[mo]} {y}"
        return f"{d} {mo} {y}"

    txt = re.sub(r"\b(20\d{2}|14\d{2})[/\-](\d{1,2})[/\-](\d{1,2})\b", _spoken_date, txt)
    txt = re.sub(r"\s*\n+\s*", " ، ", txt)
    txt = re.sub(r"\s*[|•—–/\\:]+\s*", " ، ", txt)
    txt = re.sub(r"(\s*،\s*)+", " ، ", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    txt = re.sub(r"\s*،\s*\.$", ".", txt)
    if txt and txt[-1] not in ".!؟":
        txt += "."
    return txt


def build_official_emblem(
    size: int = 220,
    custom_logo_path: Optional[str] = None,
    use_saved_traffic_logo: bool = True,
    emblem_main_text: str = "المرور",
    emblem_sub_text: str = "الأمن العام",
    theme_key: str = "emerald",
) -> Image.Image:
    pal = THEME_PALETTES.get(theme_key, THEME_PALETTES["emerald"])
    acc = pal["accent"]
    bg_dark = pal["bg_top"]
    bg_mid = pal["bg_mid"]

    badge = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(badge)

    edge = max(2, size // 110)
    draw.ellipse((edge, edge, size - 1 - edge, size - 1 - edge), fill=(*acc, 255))
    pad = max(6, size // 28)
    draw.ellipse((pad, pad, size - 1 - pad, size - 1 - pad), fill=(*bg_dark, 255))
    inner_pad = pad + max(4, size // 40)
    draw.ellipse(
        (inner_pad, inner_pad, size - 1 - inner_pad, size - 1 - inner_pad),
        outline=(*pal["accent_light"], 225),
        width=max(2, size // 90),
    )

    logo_candidate = None
    if custom_logo_path and os.path.exists(custom_logo_path):
        logo_candidate = custom_logo_path
    elif use_saved_traffic_logo:
        for name in ("traffic_logo.png", "traffic_logo.jpg", "traffic_logo.jpeg", "logo.png", "logo.jpeg", "logo.jpg"):
            p = BASE_DIR / name
            if p.exists():
                logo_candidate = str(p)
                break

    if logo_candidate:
        try:
            raw = Image.open(logo_candidate).convert("RGBA")
            c_pad = max(4, size // 55)
            inner_size = size - 2 * (inner_pad + c_pad)
            fitted = ImageOps.contain(raw, (inner_size, inner_size), Image.Resampling.LANCZOS)
            mask = Image.new("L", (inner_size, inner_size), 0)
            mdraw = ImageDraw.Draw(mask)
            mdraw.ellipse((0, 0, inner_size - 1, inner_size - 1), fill=255)

            square_canvas = Image.new("RGBA", (inner_size, inner_size), (255, 255, 255, 255))
            ox = (inner_size - fitted.width) // 2
            oy = (inner_size - fitted.height) // 2
            square_canvas.paste(fitted, (ox, oy), fitted)

            clipped = Image.new("RGBA", (inner_size, inner_size), (0, 0, 0, 0))
            clipped.paste(square_canvas, (0, 0), mask)
            badge.paste(clipped, (inner_pad + c_pad, inner_pad + c_pad), clipped)
            return badge
        except Exception:
            pass

    cx, cy = size // 2, size // 2
    r_oct = int(size * 0.32)
    pts = []
    for i in range(8):
        ang = math.radians(i * 45 + 22.5)
        pts.append((cx + r_oct * math.cos(ang), cy + r_oct * math.sin(ang)))
    draw.polygon(pts, outline=(*pal["accent_light"], 255), fill=(*bg_mid, 255), width=max(2, size // 75))

    main_lbl = (emblem_main_text or "تغطية").strip()[:10]
    sub_lbl = (emblem_sub_text or "إعلامية").strip()[:14]

    max_oct_w = int(size * 0.50)
    main_px = max(9, int(size * 0.145))
    f_main = load_font(main_px, bold=True)
    while main_lbl and main_px > 8 and measure_text(draw, main_lbl, f_main)[0] > max_oct_w:
        main_px -= max(1, size // 90)
        f_main = load_font(main_px, bold=True)

    sub_px = max(7, int(size * 0.092))
    f_sub = load_font(sub_px, bold=True)
    while sub_lbl and sub_px > 6 and measure_text(draw, sub_lbl, f_sub)[0] > max_oct_w:
        sub_px -= max(1, size // 100)
        f_sub = load_font(sub_px, bold=True)
    if sub_lbl:
        draw_ar_text(draw, (cx, cy - int(size * 0.06)), main_lbl, f_main, (255, 255, 255, 255))
        draw_ar_text(draw, (cx, cy + int(size * 0.12)), sub_lbl, f_sub, (*pal["accent_light"], 255))
    else:
        draw_ar_text(draw, (cx, cy), main_lbl, f_main, (255, 255, 255, 255))
    return badge


def _draw_luxury_corner_ornaments(
    draw: ImageDraw.ImageDraw, width: int, height: int, margin: int, color: Tuple[int, ...], u: float = 1.0
) -> None:
    """Draw royal geometric double corner brackets & diamond accents scaled cleanly from 540p to 8K."""
    def px(v: float) -> int:
        return max(1, int(round(v * u)))

    arm = int(min(width, height) * 0.065)
    off = margin + px(22)
    line_w = px(5)
    r = px(7)
    corners = [
        (off, off, 1, 1),
        (width - off, off, -1, 1),
        (off, height - off, 1, -1),
        (width - off, height - off, -1, -1),
    ]
    for cx, cy, dx, dy in corners:
        draw.line([(cx, cy), (cx + dx * arm, cy)], fill=color, width=line_w)
        draw.line([(cx, cy), (cx, cy + dy * arm)], fill=color, width=line_w)
        draw.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=color)


def render_intro_or_outro_card(
    output_png: str,
    width: int,
    height: int,
    title: str,
    subtitle: str,
    date_str: str,
    department_name: str = "قسم مرور محافظة العارضة",
    top_header_line1: str = "",
    top_header_line2: str = "",
    outro_main_text: str = "",
    outro_sub_text: str = "",
    outro_footer_motto: str = "",
    custom_logo_path: Optional[str] = None,
    use_saved_traffic_logo: bool = True,
    show_emblem_on_cards: bool = True,
    emblem_main_text: str = "المرور",
    emblem_sub_text: str = "الأمن العام",
    theme_key: str = "emerald",
    layout_style: str = "classic_news",
    is_outro: bool = False,
    font_scale: float = 1.25,
) -> None:
    """Create Luxury Royal Broadcast Intro or Outro card (scaled cleanly from 720p up to 8K Ultra HD)."""
    pal = THEME_PALETTES.get(theme_key, THEME_PALETTES["emerald"])
    c_top = pal["bg_top"]
    c_mid = pal["bg_mid"]
    acc = pal["accent"]
    acc_light = pal["accent_light"]

    base_dim = min(width, height)
    u = max(0.45, base_dim / 1080.0)

    def px(v: float) -> int:
        return max(1, int(round(v * u)))

    # Ultra-fast smooth vertical royal gradient (renders 8K in <0.03s!)
    grad_h_strip = 256
    grad_strip = Image.new("RGBA", (1, grad_h_strip))
    for gy in range(grad_h_strip):
        t = gy / (grad_h_strip - 1)
        blend = 1.0 - abs(2.0 * t - 1.0)
        r = int(c_top[0] + (c_mid[0] - c_top[0]) * blend)
        g = int(c_top[1] + (c_mid[1] - c_top[1]) * blend)
        b = int(c_top[2] + (c_mid[2] - c_top[2]) * blend)
        grad_strip.putpixel((0, gy), (r, g, b, 255))
    img = grad_strip.resize((width, height), Image.Resampling.BILINEAR)

    # Subtle geometric background pattern + Soft Royal Golden Spotlight Halo
    pattern = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(pattern)
    if layout_style == "sports_broadcast":
        step_p = px(75)
        for offset in range(-height, width + height, step_p):
            pdraw.line([(offset, height), (offset + height // 2, 0)], fill=(*acc_light, 18), width=px(3))
    elif layout_style != "cinematic_minimal":
        step_p = px(110)
        for offset in range(-height, width + height, step_p):
            pdraw.line([(offset, 0), (offset + height, height)], fill=(*acc_light, 12), width=px(2))

    # Fast resolution-independent radial spotlight glow
    gw, gh = (180, 320) if height > width else (320, 180)
    glow = Image.new("RGBA", (gw, gh), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    g_rad = int(min(gw, gh) * 0.42)
    gdraw.ellipse((gw // 2 - g_rad, int(gh * 0.36) - g_rad, gw // 2 + g_rad, int(gh * 0.36) + g_rad), fill=(*acc, 52))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=22)).resize((width, height), Image.Resampling.BILINEAR)
    img = Image.alpha_composite(img, pattern)
    img = Image.alpha_composite(img, glow)

    draw = ImageDraw.Draw(img)
    margin = int(base_dim * 0.042)

    if layout_style == "cinematic_minimal":
        draw.line([(int(width * 0.16), margin + px(15)), (int(width * 0.84), margin + px(15))], fill=(*acc, 195), width=px(3))
        draw.line([(int(width * 0.16), height - margin - px(15)), (int(width * 0.84), height - margin - px(15))], fill=(*acc, 195), width=px(3))
    elif layout_style == "modern_floating":
        draw.rounded_rectangle((margin, margin, width - margin, height - margin), radius=px(36), outline=(*acc, 215), width=px(4))
        _draw_luxury_corner_ornaments(draw, width, height, margin, (*acc_light, 225), u=u)
    else:
        draw.rectangle((margin, margin, width - margin, height - margin), outline=(*acc, 235), width=px(4))
        inner_m = margin + px(12)
        draw.rectangle((inner_m, inner_m, width - inner_m, height - inner_m), outline=(*acc, 115), width=px(2))
        _draw_luxury_corner_ornaments(draw, width, height, margin, (*acc_light, 240), u=u)

    is_portrait = height > width
    cx = width // 2

    s = min(max(font_scale, 0.9), 1.55)
    kicker_px = int(base_dim * 0.028)
    min_kicker_px = px(18)
    step_dec = max(2, px(2))
    f_kicker = load_font(kicker_px, bold=True)
    longest_hdr = max([top_header_line1.strip(), top_header_line2.strip()], key=len)
    while longest_hdr and kicker_px > min_kicker_px and measure_text(draw, longest_hdr, f_kicker)[0] > int(width * 0.82):
        kicker_px -= step_dec
        f_kicker = load_font(kicker_px, bold=True)

    f_title = load_font(int(base_dim * (0.048 if is_portrait else 0.050) * s), bold=True)
    f_sub = load_font(int(base_dim * 0.033 * min(s, 1.28)), bold=True)
    f_date = load_font(int(base_dim * 0.030 * min(s, 1.25)), bold=True)

    cur_y = int(height * (0.12 if is_portrait else 0.10))
    if top_header_line1.strip():
        draw_ar_text(draw, (cx, cur_y), top_header_line1.strip(), f_kicker, (*acc_light, 255))
        cur_y += int(height * 0.045)
    if top_header_line2.strip():
        draw_ar_text(draw, (cx, cur_y), top_header_line2.strip(), f_kicker, (238, 244, 248, 245))
        cur_y += int(height * 0.045)

    if show_emblem_on_cards:
        logo_size = int(base_dim * 0.205)
        emblem = build_official_emblem(
            size=logo_size,
            custom_logo_path=custom_logo_path,
            use_saved_traffic_logo=use_saved_traffic_logo,
            emblem_main_text=emblem_main_text,
            emblem_sub_text=emblem_sub_text,
            theme_key=theme_key,
        )
        logo_y = cur_y + int(height * 0.022)
        ring_pad = px(10)
        draw.ellipse(
            (cx - logo_size // 2 - ring_pad, logo_y - ring_pad, cx + logo_size // 2 + ring_pad, logo_y + logo_size + ring_pad),
            outline=(*acc_light, 110),
            width=px(2),
        )
        img.paste(emblem, (cx - logo_size // 2, logo_y), emblem)
        cur_y = logo_y + logo_size + int(height * 0.044)
    else:
        cur_y += int(height * 0.06)

    if department_name.strip():
        dept_clean = department_name.strip()
        dept_px = int(base_dim * 0.040 * min(s, 1.22))
        min_dept_px = px(22)
        f_dept = load_font(dept_px, bold=True)
        while dept_px > min_dept_px and measure_text(draw, dept_clean, f_dept)[0] > int(width * 0.76):
            dept_px -= step_dec
            f_dept = load_font(dept_px, bold=True)
        dept_w, dept_h = measure_text(draw, dept_clean, f_dept)
        pill_w = min(int(width * 0.84), dept_w + px(88))
        pill_h = dept_h + px(34)

        if layout_style == "sports_broadcast":
            slant = px(22)
            pts_pill = [
                (cx - pill_w // 2 + slant, cur_y - pill_h // 2),
                (cx + pill_w // 2 + slant, cur_y - pill_h // 2),
                (cx + pill_w // 2 - slant, cur_y + pill_h // 2),
                (cx - pill_w // 2 - slant, cur_y + pill_h // 2),
            ]
            draw.polygon(pts_pill, fill=(*acc, 255))
        else:
            draw.rounded_rectangle(
                (cx - pill_w // 2, cur_y - pill_h // 2, cx + pill_w // 2, cur_y + pill_h // 2),
                radius=pill_h // 2,
                fill=(*acc, 255),
                outline=(255, 255, 255, 110),
                width=px(2),
            )
        draw_ar_text(draw, (cx, cur_y), dept_clean, f_dept, (*pal["pill_text"], 255))
        cur_y += int(height * (0.105 if is_portrait else 0.115))
    else:
        cur_y += int(height * 0.05)

    max_text_w = int(width * 0.82)

    if is_outro:
        closing_main = outro_main_text.strip()
        closing_sub = outro_sub_text.strip()
        lines_out = wrap_arabic_lines(draw, closing_main, f_title, max_width=max_text_w, max_lines=2) if closing_main else []
        gap_out = int(base_dim * 0.072 * s)
        for idx, ln in enumerate(lines_out):
            draw_ar_text(draw, (cx, cur_y + idx * gap_out), ln, f_title, (255, 255, 255, 255), stroke_width=px(2), stroke_fill=(0, 0, 0, 180))

        if closing_sub:
            sig_y = cur_y + max(1, len(lines_out)) * gap_out + int(height * 0.038)
            sig_px = int(base_dim * 0.033 * min(s, 1.28))
            min_sig_px = px(20)
            f_sig = load_font(sig_px, bold=True)
            while sig_px > min_sig_px and measure_text(draw, closing_sub, f_sig)[0] > int(width * 0.74):
                sig_px -= step_dec
                f_sig = load_font(sig_px, bold=True)
            sw, sh = measure_text(draw, closing_sub, f_sig)
            box_w = min(int(width * 0.84), sw + px(74))
            box_h = sh + px(30)
            draw.rounded_rectangle(
                (cx - box_w // 2, sig_y - box_h // 2, cx + box_w // 2, sig_y + box_h // 2),
                radius=px(16),
                fill=(0, 0, 0, 95),
                outline=(*acc, 210),
                width=px(2),
            )
            draw_ar_text(draw, (cx, sig_y), closing_sub, f_sig, (*acc_light, 255))

        footer_parts = [p for p in [date_str.strip(), outro_footer_motto.strip()] if p]
        if footer_parts:
            draw_ar_text(
                draw,
                (cx, height - margin - int(height * 0.062)),
                "   •   ".join(footer_parts),
                f_date,
                (225, 235, 240, 245),
            )
    else:
        lines = wrap_arabic_lines(draw, title, f_title, max_width=max_text_w, max_lines=3)
        line_gap = int(base_dim * 0.070 * s)
        for idx, line in enumerate(lines):
            draw_ar_text(
                draw,
                (cx, cur_y + idx * line_gap),
                line,
                f_title,
                (255, 255, 255, 255),
                stroke_width=px(2),
                stroke_fill=(4, 15, 25, 220),
            )

        sub_y = cur_y + len(lines) * line_gap + int(height * 0.032)
        if subtitle.strip():
            sub_lines = wrap_arabic_lines(draw, subtitle.strip(), f_sub, max_width=max_text_w, max_lines=2)
            for j, sline in enumerate(sub_lines):
                draw_ar_text(
                    draw,
                    (cx, sub_y + j * int(base_dim * 0.052 * min(s, 1.25))),
                    sline,
                    f_sub,
                    (*acc_light, 255),
                )

        if date_str.strip():
            footer_y = height - margin - int(height * 0.062)
            draw.line(
                [(cx - int(width * 0.28), footer_y - px(36)), (cx + int(width * 0.28), footer_y - px(36))],
                fill=(*acc, 165),
                width=px(2),
            )
            draw_ar_text(draw, (cx, footer_y), f"التاريخ: {date_str.strip()}", f_date, (240, 246, 248, 255))

    rgb_out = img.convert("RGB")
    if output_png.lower().endswith((".jpg", ".jpeg")):
        rgb_out.save(output_png, format="JPEG", quality=96, subsampling=0)
    else:
        rgb_out.save(output_png, format="PNG", compress_level=1)


def _save_overlay_with_crop_cache(overlay: Image.Image, output_png: str) -> None:
    """Save RGBA overlay and also cache its tight even-aligned non-zero alpha bounding box for blazing 4K/8K compositing."""
    overlay.save(output_png, format="PNG", compress_level=1)
    bbox = overlay.getbbox()
    xy_file = f"{output_png}.xy"
    crop_file = f"{output_png}.crop.png"
    if not bbox:
        Path(xy_file).write_text("empty", encoding="utf-8")
        return
    w, h = overlay.size
    x1 = max(0, (bbox[0] // 2) * 2)
    y1 = max(0, (bbox[1] // 2) * 2)
    x2 = min(w, ((bbox[2] + 1) // 2) * 2)
    y2 = min(h, ((bbox[3] + 1) // 2) * 2)
    if x2 <= x1 or y2 <= y1:
        Path(xy_file).write_text("empty", encoding="utf-8")
        return
    cropped = overlay.crop((x1, y1, x2, y2))
    cropped.save(crop_file, format="PNG", compress_level=1)
    Path(xy_file).write_text(f"{x1},{y1}", encoding="utf-8")


def _get_cropped_overlay(png_path: Optional[str]) -> Optional[Tuple[str, int, int]]:
    if not png_path or not os.path.exists(png_path):
        return None
    xy_file = f"{png_path}.xy"
    crop_file = f"{png_path}.crop.png"
    if not os.path.exists(xy_file):
        ov = Image.open(png_path).convert("RGBA")
        _save_overlay_with_crop_cache(ov, png_path)
    meta = Path(xy_file).read_text(encoding="utf-8").strip()
    if meta == "empty" or not os.path.exists(crop_file):
        return None
    x_s, y_s = meta.split(",")
    return crop_file, int(x_s), int(y_s)


def _paste_cropped_overlay_on_rgb(base_rgb: Image.Image, png_path: Optional[str]) -> Image.Image:
    spec = _get_cropped_overlay(png_path)
    if not spec:
        return base_rgb
    crop_file, x1, y1 = spec
    ov_crop = Image.open(crop_file).convert("RGBA")
    cw, ch = ov_crop.size
    region = base_rgb.crop((x1, y1, x1 + cw, y1 + ch)).convert("RGBA")
    blended = Image.alpha_composite(region, ov_crop).convert("RGB")
    out = base_rgb.copy()
    out.paste(blended, (x1, y1))
    return out


def render_transparent_overlay(
    output_png: str,
    width: int,
    height: int,
    banner_title: str,
    banner_subtitle: str,
    date_str: str,
    corner_label: str = "قسم مرور العارضة",
    custom_logo_path: Optional[str] = None,
    use_saved_traffic_logo: bool = True,
    emblem_main_text: str = "المرور",
    emblem_sub_text: str = "الأمن العام",
    theme_key: str = "emerald",
    layout_style: str = "classic_news",
    show_logo: bool = True,
    show_lower_third: bool = True,
    scene_label: Optional[str] = None,
    font_scale: float = 1.35,
) -> None:
    pal = THEME_PALETTES.get(theme_key, THEME_PALETTES["emerald"])
    acc = pal["accent"]
    acc_light = pal["accent_light"]

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    is_portrait = height > width
    base_dim = min(width, height)
    u = max(0.45, base_dim / 1080.0)

    def px(v: float) -> int:
        return max(1, int(round(v * u)))

    pad_x = int(width * 0.035)
    pad_y = int(height * 0.032)

    if show_lower_third and layout_style == "cinematic_minimal" and (banner_title.strip() or banner_subtitle.strip()):
        grad_h = int(height * (0.28 if is_portrait else 0.34))
        grad_top = height - grad_h
        g_steps = 128
        g_strip = Image.new("RGBA", (1, g_steps))
        for gi in range(g_steps):
            prog = gi / (g_steps - 1)
            alpha = int(215 * (prog ** 1.6))
            g_strip.putpixel((0, gi), (6, 12, 18, alpha))
        overlay.paste(g_strip.resize((width, grad_h), Image.Resampling.BILINEAR), (0, grad_top))
        draw = ImageDraw.Draw(overlay)

    if show_logo:
        logo_sz = int(base_dim * (0.12 if is_portrait else 0.125))
        emblem = build_official_emblem(
            size=logo_sz,
            custom_logo_path=custom_logo_path,
            use_saved_traffic_logo=use_saved_traffic_logo,
            emblem_main_text=emblem_main_text,
            emblem_sub_text=emblem_sub_text,
            theme_key=theme_key,
        )
        lx = width - pad_x - logo_sz
        ly = pad_y

        clean_corner = corner_label.strip()
        if clean_corner:
            f_corner = load_font(int(base_dim * 0.029 * min(font_scale, 1.28)), bold=True)
            cw, ch = measure_text(draw, clean_corner, f_corner)
            tag_h = max(ch + px(24), int(logo_sz * 0.56))
            tag_x1 = max(pad_x, lx - cw - px(40))
            tag_y1 = ly + (logo_sz - tag_h) // 2

            if layout_style == "sports_broadcast":
                sl = px(14)
                draw.polygon(
                    [
                        (tag_x1 + sl, tag_y1),
                        (lx + logo_sz // 2, tag_y1),
                        (lx + logo_sz // 2, tag_y1 + tag_h),
                        (tag_x1 - sl, tag_y1 + tag_h),
                    ],
                    fill=pal["tag_fill"],
                    outline=(*acc, 235),
                    width=px(2),
                )
            elif layout_style == "cinematic_minimal":
                draw.rounded_rectangle(
                    (tag_x1, tag_y1, lx + logo_sz // 2, tag_y1 + tag_h),
                    radius=tag_h // 2,
                    fill=(10, 14, 20, 145),
                )
            else:
                draw.rounded_rectangle(
                    (tag_x1, tag_y1, lx + logo_sz // 2, tag_y1 + tag_h),
                    radius=tag_h // 2,
                    fill=pal["tag_fill"],
                    outline=(*acc, 230),
                    width=px(3),
                )
            draw_ar_text(
                draw,
                (tag_x1 + (lx - tag_x1) // 2, tag_y1 + tag_h // 2),
                clean_corner,
                f_corner,
                (255, 255, 255, 255),
            )
        overlay.paste(emblem, (lx, ly), emblem)

    if scene_label:
        f_scene = load_font(int(base_dim * 0.028 * min(font_scale, 1.28)), bold=True)
        sw, sh = measure_text(draw, scene_label, f_scene)
        bx1, by1 = pad_x, pad_y + px(10)
        bx2, by2 = bx1 + sw + px(40), by1 + sh + px(22)
        draw.rounded_rectangle(
            (bx1, by1, bx2, by2),
            radius=(by2 - by1) // 2,
            fill=(10, 16, 24, 175) if layout_style == "cinematic_minimal" else pal["tag_fill"],
            outline=(*acc, 200),
            width=px(2),
        )
        draw_ar_text(draw, ((bx1 + bx2) // 2, (by1 + by2) // 2), scene_label, f_scene, (*acc_light, 255))

    if show_lower_third and (banner_title.strip() or banner_subtitle.strip()):
        bar_margin_x = int(width * 0.032)
        bar_bottom = height - int(height * (0.046 if is_portrait else 0.052))
        bar_right = width - bar_margin_x
        full_max_w = (width - 2 * bar_margin_x) - px(70)

        step_dec = max(2, px(2))
        title_px = int(base_dim * 0.038 * font_scale)
        min_title_px = px(26)
        f_bar_title = load_font(title_px, bold=True)
        while title_px > min_title_px:
            raw_wrapped = wrap_arabic_lines(draw, banner_title, f_bar_title, max_width=full_max_w, max_lines=5)
            if len(raw_wrapped) <= 2 and all(measure_text(draw, ln, f_bar_title)[0] <= full_max_w for ln in raw_wrapped):
                break
            title_px -= step_dec
            f_bar_title = load_font(title_px, bold=True)
        title_lines = wrap_arabic_lines(draw, banner_title, f_bar_title, max_width=full_max_w, max_lines=2) or [banner_title]

        sub_parts = [p.strip() for p in [banner_subtitle, date_str] if p and p.strip()]
        info_line_test = "  •  ".join(sub_parts)

        sub_px = int(base_dim * 0.027 * font_scale)
        min_sub_px = px(20)
        f_bar_sub = load_font(sub_px, bold=True)
        while info_line_test and sub_px > min_sub_px and measure_text(draw, info_line_test, f_bar_sub)[0] > full_max_w:
            sub_px -= step_dec
            f_bar_sub = load_font(sub_px, bold=True)

        _, th = measure_text(draw, title_lines[0], f_bar_title)
        _, sh = measure_text(draw, "نص", f_bar_sub) if info_line_test else (0, 0)
        line_spacing = int(th * 1.32)
        bar_h = int(len(title_lines) * line_spacing + (sh + px(22) if info_line_test else 0) + px(38))
        bar_top = bar_bottom - bar_h

        if layout_style == "cinematic_minimal":
            cx = width // 2
            cur_y = bar_top + px(16) + th // 2
            for tline in title_lines:
                draw_ar_text(
                    draw, (cx, cur_y), tline, f_bar_title, (255, 255, 255, 255),
                    anchor="mm", stroke_width=px(3), stroke_fill=(0, 0, 0, 210),
                )
                cur_y += line_spacing
            if info_line_test:
                line_y = bar_bottom - sh - px(24)
                draw.line([(cx - int(width * 0.18), line_y), (cx + int(width * 0.18), line_y)], fill=(*acc, 220), width=px(3))
                draw_ar_text(
                    draw, (cx, bar_bottom - px(10) - sh // 2), info_line_test, f_bar_sub, (*acc_light, 255),
                    anchor="mm", stroke_width=px(2), stroke_fill=(0, 0, 0, 200),
                )

        elif layout_style == "modern_floating":
            max_used_w = max(
                [measure_text(draw, ln, f_bar_title)[0] for ln in title_lines]
                + ([measure_text(draw, info_line_test, f_bar_sub)[0]] if info_line_test else [px(200)])
            )
            capsule_w = min(width - 2 * bar_margin_x, max_used_w + px(82))
            cap_left = bar_right - capsule_w

            draw.rounded_rectangle(
                (cap_left, bar_top, bar_right, bar_bottom),
                radius=px(28),
                fill=(pal["bar_fill"][0], pal["bar_fill"][1], pal["bar_fill"][2], 220),
                outline=(255, 255, 255, 65),
                width=px(2),
            )
            pill_m = px(14)
            draw.rounded_rectangle(
                (bar_right - px(22), bar_top + pill_m, bar_right - px(10), bar_bottom - pill_m),
                radius=px(6),
                fill=(*acc, 255),
            )
            text_right_x = bar_right - px(36)
            cur_y = bar_top + px(20) + th // 2
            for tline in title_lines:
                draw_ar_text(
                    draw, (text_right_x, cur_y), tline, f_bar_title, (255, 255, 255, 255),
                    anchor="rm", stroke_width=px(2), stroke_fill=(0, 0, 0, 180),
                )
                cur_y += line_spacing
            if info_line_test:
                draw_ar_text(draw, (text_right_x, bar_bottom - px(20) - sh // 2), info_line_test, f_bar_sub, (*acc_light, 255), anchor="rm")

        elif layout_style == "sports_broadcast":
            bar_left = bar_margin_x + px(24)
            slant = px(28)
            poly_main = [
                (bar_left + slant, bar_top),
                (bar_right, bar_top),
                (bar_right - slant, bar_bottom),
                (bar_left, bar_bottom),
            ]
            draw.polygon(poly_main, fill=pal["bar_fill"], outline=(*acc, 245))
            stripe_w = px(22)
            poly_stripe = [
                (bar_right - stripe_w, bar_top),
                (bar_right, bar_top),
                (bar_right - slant, bar_bottom),
                (bar_right - slant - stripe_w, bar_bottom),
            ]
            draw.polygon(poly_stripe, fill=(*acc, 255))
            draw.line([(bar_left + slant, bar_top), (bar_right, bar_top)], fill=(*acc_light, 255), width=px(4))

            text_right_x = bar_right - slant - stripe_w - px(18)
            cur_y = bar_top + px(20) + th // 2
            for tline in title_lines:
                draw_ar_text(
                    draw, (text_right_x, cur_y), tline, f_bar_title, (255, 255, 255, 255),
                    anchor="rm", stroke_width=px(2), stroke_fill=(4, 12, 24, 230),
                )
                cur_y += line_spacing
            if info_line_test:
                draw_ar_text(draw, (text_right_x, bar_bottom - px(20) - sh // 2), info_line_test, f_bar_sub, (*acc_light, 255), anchor="rm")

        else:
            bar_left = bar_margin_x
            accent_w = px(18)
            draw.rounded_rectangle(
                (bar_left, bar_top, bar_right, bar_bottom),
                radius=px(20),
                fill=pal["bar_fill"],
                outline=(*acc, 240),
                width=px(3),
            )
            draw.rounded_rectangle(
                (bar_right - accent_w, bar_top, bar_right, bar_bottom),
                radius=px(10),
                fill=(*acc, 255),
            )
            text_right_x = bar_right - accent_w - px(24)
            cur_y = bar_top + px(20) + th // 2
            for tline in title_lines:
                draw_ar_text(
                    draw, (text_right_x, cur_y), tline, f_bar_title, (255, 255, 255, 255),
                    anchor="rm", stroke_width=px(2), stroke_fill=(4, 15, 24, 230),
                )
                cur_y += line_spacing
            if info_line_test:
                draw_ar_text(draw, (text_right_x, bar_bottom - px(20) - sh // 2), info_line_test, f_bar_sub, (*acc_light, 255), anchor="rm")

    _save_overlay_with_crop_cache(overlay, output_png)


def generate_live_studio_preview(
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
    font_family_key: str = "kufi_royal",
    custom_font_path: Optional[str] = None,
    sample_image_bytes: Optional[bytes] = None,
) -> Tuple[Image.Image, Image.Image]:
    """Render instant 0.15s live preview of BOTH the Royal Intro Card and Scene Overlay!"""
    set_active_video_font(font_family_key, custom_font_path)
    w, h = (540, 960) if orientation == "portrait" else (960, 540)
    with tempfile.TemporaryDirectory(dir=str(WORK_ROOT)) as ptmp:
        intro_p = os.path.join(ptmp, "prev_intro.jpg")
        ov_p = os.path.join(ptmp, "prev_ov.png")

        render_intro_or_outro_card(
            output_png=intro_p,
            width=w,
            height=h,
            title=title,
            subtitle=subtitle,
            date_str=date_str,
            department_name=department_name,
            top_header_line1=top_header_line1,
            top_header_line2=top_header_line2,
            custom_logo_path=custom_logo_path,
            use_saved_traffic_logo=use_saved_traffic_logo,
            show_emblem_on_cards=show_logo,
            emblem_main_text=emblem_main_text,
            emblem_sub_text=emblem_sub_text,
            theme_key=theme_key,
            layout_style=layout_style,
            is_outro=False,
            font_scale=font_scale,
        )
        intro_img = Image.open(intro_p).convert("RGB")

        if sample_image_bytes:
            import io
            raw = ImageOps.exif_transpose(Image.open(io.BytesIO(sample_image_bytes))).convert("RGB")
            bg = ImageOps.fit(raw, (w // 8, h // 8), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(radius=2)).resize((w, h), Image.Resampling.BILINEAR)
            bg = Image.blend(bg, Image.new("RGB", (w, h), (8, 16, 24)), 0.42)
            fg = ImageOps.contain(raw, (w, h), Image.Resampling.LANCZOS)
            scene_bg = bg.copy()
            scene_bg.paste(fg, ((w - fg.width) // 2, (h - fg.height) // 2))
        else:
            strip = Image.new("RGB", (1, 128))
            for sy in range(128):
                ratio = sy / 127.0
                strip.putpixel((0, sy), (int(28 + 45 * (1 - ratio)), int(68 + 65 * (1 - ratio)), int(88 + 55 * (1 - ratio))))
            scene_bg = strip.resize((w, h), Image.Resampling.BILINEAR)

        c_mult, s_mult, b_mult = COLOR_GRADES.get(color_grade_key, COLOR_GRADES["cinema_hdr"])["pil"]
        if c_mult != 1.0:
            scene_bg = ImageEnhance.Contrast(scene_bg).enhance(c_mult)
        if s_mult != 1.0:
            scene_bg = ImageEnhance.Color(scene_bg).enhance(s_mult)
        if b_mult != 1.0:
            scene_bg = ImageEnhance.Brightness(scene_bg).enhance(b_mult)

        render_transparent_overlay(
            output_png=ov_p,
            width=w,
            height=h,
            banner_title=title,
            banner_subtitle=subtitle,
            date_str=date_str,
            corner_label=corner_label,
            custom_logo_path=custom_logo_path,
            use_saved_traffic_logo=use_saved_traffic_logo,
            emblem_main_text=emblem_main_text,
            emblem_sub_text=emblem_sub_text,
            theme_key=theme_key,
            layout_style=layout_style,
            show_logo=show_logo,
            show_lower_third=show_lower_third,
            scene_label=None,
            font_scale=font_scale,
        )
        ov_img = Image.open(ov_p).convert("RGBA")
        comp = Image.alpha_composite(scene_bg.convert("RGBA"), ov_img)
        cdraw = ImageDraw.Draw(comp)
        acc = THEME_PALETTES.get(theme_key, THEME_PALETTES["emerald"])["accent"]
        cdraw.rectangle((0, h - 5, int(w * 0.62), h), fill=(*acc, 255))
        return intro_img, comp.convert("RGB")



MOBILE_VIDEO_EXTS = {
    ".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v",
    ".3gp", ".3g2", ".ts", ".mts", ".m2ts", ".mpeg", ".mpg", ".wmv", ".flv",
}
MOBILE_IMAGE_EXTS = {
    ".jpg", ".jpeg", ".png", ".webp", ".bmp", ".jfif", ".heic", ".heif", ".avif", ".tiff", ".tif",
}


def open_any_image_rgb(image_path: str, ffmpeg_exe: Optional[str] = None) -> Image.Image:
    """Open any phone/PC photo, auto-fixing EXIF camera rotation and converting HEIC/HEIF via FFmpeg if needed."""
    try:
        with Image.open(image_path) as im:
            transposed = ImageOps.exif_transpose(im)
            return transposed.convert("RGB")
    except Exception:
        ff = ffmpeg_exe or get_ffmpeg_path()
        conv_jpg = f"{image_path}.conv.jpg"
        try:
            res = subprocess.run(
                [ff, "-y", "-i", image_path, "-frames:v", "1", "-q:v", "2", conv_jpg],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if res.returncode == 0 and os.path.exists(conv_jpg):
                with Image.open(conv_jpg) as im2:
                    return im2.convert("RGB")
        finally:
            if os.path.exists(conv_jpg):
                try:
                    os.remove(conv_jpg)
                except Exception:
                    pass
        raise RuntimeError(f"تعذر قراءة ملف الصورة: {os.path.basename(image_path)}")


def inspect_mobile_or_pc_media(file_path: str, orig_name: str = "", mime_type: str = "") -> Tuple[Optional[str], str]:
    """
    Detect whether an uploaded file from Android/iOS Gallery, Google Photos Picker (often extensionless like '1000119463'),
    or PC is a 'video' or 'image', and ensure file_path has a clean extension for FFmpeg.
    Returns (kind_or_None, normalized_file_path).
    """
    ext = Path(orig_name or file_path).suffix.lower()
    mime = (mime_type or "").lower().strip()

    kind: Optional[str] = None
    if mime.startswith("video/") or ext in MOBILE_VIDEO_EXTS:
        kind = "video"
    elif mime.startswith("image/") or ext in MOBILE_IMAGE_EXTS:
        kind = "image"
    else:
        # Fallback for extensionless Android content:// picker files with generic application/octet-stream MIME
        try:
            with Image.open(file_path) as im:
                im.verify()
            kind = "image"
        except Exception:
            ff = get_ffmpeg_path()
            meta = probe_media_with_ffmpeg(ff, file_path)
            if int(meta.get("width", 0)) > 0 and float(meta.get("duration", 0.0)) > 0.0:
                kind = "video"

    if kind is None:
        return None, file_path

    # Ensure path on disk has a valid media extension if Android picker stripped it
    cur_ext = Path(file_path).suffix.lower()
    if not cur_ext:
        default_ext = ".mp4" if kind == "video" else ".jpg"
        new_path = f"{file_path}{default_ext}"
        try:
            os.replace(file_path, new_path)
            file_path = new_path
        except Exception:
            pass

    return kind, file_path


def probe_media_with_ffmpeg(ffmpeg_exe: str, media_path: str) -> Dict[str, object]:
    proc = subprocess.run(
        [ffmpeg_exe, "-hide_banner", "-i", media_path],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    info_text = (proc.stderr or "") + "\n" + (proc.stdout or "")

    duration = 0.0
    m_dur = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", info_text)
    if m_dur:
        hh, mm, ss = int(m_dur.group(1)), int(m_dur.group(2)), float(m_dur.group(3))
        duration = hh * 3600 + mm * 60 + ss

    has_audio = bool(re.search(r"Stream\s+#\d+:\d+.*Audio:", info_text))

    vw, vh = 0, 0
    m_dim = re.search(r"Stream\s+#\d+:\d+.*Video:.*?\s(\d{2,5})x(\d{2,5})\b", info_text)
    if m_dim:
        vw, vh = int(m_dim.group(1)), int(m_dim.group(2))
        if re.search(r"rotation of -?(?:90|270)", info_text, re.IGNORECASE):
            vw, vh = vh, vw

    return {"duration": duration, "has_audio": has_audio, "width": vw, "height": vh}


def _video_encoding_flags(resolution_key: str = "fhd_whatsapp", still_tune: bool = False) -> List[str]:
    prof = RESOLUTION_PROFILES.get(resolution_key, RESOLUTION_PROFILES["fhd_whatsapp"])
    flags = list(prof["flags"])
    if still_tune:
        flags += ["-tune", "stillimage"]
    return flags


def _camera_zoompan_expr(motion_idx: int, total_frames: int, width: int, height: int) -> str:
    """Alternate 4 smooth Hollywood documentary camera movements across still photos!"""
    mode = motion_idx % 4
    n = max(1, total_frames)
    if mode == 0:
        return f"zoompan=z='min(1.0+0.055*on/{n},1.055)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={width}x{height}:fps=30"
    elif mode == 1:
        return f"zoompan=z='max(1.055-0.055*on/{n},1.0)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={width}x{height}:fps=30"
    elif mode == 2:
        return f"zoompan=z='1.05':x='(iw-iw/zoom)*(1-on/{n})':y='ih/2-(ih/zoom/2)':d={n}:s={width}x{height}:fps=30"
    else:
        return f"zoompan=z='1.05':x='(iw-iw/zoom)*(on/{n})':y='ih/2-(ih/zoom/2)':d={n}:s={width}x{height}:fps=30"


def encode_still_segment(
    ffmpeg_exe: str,
    image_path: str,
    output_mp4: str,
    duration_sec: float,
    width: int,
    height: int,
    corner_png: Optional[str] = None,
    lower_third_png: Optional[str] = None,
    auto_hide_lower_third: bool = False,
    color_grade_key: str = "cinema_hdr",
    motion_idx: int = 0,
    enable_transitions: bool = True,
    with_sfx: bool = False,
    show_progress_bar: bool = False,
    seg_start_sec: float = 0.0,
    est_total_sec: float = 10.0,
    progress_hex: str = "0xCDA85C",
    resolution_key: str = "fhd_whatsapp",
) -> None:
    raw = open_any_image_rgb(image_path, ffmpeg_exe=ffmpeg_exe)
    is_card = (corner_png is None and lower_third_png is None)
    if raw.size == (width, height) and is_card:
        base_rgb = raw
    else:
        small_w, small_h = max(32, min(240, width // 12)), max(32, min(240, height // 12))
        bg = ImageOps.fit(raw, (small_w, small_h), Image.Resampling.BILINEAR)
        bg = bg.filter(ImageFilter.GaussianBlur(radius=3)).resize((width, height), Image.Resampling.BILINEAR)
        dark = Image.new("RGB", (width, height), (8, 16, 24))
        bg = Image.blend(bg, dark, alpha=0.45)

        fg = ImageOps.contain(raw, (width, height), Image.Resampling.LANCZOS)
        canvas = bg.copy()
        ox = (width - fg.width) // 2
        oy = (height - fg.height) // 2
        canvas.paste(fg, (ox, oy))
        base_rgb = canvas

    is_ultra_res = min(width, height) >= 2160
    total_frames = max(1, int(round(duration_sec * 30)))

    # At 4K/8K on still scenes, pre-apply color grade and static overlays in Pillow once (30x faster!)
    need_dynamic_lt = bool(lower_third_png and auto_hide_lower_third and duration_sec > 2.2)
    if (not is_card) and is_ultra_res:
        c_mult, s_mult, b_mult = COLOR_GRADES.get(color_grade_key, COLOR_GRADES["natural"])["pil"]
        if c_mult != 1.0:
            base_rgb = ImageEnhance.Contrast(base_rgb).enhance(c_mult)
        if s_mult != 1.0:
            base_rgb = ImageEnhance.Color(base_rgb).enhance(s_mult)
        if b_mult != 1.0:
            base_rgb = ImageEnhance.Brightness(base_rgb).enhance(b_mult)
        if corner_png:
            base_rgb = _paste_cropped_overlay_on_rgb(base_rgb, corner_png)
        if lower_third_png and not need_dynamic_lt:
            base_rgb = _paste_cropped_overlay_on_rgb(base_rgb, lower_third_png)

    base_jpg = f"{output_mp4}.base.jpg"
    base_rgb.save(base_jpg, format="JPEG", quality=96, subsampling=0)

    fade_d = min(0.42, duration_sec * 0.2)
    fade_out_st = max(0.0, duration_sec - fade_d)
    use_sfx = with_sfx and enable_transitions and DEFAULT_SFX_PATH.exists()

    grade_flt = COLOR_GRADES.get(color_grade_key, COLOR_GRADES["natural"])["ffmpeg"] if (not is_card and not is_ultra_res) else ""
    grade_prefix = f"{grade_flt}," if grade_flt else ""

    try:
        if not is_card:
            cmd = [ffmpeg_exe, "-y", "-i", base_jpg]
            if is_ultra_res:
                f_parts = [
                    f"[0:v]format=yuv420p,setsar=1,loop=loop={total_frames}:size=1:start=0,"
                    f"setpts=N/(30*TB),trim=duration={duration_sec:.2f}[v0]"
                ]
            else:
                zp = _camera_zoompan_expr(motion_idx, total_frames, width, height)
                f_parts = [f"[0:v]{grade_prefix}scale={int(width*1.07)}:{int(height*1.07)},{zp},setsar=1[v0]"]
            cur_v = "[v0]"
            next_in = 1

            if (not is_ultra_res) and corner_png:
                c_spec = _get_cropped_overlay(corner_png)
                if c_spec:
                    c_file, cx_pos, cy_pos = c_spec
                    cmd += ["-i", c_file]
                    f_parts.append(
                        f"[{next_in}:v]format=rgba,loop=loop=-1:size=1:start=0,setpts=N/(30*TB)[vc_in];"
                        f"{cur_v}[vc_in]overlay=x={cx_pos}:y={cy_pos}:format=auto:shortest=1[vc]"
                    )
                    cur_v = "[vc]"
                    next_in += 1

            if lower_third_png and ((not is_ultra_res) or need_dynamic_lt):
                lt_spec = _get_cropped_overlay(lower_third_png)
                if lt_spec:
                    lt_file, ltx, lty = lt_spec
                    cmd += ["-i", lt_file]
                    if need_dynamic_lt:
                        lt_out = max(1.2, min(duration_sec - 0.6, 5.2))
                        f_parts.append(
                            f"[{next_in}:v]format=rgba,loop=loop=-1:size=1:start=0,setpts=N/(30*TB),"
                            f"fade=t=in:st=0.25:d=0.45:alpha=1,fade=t=out:st={lt_out:.2f}:d=0.55:alpha=1[ltf];"
                            f"{cur_v}[ltf]overlay=x={ltx}:y={lty}:format=auto:shortest=1[vlt]"
                        )
                    else:
                        f_parts.append(
                            f"[{next_in}:v]format=rgba,loop=loop=-1:size=1:start=0,setpts=N/(30*TB)[lt_in];"
                            f"{cur_v}[lt_in]overlay=x={ltx}:y={lty}:format=auto:shortest=1[vlt]"
                        )
                    cur_v = "[vlt]"
                    next_in += 1

            if show_progress_bar and est_total_sec > 0.5:
                bar_h = max(6, (int(7 * min(width, height) / 1080) // 2) * 2)
                f_parts.append(
                    f"color=c={progress_hex}:s={width}x{bar_h}:r=30:d={duration_sec + 0.2:.2f}[pbar];"
                    f"{cur_v}[pbar]overlay=x='-W+W*min(1,({seg_start_sec:.2f}+t)/{est_total_sec:.2f})':y=H-{bar_h}:shortest=1[vp]"
                )
                cur_v = "[vp]"

            fade_tail = (
                f"fade=t=in:st=0:d={fade_d:.2f},fade=t=out:st={fade_out_st:.2f}:d={fade_d:.2f},format=yuv420p,setsar=1"
                if enable_transitions
                else "format=yuv420p,setsar=1"
            )
            f_parts.append(f"{cur_v}{fade_tail}[vout]")

            cmd += ["-f", "lavfi", "-t", f"{duration_sec:.2f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
            null_a_idx = next_in
            next_in += 1

            if use_sfx:
                cmd += ["-i", str(DEFAULT_SFX_PATH)]
                sfx_idx = next_in
                f_parts.append(
                    f"[{sfx_idx}:a]aresample=44100,aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,volume=0.30,apad[sfx];"
                    f"[{null_a_idx}:a][sfx]amix=inputs=2:duration=first:normalize=0[aout]"
                )
                cmd += ["-filter_complex", ";".join(f_parts), "-map", "[vout]", "-map", "[aout]"]
            else:
                cmd += ["-filter_complex", ";".join(f_parts), "-map", "[vout]", "-map", f"{null_a_idx}:a:0"]
        else:
            fade_part = (
                f",fade=t=in:st=0:d={fade_d:.2f},fade=t=out:st={fade_out_st:.2f}:d={fade_d:.2f}"
                if enable_transitions
                else ""
            )
            vf_card = (
                f"format=yuv420p,setsar=1,loop=loop={total_frames}:size=1:start=0,"
                f"setpts=N/(30*TB),trim=duration={duration_sec:.2f}{fade_part}"
            )
            cmd = [
                ffmpeg_exe, "-y",
                "-i", base_jpg,
                "-f", "lavfi", "-t", f"{duration_sec:.2f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
            ]
            if use_sfx:
                cmd += ["-i", str(DEFAULT_SFX_PATH)]
                fc_card = (
                    f"[0:v]{vf_card}[vout];"
                    f"[2:a]aresample=44100,aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,volume=0.30,apad[sfx];"
                    f"[1:a][sfx]amix=inputs=2:duration=first:normalize=0[aout]"
                )
                cmd += ["-filter_complex", fc_card, "-map", "[vout]", "-map", "[aout]"]
            else:
                cmd += ["-vf", vf_card, "-map", "0:v:0", "-map", "1:a:0"]

        cmd += _video_encoding_flags(resolution_key, still_tune=(is_card or is_ultra_res)) + [
            "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
            "-shortest", output_mp4,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg still segment error:\n{res.stderr[-800:]}")
    finally:
        if os.path.exists(base_jpg):
            os.remove(base_jpg)


def encode_video_segment(
    ffmpeg_exe: str,
    video_path: str,
    output_mp4: str,
    width: int,
    height: int,
    corner_png: Optional[str] = None,
    lower_third_png: Optional[str] = None,
    auto_hide_lower_third: bool = False,
    color_grade_key: str = "cinema_hdr",
    keep_original_audio: bool = False,
    enable_transitions: bool = True,
    with_sfx: bool = False,
    show_progress_bar: bool = False,
    seg_start_sec: float = 0.0,
    est_total_sec: float = 10.0,
    progress_hex: str = "0xCDA85C",
    resolution_key: str = "fhd_whatsapp",
) -> float:
    meta = probe_media_with_ffmpeg(ffmpeg_exe, video_path)
    dur = float(meta["duration"]) or 4.0
    has_audio = bool(meta["has_audio"]) and keep_original_audio
    vw, vh = int(meta.get("width", 0)), int(meta.get("height", 0))

    grade_flt = COLOR_GRADES.get(color_grade_key, COLOR_GRADES["natural"])["ffmpeg"]
    fg_grade = f",{grade_flt}" if grade_flt else ""
    scale_flag = "fast_bilinear" if min(width, height) >= 2160 else "bicubic"

    # Fast path when input video aspect ratio already matches output frame (no sidebars visible anyway, zero cropping!)
    same_aspect = vw > 0 and vh > 0 and abs((vw / vh) - (width / height)) < 0.025
    if same_aspect:
        f_parts = [
            f"[0:v]fps=30,scale={width}:{height}:force_original_aspect_ratio=decrease:flags={scale_flag},"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black{fg_grade},setsar=1[v0]"
        ]
    else:
        small_w = max(64, min(240, width // 12) // 2 * 2)
        small_h = max(64, min(240, height // 12) // 2 * 2)
        f_parts = [
            f"[0:v]fps=30,split=2[vbg][vfg];"
            f"[vbg]scale={small_w}:{small_h}:force_original_aspect_ratio=increase,"
            f"crop={small_w}:{small_h},boxblur=3:1,eq=brightness=-0.18,"
            f"scale={width}:{height}:flags=fast_bilinear[bg];"
            f"[vfg]scale={width}:{height}:force_original_aspect_ratio=decrease:flags={scale_flag}{fg_grade}[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[v0]"
        ]

    cur_v = "[v0]"
    cmd = [ffmpeg_exe, "-y", "-i", video_path]
    next_in = 1

    if corner_png:
        c_spec = _get_cropped_overlay(corner_png)
        if c_spec:
            c_file, cx_pos, cy_pos = c_spec
            cmd += ["-i", c_file]
            f_parts.append(
                f"[{next_in}:v]format=rgba,loop=loop=-1:size=1:start=0,setpts=N/(30*TB)[vc_in];"
                f"{cur_v}[vc_in]overlay=x={cx_pos}:y={cy_pos}:format=auto:shortest=1[vc]"
            )
            cur_v = "[vc]"
            next_in += 1

    if lower_third_png:
        lt_spec = _get_cropped_overlay(lower_third_png)
        if lt_spec:
            lt_file, ltx, lty = lt_spec
            cmd += ["-i", lt_file]
            if auto_hide_lower_third and dur > 3.0:
                lt_out = min(5.5, dur - 0.8)
                f_parts.append(
                    f"[{next_in}:v]format=rgba,loop=loop=-1:size=1:start=0,setpts=N/(30*TB),"
                    f"fade=t=in:st=0.35:d=0.50:alpha=1,fade=t=out:st={lt_out:.2f}:d=0.65:alpha=1[ltf];"
                    f"{cur_v}[ltf]overlay=x={ltx}:y={lty}:format=auto:shortest=1[vlt]"
                )
            else:
                f_parts.append(
                    f"[{next_in}:v]format=rgba,loop=loop=-1:size=1:start=0,setpts=N/(30*TB)[lt_in];"
                    f"{cur_v}[lt_in]overlay=x={ltx}:y={lty}:format=auto:shortest=1[vlt]"
                )
            cur_v = "[vlt]"
            next_in += 1

    if show_progress_bar and est_total_sec > 0.5:
        bar_h = max(6, (int(7 * min(width, height) / 1080) // 2) * 2)
        f_parts.append(
            f"color=c={progress_hex}:s={width}x{bar_h}:r=30:d={dur + 0.5:.2f}[pbar];"
            f"{cur_v}[pbar]overlay=x='-W+W*min(1,({seg_start_sec:.2f}+t)/{est_total_sec:.2f})':y=H-{bar_h}:shortest=1[vp]"
        )
        cur_v = "[vp]"

    fade_tail = "format=yuv420p,setsar=1"
    if enable_transitions and dur > 0.8:
        fade_d = min(0.35, dur * 0.15)
        fade_out_st = max(0.0, dur - fade_d)
        fade_tail = f"fade=t=in:st=0:d={fade_d:.2f},fade=t=out:st={fade_out_st:.2f}:d={fade_d:.2f},format=yuv420p,setsar=1"
    f_parts.append(f"{cur_v}{fade_tail}[vout]")

    use_sfx = with_sfx and enable_transitions and DEFAULT_SFX_PATH.exists()

    if has_audio:
        if use_sfx:
            cmd += ["-i", str(DEFAULT_SFX_PATH)]
            sfx_idx = next_in
            f_parts.append(
                f"[0:a]aresample=44100,aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[va];"
                f"[{sfx_idx}:a]aresample=44100,aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,volume=0.28,apad[sfx];"
                f"[va][sfx]amix=inputs=2:duration=first:normalize=0[aout]"
            )
            cmd += ["-filter_complex", ";".join(f_parts), "-map", "[vout]", "-map", "[aout]"]
        else:
            f_parts.append("[0:a]aresample=44100,aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[aout]")
            cmd += ["-filter_complex", ";".join(f_parts), "-map", "[vout]", "-map", "[aout]"]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
        null_idx = next_in
        next_in += 1
        if use_sfx:
            cmd += ["-i", str(DEFAULT_SFX_PATH)]
            sfx_idx = next_in
            f_parts.append(
                f"[{sfx_idx}:a]aresample=44100,aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,volume=0.32,apad[sfx];"
                f"[{null_idx}:a][sfx]amix=inputs=2:duration=first:normalize=0[aout]"
            )
            cmd += ["-filter_complex", ";".join(f_parts), "-map", "[vout]", "-map", "[aout]", "-shortest"]
        else:
            cmd += ["-filter_complex", ";".join(f_parts), "-map", "[vout]", "-map", f"{null_idx}:a:0", "-shortest"]

    cmd += _video_encoding_flags(resolution_key) + [
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2", output_mp4,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"فشل معالجة مقطع الفيديو:\n{res.stderr[-900:]}")
    return dur


def master_broadcast_voice_audio(raw_audio_path: str, mastered_mp3_path: str) -> bool:
    ffmpeg_exe = get_ffmpeg_path()
    af_chain = (
        "aresample=44100,"
        "aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,"
        "highpass=f=65,"
        "equalizer=f=125:width_type=q:width=1.1:g=2.4,"
        "equalizer=f=3400:width_type=q:width=1.3:g=1.6,"
        "acompressor=threshold=-18dB:ratio=2.1:attack=18:release=200:makeup=2.0dB,"
        "alimiter=limit=0.95"
    )
    cmd = [
        ffmpeg_exe, "-y", "-i", raw_audio_path,
        "-af", af_chain,
        "-c:a", "libmp3lame", "-b:a", "192k", "-ar", "44100", "-ac", "2",
        mastered_mp3_path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return res.returncode == 0 and os.path.exists(mastered_mp3_path) and os.path.getsize(mastered_mp3_path) > 800


async def _synthesize_edge_tts(
    text: str,
    out_mp3: str,
    voice: str = "ar-OM-AbdullahNeural",
    speech_rate: str = "+0%",
) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text=text, voice=voice, rate=speech_rate, pitch="+0Hz")
    await communicate.save(out_mp3)


def generate_arabic_voiceover(
    text: str,
    out_mp3: str,
    voice: str = "ar-OM-AbdullahNeural",
    speech_rate: str = "+0%",
) -> bool:
    cleaned = clean_tts_arabic_script(text)
    if not cleaned:
        return False

    raw_mp3 = f"{out_mp3}.edge_raw.mp3"
    try:
        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(
                _synthesize_edge_tts(cleaned, raw_mp3, voice=voice, speech_rate=speech_rate)
            )
        finally:
            try:
                loop.close()
            except Exception:
                pass

        if os.path.exists(raw_mp3) and os.path.getsize(raw_mp3) > 800:
            ok = master_broadcast_voice_audio(raw_mp3, out_mp3)
            if os.path.exists(raw_mp3):
                os.remove(raw_mp3)
            return ok
        return False
    except Exception:
        return False


def finalize_master_audio(
    ffmpeg_exe: str,
    concat_mp4: str,
    final_mp4: str,
    total_duration: float,
    music_path: Optional[str] = None,
    music_volume: float = 0.35,
    voiceover_mp3: Optional[str] = None,
    start_delay_ms: int = 1200,
) -> None:
    """
    Studio TV Audio Mixer with Automatic Dynamic Fader Ducking & Swell:
    Music plays richly during Intro -> smoothly ducks down while announcer speaks ->
    smoothly swells back up after announcer finishes to carry the remaining scenes emotionally!
    """
    has_music = bool(music_path and os.path.exists(music_path))
    has_vo = bool(voiceover_mp3 and os.path.exists(voiceover_mp3))

    if not has_music and not has_vo:
        if concat_mp4 != final_mp4:
            os.replace(concat_mp4, final_mp4)
        return

    cmd = [ffmpeg_exe, "-y", "-i", concat_mp4]
    filter_parts = ["[0:a]aresample=44100,aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[base_a]"]
    mix_inputs = ["[base_a]"]
    next_idx = 1

    vo_dur = 0.0
    if has_vo and voiceover_mp3:
        vo_dur = float(probe_media_with_ffmpeg(ffmpeg_exe, voiceover_mp3)["duration"]) or 8.0

    if has_music:
        cmd += ["-stream_loop", "-1", "-i", str(music_path)]
        fade_out_st = max(0.5, total_duration - 2.5)
        if has_vo and vo_dur > 0.5:
            vo_st = max(0.2, start_delay_ms / 1000.0 - 0.3)
            vo_end = vo_st + vo_dur + 0.6
            ducked_vol = min(music_volume * 0.38, 0.14)
            drop_amt = max(0.0, music_volume - ducked_vol)
            vol_expr = f"'{music_volume:.3f}-{drop_amt:.3f}*clip((t-{vo_st:.2f})/0.6,0,1)*clip(({vo_end:.2f}-t)/0.9,0,1)'"
            vol_filter = f"volume={vol_expr}:eval=frame"
        else:
            vol_filter = f"volume={music_volume:.3f}"

        filter_parts.append(
            f"[{next_idx}:a]atrim=0:{total_duration:.2f},asetpts=PTS-STARTPTS,"
            f"aresample=44100,aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,"
            f"afade=t=in:st=0:d=1.4,afade=t=out:st={fade_out_st:.2f}:d=2.5,"
            f"{vol_filter}[mus_a]"
        )
        mix_inputs.append("[mus_a]")
        next_idx += 1

    if has_vo:
        cmd += ["-i", str(voiceover_mp3)]
        filter_parts.append(
            f"[{next_idx}:a]aresample=44100,aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,"
            f"adelay={start_delay_ms}|{start_delay_ms},apad[vo_a]"
        )
        mix_inputs.append("[vo_a]")
        next_idx += 1

    n_in = len(mix_inputs)
    filter_parts.append(
        f"{''.join(mix_inputs)}amix=inputs={n_in}:duration=first:dropout_transition=0:normalize=0,"
        f"alimiter=limit=0.94:attack=5:release=50[aout]"
    )

    cmd += [
        "-filter_complex", ";".join(filter_parts),
        "-map", "0:v:0", "-map", "[aout]",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
        "-movflags", "+faststart", final_mp4,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        if concat_mp4 != final_mp4 and os.path.exists(concat_mp4):
            os.replace(concat_mp4, final_mp4)


def generate_smart_official_copy(
    mission_type: str,
    raw_notes: str,
    date_str: str,
    entity_name: str = "",
    identity_mode: str = "traffic",
) -> Dict[str, str]:
    notes = raw_notes.strip() or mission_type
    clean_entity = entity_name.strip()

    if identity_mode == "sports" or "كرة قدم" in mission_type or "رياض" in mission_type:
        sub_lbl = f"{clean_entity} • تغطية رياضية خاصة" if clean_entity else "تغطية كروية وميدانية خاصة"
        return {
            "title": f"تغطية كروية | {notes}",
            "subtitle": sub_lbl,
            "voiceover": (
                f"أهلاً بكم في هذه التغطية الرياضية الخاصة التي ترصد أجمل اللحظات واللقطات الحماسية من {notes}.\n"
                "حيث حضرت الإثارة والندية والمهارات الكروية الرائعة وسط تفاعل كبير وحضور مميز على أرضية الميدان.\n"
                f"{'ننقلها لكم عبر ' + clean_entity + ' ، ' if clean_entity else ''}مع تمنياتنا لكم بمشاهدة ممتعة."
            ),
        }

    if identity_mode == "tourism":
        sub_lbl = f"{clean_entity} • جمال الطبيعة والأجواء" if clean_entity else "توثيق جمال الطبيعة والأمطار"
        return {
            "title": f"لقطات ومشاهد | {notes}",
            "subtitle": sub_lbl,
            "voiceover": (
                f"مشاهد ساحرة تأخذكم في جولة هادئة لرصد الأجواء الجميلة والمناظر الخلابة من {notes}.\n"
                "حيث تتعانق السحب مع قمم الجبال والطبيعة الخضراء في لوحة ربانية تبعث على الراحة والجمال."
            ),
        }

    if identity_mode == "celebration":
        sub_lbl = f"{clean_entity} • مناسبات وتكريم" if clean_entity else "تغطية احتفالية خاصة"
        return {
            "title": f"تغطية خاصة | {notes}",
            "subtitle": sub_lbl,
            "voiceover": (
                f"في ليلة عامرة بالود والوفاء ، نصحبكم في هذه التغطية المميزة لتوثيق مراسم ومشاهد {notes}.\n"
                "وسط حضور كريم ومشاعر صادقة تجسد روح الإخاء والتقدير ، سائلين الله دوام الأفراح والمسرات."
            ),
        }

    if identity_mode in ("media", "gov", "charity"):
        sub_lbl = clean_entity if clean_entity else "توثيق وتغطية إعلامية"
        return {
            "title": f"{mission_type} | {notes}",
            "subtitle": sub_lbl,
            "voiceover": (
                f"توثيق مرئي يستعرض أبرز الأعمال والمشاهد المميزة الخاصة بـ {notes}.\n"
                f"حيث تتكامل الجهود المخلصة والتنظيم المميز {'بإشراف ' + clean_entity + ' ' if clean_entity else ''}لتقديم نموذج مشرف يليق بالجميع."
            ),
        }

    dept = clean_entity or "قسم مرور محافظة الحُرَّث"
    return {
        "title": f"{mission_type} | {notes}",
        "subtitle": f"مرور منطقة جازان • {dept}",
        "voiceover": (
            f"في إطار الجهود الميدانية المستمرة لمرور منطقة جازان ، باشر {dept} أعماله الميدانية في {notes}.\n"
            "وشملت المهام تنظيم وانسيابية الحركة المرورية ومتابعة السلامة على الطرق لخدمة المواطنين ومرتادي المحافظة."
        ),
    }


def build_official_montage(
    media_items: List[Dict[str, object]],
    output_mp4_path: str,
    orientation: str,
    title: str,
    subtitle: str,
    date_str: str,
    department_name: str = "قسم مرور محافظة الحُرَّث",
    corner_label: Optional[str] = None,
    top_header_line1: str = "",
    top_header_line2: str = "",
    outro_main_text: str = "",
    outro_sub_text: str = "",
    outro_footer_motto: str = "",
    use_saved_traffic_logo: bool = True,
    emblem_main_text: str = "المرور",
    emblem_sub_text: str = "الأمن العام",
    theme_key: str = "emerald",
    layout_style: str = "classic_news",
    color_grade_key: str = "cinema_hdr",
    auto_hide_lower_third: bool = False,
    show_progress_bar: bool = True,
    resolution_key: str = "fhd_whatsapp",
    audio_mode: str = "music_only",
    voiceover_text: str = "",
    voice_name: str = "ar-OM-AbdullahNeural",
    speech_rate: str = "+0%",
    pregenerated_vo_path: Optional[str] = None,
    music_volume: float = 0.35,
    selected_music_path: Optional[str] = None,
    enable_transitions: bool = True,
    font_scale: float = 1.35,
    font_family_key: str = "kufi_royal",
    custom_font_path: Optional[str] = None,
    photo_duration: float = 4.0,
    include_intro: bool = True,
    include_outro: bool = True,
    show_logo: bool = True,
    show_lower_third: bool = True,
    show_scene_numbers: bool = True,
    custom_logo_path: Optional[str] = None,
    delete_inputs_after_encode: bool = False,
    progress_callback: Optional[Callable[[float, str], None]] = None,
) -> Dict[str, object]:
    if not media_items:
        raise ValueError("يرجى رفع صورة واحدة أو مقطع فيديو واحد على الأقل.")
    set_active_video_font(font_family_key, custom_font_path)

    ffmpeg_exe = get_ffmpeg_path()
    eff_res_key = resolution_key
    if os.path.exists("/mount/src") and eff_res_key in ("uhd_4k", "uhd_8k"):
        eff_res_key = "qhd_2k"
    res_prof = RESOLUTION_PROFILES.get(eff_res_key, RESOLUTION_PROFILES["fhd_whatsapp"])
    width, height = res_prof["portrait"] if orientation == "portrait" else res_prof["landscape"]
    resolution_key = eff_res_key
    eff_corner_label = corner_label if corner_label is not None else department_name
    pal = THEME_PALETTES.get(theme_key, THEME_PALETTES["emerald"])
    progress_hex = pal.get("accent_hex", "0xCDA85C")

    def notify(pct: float, msg: str) -> None:
        if progress_callback:
            progress_callback(min(max(pct, 0.0), 1.0), msg)

    WORK_ROOT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="job_", dir=str(WORK_ROOT)) as tmpdir:
        tmp = Path(tmpdir)
        segments: List[Path] = []
        total_items = len(media_items)
        total_steps = total_items + (1 if include_intro else 0) + (1 if include_outro else 0) + 1
        step_idx = 0

        est_scenes_dur = sum(
            float(it.get("duration", photo_duration)) if str(it["kind"]) == "image" else 8.0
            for it in media_items
        )
        running_t = 0.0

        if include_intro:
            notify(step_idx / total_steps, f"جاري تصميم شاشة البداية الملكية الفخمة ({width}×{height})...")
            intro_jpg = tmp / "intro.jpg"
            intro_mp4 = tmp / "seg_000_intro.mp4"
            render_intro_or_outro_card(
                output_png=str(intro_jpg),
                width=width,
                height=height,
                title=title,
                subtitle=subtitle,
                date_str=date_str,
                department_name=department_name,
                top_header_line1=top_header_line1,
                top_header_line2=top_header_line2,
                outro_main_text=outro_main_text,
                outro_sub_text=outro_sub_text,
                outro_footer_motto=outro_footer_motto,
                custom_logo_path=custom_logo_path,
                use_saved_traffic_logo=use_saved_traffic_logo,
                show_emblem_on_cards=show_logo,
                emblem_main_text=emblem_main_text,
                emblem_sub_text=emblem_sub_text,
                theme_key=theme_key,
                layout_style=layout_style,
                is_outro=False,
                font_scale=font_scale,
            )
            encode_still_segment(
                ffmpeg_exe=ffmpeg_exe,
                image_path=str(intro_jpg),
                output_mp4=str(intro_mp4),
                duration_sec=3.5,
                width=width,
                height=height,
                enable_transitions=enable_transitions,
                with_sfx=False,
                resolution_key=resolution_key,
            )
            if intro_jpg.exists():
                intro_jpg.unlink()
            segments.append(intro_mp4)
            step_idx += 1

        keep_orig_audio = audio_mode in ("original", "original_with_music")

        lt_shared_png: Optional[Path] = None
        if show_lower_third and (title.strip() or subtitle.strip()):
            lt_shared_png = tmp / "lower_third_only.png"
            render_transparent_overlay(
                output_png=str(lt_shared_png),
                width=width,
                height=height,
                banner_title=title,
                banner_subtitle=subtitle,
                date_str=date_str,
                corner_label="",
                custom_logo_path=custom_logo_path,
                use_saved_traffic_logo=use_saved_traffic_logo,
                emblem_main_text=emblem_main_text,
                emblem_sub_text=emblem_sub_text,
                theme_key=theme_key,
                layout_style=layout_style,
                show_logo=False,
                show_lower_third=True,
                scene_label=None,
                font_scale=font_scale,
            )

        corner_shared_png: Optional[Path] = None
        if show_logo and not (show_scene_numbers and total_items > 1):
            corner_shared_png = tmp / "corner_shared.png"
            render_transparent_overlay(
                output_png=str(corner_shared_png),
                width=width,
                height=height,
                banner_title="",
                banner_subtitle="",
                date_str="",
                corner_label=eff_corner_label,
                custom_logo_path=custom_logo_path,
                use_saved_traffic_logo=use_saved_traffic_logo,
                emblem_main_text=emblem_main_text,
                emblem_sub_text=emblem_sub_text,
                theme_key=theme_key,
                layout_style=layout_style,
                show_logo=show_logo,
                show_lower_third=False,
                scene_label=None,
                font_scale=font_scale,
            )

        for idx, item in enumerate(media_items, start=1):
            if "materialize" in item and callable(item["materialize"]):
                src_path = str(item["materialize"](tmp, idx))
            else:
                src_path = str(item["path"])

            kind = str(item["kind"])
            orig_name = str(item.get("name", f"item_{idx}"))
            notify(
                step_idx / total_steps,
                f"جاري الإخراج السينمائي للمشهد ({idx} من {total_items}) بدقة {width}×{height}: {orig_name}...",
            )

            if kind == "video":
                v_dur = float(probe_media_with_ffmpeg(ffmpeg_exe, src_path)["duration"]) or 8.0
                est_scenes_dur = max(running_t + v_dur + (total_items - idx) * 4.0, est_scenes_dur + (v_dur - 8.0))
            else:
                v_dur = float(item.get("duration", photo_duration))

            c_png_path: Optional[str] = None
            temp_c_png: Optional[Path] = None
            if corner_shared_png is not None:
                c_png_path = str(corner_shared_png)
            elif show_logo or (show_scene_numbers and total_items > 1):
                temp_c_png = tmp / f"corner_{idx:03d}.png"
                render_transparent_overlay(
                    output_png=str(temp_c_png),
                    width=width,
                    height=height,
                    banner_title="",
                    banner_subtitle="",
                    date_str="",
                    corner_label=eff_corner_label,
                    custom_logo_path=custom_logo_path,
                    use_saved_traffic_logo=use_saved_traffic_logo,
                    emblem_main_text=emblem_main_text,
                    emblem_sub_text=emblem_sub_text,
                    theme_key=theme_key,
                    layout_style=layout_style,
                    show_logo=show_logo,
                    show_lower_third=False,
                    scene_label=f"مشهد {idx} من {total_items}" if (show_scene_numbers and total_items > 1) else None,
                    font_scale=font_scale,
                )
                c_png_path = str(temp_c_png)

            seg_mp4 = tmp / f"seg_{idx:03d}.mp4"
            play_sfx = enable_transitions and (idx == 1 or total_items <= 25)
            use_lt_this_scene = (
                str(lt_shared_png)
                if (lt_shared_png is not None and (not auto_hide_lower_third or idx == 1 or idx % 5 == 0))
                else None
            )

            try:
                if kind == "video":
                    encode_video_segment(
                        ffmpeg_exe=ffmpeg_exe,
                        video_path=src_path,
                        output_mp4=str(seg_mp4),
                        width=width,
                        height=height,
                        corner_png=c_png_path,
                        lower_third_png=use_lt_this_scene,
                        auto_hide_lower_third=auto_hide_lower_third,
                        color_grade_key=color_grade_key,
                        keep_original_audio=keep_orig_audio,
                        enable_transitions=enable_transitions,
                        with_sfx=play_sfx,
                        show_progress_bar=show_progress_bar,
                        seg_start_sec=running_t,
                        est_total_sec=max(1.0, est_scenes_dur),
                        progress_hex=progress_hex,
                        resolution_key=resolution_key,
                    )
                else:
                    encode_still_segment(
                        ffmpeg_exe=ffmpeg_exe,
                        image_path=src_path,
                        output_mp4=str(seg_mp4),
                        duration_sec=v_dur,
                        width=width,
                        height=height,
                        corner_png=c_png_path,
                        lower_third_png=use_lt_this_scene,
                        auto_hide_lower_third=auto_hide_lower_third,
                        color_grade_key=color_grade_key,
                        motion_idx=idx - 1,
                        enable_transitions=enable_transitions,
                        with_sfx=play_sfx,
                        show_progress_bar=show_progress_bar,
                        seg_start_sec=running_t,
                        est_total_sec=max(1.0, est_scenes_dur),
                        progress_hex=progress_hex,
                        resolution_key=resolution_key,
                    )
            finally:
                if temp_c_png is not None:
                    for p_cleanup in (temp_c_png, Path(f"{temp_c_png}.crop.png"), Path(f"{temp_c_png}.xy")):
                        if p_cleanup.exists():
                            try:
                                p_cleanup.unlink()
                            except Exception:
                                pass
                if delete_inputs_after_encode and os.path.exists(src_path):
                    try:
                        os.remove(src_path)
                    except Exception:
                        pass

            running_t += v_dur
            segments.append(seg_mp4)
            step_idx += 1

        if include_outro:
            notify(step_idx / total_steps, f"جاري تجهيز شاشة الخاتمة والتوقيع الملكي ({width}×{height})...")
            outro_jpg = tmp / "outro.jpg"
            outro_mp4 = tmp / "seg_999_outro.mp4"
            render_intro_or_outro_card(
                output_png=str(outro_jpg),
                width=width,
                height=height,
                title=title,
                subtitle=subtitle,
                date_str=date_str,
                department_name=department_name,
                top_header_line1=top_header_line1,
                top_header_line2=top_header_line2,
                outro_main_text=outro_main_text,
                outro_sub_text=outro_sub_text,
                outro_footer_motto=outro_footer_motto,
                custom_logo_path=custom_logo_path,
                use_saved_traffic_logo=use_saved_traffic_logo,
                show_emblem_on_cards=show_logo,
                emblem_main_text=emblem_main_text,
                emblem_sub_text=emblem_sub_text,
                theme_key=theme_key,
                layout_style=layout_style,
                is_outro=True,
                font_scale=font_scale,
            )
            encode_still_segment(
                ffmpeg_exe=ffmpeg_exe,
                image_path=str(outro_jpg),
                output_mp4=str(outro_mp4),
                duration_sec=3.0,
                width=width,
                height=height,
                enable_transitions=enable_transitions,
                with_sfx=enable_transitions,
                resolution_key=resolution_key,
            )
            if outro_jpg.exists():
                outro_jpg.unlink()
            segments.append(outro_mp4)
            step_idx += 1

        notify(0.91, "جاري دمج المشاهد وتطبيق المكساج الصوتي التلفزيوني الذكي...")
        concat_txt = tmp / "concat_list.txt"
        lines = [f"file '{seg.resolve().as_posix().replace(chr(39), chr(39)+chr(92)+chr(39)+chr(39))}'" for seg in segments]
        concat_txt.write_text("\n".join(lines), encoding="utf-8")

        use_music = audio_mode in ("music_only", "vo_with_music", "original_with_music", "custom_vo_with_music")
        use_vo = audio_mode in ("vo_with_music", "vo_only", "custom_vo_with_music", "custom_vo_only")

        active_music_file: Optional[str] = None
        if use_music:
            if selected_music_path and os.path.exists(selected_music_path):
                active_music_file = selected_music_path
            elif DEFAULT_MUSIC_PATH.exists():
                active_music_file = str(DEFAULT_MUSIC_PATH)

        need_master_mix = bool(active_music_file) or use_vo
        concat_target = str(tmp / "assembled.mp4") if need_master_mix else output_mp4_path

        cmd_concat = [
            ffmpeg_exe, "-y",
            "-f", "concat", "-safe", "0",
            "-i", str(concat_txt),
            "-c", "copy",
            "-movflags", "+faststart",
            concat_target,
        ]
        res = subprocess.run(cmd_concat, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if res.returncode != 0:
            raise RuntimeError(f"فشل الدمج النهائي للمشاهد:\n{res.stderr[-800:]}")

        for seg in segments:
            if seg.exists():
                try:
                    seg.unlink()
                except Exception:
                    pass

        assembled_meta = probe_media_with_ffmpeg(ffmpeg_exe, concat_target)
        total_dur = float(assembled_meta["duration"]) or 10.0

        voiceover_applied = False
        vo_mp3_path: Optional[str] = None
        if use_vo:
            if pregenerated_vo_path and os.path.exists(pregenerated_vo_path) and os.path.getsize(pregenerated_vo_path) > 800:
                vo_mp3_path = pregenerated_vo_path
                voiceover_applied = True
            elif voiceover_text.strip():
                notify(0.95, "جاري تجهيز التعليق الصوتي الإذاعي...")
                candidate_vo = tmp / "voiceover.mp3"
                if generate_arabic_voiceover(
                    voiceover_text,
                    str(candidate_vo),
                    voice=voice_name,
                    speech_rate=speech_rate,
                ):
                    vo_mp3_path = str(candidate_vo)
                    voiceover_applied = True

        if need_master_mix:
            notify(0.98, "جاري تطبيق المكساج الذكي (خفض الموسيقى وقت الكلام ورفعها بعده بنعومة)...")
            delay_ms = 3600 if include_intro else 700
            finalize_master_audio(
                ffmpeg_exe=ffmpeg_exe,
                concat_mp4=concat_target,
                final_mp4=output_mp4_path,
                total_duration=total_dur,
                music_path=active_music_file,
                music_volume=music_volume,
                voiceover_mp3=vo_mp3_path,
                start_delay_ms=delay_ms,
            )

        final_meta = probe_media_with_ffmpeg(ffmpeg_exe, output_mp4_path)
        notify(1.0, "اكتمل الإخراج السينمائي الفخم بنجاح!")
        return {
            "duration": final_meta["duration"],
            "voiceover_applied": voiceover_applied,
            "music_applied": bool(active_music_file),
            "width": width,
            "height": height,
            "scenes_count": total_items,
            "resolution_key": resolution_key,
        }
