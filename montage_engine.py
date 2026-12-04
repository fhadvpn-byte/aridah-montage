import asyncio
import base64
import math
import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
import wave
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, features

HAS_RAQM = bool(features.check("raqm"))

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
ASSETS_DIR.mkdir(exist_ok=True)

DEFAULT_MUSIC_PATH = ASSETS_DIR / "official_music.mp3"
DEFAULT_SFX_PATH = ASSETS_DIR / "transition_whoosh.mp3"

WORK_ROOT = BASE_DIR / "temp_work"
WORK_ROOT.mkdir(exist_ok=True)

ARABIC_MONTHS = {
    1: "يناير",
    2: "فبراير",
    3: "مارس",
    4: "أبريل",
    5: "مايو",
    6: "يونيو",
    7: "يوليو",
    8: "أغسطس",
    9: "سبتمبر",
    10: "أكتوبر",
    11: "نوفمبر",
    12: "ديسمبر",
}

THEME_PALETTES = {
    "emerald": {
        "bg_top": (6, 40, 25),
        "bg_mid": (15, 74, 45),
        "bar_fill": (7, 44, 28, 236),
        "tag_fill": (8, 48, 30, 225),
        "accent": (197, 160, 89),
        "accent_light": (235, 208, 145),
        "pill_text": (10, 46, 29),
    },
    "stadium_navy": {
        "bg_top": (8, 22, 48),
        "bg_mid": (18, 48, 96),
        "bar_fill": (10, 26, 56, 238),
        "tag_fill": (12, 30, 64, 228),
        "accent": (234, 179, 8),
        "accent_light": (253, 224, 71),
        "pill_text": (10, 24, 52),
    },
    "charcoal_gold": {
        "bg_top": (18, 20, 24),
        "bg_mid": (38, 42, 50),
        "bar_fill": (20, 22, 27, 238),
        "tag_fill": (24, 27, 33, 228),
        "accent": (212, 175, 55),
        "accent_light": (243, 216, 125),
        "pill_text": (18, 20, 24),
    },
}


def get_ffmpeg_path() -> str:
    """Return a working ffmpeg binary path on Windows, macOS, or Streamlit Cloud Linux."""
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
    raise RuntimeError("لم يتم العثور على محرك FFmpeg. تأكد من تثبيت مكتبة imageio-ffmpeg.")


def ensure_arabic_font(bold: bool = True) -> str:
    """Locate or download a full-glyph Arabic+Latin TTF font compatible with Windows and Linux."""
    font_filename = "Tajawal-Bold.ttf" if bold else "Tajawal-Medium.ttf"
    cached_font = ASSETS_DIR / font_filename
    if cached_font.exists() and cached_font.stat().st_size > 20_000:
        return str(cached_font)

    urls = [
        f"https://raw.githubusercontent.com/google/fonts/main/ofl/tajawal/{font_filename}",
        "https://raw.githubusercontent.com/google/fonts/main/ofl/tajawal/Tajawal-Bold.ttf",
    ]
    for url in urls:
        try:
            resp = requests.get(url, timeout=6)
            if resp.status_code == 200 and len(resp.content) > 20_000:
                cached_font.write_bytes(resp.content)
                return str(cached_font)
        except Exception:
            pass

    fallback_paths = [
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/tahomabd.ttf",
        str(ASSETS_DIR / "DejaVuSans-Bold.ttf"),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
    ]
    for path in fallback_paths:
        if os.path.exists(path):
            return path
    return ""


