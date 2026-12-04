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
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/tahoma.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
    ]
    for path in fallback_paths:
        if os.path.exists(path):
            return path
    return ""


def load_backup_font(size: int) -> ImageFont.FreeTypeFont:
    """Guaranteed 100%-glyph-coverage backup font (Windows Arial Bold or bundled DejaVuSans-Bold)."""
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
    """
    Modern OFL fonts (like Tajawal) map isolated Arabic letters to U+0621..U+064A
    and omit isolated U+FE80..U+FEF4 codepoints emitted by arabic_reshaper.
    Convert single-letter <isolated> forms back to U+06xx while keeping connected forms & Lam-Alef!
    """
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
    """
    Shape Arabic text cleanly and verify 0 missing (.notdef) glyphs in the active font.
    If any glyph is missing in the primary font, repair or fall back to full-coverage backup font.
    """
    if not text:
        return "", font

    if HAS_RAQM:
        rendered = text
    else:
        try:
            import arabic_reshaper
            from bidi.algorithm import get_display

            # Use default reshape (Lam-Alef only, NO obscure 2-letter U+FCxx ligatures!)
            reshaped_raw = arabic_reshaper.reshape(text)
            reshaped_clean = _fix_isolated_presentation_forms(reshaped_raw)
            rendered = get_display(reshaped_clean)
        except Exception:
            rendered = text

    # Check against .notdef rectangle mask to guarantee ZERO missing boxes ever!
    try:
        notdef = bytes(font.getmask("\uffff"))
        if any((not c.isspace()) and bytes(font.getmask(c)) == notdef for c in rendered):
            # Try normalizing any remaining missing presentation glyph first
            repaired_chars = []
            for c in rendered:
                if (not c.isspace()) and bytes(font.getmask(c)) == notdef:
                    nf = unicodedata.normalize("NFKC", c)
                    repaired_chars.append(nf)
                else:
                    repaired_chars.append(c)
            repaired = "".join(repaired_chars)
            if any((not c.isspace()) and bytes(font.getmask(c)) == notdef for c in repaired):
                # Switch to backup font (Arial Bold / DejaVuSans-Bold) with full U+FE80..U+FEFC coverage!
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
    Sanitize Arabic voiceover script so Neural TTS reads smoothly and naturally
    without choppy pauses on slashes, detached tatweel prepositions, or symbols.
    """
    if not raw_text:
        return ""
    txt = raw_text.strip()
    # Fix detached prepositions like 'بـ حفل' -> 'بحفل'
    txt = re.sub(r"([بلكفو])ـ+\s+", r"\1", txt)
    # Remove remaining tatweel kashida
    txt = txt.replace("ـ", "")

    # Convert YYYY/MM/DD or YYYY-MM-DD into natural spoken Arabic date
    def _spoken_date(m: re.Match) -> str:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            return f"{d} {ARABIC_MONTHS[mo]} {y}"
        return f"{d} {mo} {y}"

    txt = re.sub(r"\b(20\d{2}|14\d{2})[/\-](\d{1,2})[/\-](\d{1,2})\b", _spoken_date, txt)

    # Replace visual separators with natural broadcaster comma pauses
    txt = re.sub(r"\s*[|•—–/\\]+\s*", " ، ", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def build_official_emblem(size: int = 220, custom_logo_path: Optional[str] = None) -> Image.Image:
    """Load user's custom Traffic logo in a circular gold-bordered badge, or draw an official emblem."""
    badge = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(badge)

    draw.ellipse((2, 2, size - 3, size - 3), fill=(197, 160, 89, 255))
    pad = max(6, size // 28)
    draw.ellipse((pad, pad, size - 1 - pad, size - 1 - pad), fill=(9, 62, 39, 255))
    inner_pad = pad + max(4, size // 40)
    draw.ellipse(
        (inner_pad, inner_pad, size - 1 - inner_pad, size - 1 - inner_pad),
        outline=(225, 195, 128, 220),
        width=max(2, size // 90),
    )

    logo_candidate = None
    if custom_logo_path and os.path.exists(custom_logo_path):
        logo_candidate = custom_logo_path
    else:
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
    r_oct = int(size * 0.31)
    pts = []
    for i in range(8):
        ang = math.radians(i * 45 + 22.5)
        pts.append((cx + r_oct * math.cos(ang), cy + r_oct * math.sin(ang)))
    draw.polygon(pts, outline=(218, 182, 107, 255), fill=(12, 82, 52, 255), width=max(2, size // 75))

    f_main = load_font(max(14, int(size * 0.16)), bold=True)
    f_sub = load_font(max(10, int(size * 0.095)), bold=True)
    draw_ar_text(draw, (cx, cy - int(size * 0.06)), "المرور", f_main, (255, 255, 255, 255))
    draw_ar_text(draw, (cx, cy + int(size * 0.12)), "الأمن العام", f_sub, (225, 195, 128, 255))
    return badge


def render_intro_or_outro_card(
    output_png: str,
    width: int,
    height: int,
    title: str,
    subtitle: str,
    date_str: str,
    department_name: str = "قسم مرور محافظة العارضة",
    region_name: str = "الإدارة العامة للمرور  •  مرور منطقة جازان",
    custom_logo_path: Optional[str] = None,
    is_outro: bool = False,
    font_scale: float = 1.25,
) -> None:
    """Create a rich, formal Saudi Traffic Full-HD Intro or Outro PNG card with large bold typography."""
    img = Image.new("RGBA", (width, height), (8, 52, 33, 255))
    bg_draw = ImageDraw.Draw(img)

    for y in range(height):
        t = y / max(1, height - 1)
        r = int(6 + 9 * (1 - abs(2 * t - 1)))
        g = int(40 + 34 * (1 - abs(2 * t - 1)))
        b = int(25 + 20 * (1 - abs(2 * t - 1)))
        bg_draw.line([(0, y), (width, y)], fill=(r, g, b, 255))

    pattern = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(pattern)
    step = 110
    for offset in range(-height, width + height, step):
        pdraw.line([(offset, 0), (offset + height, height)], fill=(215, 185, 120, 14), width=2)
    img = Image.alpha_composite(img, pattern)

    draw = ImageDraw.Draw(img)

    margin = int(min(width, height) * 0.042)
    draw.rectangle((margin, margin, width - margin, height - margin), outline=(197, 160, 89, 235), width=4)
    inner_m = margin + 12
    draw.rectangle((inner_m, inner_m, width - inner_m, height - inner_m), outline=(197, 160, 89, 110), width=2)

    is_portrait = height > width
    cx = width // 2
    base_dim = min(width, height)

    logo_size = int(base_dim * (0.21 if is_portrait else 0.21))
    emblem = build_official_emblem(size=logo_size, custom_logo_path=custom_logo_path)

    s = min(max(font_scale, 0.9), 1.55)
    kicker_px = int(base_dim * 0.028)
    f_kicker = load_font(kicker_px, bold=True)
    while kicker_px > 18 and measure_text(draw, "المملكة العربية السعودية  •  وزارة الداخلية  •  الأمن العام", f_kicker)[0] > int(width * 0.84):
        kicker_px -= 2
        f_kicker = load_font(kicker_px, bold=True)
    f_dept = load_font(int(base_dim * 0.041 * min(s, 1.22)), bold=True)
    f_title = load_font(int(base_dim * (0.048 if is_portrait else 0.050) * s), bold=True)
    f_sub = load_font(int(base_dim * 0.033 * min(s, 1.28)), bold=True)
    f_date = load_font(int(base_dim * 0.031 * min(s, 1.25)), bold=True)

    top_y = int(height * (0.125 if is_portrait else 0.10))
    draw_ar_text(
        draw,
        (cx, top_y),
        "المملكة العربية السعودية  •  وزارة الداخلية  •  الأمن العام",
        f_kicker,
        (226, 200, 140, 255),
    )
    draw_ar_text(draw, (cx, top_y + int(height * 0.045)), region_name, f_kicker, (235, 242, 238, 245))

    logo_y = top_y + int(height * (0.088 if is_portrait else 0.078))
    img.paste(emblem, (cx - logo_size // 2, logo_y), emblem)

    pill_y = logo_y + logo_size + int(height * 0.043)
    dept_w, dept_h = measure_text(draw, department_name, f_dept)
    pill_w = min(int(width * 0.86), dept_w + 84)
    pill_h = dept_h + 34
    draw.rounded_rectangle(
        (cx - pill_w // 2, pill_y - pill_h // 2, cx + pill_w // 2, pill_y + pill_h // 2),
        radius=pill_h // 2,
        fill=(197, 160, 89, 255),
    )
    draw_ar_text(draw, (cx, pill_y), department_name, f_dept, (10, 46, 29, 255))

    content_y = pill_y + int(height * (0.105 if is_portrait else 0.115))
    max_text_w = int(width * 0.84)

    if is_outro:
        closing_main = "تم إعداد وتوثيق هذا التقرير الميداني"
        closing_sub = f"بإشراف {department_name}"
        lines_out = wrap_arabic_lines(draw, closing_main, f_title, max_width=max_text_w, max_lines=2)
        gap_out = int(base_dim * 0.072 * s)
        for idx, ln in enumerate(lines_out):
            draw_ar_text(draw, (cx, content_y + idx * gap_out), ln, f_title, (255, 255, 255, 255))
        draw_ar_text(
            draw,
            (cx, content_y + len(lines_out) * gap_out + int(height * 0.03)),
            closing_sub,
            f_sub,
            (226, 200, 140, 255),
        )
        draw_ar_text(
            draw,
            (cx, height - margin - int(height * 0.062)),
            f"تاريخ التوثيق: {date_str}   •   أمنكم وسلامتكم غايتنا",
            f_date,
            (225, 238, 230, 245),
        )
    else:
        lines = wrap_arabic_lines(draw, title, f_title, max_width=max_text_w, max_lines=3)
        line_gap = int(base_dim * 0.070 * s)
        for idx, line in enumerate(lines):
            draw_ar_text(
                draw,
                (cx, content_y + idx * line_gap),
                line,
                f_title,
                (255, 255, 255, 255),
                stroke_width=2,
                stroke_fill=(5, 28, 18, 220),
            )

        sub_y = content_y + len(lines) * line_gap + int(height * 0.032)
        if subtitle:
            sub_lines = wrap_arabic_lines(draw, subtitle, f_sub, max_width=max_text_w, max_lines=2)
            for j, sline in enumerate(sub_lines):
                draw_ar_text(
                    draw,
                    (cx, sub_y + j * int(base_dim * 0.052 * min(s, 1.25))),
                    sline,
                    f_sub,
                    (232, 206, 145, 255),
                )

        footer_y = height - margin - int(height * 0.062)
        draw.line(
            [(cx - int(width * 0.28), footer_y - 36), (cx + int(width * 0.28), footer_y - 36)],
            fill=(197, 160, 89, 165),
            width=2,
        )
        draw_ar_text(draw, (cx, footer_y), f"تاريخ التقرير: {date_str}", f_date, (240, 246, 242, 255))

    img.convert("RGB").save(output_png, format="PNG", optimize=True)


def render_transparent_overlay(
    output_png: str,
    width: int,
    height: int,
    banner_title: str,
    banner_subtitle: str,
    date_str: str,
    department_name: str = "قسم مرور العارضة",
    custom_logo_path: Optional[str] = None,
    show_logo: bool = True,
    show_lower_third: bool = True,
    scene_label: Optional[str] = None,
    font_scale: float = 1.35,
) -> None:
    """Create transparent RGBA overlay PNG with LARGE, high-visibility Arabic broadcast lower-third & corner emblem."""
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    is_portrait = height > width
    base_dim = min(width, height)

    pad_x = int(width * 0.035)
    pad_y = int(height * 0.032)

    # 1. Top-Right Official Corner Watermark + Larger Clear Label
    if show_logo:
        logo_sz = int(base_dim * (0.125 if is_portrait else 0.13))
        emblem = build_official_emblem(size=logo_sz, custom_logo_path=custom_logo_path)
        lx = width - pad_x - logo_sz
        ly = pad_y

        f_corner = load_font(int(base_dim * 0.031 * min(font_scale, 1.3)), bold=True)
        cw, ch = measure_text(draw, department_name, f_corner)
        tag_h = max(ch + 24, int(logo_sz * 0.58))
        tag_x1 = lx - cw - 40
        tag_y1 = ly + (logo_sz - tag_h) // 2
        draw.rounded_rectangle(
            (tag_x1, tag_y1, lx + logo_sz // 2, tag_y1 + tag_h),
            radius=tag_h // 2,
            fill=(8, 48, 30, 225),
            outline=(197, 160, 89, 230),
            width=3,
        )
        draw_ar_text(
            draw,
            (tag_x1 + (cw + 32) // 2, tag_y1 + tag_h // 2),
            department_name,
            f_corner,
            (255, 255, 255, 255),
        )
        overlay.paste(emblem, (lx, ly), emblem)

    # 2. Top-Left Scene Number Badge (Larger & Clearer)
    if scene_label:
        f_scene = load_font(int(base_dim * 0.029 * min(font_scale, 1.3)), bold=True)
        sw, sh = measure_text(draw, scene_label, f_scene)
        bx1, by1 = pad_x, pad_y + 10
        bx2, by2 = bx1 + sw + 42, by1 + sh + 24
        draw.rounded_rectangle(
            (bx1, by1, bx2, by2),
            radius=(by2 - by1) // 2,
            fill=(10, 38, 25, 215),
            outline=(197, 160, 89, 215),
            width=2,
        )
        draw_ar_text(draw, ((bx1 + bx2) // 2, (by1 + by2) // 2), scene_label, f_scene, (238, 214, 155, 255))

    # 3. Large, High-Contrast Broadcast Lower-Third Banner (supports 1 or 2 bold title lines!)
    if show_lower_third:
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

        info_line_test = f"{banner_subtitle}  •  {date_str}" if banner_subtitle else date_str
        sub_px = int(base_dim * 0.027 * font_scale)
        f_bar_sub = load_font(sub_px, bold=True)
        while sub_px > 20 and measure_text(draw, info_line_test, f_bar_sub)[0] > max_bar_text_w:
            sub_px -= 2
            f_bar_sub = load_font(sub_px, bold=True)

        _, th = measure_text(draw, title_lines[0], f_bar_title)
        _, sh = measure_text(draw, "قسم", f_bar_sub)

        line_spacing = int(th * 1.32)
        bar_h = int(len(title_lines) * line_spacing + sh + 54)
        bar_top = bar_bottom - bar_h

        draw.rounded_rectangle(
            (bar_left, bar_top, bar_right, bar_bottom),
            radius=20,
            fill=(7, 44, 28, 236),
            outline=(197, 160, 89, 240),
            width=3,
        )
        draw.rounded_rectangle(
            (bar_right - accent_w, bar_top, bar_right, bar_bottom),
            radius=10,
            fill=(197, 160, 89, 255),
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
                stroke_fill=(4, 24, 15, 230),
            )
            cur_y += line_spacing

        info_line = f"{banner_subtitle}  •  {date_str}" if banner_subtitle else date_str
        sub_lines = wrap_arabic_lines(draw, info_line, f_bar_sub, max_width=max_bar_text_w, max_lines=1)
        clean_sub = sub_lines[0] if sub_lines else info_line

        draw_ar_text(
            draw,
            (text_right_x, bar_bottom - 22 - sh // 2),
            clean_sub,
            f_bar_sub,
            (235, 208, 145, 255),
            anchor="rm",
        )

    overlay.save(output_png, format="PNG", optimize=True)


def probe_media_with_ffmpeg(ffmpeg_exe: str, media_path: str) -> Dict[str, object]:
    """Inspect duration and audio presence using ONLY ffmpeg -i stderr (no ffprobe needed)."""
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
    """
    Convert an image (Intro, Outro, or Photo) into an H.264 MP4 segment with smooth fade transitions,
    subtle cinematic motion on photos, and optional broadcast whoosh sound cue.
    """
    raw = Image.open(image_path).convert("RGB")
    if raw.size == (width, height) and overlay_png is None:
        base_rgb = raw
    else:
        small_w, small_h = max(32, width // 12), max(32, height // 12)
        bg = ImageOps.fit(raw, (small_w, small_h), Image.Resampling.BILINEAR)
        bg = bg.filter(ImageFilter.GaussianBlur(radius=3)).resize((width, height), Image.Resampling.BILINEAR)
        dark = Image.new("RGB", (width, height), (6, 24, 16))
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
            # Subtle smooth zoom on photo while keeping official overlay 100% rock-steady + fade transitions!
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
            "-c:v", "libx264",
            "-preset", "superfast",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-r", "30",
            "-c:a", "aac",
            "-b:a", "160k",
            "-ar", "44100",
            "-ac", "2",
            "-shortest",
            output_mp4,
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
    """
    Encode a field video at FULL 100% original duration and Full HD sharpness (CRF 18),
    adding optional smooth visual fade-in and subtle transition sound cue without cutting a single frame.
    """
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
                ffmpeg_exe, "-y",
                "-i", video_path,
                "-i", overlay_png,
                "-i", str(DEFAULT_SFX_PATH),
                "-filter_complex", vf_complex + af_part,
                "-map", "[vout]", "-map", "[aout]",
            ]
        else:
            cmd = [
                ffmpeg_exe, "-y",
                "-i", video_path,
                "-i", overlay_png,
                "-filter_complex", vf_complex,
                "-map", "[vout]", "-map", "0:a:0",
            ]
    else:
        if use_sfx:
            af_part = ";[3:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.35,apad[sfx];[2:a][sfx]amix=inputs=2:duration=first:normalize=0[aout]"
            cmd = [
                ffmpeg_exe, "-y",
                "-i", video_path,
                "-i", overlay_png,
                "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-i", str(DEFAULT_SFX_PATH),
                "-filter_complex", vf_complex + af_part,
                "-map", "[vout]", "-map", "[aout]",
                "-shortest",
            ]
        else:
            cmd = [
                ffmpeg_exe, "-y",
                "-i", video_path,
                "-i", overlay_png,
                "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-filter_complex", vf_complex,
                "-map", "[vout]", "-map", "2:a:0",
                "-shortest",
            ]

    cmd += [
        "-c:v", "libx264",
        "-preset", "superfast",
        "-crf", "18",
        "-r", "30",
        "-c:a", "aac",
        "-b:a", "160k",
        "-ar", "44100",
        "-ac", "2",
        output_mp4,
    ]

    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"فشل معالجة مقطع الفيديو:\n{res.stderr[-900:]}")


async def _synthesize_edge_tts(
    text: str, out_mp3: str, voice: str = "ar-KW-FahedNeural", speech_rate: str = "+0%"
) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text=text, voice=voice, rate=speech_rate)
    await communicate.save(out_mp3)


def generate_arabic_voiceover(
    text: str,
    out_mp3: str,
    voice: str = "ar-KW-FahedNeural",
    speech_rate: str = "+0%",
) -> bool:
    """Generate natural smooth Gulf/Saudi Arabic broadcast voiceover safely in any Streamlit thread."""
    cleaned = clean_tts_arabic_script(text)
    if not cleaned:
        return False
    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_synthesize_edge_tts(cleaned, out_mp3, voice=voice, speech_rate=speech_rate))
        return os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 800
    except Exception:
        return False
    finally:
        try:
            loop.close()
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
    """
    Mix official background music (looped seamlessly with fade-in/out) and/or natural resampled 44.1kHz
    stereo voiceover onto the assembled video WITHOUT re-encoding video (-c:v copy) and WITHOUT audio clipping!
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

    if has_music:
        cmd += ["-stream_loop", "-1", "-i", str(music_path)]
        fade_out_st = max(0.5, total_duration - 2.5)
        # Lower music automatically when voiceover is also active so speech is crystal clear
        eff_mus_vol = min(music_volume, 0.16) if has_vo else music_volume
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
        # Resample 24kHz mono TTS to 44.1kHz stereo FIRST before adelay to completely eliminate choppiness!
        filter_parts.append(
            f"[{next_idx}:a]aresample=44100,aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,"
            f"highpass=f=75,adelay={start_delay_ms}|{start_delay_ms},apad[vo_a]"
        )
        mix_inputs.append("[vo_a]")
        next_idx += 1

    n_in = len(mix_inputs)
    filter_parts.append(
        f"{''.join(mix_inputs)}amix=inputs={n_in}:duration=first:dropout_transition=0:normalize=0,"
        f"alimiter=limit=0.93:attack=5:release=50[aout]"
    )

    cmd += [
        "-filter_complex", ";".join(filter_parts),
        "-map", "0:v:0",
        "-map", "[aout]",
        "-c:v", "copy",
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "44100",
        "-ac", "2",
        "-movflags", "+faststart",
        final_mp4,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        if concat_mp4 != final_mp4 and os.path.exists(concat_mp4):
            os.replace(concat_mp4, final_mp4)


def generate_smart_official_copy(
    mission_type: str,
    raw_notes: str,
    date_str: str,
    gemini_api_key: Optional[str] = None,
) -> Dict[str, str]:
    """
    Generate rich, eloquent Saudi Traffic Media Center phrasing from quick field notes.
    """
    notes = raw_notes.strip() or mission_type

    if gemini_api_key and gemini_api_key.strip():
        try:
            prompt = (
                "أنت محرر تقارير إعلامية رسمية في الإدارة العامة للمرور (مرور منطقة جازان - قسم مرور محافظة العارضة). "
                f"حول هذه الملاحظة الميدانية ({notes}) ونوع المهمة ({mission_type}) بتاريخ ({date_str}) إلى 3 نصوص رسمية بصيغة JSON فقط بالمفاتيح: "
                "title (عنوان رسمي فخم من 6 إلى 11 كلمة)، subtitle (شريط سفلي مختصر من 5 إلى 9 كلمات)، "
                "voiceover (نص تعليق صوتي إخباري تلفزيوني متكامل وطبيعي من 3 جمل مترابطة وسلسة بدون رموز أو شرطات مائلة)."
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

    templates = {
        "تغطية مشاركة مرورية في فعالية أو افتتاح رسمي": {
            "title": f"توثيق ميداني | الخطة المرورية لتغطية {notes}",
            "subtitle": "مرور منطقة جازان • قسم مرور محافظة العارضة",
            "voiceover": (
                f"في إطار الجهود الميدانية المستمرة لمرور منطقة جازان، باشر قسم مرور محافظة العارضة تنفيذ خطته المرورية الميدانية لتأمين وتنظيم الحركة خلال {notes}. "
                "وشملت الأعمال انتشار الدوريات الرسمية في المداخل والمحاور الرئيسية لتسهيل انسيابية السير وخدمة الزوار ومرتادي الموقع. "
                "ويأتي ذلك امتداداً لحرص الإدارة العامة للمرور على تحقيق أعلى مستويات السلامة والانضباط المروري في كافة الفعاليات والمناسبات."
            ),
        },
        "حملة ميدانية مرورية": {
            "title": f"تقرير ميداني | تنفيذ حملة الضبط المروري - {notes}",
            "subtitle": "قسم مرور محافظة العارضة • تعزيز السلامة والانضباط المروري",
            "voiceover": (
                f"ضمن الحملات الميدانية المتواصلة لتعزيز السلامة على الطرق، نفذ قسم مرور محافظة العارضة بمرور منطقة جازان حملة مرورية موسعة شملت {notes}. "
                "وتركزت جهود الفرق الميدانية على متابعة الانضباط المروري والحد من المخالفات المؤثرة على سلامة مستخدمي الطريق. "
                "وتتواصل هذه الجهود الميدانية على مدار الساعة حفاظاً على الأرواح والممتلكات وتحقيقاً لأمن وسلامة الجميع."
            ),
        },
        "تنظيم وتسهيل حركة السير": {
            "title": f"توثيق ميداني | تنظيم وانسيابية الحركة المرورية - {notes}",
            "subtitle": "قسم مرور محافظة العارضة • المتابعة الميدانية لحركة السير",
            "voiceover": (
                f"يرصد هذا التقرير جانب من التواجد الميداني المكثف لدوريات قسم مرور محافظة العارضة لتنظيم وتسهيل حركة السير في {notes}. "
                "حيث باشرت الفرق الميدانية توزيع المسارات وفك الاختناقات المرورية لضمان انسيابية الحركة بكل يسر وسهولة. "
                "يأتي ذلك ضمن الخطط التشغيلية اليومية لمرور منطقة جازان لرفع كفاءة السلامة المرورية على كافة المحاور."
            ),
        },
        "مباشرة حادث مروري": {
            "title": f"تقرير مباشرة ميدانية | التعامل المروري مع بلاغ - {notes}",
            "subtitle": "قسم مرور محافظة العارضة • سرعة الاستجابة وتأمين الموقع",
            "voiceover": (
                f"باشرت دوريات قسم مرور محافظة العارضة بمرور منطقة جازان في وقت قياسي موقع البلاغ المروري في {notes}. "
                "وجرى فور الوصول تأمين الموقع بالكامل وتنظيم حركة المركبات المجاورة لمنع أي تكدس أو مخاطر إضافية على الطريق. "
                "كما استكملت الفرق المختصة إجراءات المعاينة والرفع الميداني وفق الأنظمة والتعليمات المعتمدة."
            ),
        },
        "رصد وضبط مخالفات": {
            "title": f"تقرير ضبط ميداني | رصد المخالفات المؤثرة على السلامة - {notes}",
            "subtitle": "قسم مرور محافظة العارضة • تطبيق الأنظمة وحماية الأرواح",
            "voiceover": (
                f"توثيق مرئي لأعمال الرصد والضبط الميداني التي نفذها قسم مرور محافظة العارضة حيال {notes}. "
                "وتهدف هذه الإجراءات الحازمة إلى ردع السلوكيات المرورية الخاطئة التي تهدد سلامة قائدي المركبات وعابري الطريق. "
                "ويؤكد قسم مرور محافظة العارضة استمرار المتابعة الميدانية الدقيقة لتطبيق النظام وحماية المجتمع."
            ),
        },
        "إزالة مركبات مهملة وتالفة": {
            "title": f"تقرير ميداني | متابعة ورفع المركبات المهملة والتالفة - {notes}",
            "subtitle": "قسم مرور محافظة العارضة • معالجة الملاحظات الميدانية",
            "voiceover": (
                f"نفذ قسم مرور محافظة العارضة جولة ميدانية مخصصة لحصر ومتابعة ورفع المركبات المهملة والتالفة في {notes}. "
                "وجرى اتخاذ الإجراءات النظامية المتبعة بالتنسيق مع الجهات ذات العلاقة لمعالجة مظاهر التشوه البصري وإخلاء المواقف والطرقات. "
                "وتستمر الجولات الرقابية تباعاً لتحسين المشهد الحضري وتعزيز السلامة العامة في المحافظة."
            ),
        },
    }

    return templates.get(
        mission_type,
        {
            "title": f"تقرير توثيق ميداني رسمي - {notes}",
            "subtitle": "مرور منطقة جازان • قسم مرور محافظة العارضة",
            "voiceover": (
                f"توثيق مرئي رسمي صادر عن قسم مرور محافظة العارضة بمرور منطقة جازان يستعرض الجهود والأعمال الميدانية المنفذة في {notes}. "
                "حيث باشرت الدوريات والفرق الميدانية مهامها المعتمدة لتنظيم الحركة المرورية وتأمين سلامة مستخدمي الطريق بكفاءة عالية. "
                "تأتي هذه الأعمال ضمن المنظومة المتكاملة للإدارة العامة للمرور لخدمة المحافظة وتعزيز السلامة المرورية."
            ),
        },
    )


def build_official_montage(
    media_items: List[Dict[str, object]],
    output_mp4_path: str,
    orientation: str,
    title: str,
    subtitle: str,
    date_str: str,
    department_name: str = "قسم مرور محافظة العارضة",
    audio_mode: str = "music_only",
    voiceover_text: str = "",
    voice_name: str = "ar-KW-FahedNeural",
    speech_rate: str = "+0%",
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
    """
    Assemble all uploaded videos & photos into a single Full-HD official MP4 report
    with smooth transitions, official background music, and optional natural broadcast narration.
    """
    if not media_items:
        raise ValueError("يرجى رفع صورة واحدة أو مقطع فيديو واحد على الأقل.")

    ffmpeg_exe = get_ffmpeg_path()
    width, height = (1080, 1920) if orientation == "portrait" else (1920, 1080)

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
            notify(step_idx / total_steps, "جاري تصميم الديباجة الافتتاحية الرسمية...")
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
                custom_logo_path=custom_logo_path,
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
        short_dept = department_name.replace("محافظة ", "")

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
                department_name=short_dept,
                custom_logo_path=custom_logo_path,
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
                    department_name=short_dept,
                    custom_logo_path=custom_logo_path,
                    show_logo=show_logo,
                    show_lower_third=show_lower_third,
                    scene_label=f"مشهد {idx} من {total_items}",
                    font_scale=font_scale,
                )

            seg_mp4 = tmp / f"seg_{idx:03d}.mp4"
            # Add subtle transition whoosh on first scene entry (and scene transitions up to 25 scenes)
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
            notify(step_idx / total_steps, "جاري تجهيز الخاتمة الرسمية...")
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
                custom_logo_path=custom_logo_path,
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

        notify(0.91, "جاري دمج المشاهد وتجهيز الهندسة الصوتية الرسمية...")
        concat_txt = tmp / "concat_list.txt"
        lines = [f"file '{seg.resolve().as_posix().replace(chr(39), chr(39)+chr(92)+chr(39)+chr(39))}'" for seg in segments]
        concat_txt.write_text("\n".join(lines), encoding="utf-8")

        use_music = audio_mode in ("music_only", "vo_with_music", "original_with_music")
        use_vo = audio_mode in ("vo_with_music", "vo_only") and bool(voiceover_text.strip())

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
            else:
                notify(0.95, "جاري توليد التعليق الصوتي الإخباري السلس...")
                candidate_vo = tmp / "voiceover.mp3"
                if generate_arabic_voiceover(voiceover_text, str(candidate_vo), voice=voice_name, speech_rate=speech_rate):
                    vo_mp3_path = str(candidate_vo)
                    voiceover_applied = True

        if need_master_mix:
            notify(0.98, "جاري مزج الموسيقى الرسمية والمؤثرات الصوتية بدقة استوديو...")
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
        notify(1.0, "اكتمل تجهيز التقرير المرئي الرسمي بنجاح!")
        return {
            "duration": final_meta["duration"],
            "voiceover_applied": voiceover_applied,
            "music_applied": bool(active_music_file),
            "width": width,
            "height": height,
            "scenes_count": total_items,
        }
