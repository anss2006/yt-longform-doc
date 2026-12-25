from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

from src.schema import ThumbnailSpec

THUMB_W, THUMB_H = 1280, 720

_FONT_CANDIDATES: dict[str, list[str]] = {
    "headline": [
        "/usr/share/fonts/opentype/inter/InterDisplay-ExtraBold.otf",
        "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ],
    "subline": [
        "/usr/share/fonts/opentype/ebgaramond/EBGaramond12-Regular.otf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    ],
}


@lru_cache(maxsize=16)
def _load_font(role: str, size: int) -> ImageFont.FreeTypeFont:
    for candidate in _FONT_CANDIDATES[role]:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size=size)
    raise FileNotFoundError(f"No font found for thumbnail role '{role}'")


def _wrap_headline(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    words = text.strip().split()
    if not words:
        return []
    lines: list[str] = []
    cur = words[0]
    for word in words[1:]:
        cand = f"{cur} {word}"
        box = draw.textbbox((0, 0), cand, font=font)
        if box[2] - box[0] <= max_w:
            cur = cand
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    return lines


def build_thumbnail(
    spec: ThumbnailSpec,
    hero_image_path: Path | None,
    out_jpg: Path,
) -> Path:
    """Create a restrained 1280x720 editorial documentary thumbnail (portrait right, headline left).

    Keeps bottom-right clear for YouTube's duration pill and avoids arrows, pills, or neon clutter.
    """
    canvas = Image.new("RGB", (THUMB_W, THUMB_H), (12, 14, 18))
    photo_left = int(THUMB_W * 0.42)

    if hero_image_path is not None and hero_image_path.exists():
        with Image.open(hero_image_path) as im:
            rgb = im.convert("RGB")
            rgb = ImageEnhance.Contrast(rgb).enhance(1.12)
            rgb = ImageEnhance.Color(rgb).enhance(0.95)
            ratio = rgb.width / float(max(1, rgb.height))
            if ratio < 1.0:
                scale = (THUMB_H * 1.04) / rgb.height
            else:
                scale = max((THUMB_W * 0.72) / rgb.width, THUMB_H / rgb.height)
            nw, nh = int(rgb.width * scale) + 2, int(rgb.height * scale) + 2
            resized = rgb.resize((nw, nh), Image.Resampling.LANCZOS)
            paste_x = int(THUMB_W * spec.focus_x_pct - nw * 0.50)
            paste_x = max(THUMB_W - nw, min(int(THUMB_W * 0.44), paste_x))
            paste_y = max(THUMB_H - nh, min(0, int((THUMB_H - nh) * 0.22)))
            canvas.paste(resized, (paste_x, paste_y))
            photo_left = max(0, paste_x)

    # Seamless left-to-right matte charcoal gradient starting well past the photo edge (zero seam).
    fade_start = photo_left + 12
    fade_end = min(THUMB_W - 180, photo_left + 320)
    xs = np.arange(THUMB_W, dtype=np.float32)[None, :]
    fade_alpha = np.clip((fade_end - xs) / float(max(1, fade_end - fade_start)), 0.0, 1.0) ** 1.35
    overlay = np.zeros((THUMB_H, THUMB_W, 4), dtype=np.uint8)
    overlay[:, :, 0] = 12
    overlay[:, :, 1] = 14
    overlay[:, :, 2] = 18
    overlay[:, :, 3] = (fade_alpha * 255.0).astype(np.uint8)
    composed = Image.alpha_composite(canvas.convert("RGBA"), Image.fromarray(overlay, mode="RGBA"))

    draw = ImageDraw.Draw(composed)
    max_text_w = 450
    headline = spec.headline.strip().upper()
    font_size = 90
    font = _load_font("headline", font_size)
    lines = _wrap_headline(draw, headline, font, max_text_w)
    while len(lines) > 3 and font_size > 54:
        font_size -= 6
        font = _load_font("headline", font_size)
        lines = _wrap_headline(draw, headline, font, max_text_w)

    line_step = int(font_size * 1.08)
    block_h = line_step * len(lines)
    start_y = (THUMB_H - block_h) // 2 - (18 if spec.subline.strip() else 0)
    x_pad = 68

    for i, ln in enumerate(lines):
        y = start_y + i * line_step
        draw.text((x_pad, y + 4), ln, font=font, fill=(0, 0, 0, 150))
        draw.text((x_pad, y), ln, font=font, fill=(246, 243, 236, 255))

    if spec.subline.strip():
        rule_y = start_y + block_h + 18
        draw.rectangle((x_pad, rule_y, x_pad + 68, rule_y + 3), fill=(214, 178, 107, 255))
        sub_font = _load_font("subline", 34)
        draw.text((x_pad, rule_y + 18), spec.subline.strip(), font=sub_font, fill=(216, 212, 204, 245))

    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    composed.convert("RGB").save(out_jpg, format="JPEG", quality=92, optimize=True)
    return out_jpg