def load_backup_font(size: int) -> ImageFont.FreeTypeFont:
    backup_candidates = [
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


def prepare_text_and_font(
    text: str, font: ImageFont.FreeTypeFont
) -> Tuple[str, ImageFont.FreeTypeFont]:
    if not text:
        return "", font

    if HAS_RAQM:
        rendered = text
    else:
        try:
            import arabic_reshaper
            from bidi.algorithm import get_display

            reshaped_raw = arabic_reshaper.reshape(text)
            reshaped_clean = _fix_isolated_presentation_forms(reshaped_raw)
            rendered = get_display(reshaped_clean)
        except Exception:
            rendered = text

    try:
        notdef = bytes(font.getmask("\uffff"))
        if any((not c.isspace()) and bytes(font.getmask(c)) == notdef for c in rendered):
            repaired_chars = []
            for c in rendered:
                if (not c.isspace()) and bytes(font.getmask(c)) == notdef:
                    repaired_chars.append(unicodedata.normalize("NFKC", c))
                else:
                    repaired_chars.append(c)
            repaired = "".join(repaired_chars)
            if any((not c.isspace()) and bytes(font.getmask(c)) == notdef for c in repaired):
                bfont = load_backup_font(getattr(font, "size", 32))
                if not HAS_RAQM:
                    try:
                        import arabic_reshaper
                        from bidi.algorithm import get_display
                        return get_display(arabic_reshaper.reshape(text)), bfont
                    except Exception:
                        pass
                return repaired, bfont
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
    """
    Format Arabic script for natural human-like prosody, breathing pauses, and smooth pronunciation.
    """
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
    txt = re.sub(r"\s*[|•—–/\\:]+\s*", " ، ", txt)
    txt = re.sub(r"(\s*،\s*)+", " ، ", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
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
    """
    Build circular badge using custom logo, saved Traffic logo (ONLY when use_saved_traffic_logo=True!),
    or clean vector emblem with customizable label (e.g., sports / media / traffic).
    """
    pal = THEME_PALETTES.get(theme_key, THEME_PALETTES["emerald"])
    acc = pal["accent"]
    bg_dark = pal["bg_top"]
    bg_mid = pal["bg_mid"]

    badge = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(badge)

    draw.ellipse((2, 2, size - 3, size - 3), fill=(*acc, 255))
    pad = max(6, size // 28)
    draw.ellipse((pad, pad, size - 1 - pad, size - 1 - pad), fill=(*bg_dark, 255))
    inner_pad = pad + max(4, size // 40)
    draw.ellipse(
        (inner_pad, inner_pad, size - 1 - inner_pad, size - 1 - inner_pad),
        outline=(*pal["accent_light"], 220),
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
            inner_size = size - 2 * (inner_pad + 4)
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
            badge.paste(clipped, (inner_pad + 4, inner_pad + 4), clipped)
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

    f_main = load_font(max(13, int(size * 0.145)), bold=True)
    f_sub = load_font(max(10, int(size * 0.092)), bold=True)
    if sub_lbl:
        draw_ar_text(draw, (cx, cy - int(size * 0.06)), main_lbl, f_main, (255, 255, 255, 255))
        draw_ar_text(draw, (cx, cy + int(size * 0.12)), sub_lbl, f_sub, (*pal["accent_light"], 255))
    else:
        draw_ar_text(draw, (cx, cy), main_lbl, f_main, (255, 255, 255, 255))
    return badge


def render_intro_or_outro_card(
    output_png: str,
    width: int,
    height: int,
    title: str,
    subtitle: str,
    date_str: str,
    department_name: str = "قسم مرور محافظة العارضة",
    top_header_line1: str = "المملكة العربية السعودية  •  وزارة الداخلية  •  الأمن العام",
    top_header_line2: str = "الإدارة العامة للمرور  •  مرور منطقة جازان",
    outro_main_text: str = "تم إعداد وتوثيق هذا التقرير الميداني",
    outro_sub_text: str = "بإشراف قسم مرور محافظة العارضة",
    outro_footer_motto: str = "أمنكم وسلامتكم غايتنا",
    custom_logo_path: Optional[str] = None,
    use_saved_traffic_logo: bool = True,
    show_emblem_on_cards: bool = True,
    emblem_main_text: str = "المرور",
    emblem_sub_text: str = "الأمن العام",
    theme_key: str = "emerald",
    is_outro: bool = False,
    font_scale: float = 1.25,
) -> None:
    """Create Full-HD Intro or Outro PNG card with 100% customizable headers, colors, emblem, and outro lines."""
    pal = THEME_PALETTES.get(theme_key, THEME_PALETTES["emerald"])
    c_top = pal["bg_top"]
    c_mid = pal["bg_mid"]
    acc = pal["accent"]
    acc_light = pal["accent_light"]

    img = Image.new("RGBA", (width, height), (*c_top, 255))
    bg_draw = ImageDraw.Draw(img)

    for y in range(height):
        t = y / max(1, height - 1)
        blend = 1.0 - abs(2.0 * t - 1.0)
        r = int(c_top[0] + (c_mid[0] - c_top[0]) * blend)
        g = int(c_top[1] + (c_mid[1] - c_top[1]) * blend)
        b = int(c_top[2] + (c_mid[2] - c_top[2]) * blend)
        bg_draw.line([(0, y), (width, y)], fill=(r, g, b, 255))

    pattern = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(pattern)
    step = 110
    for offset in range(-height, width + height, step):
        pdraw.line([(offset, 0), (offset + height, height)], fill=(*acc_light, 14), width=2)
    img = Image.alpha_composite(img, pattern)

    draw = ImageDraw.Draw(img)

    margin = int(min(width, height) * 0.042)
    draw.rectangle((margin, margin, width - margin, height - margin), outline=(*acc, 235), width=4)
    inner_m = margin + 12
    draw.rectangle((inner_m, inner_m, width - inner_m, height - inner_m), outline=(*acc, 110), width=2)

    is_portrait = height > width
    cx = width // 2
    base_dim = min(width, height)

    s = min(max(font_scale, 0.9), 1.55)
    kicker_px = int(base_dim * 0.028)
    f_kicker = load_font(kicker_px, bold=True)
    longest_hdr = max([top_header_line1.strip(), top_header_line2.strip()], key=len)
    while longest_hdr and kicker_px > 18 and measure_text(draw, longest_hdr, f_kicker)[0] > int(width * 0.84):
        kicker_px -= 2
        f_kicker = load_font(kicker_px, bold=True)

    f_dept = load_font(int(base_dim * 0.040 * min(s, 1.22)), bold=True)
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
        logo_size = int(base_dim * 0.20)
        emblem = build_official_emblem(
            size=logo_size,
            custom_logo_path=custom_logo_path,
            use_saved_traffic_logo=use_saved_traffic_logo,
            emblem_main_text=emblem_main_text,
            emblem_sub_text=emblem_sub_text,
            theme_key=theme_key,
        )
        logo_y = cur_y + int(height * 0.025)
        img.paste(emblem, (cx - logo_size // 2, logo_y), emblem)
        cur_y = logo_y + logo_size + int(height * 0.042)
    else:
        cur_y += int(height * 0.06)

    if department_name.strip():
        dept_clean = department_name.strip()
        dept_px = int(base_dim * 0.040 * min(s, 1.22))
        f_dept = load_font(dept_px, bold=True)
        while dept_px > 22 and measure_text(draw, dept_clean, f_dept)[0] > int(width * 0.78):
            dept_px -= 2
            f_dept = load_font(dept_px, bold=True)
        dept_w, dept_h = measure_text(draw, dept_clean, f_dept)
        pill_w = min(int(width * 0.86), dept_w + 84)
        pill_h = dept_h + 34
        draw.rounded_rectangle(
            (cx - pill_w // 2, cur_y - pill_h // 2, cx + pill_w // 2, cur_y + pill_h // 2),
            radius=pill_h // 2,
            fill=(*acc, 255),
        )
        draw_ar_text(draw, (cx, cur_y), dept_clean, f_dept, (*pal["pill_text"], 255))
        cur_y += int(height * (0.105 if is_portrait else 0.115))
    else:
        cur_y += int(height * 0.05)

    max_text_w = int(width * 0.84)

    if is_outro:
        closing_main = outro_main_text.strip()
        closing_sub = outro_sub_text.strip()
        lines_out = wrap_arabic_lines(draw, closing_main, f_title, max_width=max_text_w, max_lines=2) if closing_main else []
        gap_out = int(base_dim * 0.072 * s)
        for idx, ln in enumerate(lines_out):
            draw_ar_text(draw, (cx, cur_y + idx * gap_out), ln, f_title, (255, 255, 255, 255))
        if closing_sub:
            draw_ar_text(
                draw,
                (cx, cur_y + max(1, len(lines_out)) * gap_out + int(height * 0.03)),
                closing_sub,
                f_sub,
                (*acc_light, 255),
            )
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
                stroke_width=2,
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
                [(cx - int(width * 0.28), footer_y - 36), (cx + int(width * 0.28), footer_y - 36)],
                fill=(*acc, 165),
                width=2,
            )
            draw_ar_text(draw, (cx, footer_y), f"التاريخ: {date_str.strip()}", f_date, (240, 246, 248, 255))

    img.convert("RGB").save(output_png, format="PNG", optimize=True)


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
    show_logo: bool = True,
    show_lower_third: bool = True,
    scene_label: Optional[str] = None,
    font_scale: float = 1.35,
) -> None:
    """Create transparent RGBA overlay PNG with fully customizable corner badge, colors, and lower-third."""
    pal = THEME_PALETTES.get(theme_key, THEME_PALETTES["emerald"])
    acc = pal["accent"]
    acc_light = pal["accent_light"]

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    is_portrait = height > width
    base_dim = min(width, height)

    pad_x = int(width * 0.035)
    pad_y = int(height * 0.032)

    if show_logo:
        logo_sz = int(base_dim * (0.125 if is_portrait else 0.13))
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
            f_corner = load_font(int(base_dim * 0.030 * min(font_scale, 1.3)), bold=True)
            cw, ch = measure_text(draw, clean_corner, f_corner)
            tag_h = max(ch + 24, int(logo_sz * 0.58))
            tag_x1 = max(pad_x, lx - cw - 40)
            tag_y1 = ly + (logo_sz - tag_h) // 2
            draw.rounded_rectangle(
                (tag_x1, tag_y1, lx + logo_sz // 2, tag_y1 + tag_h),
                radius=tag_h // 2,
                fill=pal["tag_fill"],
                outline=(*acc, 230),
                width=3,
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
        f_scene = load_font(int(base_dim * 0.029 * min(font_scale, 1.3)), bold=True)
        sw, sh = measure_text(draw, scene_label, f_scene)
        bx1, by1 = pad_x, pad_y + 10
        bx2, by2 = bx1 + sw + 42, by1 + sh + 24
        draw.rounded_rectangle(
            (bx1, by1, bx2, by2),
            radius=(by2 - by1) // 2,
            fill=pal["tag_fill"],
            outline=(*acc, 215),
            width=2,
        )
        draw_ar_text(draw, ((bx1 + bx2) // 2, (by1 + by2) // 2), scene_label, f_scene, (*acc_light, 255))

    if show_lower_third and (banner_title.strip() or banner_subtitle.strip()):
        bar_margin_x = int(width * 0.03)
        bar_bottom = height - int(height * (0.042 if is_portrait else 0.048))
        bar_left = bar_margin_x
        bar_right = width - bar_margin_x
        accent_w = 18
        max_bar_text_w = (bar_right - bar_left) - accent_w - 48

        title_px = int(base_dim * 0.038 * font_scale)
        f_bar_title = load_font(title_px, bold=True)
        while title_px > 26:
            raw_wrapped = wrap_arabic_lines(draw, banner_title, f_bar_title, max_width=max_bar_text_w, max_lines=5)
            if len(raw_wrapped) <= 2 and all(measure_text(draw, ln, f_bar_title)[0] <= max_bar_text_w for ln in raw_wrapped):
                break
            title_px -= 2
            f_bar_title = load_font(title_px, bold=True)
        title_lines = wrap_arabic_lines(draw, banner_title, f_bar_title, max_width=max_bar_text_w, max_lines=2) or [banner_title]

        sub_parts = [p.strip() for p in [banner_subtitle, date_str] if p and p.strip()]
        info_line_test = "  •  ".join(sub_parts)

        sub_px = int(base_dim * 0.027 * font_scale)
        f_bar_sub = load_font(sub_px, bold=True)
        while info_line_test and sub_px > 20 and measure_text(draw, info_line_test, f_bar_sub)[0] > max_bar_text_w:
            sub_px -= 2
            f_bar_sub = load_font(sub_px, bold=True)

        _, th = measure_text(draw, title_lines[0], f_bar_title)
        _, sh = measure_text(draw, "نص", f_bar_sub) if info_line_test else (0, 0)

        line_spacing = int(th * 1.32)
        bar_h = int(len(title_lines) * line_spacing + (sh + 22 if info_line_test else 0) + 36)
        bar_top = bar_bottom - bar_h

        draw.rounded_rectangle(
            (bar_left, bar_top, bar_right, bar_bottom),
            radius=20,
            fill=pal["bar_fill"],
            outline=(*acc, 240),
            width=3,
        )
        draw.rounded_rectangle(
            (bar_right - accent_w, bar_top, bar_right, bar_bottom),
            radius=10,
            fill=(*acc, 255),
        )

        text_right_x = bar_right - accent_w - 24
        cur_y = bar_top + 20 + th // 2
        for tline in title_lines:
            draw_ar_text(
                draw,
                (text_right_x, cur_y),
                tline,
                f_bar_title,
                (255, 255, 255, 255),
                anchor="rm",
                stroke_width=2,
                stroke_fill=(4, 15, 24, 230),
            )
            cur_y += line_spacing

        if info_line_test:
            draw_ar_text(
                draw,
                (text_right_x, bar_bottom - 20 - sh // 2),
                info_line_test,
                f_bar_sub,
                (*acc_light, 255),
                anchor="rm",
            )

    overlay.save(output_png, format="PNG", optimize=True)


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
    return {"duration": duration, "has_audio": has_audio}


def encode_still_segment(
    ffmpeg_exe: str,
    image_path: str,
    output_mp4: str,
    duration_sec: float,
    width: int,
    height: int,
    overlay_png: Optional[str] = None,
    enable_transitions: bool = True,
    with_sfx: bool = False,
) -> None:
    raw = Image.open(image_path).convert("RGB")
    if raw.size == (width, height) and overlay_png is None:
        base_rgb = raw
    else:
        small_w, small_h = max(32, width // 12), max(32, height // 12)
        bg = ImageOps.fit(raw, (small_w, small_h), Image.Resampling.BILINEAR)
        bg = bg.filter(ImageFilter.GaussianBlur(radius=3)).resize((width, height), Image.Resampling.BILINEAR)
        dark = Image.new("RGB", (width, height), (8, 16, 24))
        bg = Image.blend(bg, dark, alpha=0.45)

        fg = ImageOps.contain(raw, (width, height), Image.Resampling.LANCZOS)
        canvas = bg.convert("RGBA")
        ox = (width - fg.width) // 2
        oy = (height - fg.height) // 2
        canvas.paste(fg.convert("RGBA"), (ox, oy))
        base_rgb = canvas.convert("RGB")

    base_png = f"{output_mp4}.base.png"
    base_rgb.save(base_png, format="PNG")

    fade_d = min(0.42, duration_sec * 0.2)
    fade_out_st = max(0.0, duration_sec - fade_d)
    use_sfx = with_sfx and enable_transitions and DEFAULT_SFX_PATH.exists()

    try:
        if overlay_png and os.path.exists(overlay_png):
            total_frames = max(1, int(round(duration_sec * 30)))
            fade_clause = (
                f",fade=t=in:st=0:d={fade_d:.2f},fade=t=out:st={fade_out_st:.2f}:d={fade_d:.2f}"
                if enable_transitions
                else ""
            )
            vf_complex = (
                f"[0:v]scale={int(width*1.06)}:{int(height*1.06)},"
                f"zoompan=z='min(zoom+0.0012,1.05)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d={total_frames}:s={width}x{height}:fps=30[z];"
                f"[z][1:v]overlay=0:0:format=auto{fade_clause},format=yuv420p[vout]"
            )
            cmd = [ffmpeg_exe, "-y", "-i", base_png, "-loop", "1", "-t", f"{duration_sec:.2f}", "-i", overlay_png]
            if use_sfx:
                cmd += [
                    "-f", "lavfi", "-t", f"{duration_sec:.2f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                    "-i", str(DEFAULT_SFX_PATH),
                    "-filter_complex",
                    vf_complex + ";[3:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.35,apad[sfx];[2:a][sfx]amix=inputs=2:duration=first:normalize=0[aout]",
                    "-map", "[vout]", "-map", "[aout]",
                ]
            else:
                cmd += [
                    "-f", "lavfi", "-t", f"{duration_sec:.2f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                    "-filter_complex", vf_complex,
                    "-map", "[vout]", "-map", "2:a:0",
                ]
        else:
            vf_simple = (
                f"fade=t=in:st=0:d={fade_d:.2f},fade=t=out:st={fade_out_st:.2f}:d={fade_d:.2f},format=yuv420p"
                if enable_transitions
                else "format=yuv420p"
            )
            cmd = [
                ffmpeg_exe, "-y",
                "-loop", "1", "-framerate", "30", "-t", f"{duration_sec:.2f}", "-i", base_png,
                "-f", "lavfi", "-t", f"{duration_sec:.2f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-vf", vf_simple,
                "-map", "0:v:0", "-map", "1:a:0",
            ]

        cmd += [
            "-c:v", "libx264", "-preset", "superfast", "-crf", "18",
            "-pix_fmt", "yuv420p", "-r", "30",
            "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
            "-shortest", output_mp4,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg still segment error:\n{res.stderr[-800:]}")
    finally:
        if os.path.exists(base_png):
            os.remove(base_png)


def encode_video_segment(
    ffmpeg_exe: str,
    video_path: str,
    overlay_png: str,
    output_mp4: str,
    width: int,
    height: int,
    keep_original_audio: bool = False,
    enable_transitions: bool = True,
    with_sfx: bool = False,
) -> None:
    meta = probe_media_with_ffmpeg(ffmpeg_exe, video_path)
    dur = float(meta["duration"])
    has_audio = bool(meta["has_audio"]) and keep_original_audio

    small_w = (width // 12) // 2 * 2
    small_h = (height // 12) // 2 * 2

    fade_clause = ""
    if enable_transitions and dur > 0.8:
        fade_d = min(0.35, dur * 0.15)
        fade_out_st = max(0.0, dur - fade_d)
        fade_clause = f",fade=t=in:st=0:d={fade_d:.2f},fade=t=out:st={fade_out_st:.2f}:d={fade_d:.2f}"

    vf_complex = (
        f"[0:v]split=2[vbg][vfg];"
        f"[vbg]scale={small_w}:{small_h}:force_original_aspect_ratio=increase,"
        f"crop={small_w}:{small_h},boxblur=3:1,eq=brightness=-0.18,"
        f"scale={width}:{height}:flags=bilinear[bg];"
        f"[vfg]scale={width}:{height}:force_original_aspect_ratio=decrease[fg];"
        f"[bg][fg]overlay=(W-w)/2:(H-h)/2[base];"
        f"[base][1:v]overlay=0:0:format=auto,fps=30{fade_clause},format=yuv420p[vout]"
    )

    use_sfx = with_sfx and enable_transitions and DEFAULT_SFX_PATH.exists()

    if has_audio:
        if use_sfx:
            af_part = ";[0:a]aresample=44100,aformat=channel_layouts=stereo[va];[2:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.30,apad[sfx];[va][sfx]amix=inputs=2:duration=first:normalize=0[aout]"
            cmd = [
                ffmpeg_exe, "-y", "-i", video_path, "-i", overlay_png, "-i", str(DEFAULT_SFX_PATH),
                "-filter_complex", vf_complex + af_part, "-map", "[vout]", "-map", "[aout]",
            ]
        else:
            cmd = [
                ffmpeg_exe, "-y", "-i", video_path, "-i", overlay_png,
                "-filter_complex", vf_complex, "-map", "[vout]", "-map", "0:a:0",
            ]
    else:
        if use_sfx:
            af_part = ";[3:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.35,apad[sfx];[2:a][sfx]amix=inputs=2:duration=first:normalize=0[aout]"
            cmd = [
                ffmpeg_exe, "-y", "-i", video_path, "-i", overlay_png,
                "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-i", str(DEFAULT_SFX_PATH),
                "-filter_complex", vf_complex + af_part, "-map", "[vout]", "-map", "[aout]", "-shortest",
            ]
        else:
            cmd = [
                ffmpeg_exe, "-y", "-i", video_path, "-i", overlay_png,
                "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-filter_complex", vf_complex, "-map", "[vout]", "-map", "2:a:0", "-shortest",
            ]

    cmd += [
        "-c:v", "libx264", "-preset", "superfast", "-crf", "18", "-r", "30",
        "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2", output_mp4,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"فشل معالجة مقطع الفيديو:\n{res.stderr[-900:]}")


def master_broadcast_voice_audio(raw_audio_path: str, mastered_mp3_path: str) -> bool:
    """
    Apply Studio Condenser Microphone EQ, Warm Chest Resonance, Tube Compression,
    and Subtle 18ms Acoustic Booth Reflection so TTS or phone voice recordings sound rich and human.
    """
    ffmpeg_exe = get_ffmpeg_path()
    af_chain = (
        "aresample=44100,"
        "aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,"
        "highpass=f=70,"
        "equalizer=f=135:width_type=q:width=1.15:g=3.2,"
        "equalizer=f=3200:width_type=q:width=1.4:g=2.1,"
        "equalizer=f=7600:width_type=q:width=1.0:g=1.8,"
        "acompressor=threshold=-19dB:ratio=2.6:attack=14:release=170:makeup=2.4dB,"
        "aecho=0.8:0.88:18:0.05,"
        "alimiter=limit=0.94"
    )
    cmd = [
        ffmpeg_exe, "-y", "-i", raw_audio_path,
        "-af", af_chain,
        "-c:a", "libmp3lame", "-b:a", "192k", "-ar", "44100", "-ac", "2",
        mastered_mp3_path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return res.returncode == 0 and os.path.exists(mastered_mp3_path) and os.path.getsize(mastered_mp3_path) > 800


def _try_gemini_human_tts(
    text: str,
    out_wav_path: str,
    api_key: str,
    gemini_voice: str = "Orus",
    style_hint: str = "اقرأ هذا النص باللغة العربية الفصحى بلهجة إعلامية خليجية سعودية طبيعية وحقيقية مئة بالمئة، بنبرة مذيع تلفزيوني محترف وتنفس بشري طبيعي:",
) -> bool:
    """Use Gemini 2.5 Native Audio TTS for 100% realistic human speech with natural breath & emotion."""
    if not api_key or not api_key.strip():
        return False
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent?key={api_key.strip()}"
        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": f"{style_hint}\n\n{text}"}],
                }
            ],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {
                    "voiceConfig": {
                        "prebuiltVoiceConfig": {
                            "voiceName": gemini_voice,
                        }
                    }
                },
            },
        }
        resp = requests.post(url, json=payload, timeout=25)
        if resp.status_code != 200:
            return False
        data = resp.json()
        parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        for part in parts:
            inline = part.get("inlineData") or part.get("inline_data")
            if inline and inline.get("data"):
                pcm_bytes = base64.b64decode(inline["data"])
                with wave.open(out_wav_path, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(24000)
                    wf.writeframes(pcm_bytes)
                return os.path.exists(out_wav_path) and os.path.getsize(out_wav_path) > 1500
    except Exception:
        pass
    return False


async def _synthesize_edge_tts(
    text: str,
    out_mp3: str,
    voice: str = "ar-OM-AbdullahNeural",
    speech_rate: str = "+2%",
    pitch: str = "-2Hz",
) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text=text, voice=voice, rate=speech_rate, pitch=pitch)
    await communicate.save(out_mp3)


def generate_arabic_voiceover(
    text: str,
    out_mp3: str,
    voice: str = "ar-OM-AbdullahNeural",
    speech_rate: str = "+0%",
    gemini_api_key: Optional[str] = None,
    delivery_style: str = "official",
) -> bool:
    """
    Generate studio-mastered Arabic broadcast voiceover.
    Supports Gemini 2.5 Native Human TTS (when key provided or selected) + Studio-Mastered Neural voices.
    """
    cleaned = clean_tts_arabic_script(text)
    if not cleaned:
        return False

    raw_tmp = f"{out_mp3}.raw_tts.wav"
    try:
        # 1. If Gemini Human Studio voice selected (or Gemini key provided with gemini: prefix)
        if voice.startswith("gemini:") and gemini_api_key and gemini_api_key.strip():
            _, g_voice = voice.split(":", 1)
            if delivery_style == "sports":
                hint = (
                    "اقرأ النص التالي بصوت معلق ومراسل رياضي خليجي سعودي حقيقي وطبيعي مئة بالمئة، "
                    "بحماس كروي متزن وتنفس بشري طبيعي كأنك في استوديو قنوات رياضية:"
                )
            else:
                hint = (
                    "اقرأ النص التالي بصوت المذيع الإعلامي عبدالله، مذيع تلفزيوني خليجي سعودي حقيقي وطبيعي مئة بالمئة، "
                    "بنبرة دافئة ورزينة وتنفس بشري طبيعي بدون أي طابع آلي:"
                )
            if _try_gemini_human_tts(cleaned, raw_tmp, api_key=gemini_api_key, gemini_voice=g_voice, style_hint=hint):
                if master_broadcast_voice_audio(raw_tmp, out_mp3):
                    return True

        # 2. Enhanced Neural Voice with tuned natural pitch + Studio Broadcast Mastering!
        actual_voice = "ar-OM-AbdullahNeural" if voice.startswith("gemini:") else voice
        # Tuned chest warmth for Abdullah so he sounds rich, grounded, and natural
        pitch_val = "-2Hz" if "Abdullah" in actual_voice else "+0Hz"
        eff_rate = "+2%" if (speech_rate == "+0%" and "Abdullah" in actual_voice) else speech_rate

        raw_mp3 = f"{out_mp3}.edge_raw.mp3"
        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(
                _synthesize_edge_tts(cleaned, raw_mp3, voice=actual_voice, speech_rate=eff_rate, pitch=pitch_val)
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
    finally:
        if os.path.exists(raw_tmp):
            try:
                os.remove(raw_tmp)
            except Exception:
                pass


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

    if has_music:
        cmd += ["-stream_loop", "-1", "-i", str(music_path)]
        fade_out_st = max(0.5, total_duration - 2.5)
        eff_mus_vol = min(music_volume, 0.15) if has_vo else music_volume
        filter_parts.append(
            f"[{next_idx}:a]atrim=0:{total_duration:.2f},asetpts=PTS-STARTPTS,"
            f"aresample=44100,aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,"
            f"afade=t=in:st=0:d=1.2,afade=t=out:st={fade_out_st:.2f}:d=2.5,"
            f"volume={eff_mus_vol:.2f}[mus_a]"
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
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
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
    gemini_api_key: Optional[str] = None,
) -> Dict[str, str]:
    """
    Generate context-aware phrasing matching the exact project mode (Football/Sports, Free Media, Celebrations, or Traffic!).
    """
    notes = raw_notes.strip() or mission_type
    clean_entity = entity_name.strip()

    if gemini_api_key and gemini_api_key.strip():
        try:
            role_desc = (
                f"أنت محرر تقارير رسمية في ({clean_entity or 'قسم مرور محافظة العارضة'})."
                if identity_mode == "traffic"
                else f"أنت كاتب تقارير ومعلق تلفزيوني محترف لقناة/جهة ({clean_entity or 'تغطية إعلامية'}). لا تذكر المرور أو وزارة الداخلية نهائياً."
            )
            prompt = (
                f"{role_desc} "
                f"حول هذا الموضوع ({notes}) ونوع التغطية ({mission_type}) إلى 3 نصوص احترافية بصيغة JSON فقط بالمفاتيح: "
                "title (عنوان رئيسي جذاب وفخم من 5 إلى 10 كلمات)، subtitle (سطر فرعي مختصر من 4 إلى 8 كلمات)، "
                "voiceover (تعليق صوتي بشري سلس وطبيعي جداً من 3 جمل مترابطة بأسلوب إعلامي مشوق بدون شرطات مائلة أو رموز)."
            )
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini_api_key.strip()}"
            resp = requests.post(
                url,
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json"},
                },
                timeout=10,
            )
            if resp.status_code == 200:
                import json

                txt = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                parsed = json.loads(txt)
                if all(k in parsed for k in ("title", "subtitle", "voiceover")):
                    return {
                        "title": str(parsed["title"]).strip(),
                        "subtitle": str(parsed["subtitle"]).strip(),
                        "voiceover": str(parsed["voiceover"]).strip(),
                    }
        except Exception:
            pass

    # Sports / Football Templates (ZERO Traffic or Ministry mentions!)
    if "كرة قدم" in mission_type or "رياض" in mission_type or identity_mode == "sports":
        sub_lbl = f"{clean_entity} • تغطية رياضية خاصة" if clean_entity else "تغطية كروية وميدانية خاصة"
        return {
            "title": f"تغطية كروية | {notes}",
            "subtitle": sub_lbl,
            "voiceover": (
                f"أهلاً بكم في هذه التغطية الرياضية الخاصة التي ترصد أجمل اللحظات واللقطات الحماسية من {notes}، "
                "حيث حضرت الإثارة والندية والمهارات الكروية الرائعة وسط تفاعل كبير وحضور مميز على أرضية الميدان، "
                f"{'ننقلها لكم عبر ' + clean_entity + ' ' if clean_entity else ''}مع تمنياتنا لكم بمشاهدة ممتعة."
            ),
        }

    # Celebrations / Events / General Media (non-traffic!)
    if identity_mode == "media" or "مونتاج إعلامي حر" in mission_type or "حفل أو مناسبة" in mission_type:
        sub_lbl = clean_entity if clean_entity else "تغطية إعلامية وتوثيق مرئي"
        return {
            "title": f"{mission_type} | {notes}" if "مونتاج إعلامي" not in mission_type else notes,
            "subtitle": sub_lbl,
            "voiceover": (
                f"نصحبكم في هذه التغطية المرئية المميزة لتوثيق أبرز المشاهد واللقطات الجميلة من {notes}، "
                "في أجواء رائعة تجسد التميز وحسن التنظيم وروعة الحضور، "
                f"{'يأتيكم هذا العمل من ' + clean_entity + ' ' if clean_entity else ''}على أمل أن ينال إعجابكم واستحسانكم."
            ),
        }

    # Official Traffic Templates (when in Traffic mode)
    dept = clean_entity or "قسم مرور محافظة العارضة"
    traffic_templates = {
        "تغطية مشاركة مرورية في فعالية أو افتتاح رسمي": {
            "title": f"توثيق ميداني | الخطة المرورية لتغطية {notes}",
            "subtitle": f"مرور منطقة جازان • {dept}",
            "voiceover": (
                f"في إطار الجهود الميدانية المستمرة لمرور منطقة جازان، باشر {dept} تنفيذ خطته المرورية الميدانية لتأمين وتنظيم الحركة خلال {notes}، "
                "وشملت الأعمال انتشار الدوريات الرسمية في المداخل والمحاور الرئيسية لتسهيل انسيابية السير وخدمة الزوار ومرتادي الموقع، "
                "ويأتي ذلك امتداداً لحرص الإدارة العامة للمرور على تحقيق أعلى مستويات السلامة والانضباط المروري."
            ),
        },
        "حملة ميدانية مرورية": {
            "title": f"تقرير ميداني | تنفيذ حملة الضبط المروري - {notes}",
            "subtitle": f"{dept} • تعزيز السلامة والانضباط المروري",
            "voiceover": (
                f"ضمن الحملات الميدانية المتواصلة لتعزيز السلامة على الطرق، نفذ {dept} حملة مرورية موسعة شملت {notes}، "
                "وتركزت جهود الفرق الميدانية على متابعة الانضباط المروري والحد من المخالفات المؤثرة على سلامة مستخدمي الطريق، "
                "وتتواصل هذه الجهود على مدار الساعة حفاظاً على الأرواح والممتلكات."
            ),
        },
        "تنظيم وتسهيل حركة السير": {
            "title": f"توثيق ميداني | تنظيم وانسيابية الحركة المرورية - {notes}",
            "subtitle": f"{dept} • المتابعة الميدانية لحركة السير",
            "voiceover": (
                f"يرصد هذا التقرير جانب من التواجد الميداني المكثف لدوريات {dept} لتنظيم وتسهيل حركة السير في {notes}، "
                "حيث باشرت الفرق الميدانية توزيع المسارات وفك الاختناقات المرورية لضمان انسيابية الحركة بكل يسر وسهولة."
            ),
        },
        "مباشرة حادث مروري": {
            "title": f"تقرير مباشرة ميدانية | التعامل المروري مع بلاغ - {notes}",
            "subtitle": f"{dept} • سرعة الاستجابة وتأمين الموقع",
            "voiceover": (
                f"باشرت دوريات {dept} في وقت قياسي موقع البلاغ المروري في {notes}، "
                "وجرى فور الوصول تأمين الموقع بالكامل وتنظيم حركة المركبات المجاورة واستكمال الإجراءات النظامية المعتمدة."
            ),
        },
        "رصد وضبط مخالفات": {
            "title": f"تقرير ضبط ميداني | رصد المخالفات المؤثرة على السلامة - {notes}",
            "subtitle": f"{dept} • تطبيق الأنظمة وحماية الأرواح",
            "voiceover": (
                f"توثيق مرئي لأعمال الرصد والضبط الميداني التي نفذها {dept} حيال {notes}، "
                "بهدف ردع السلوكيات المرورية الخاطئة وحماية قائدي المركبات وعابري الطريق."
            ),
        },
    }

    if mission_type in traffic_templates:
        return traffic_templates[mission_type]

    return {
        "title": f"{mission_type} | {notes}",
        "subtitle": dept,
        "voiceover": (
            f"توثيق مرئي صادر عن {dept} يستعرض أبرز المشاهد والأعمال الخاصة بـ {notes}، "
            "ضمن الجهود المستمرة للتوثيق الإعلامي والميداني بأعلى معايير الجودة والاحترافية."
        ),
    }


def build_official_montage(
    media_items: List[Dict[str, object]],
    output_mp4_path: str,
    orientation: str,
    title: str,
    subtitle: str,
    date_str: str,
    department_name: str = "قسم مرور محافظة العارضة",
    corner_label: Optional[str] = None,
    top_header_line1: str = "المملكة العربية السعودية  •  وزارة الداخلية  •  الأمن العام",
    top_header_line2: str = "الإدارة العامة للمرور  •  مرور منطقة جازان",
    outro_main_text: str = "تم إعداد وتوثيق هذا التقرير الميداني",
    outro_sub_text: str = "بإشراف قسم مرور محافظة العارضة",
    outro_footer_motto: str = "أمنكم وسلامتكم غايتنا",
    use_saved_traffic_logo: bool = True,
    emblem_main_text: str = "المرور",
    emblem_sub_text: str = "الأمن العام",
    theme_key: str = "emerald",
    audio_mode: str = "music_only",
    voiceover_text: str = "",
    voice_name: str = "ar-OM-AbdullahNeural",
    speech_rate: str = "+0%",
    gemini_api_key: Optional[str] = None,
    delivery_style: str = "official",
    pregenerated_vo_path: Optional[str] = None,
    music_volume: float = 0.35,
    custom_music_path: Optional[str] = None,
    enable_transitions: bool = True,
    font_scale: float = 1.35,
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

    ffmpeg_exe = get_ffmpeg_path()
    width, height = (1080, 1920) if orientation == "portrait" else (1920, 1080)
    eff_corner_label = corner_label if corner_label is not None else department_name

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

        if include_intro:
            notify(step_idx / total_steps, "جاري تصميم شاشة البداية...")
            intro_png = tmp / "intro.png"
            intro_mp4 = tmp / "seg_000_intro.mp4"
            render_intro_or_outro_card(
                output_png=str(intro_png),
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
                is_outro=False,
                font_scale=font_scale,
            )
            encode_still_segment(
                ffmpeg_exe=ffmpeg_exe,
                image_path=str(intro_png),
                output_mp4=str(intro_mp4),
                duration_sec=3.5,
                width=width,
                height=height,
                overlay_png=None,
                enable_transitions=enable_transitions,
                with_sfx=False,
            )
            if intro_png.exists():
                intro_png.unlink()
            segments.append(intro_mp4)
            step_idx += 1

        keep_orig_audio = audio_mode in ("original", "original_with_music")

        shared_ov = None
        if not (show_scene_numbers and total_items > 1):
            shared_ov = tmp / "overlay_shared.png"
            render_transparent_overlay(
                output_png=str(shared_ov),
                width=width,
                height=height,
                banner_title=title,
                banner_subtitle=subtitle,
                date_str=date_str,
                corner_label=eff_corner_label,
                custom_logo_path=custom_logo_path,
                use_saved_traffic_logo=use_saved_traffic_logo,
                emblem_main_text=emblem_main_text,
                emblem_sub_text=emblem_sub_text,
                theme_key=theme_key,
                show_logo=show_logo,
                show_lower_third=show_lower_third,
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
                f"جاري معالجة المشهد ({idx} من {total_items}): {orig_name} بكامل الدقة والمدة...",
            )

            if shared_ov is not None:
                ov_png = shared_ov
            else:
                ov_png = tmp / f"overlay_{idx:03d}.png"
                render_transparent_overlay(
                    output_png=str(ov_png),
                    width=width,
                    height=height,
                    banner_title=title,
                    banner_subtitle=subtitle,
                    date_str=date_str,
                    corner_label=eff_corner_label,
                    custom_logo_path=custom_logo_path,
                    use_saved_traffic_logo=use_saved_traffic_logo,
                    emblem_main_text=emblem_main_text,
                    emblem_sub_text=emblem_sub_text,
                    theme_key=theme_key,
                    show_logo=show_logo,
                    show_lower_third=show_lower_third,
                    scene_label=f"مشهد {idx} من {total_items}",
                    font_scale=font_scale,
                )

            seg_mp4 = tmp / f"seg_{idx:03d}.mp4"
            play_sfx = enable_transitions and (idx == 1 or total_items <= 25)
            try:
                if kind == "video":
                    encode_video_segment(
                        ffmpeg_exe=ffmpeg_exe,
                        video_path=src_path,
                        overlay_png=str(ov_png),
                        output_mp4=str(seg_mp4),
                        width=width,
                        height=height,
                        keep_original_audio=keep_orig_audio,
                        enable_transitions=enable_transitions,
                        with_sfx=play_sfx,
                    )
                else:
                    encode_still_segment(
                        ffmpeg_exe=ffmpeg_exe,
                        image_path=src_path,
                        output_mp4=str(seg_mp4),
                        duration_sec=float(item.get("duration", photo_duration)),
                        width=width,
                        height=height,
                        overlay_png=str(ov_png),
                        enable_transitions=enable_transitions,
                        with_sfx=play_sfx,
                    )
            finally:
                if shared_ov is None and ov_png.exists():
                    ov_png.unlink()
                if delete_inputs_after_encode and os.path.exists(src_path):
                    try:
                        os.remove(src_path)
                    except Exception:
                        pass

            segments.append(seg_mp4)
            step_idx += 1

        if include_outro:
            notify(step_idx / total_steps, "جاري تجهيز شاشة الخاتمة...")
            outro_png = tmp / "outro.png"
            outro_mp4 = tmp / "seg_999_outro.mp4"
            render_intro_or_outro_card(
                output_png=str(outro_png),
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
                is_outro=True,
                font_scale=font_scale,
            )
            encode_still_segment(
                ffmpeg_exe=ffmpeg_exe,
                image_path=str(outro_png),
                output_mp4=str(outro_mp4),
                duration_sec=3.0,
                width=width,
                height=height,
                overlay_png=None,
                enable_transitions=enable_transitions,
                with_sfx=enable_transitions,
            )
            if outro_png.exists():
                outro_png.unlink()
            segments.append(outro_mp4)
            step_idx += 1

        notify(0.91, "جاري دمج المشاهد وتجهيز الهندسة الصوتية...")
        concat_txt = tmp / "concat_list.txt"
        lines = [f"file '{seg.resolve().as_posix().replace(chr(39), chr(39)+chr(92)+chr(39)+chr(39))}'" for seg in segments]
        concat_txt.write_text("\n".join(lines), encoding="utf-8")

        use_music = audio_mode in ("music_only", "vo_with_music", "original_with_music", "custom_vo_with_music")
        use_vo = audio_mode in ("vo_with_music", "vo_only", "custom_vo_with_music", "custom_vo_only")

        active_music_file: Optional[str] = None
        if use_music:
            if custom_music_path and os.path.exists(custom_music_path):
                active_music_file = custom_music_path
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
                    gemini_api_key=gemini_api_key,
                    delivery_style=delivery_style,
                ):
                    vo_mp3_path = str(candidate_vo)
                    voiceover_applied = True

        if need_master_mix:
            notify(0.98, "جاري مزج الصوت والموسيقى بدقة استوديو...")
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
        notify(1.0, "اكتمل تجهيز الفيديو بنجاح!")
        return {
            "duration": final_meta["duration"],
            "voiceover_applied": voiceover_applied,
            "music_applied": bool(active_music_file),
            "width": width,
            "height": height,
            "scenes_count": total_items,
        }
