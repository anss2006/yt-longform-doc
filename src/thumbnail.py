from __future__ import annotations

import base64
import html as html_lib
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from src.media import generate_cloudflare_flux_image
from src.schema import ThumbnailSpec

THUMB_W, THUMB_H = 1280, 720

_FONT_CANDIDATES: dict[str, list[str]] = {
    "headline": [
        "/usr/share/fonts/opentype/inter/InterDisplay-ExtraBold.otf",
        "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ],
}


@lru_cache(maxsize=16)
def _load_font(role: str, size: int) -> ImageFont.FreeTypeFont:
    for candidate in _FONT_CANDIDATES[role]:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size=size)
    raise FileNotFoundError(f"No font found for thumbnail role '{role}'")


def _split_two_lines(headline: str) -> tuple[str, str]:
    words = headline.strip().upper().split()
    if len(words) <= 1:
        return (words[0] if words else ""), ""
    if len(words) == 2:
        return words[0], words[1]
    mid = max(1, len(words) // 2)
    return " ".join(words[:mid]), " ".join(words[mid:])


def _render_playwright_thumbnail(
    line1: str,
    line2: str,
    hero_path: Path | None,
    out_jpg: Path,
) -> bool:
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        return False

    data_uri = ""
    if hero_path is not None and hero_path.exists():
        raw = hero_path.read_bytes()
        mime = "image/png" if hero_path.suffix.lower() == ".png" else "image/jpeg"
        data_uri = f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"

    l1_size = 196 if len(line1) <= 4 else (142 if len(line1) <= 9 else 108)
    l2_size = 116 if len(line2) <= 7 else 92
    img_tag = f'<img class="hero" src="{data_uri}" />' if data_uri else ""
    l2_tag = f'<div class="line2">{html_lib.escape(line2)}</div>' if line2 else ""

    doc = f"""<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {THUMB_W}px; height: {THUMB_H}px; overflow: hidden;
    background: #040507;
    font-family: "Inter", "Liberation Sans", "DejaVu Sans", sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  #wrap {{ position: relative; width: {THUMB_W}px; height: {THUMB_H}px; background: #040507; overflow: hidden; }}
  .hero {{
    position: absolute; right: 0; top: 0; width: 780px; height: {THUMB_H}px;
    object-fit: cover; object-position: center 22%;
    filter: contrast(1.28) brightness(0.90) saturate(0.92);
  }}
  .tint {{
    position: absolute; inset: 0;
    background: linear-gradient(
      90deg,
      #040507 0%,
      #040507 43%,
      rgba(4,5,7,0.88) 54%,
      rgba(4,5,7,0.14) 76%,
      rgba(4,5,7,0.28) 100%
    );
  }}
  .copy {{
    position: absolute; left: 64px; top: 50%; transform: translateY(-50%);
    z-index: 10; display: flex; flex-direction: column;
  }}
  .line1 {{
    font-size: {l1_size}px; font-weight: 900; line-height: 0.90;
    color: #ffffff; letter-spacing: -0.03em;
    text-shadow: 0 12px 34px rgba(0,0,0,0.85);
  }}
  .line2 {{
    font-size: {l2_size}px; font-weight: 900; line-height: 1.02;
    color: #FFB845; letter-spacing: 0.01em; margin-top: 10px;
    text-shadow: 0 0 34px rgba(255, 168, 45, 0.58), 0 8px 24px rgba(0,0,0,0.92);
  }}
</style>
</head>
<body>
  <div id="wrap">
    {img_tag}
    <div class="tint"></div>
    <div class="copy">
      <div class="line1">{html_lib.escape(line1)}</div>
      {l2_tag}
    </div>
  </div>
</body>
</html>"""

    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    html_file = out_jpg.with_suffix(".thumb.html")
    html_file.write_text(doc, encoding="utf-8")
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": THUMB_W, "height": THUMB_H})
            page.goto(html_file.resolve().as_uri(), wait_until="load")
            page.screenshot(path=str(out_jpg), type="jpeg", quality=94)
            browser.close()
        return out_jpg.exists() and out_jpg.stat().st_size > 10_000
    except Exception:
        return False


def build_thumbnail(
    spec: ThumbnailSpec,
    hero_image_path: Path | None,
    out_jpg: Path,
) -> Path:
    """Create a V9 100% watermark-free glowing 2-element documentary thumbnail (1280x720).

    Uses Cloudflare Workers AI FLUX when spec.ai_image_prompt + CF secrets are available,
    renders via Playwright Chromium for razor-sharp glowing typography, and falls back
    cleanly to an identical Pillow GaussianBlur amber-glow renderer.
    """
    active_hero = hero_image_path
    if spec.ai_image_prompt:
        flux_hero = out_jpg.with_suffix(".flux_hero.jpg")
        if generate_cloudflare_flux_image(spec.ai_image_prompt, flux_hero):
            active_hero = flux_hero

    line1, line2 = _split_two_lines(spec.headline)
    if _render_playwright_thumbnail(line1, line2, active_hero, out_jpg):
        return out_jpg

    canvas = Image.new("RGB", (THUMB_W, THUMB_H), (4, 5, 7))
    if active_hero is not None and active_hero.exists():
        with Image.open(active_hero) as im:
            rgb = im.convert("RGB")
            rgb = ImageEnhance.Contrast(rgb).enhance(1.30)
            rgb = ImageEnhance.Brightness(rgb).enhance(0.88)
            rgb = ImageEnhance.Sharpness(rgb).enhance(1.26)
            scale = max(780 / rgb.width, (THUMB_H * 1.08) / rgb.height)
            nw, nh = int(rgb.width * scale) + 2, int(rgb.height * scale) + 2
            resized = rgb.resize((nw, nh), Image.Resampling.LANCZOS)
            paste_x = max(THUMB_W - nw, min(int(THUMB_W * 0.40), THUMB_W - nw + 24))
            paste_y = max(THUMB_H - nh, min(0, int((THUMB_H - nh) * 0.20)))
            canvas.paste(resized, (paste_x, paste_y))

    xs = np.linspace(0.0, 1.0, THUMB_W, dtype=np.float32)[None, :]
    left_mask = np.clip((0.64 - xs) / 0.24, 0.0, 1.0) ** 1.35
    ov = np.zeros((THUMB_H, THUMB_W, 4), dtype=np.uint8)
    ov[:, :, 0], ov[:, :, 1], ov[:, :, 2] = 4, 5, 7
    ov[:, :, 3] = (left_mask * 255.0).astype(np.uint8)
    composed = Image.alpha_composite(canvas.convert("RGBA"), Image.fromarray(ov, "RGBA"))

    s1 = 186 if len(line1) <= 4 else (130 if len(line1) <= 9 else 96)
    s2 = 108 if len(line2) <= 7 else 84
    f1 = _load_font("headline", s1)
    f2 = _load_font("headline", s2)
    y1 = 170 if line2 else 260
    y2 = y1 + int(s1 * 1.06)

    if line2:
        glow = Image.new("RGBA", (THUMB_W, THUMB_H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.text((66, y2), line2, font=f2, fill=(255, 168, 45, 220))
        glow = glow.filter(ImageFilter.GaussianBlur(radius=16))
        composed = Image.alpha_composite(composed, glow)

    draw = ImageDraw.Draw(composed)
    draw.text((70, y1 + 6), line1, font=f1, fill=(0, 0, 0, 220))
    draw.text((64, y1), line1, font=f1, fill=(255, 255, 255, 255))
    if line2:
        draw.text((70, y2 + 4), line2, font=f2, fill=(0, 0, 0, 210))
        draw.text((66, y2), line2, font=f2, fill=(255, 184, 69, 255))

    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    composed.convert("RGB").save(out_jpg, format="JPEG", quality=94, optimize=True)
    return out_jpg
