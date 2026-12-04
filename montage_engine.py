import asyncio
import math
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, features

HAS_RAQM = bool(features.check("raqm"))

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
ASSETS_DIR.mkdir(exist_ok=True)

# Use real disk directory rather than /tmp (which is RAM-backed tmpfs on Streamlit Cloud!)
WORK_ROOT = BASE_DIR / "temp_work"
WORK_ROOT.mkdir(exist_ok=True)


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


def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    font_path = ensure_arabic_font(bold=bold)
    if font_path:
        try:
            return ImageFont.truetype(font_path, size=size)
        except Exception:
            pass
    return ImageFont.load_default()


def shape_text_if_needed(text: str) -> str:
    """Shape Arabic text only when Pillow lacks native libraqm support."""
    if not text or HAS_RAQM:
        return text
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display

        reshaper = arabic_reshaper.ArabicReshaper(
            configuration={"delete_harakat": False, "support_ligatures": True}
        )
        return get_display(reshaper.reshape(text))
    except Exception:
        return text


def measure_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont) -> Tuple[int, int]:
    if not text:
        return (0, 0)
    rendered = shape_text_if_needed(text)
    kwargs = {"direction": "rtl", "language": "ar"} if HAS_RAQM else {}
    try:
        bbox = draw.textbbox((0, 0), rendered, font=font, **kwargs)
    except Exception:
        bbox = draw.textbbox((0, 0), rendered, font=font)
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
    rendered = shape_text_if_needed(text)
    kwargs = {}
    if HAS_RAQM:
        kwargs["direction"] = "rtl"
        kwargs["language"] = "ar"
    if stroke_width > 0 and stroke_fill is not None:
        kwargs["stroke_width"] = stroke_width
        kwargs["stroke_fill"] = stroke_fill
    try:
        draw.text(xy, rendered, font=font, fill=fill, anchor=anchor, **kwargs)
    except Exception:
        kwargs.pop("direction", None)
        kwargs.pop("language", None)
        draw.text(xy, rendered, font=font, fill=fill, anchor=anchor, **kwargs)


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
        kept.append(" ".join(lines[max_lines - 1 :]))
        return kept
    return lines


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
) -> None:
    """Create a rich, formal Saudi Traffic Full-HD Intro or Outro PNG card."""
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

    margin = int(min(width, height) * 0.045)
    draw.rectangle(
        (margin, margin, width - margin, height - margin),
        outline=(197, 160, 89, 235),
        width=4,
    )
    inner_m = margin + 12
    draw.rectangle(
        (inner_m, inner_m, width - inner_m, height - inner_m),
        outline=(197, 160, 89, 110),
        width=2,
    )

    is_portrait = height > width
    cx = width // 2

    logo_size = int(min(width, height) * (0.21 if is_portrait else 0.22))
    emblem = build_official_emblem(size=logo_size, custom_logo_path=custom_logo_path)

    f_kicker = load_font(int(min(width, height) * 0.030), bold=True)
    f_dept = load_font(int(min(width, height) * 0.038), bold=True)
    f_title = load_font(int(min(width, height) * (0.045 if is_portrait else 0.048)), bold=True)
    f_sub = load_font(int(min(width, height) * 0.031), bold=False)
    f_date = load_font(int(min(width, height) * 0.028), bold=True)

    top_y = int(height * (0.135 if is_portrait else 0.11))
    draw_ar_text(
        draw,
        (cx, top_y),
        "المملكة العربية السعودية  •  وزارة الداخلية  •  الأمن العام",
        f_kicker,
        (226, 200, 140, 255),
    )
    draw_ar_text(draw, (cx, top_y + int(height * 0.045)), region_name, f_kicker, (235, 242, 238, 240))

    logo_y = top_y + int(height * (0.092 if is_portrait else 0.082))
    img.paste(emblem, (cx - logo_size // 2, logo_y), emblem)

    pill_y = logo_y + logo_size + int(height * 0.045)
    dept_w, dept_h = measure_text(draw, department_name, f_dept)
    pill_w = dept_w + 80
    pill_h = dept_h + 32
    draw.rounded_rectangle(
        (cx - pill_w // 2, pill_y - pill_h // 2, cx + pill_w // 2, pill_y + pill_h // 2),
        radius=pill_h // 2,
        fill=(197, 160, 89, 255),
    )
    draw_ar_text(draw, (cx, pill_y), department_name, f_dept, (10, 46, 29, 255))

    content_y = pill_y + int(height * (0.11 if is_portrait else 0.12))
    max_text_w = int(width * 0.80)

    if is_outro:
        closing_main = "تم إعداد وتوثيق هذا التقرير الميداني"
        closing_sub = f"بإشراف {department_name}"
        draw_ar_text(draw, (cx, content_y), closing_main, f_title, (255, 255, 255, 255))
        draw_ar_text(
            draw,
            (cx, content_y + int(height * 0.07)),
            closing_sub,
            f_sub,
            (226, 200, 140, 255),
        )
        draw_ar_text(
            draw,
            (cx, height - margin - int(height * 0.065)),
            f"تاريخ التوثيق: {date_str}   •   أمنكم وسلامتكم غايتنا",
            f_date,
            (210, 225, 216, 235),
        )
    else:
        lines = wrap_arabic_lines(draw, title, f_title, max_width=max_text_w, max_lines=3)
        line_gap = int(min(width, height) * 0.065)
        for idx, line in enumerate(lines):
            draw_ar_text(
                draw,
                (cx, content_y + idx * line_gap),
                line,
                f_title,
                (255, 255, 255, 255),
            )

        sub_y = content_y + len(lines) * line_gap + int(height * 0.035)
        if subtitle:
            sub_lines = wrap_arabic_lines(draw, subtitle, f_sub, max_width=max_text_w, max_lines=2)
            for j, sline in enumerate(sub_lines):
                draw_ar_text(
                    draw,
                    (cx, sub_y + j * int(min(width, height) * 0.048)),
                    sline,
                    f_sub,
                    (226, 200, 140, 255),
                )

        footer_y = height - margin - int(height * 0.065)
        draw.line(
            [(cx - int(width * 0.28), footer_y - 34), (cx + int(width * 0.28), footer_y - 34)],
            fill=(197, 160, 89, 150),
            width=2,
        )
        draw_ar_text(
            draw,
            (cx, footer_y),
            f"تاريخ التقرير: {date_str}",
            f_date,
            (235, 242, 238, 255),
        )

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
) -> None:
    """Create transparent RGBA overlay PNG for corner Traffic watermark, scene badge, and official lower-third."""
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    is_portrait = height > width
    base_dim = min(width, height)

    pad_x = int(width * 0.04)
    pad_y = int(height * 0.035)

    if show_logo:
        logo_sz = int(base_dim * (0.115 if is_portrait else 0.12))
        emblem = build_official_emblem(size=logo_sz, custom_logo_path=custom_logo_path)
        lx = width - pad_x - logo_sz
        ly = pad_y

        f_corner = load_font(int(base_dim * 0.025), bold=True)
        cw, ch = measure_text(draw, department_name, f_corner)
        tag_h = max(ch + 20, int(logo_sz * 0.54))
        tag_x1 = lx - cw - 34
        tag_y1 = ly + (logo_sz - tag_h) // 2
        draw.rounded_rectangle(
            (tag_x1, tag_y1, lx + logo_sz // 2, tag_y1 + tag_h),
            radius=tag_h // 2,
            fill=(8, 48, 30, 210),
            outline=(197, 160, 89, 215),
            width=2,
        )
        draw_ar_text(
            draw,
            (tag_x1 + (cw + 28) // 2, tag_y1 + tag_h // 2),
            department_name,
            f_corner,
            (255, 255, 255, 255),
        )
        overlay.paste(emblem, (lx, ly), emblem)

    if scene_label:
        f_scene = load_font(int(base_dim * 0.024), bold=True)
        sw, sh = measure_text(draw, scene_label, f_scene)
        bx1, by1 = pad_x, pad_y + 12
        bx2, by2 = bx1 + sw + 36, by1 + sh + 20
        draw.rounded_rectangle(
            (bx1, by1, bx2, by2),
            radius=(by2 - by1) // 2,
            fill=(12, 35, 24, 200),
            outline=(197, 160, 89, 200),
            width=2,
        )
        draw_ar_text(draw, ((bx1 + bx2) // 2, (by1 + by2) // 2), scene_label, f_scene, (235, 212, 155, 255))

    if show_lower_third:
        bar_margin_x = int(width * 0.035)
        bar_bottom = height - int(height * (0.045 if is_portrait else 0.05))
        bar_h = int(base_dim * (0.125 if is_portrait else 0.135))
        bar_top = bar_bottom - bar_h
        bar_left = bar_margin_x
        bar_right = width - bar_margin_x

        draw.rounded_rectangle(
            (bar_left, bar_top, bar_right, bar_bottom),
            radius=16,
            fill=(8, 46, 29, 226),
            outline=(197, 160, 89, 225),
            width=3,
        )
        accent_w = 14
        draw.rounded_rectangle(
            (bar_right - accent_w, bar_top, bar_right, bar_bottom),
            radius=8,
            fill=(197, 160, 89, 255),
        )

        f_bar_title = load_font(int(base_dim * 0.029), bold=True)
        f_bar_sub = load_font(int(base_dim * 0.022), bold=False)

        text_right_x = bar_right - accent_w - 22
        max_bar_text_w = (bar_right - bar_left) - 55

        title_lines = wrap_arabic_lines(draw, banner_title, f_bar_title, max_width=max_bar_text_w, max_lines=1)
        clean_title = title_lines[0] if title_lines else banner_title

        info_line = f"{banner_subtitle}  •  {date_str}" if banner_subtitle else date_str

        draw_ar_text(
            draw,
            (text_right_x, bar_top + int(bar_h * 0.36)),
            clean_title,
            f_bar_title,
            (255, 255, 255, 255),
            anchor="rm",
        )
        draw_ar_text(
            draw,
            (text_right_x, bar_top + int(bar_h * 0.74)),
            info_line,
            f_bar_sub,
            (226, 200, 140, 255),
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
) -> None:
    """Convert an image (Intro, Outro, or Photo) into an H.264 MP4 segment rapidly with -tune stillimage."""
    raw = Image.open(image_path).convert("RGB")
    if raw.size == (width, height):
        canvas = raw.convert("RGBA")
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

    if overlay_png and os.path.exists(overlay_png):
        ov = Image.open(overlay_png).convert("RGBA")
        if ov.size != (width, height):
            ov = ov.resize((width, height), Image.Resampling.LANCZOS)
        canvas = Image.alpha_composite(canvas, ov)

    composed_png = f"{output_mp4}.frame.png"
    canvas.convert("RGB").save(composed_png, format="PNG")

    try:
        cmd = [
            ffmpeg_exe,
            "-y",
            "-loop",
            "1",
            "-framerate",
            "30",
            "-t",
            f"{duration_sec:.2f}",
            "-i",
            composed_png,
            "-f",
            "lavfi",
            "-t",
            f"{duration_sec:.2f}",
            "-i",
            "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-c:v",
            "libx264",
            "-preset",
            "superfast",
            "-tune",
            "stillimage",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-r",
            "30",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-ar",
            "44100",
            "-ac",
            "2",
            "-shortest",
            output_mp4,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg still segment error:\n{res.stderr[-800:]}")
    finally:
        if os.path.exists(composed_png):
            os.remove(composed_png)


def encode_video_segment(
    ffmpeg_exe: str,
    video_path: str,
    overlay_png: str,
    output_mp4: str,
    width: int,
    height: int,
    keep_original_audio: bool = False,
) -> None:
    """
    Encode a field video at FULL 100% original duration and Full HD sharpness (CRF 18),
    using ultra-fast downscale-blur-upscale background fill (10x faster CPU!) + official overlay.
    """
    meta = probe_media_with_ffmpeg(ffmpeg_exe, video_path)
    has_audio = bool(meta["has_audio"]) and keep_original_audio

    small_w = (width // 12) // 2 * 2
    small_h = (height // 12) // 2 * 2

    # Fast blur background (144x fewer pixels blurred!) while keeping foreground [vfg] 100% Full HD crisp!
    vf_complex = (
        f"[0:v]split=2[vbg][vfg];"
        f"[vbg]scale={small_w}:{small_h}:force_original_aspect_ratio=increase,"
        f"crop={small_w}:{small_h},boxblur=3:1,eq=brightness=-0.18,"
        f"scale={width}:{height}:flags=bilinear[bg];"
        f"[vfg]scale={width}:{height}:force_original_aspect_ratio=decrease[fg];"
        f"[bg][fg]overlay=(W-w)/2:(H-h)/2[base];"
        f"[base][1:v]overlay=0:0:format=auto,fps=30,format=yuv420p[vout]"
    )

    if has_audio:
        cmd = [
            ffmpeg_exe,
            "-y",
            "-i",
            video_path,
            "-i",
            overlay_png,
            "-filter_complex",
            vf_complex,
            "-map",
            "[vout]",
            "-map",
            "0:a:0",
            "-c:v",
            "libx264",
            "-preset",
            "superfast",
            "-crf",
            "18",
            "-r",
            "30",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-ar",
            "44100",
            "-ac",
            "2",
            output_mp4,
        ]
    else:
        cmd = [
            ffmpeg_exe,
            "-y",
            "-i",
            video_path,
            "-i",
            overlay_png,
            "-f",
            "lavfi",
            "-i",
            "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-filter_complex",
            vf_complex,
            "-map",
            "[vout]",
            "-map",
            "2:a:0",
            "-c:v",
            "libx264",
            "-preset",
            "superfast",
            "-crf",
            "18",
            "-r",
            "30",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-ar",
            "44100",
            "-ac",
            "2",
            "-shortest",
            output_mp4,
        ]

    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"فشل معالجة مقطع الفيديو:\n{res.stderr[-900:]}")


async def _synthesize_edge_tts(text: str, out_mp3: str, voice: str = "ar-SA-HamedNeural") -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text=text, voice=voice, rate="-4%")
    await communicate.save(out_mp3)


def generate_arabic_voiceover(text: str, out_mp3: str, voice: str = "ar-SA-HamedNeural") -> bool:
    """Generate Saudi Arabic formal AI voiceover via edge-tts. Returns True on success."""
    if not text.strip():
        return False
    try:
        asyncio.run(_synthesize_edge_tts(text.strip(), out_mp3, voice=voice))
        return os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 1000
    except Exception:
        return False


def mix_voiceover_onto_video(
    ffmpeg_exe: str,
    concat_mp4: str,
    voiceover_mp3: str,
    final_mp4: str,
    start_delay_ms: int = 800,
) -> None:
    """Overlay AI voiceover onto the assembled video without re-encoding video (-c:v copy)."""
    af_complex = (
        f"[1:a]adelay={start_delay_ms}|{start_delay_ms},apad[vo];"
        f"[0:a][vo]amix=inputs=2:duration=first:dropout_transition=0,volume=1.6[aout]"
    )
    cmd = [
        ffmpeg_exe,
        "-y",
        "-i",
        concat_mp4,
        "-i",
        voiceover_mp3,
        "-filter_complex",
        af_complex,
        "-map",
        "0:v:0",
        "-map",
        "[aout]",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-ar",
        "44100",
        "-ac",
        "2",
        "-movflags",
        "+faststart",
        final_mp4,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        os.replace(concat_mp4, final_mp4)


def generate_smart_official_copy(
    mission_type: str,
    raw_notes: str,
    date_str: str,
    gemini_api_key: Optional[str] = None,
) -> Dict[str, str]:
    notes = raw_notes.strip() or mission_type

    if gemini_api_key and gemini_api_key.strip():
        try:
            prompt = (
                "أنت محرر تقارير رسمية في الإدارة العامة للمرور (مرور منطقة جازان - قسم مرور محافظة العارضة). "
                f"حول هذه الملاحظة الميدانية ({notes}) ونوع المهمة ({mission_type}) بتاريخ ({date_str}) إلى 3 نصوص رسمية موجزة جداً بصيغة JSON فقط بالمفاتيح: "
                "title (عنوان رسمي من 6 إلى 11 كلمة)، subtitle (شريط سفلي مختصر من 5 إلى 9 كلمات)، voiceover (تعليق صوتي رسمي فخم من جملتين لقراءته على الفيديو)."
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
        "حملة ميدانية مرورية": {
            "title": f"تقرير ميداني | تنفيذ حملة الضبط المروري - {notes}",
            "subtitle": "قسم مرور محافظة العارضة • تعزيز السلامة والانضباط المروري",
            "voiceover": (
                f"توثيق ميداني صادر عن قسم مرور محافظة العارضة بمرور منطقة جازان، "
                f"يرصد جهود الفرق الميدانية في {notes} بتاريخ {date_str}، تعزيزاً للسلامة المرورية وحفاظاً على أمن الطرق."
            ),
        },
        "تنظيم وتسهيل حركة السير": {
            "title": f"توثيق ميداني | تنظيم وانسيابية الحركة المرورية - {notes}",
            "subtitle": "قسم مرور محافظة العارضة • المتابعة الميدانية لحركة السير",
            "voiceover": (
                f"جانب من التواجد الميداني لدوريات قسم مرور محافظة العارضة لتنظيم وتسهيل حركة السير في {notes}، "
                f"وضمان أعلى درجات الانسيابية والسلامة لمستخدمي الطريق."
            ),
        },
        "مباشرة حادث مروري": {
            "title": f"تقرير مباشرة ميدانية | التعامل المروري مع بلاغ - {notes}",
            "subtitle": "قسم مرور محافظة العارضة • سرعة الاستجابة وتأمين الموقع",
            "voiceover": (
                f"توثيق لمباشرة دوريات قسم مرور محافظة العارضة لموقع {notes}، "
                f"حيث جرى تأمين الموقع وتنظيم المسارات واستكمال الإجراءات النظامية في حينه."
            ),
        },
        "رصد وضبط مخالفات": {
            "title": f"تقرير ضبط ميداني | رصد المخالفات المؤثرة على السلامة - {notes}",
            "subtitle": "قسم مرور محافظة العارضة • تطبيق الأنظمة وحماية الأرواح",
            "voiceover": (
                f"تقرير مرئي يوثق أعمال الرصد والضبط الميداني بقسم مرور محافظة العارضة حيال {notes}، "
                f"ضمن الجهود المستمرة للحد من السلوكيات الخاطئة وحماية مستخدمي الطريق."
            ),
        },
        "إزالة مركبات مهملة وتالفة": {
            "title": f"تقرير ميداني | متابعة ورفع المركبات المهملة والتالفة - {notes}",
            "subtitle": "قسم مرور محافظة العارضة • معالجة الملاحظات الميدانية",
            "voiceover": (
                f"توثيق لأعمال قسم مرور محافظة العارضة في حصر ورفع المركبات المهملة والتالفة في {notes}، "
                f"استكمالاً للإجراءات النظامية المعتمدة."
            ),
        },
    }

    return templates.get(
        mission_type,
        {
            "title": f"تقرير توثيق ميداني رسمي - {notes}",
            "subtitle": "مرور منطقة جازان • قسم مرور محافظة العارضة",
            "voiceover": (
                f"تقرير مرئي رسمي صادر عن قسم مرور محافظة العارضة يوثق الأعمال الميدانية الخاصة بـ {notes} "
                f"بتاريخ {date_str}."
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
    audio_mode: str = "mute",
    voiceover_text: str = "",
    voice_name: str = "ar-SA-HamedNeural",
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
    Assemble all uploaded videos & photos into a single high-definition official MP4 report
    using minimal RAM/disk (safe for 50–100+ clips even on Streamlit Cloud!).
    """
    if not media_items:
        raise ValueError("يرجى رفع صورة واحدة أو مقطع فيديو واحد على الأقل.")

    ffmpeg_exe = get_ffmpeg_path()
    width, height = (1080, 1920) if orientation == "portrait" else (1920, 1080)

    def notify(pct: float, msg: str) -> None:
        if progress_callback:
            progress_callback(min(max(pct, 0.0), 1.0), msg)

    # Use WORK_ROOT on real disk (NOT /tmp RAM tmpfs!) so large batches never trigger OOM!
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
            )
            encode_still_segment(
                ffmpeg_exe=ffmpeg_exe,
                image_path=str(intro_png),
                output_mp4=str(intro_mp4),
                duration_sec=3.5,
                width=width,
                height=height,
                overlay_png=None,
            )
            if intro_png.exists():
                intro_png.unlink()
            segments.append(intro_mp4)
            step_idx += 1

        keep_orig_audio = audio_mode == "original"
        short_dept = department_name.replace("محافظة ", "")

        # Pre-render static overlay once if scene numbers are disabled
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
            )

        for idx, item in enumerate(media_items, start=1):
            # Support lazy callable or stream-on-demand to avoid holding all raw files on disk simultaneously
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
                )

            seg_mp4 = tmp / f"seg_{idx:03d}.mp4"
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
            )
            encode_still_segment(
                ffmpeg_exe=ffmpeg_exe,
                image_path=str(outro_png),
                output_mp4=str(outro_mp4),
                duration_sec=3.0,
                width=width,
                height=height,
                overlay_png=None,
            )
            if outro_png.exists():
                outro_png.unlink()
            segments.append(outro_mp4)
            step_idx += 1

        notify(0.93, "جاري دمج جميع المشاهد بدون ضغط إضافي وتجهيز الملف النهائي...")
        concat_txt = tmp / "concat_list.txt"
        lines = []
        for seg in segments:
            safe_posix = seg.resolve().as_posix().replace("'", "'\\''")
            lines.append(f"file '{safe_posix}'")
        concat_txt.write_text("\n".join(lines), encoding="utf-8")

        need_voiceover = audio_mode == "ai_voiceover" and bool(voiceover_text.strip())
        concat_target = str(tmp / "assembled.mp4") if need_voiceover else output_mp4_path

        cmd_concat = [
            ffmpeg_exe,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_txt),
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            concat_target,
        ]
        res = subprocess.run(cmd_concat, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if res.returncode != 0:
            raise RuntimeError(f"فشل الدمج النهائي للمشاهد:\n{res.stderr[-800:]}")

        # Immediately free all segment files before optional voiceover or exit!
        for seg in segments:
            if seg.exists():
                try:
                    seg.unlink()
                except Exception:
                    pass

        voiceover_applied = False
        if need_voiceover:
            notify(0.97, "جاري توليد وتركيب التعليق الصوتي الرسمي بالذكاء الاصطناعي...")
            vo_mp3 = tmp / "voiceover.mp3"
            if generate_arabic_voiceover(voiceover_text, str(vo_mp3), voice=voice_name):
                delay_ms = 3600 if include_intro else 600
                mix_voiceover_onto_video(
                    ffmpeg_exe=ffmpeg_exe,
                    concat_mp4=concat_target,
                    voiceover_mp3=str(vo_mp3),
                    final_mp4=output_mp4_path,
                    start_delay_ms=delay_ms,
                )
                voiceover_applied = True
            else:
                os.replace(concat_target, output_mp4_path)

        final_meta = probe_media_with_ffmpeg(ffmpeg_exe, output_mp4_path)
        notify(1.0, "اكتمل تجهيز الفيديو الرسمي بنجاح!")
        return {
            "duration": final_meta["duration"],
            "voiceover_applied": voiceover_applied,
            "width": width,
            "height": height,
            "scenes_count": total_items,
        }
