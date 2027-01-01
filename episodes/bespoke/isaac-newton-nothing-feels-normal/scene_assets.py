from __future__ import annotations

import html
import re
import shutil
from collections import deque
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from src.media import generate_cloudflare_flux_image
from src.schema import BeatTiming

EP_DIR = Path(__file__).resolve().parent
MEDIA_DIR = EP_DIR / "media"
REPO_ROOT = EP_DIR.parents[2]
GSAP_SRC = REPO_ROOT / "assets" / "vendor" / "gsap.min.js"

# Watermark-free Cloudflare Workers AI (@cf/black-forest-labs/flux-1-schnell) plate specs
CF_PLATES: dict[str, tuple[str, str]] = {
    "bg_eye_diagram": (
        "plate",
        ("Authentic 17th-century monochrome black ink copperplate anatomical diagram of a human eyeball "
        "in cross-section with a slender antique sewing bodkin needle gently pressing near the back of "
        "the eye socket and concentric optical circles, drawn on warm aged cream parchment paper, "
        "museum archival engraving style, no text, no letters, no numbers, no watermark"),
    ),
    "bg_prism": (
        "plate",
        ("Minimalist editorial documentary studio photograph of an antique heavy triangular crystal "
        "glass prism resting on a dark matte charcoal slate surface, a single thin beam of warm white "
        "light entering from the left and refracting into a subtle muted spectrum, dramatic chiaroscuro "
        "rim lighting, subtle film grain, no text, no watermark"),
    ),
    "bg_manuscript": (
        "plate",
        ("Authentic 17th-century museum scan of aged cream rag-paper manuscript pages spread open flat, "
        "covered in crisp sepia-black ink geometric diagrams of elliptical planetary orbits, triangles, "
        "concentric circles, and optical refraction lines, subtle paper grain and foxing, strictly no "
        "readable words, no letters, no numbers, no watermark"),
    ),
    "cut_newton": (
        "cutout",
        ("High-contrast 18th-century monochrome black and white copperplate steel-engraving bust "
        "portrait of Sir Isaac Newton with long wavy shoulder-length hair and intense piercing gaze, "
        "crisp vintage crosshatching, isolated cleanly on a pure solid pitch-black #000000 background, "
        "centered head and shoulders with generous headroom, no text, no watermark, no frame"),
    ),
    "cut_alchemy": (
        "cutout",
        ("High-contrast 17th-century monochrome black and white copperplate engraving of an antique "
        "alchemical glass alembic retort flask and brass balance scale, crisp museum etching linework, "
        "isolated cleanly on a pure solid pitch-black #000000 background, centered with generous "
        "margin, no text, no letters, no watermark"),
    ),
    "cut_coins": (
        "cutout",
        ("High-contrast 18th-century monochrome black and white copperplate steel engraving of three "
        "antique hammered and milled silver coins beside an antique brass magnifying glass, crisp "
        "museum crosshatching, isolated cleanly on a pure solid pitch-black #000000 background, "
        "centered with generous margin, no text, no letters, no watermark"),
    ),
    "cut_apple": (
        "cutout",
        ("High-contrast 17th-century monochrome black and white copperplate botanical engraving of a "
        "single heritage apple hanging from a short twig with two leaves, crisp vintage ink "
        "crosshatching, isolated cleanly on a pure solid pitch-black #000000 background, centered "
        "with generous margin, no text, no letters, no watermark"),
    ),
}


def _norm(token: str) -> str:
    return re.sub(r"[^a-z0-9]", "", token.lower())


def word_time(
    bt: BeatTiming,
    phrase: str,
    ch_start: float = 0.0,
    fallback_frac: float = 0.5,
) -> float:
    """Resolve Whisper word timestamp relative to `ch_start`."""
    words = bt.words or []
    target = [_norm(t) for t in phrase.split() if _norm(t)]
    if words and target:
        norm_w = [_norm(w.text) for w in words]
        for i in range(len(norm_w) - len(target) + 1):
            if all(
                norm_w[i + k] == target[k]
                or (len(target[k]) >= 4 and norm_w[i + k].startswith(target[k][:4]))
                for k in range(len(target))
            ):
                return max(0.0, words[i].start - 0.05 - ch_start)
    rel_s = bt.speech_start - ch_start
    rel_e = bt.speech_end - ch_start
    return max(0.0, rel_s + max(0.2, rel_e - rel_s) * fallback_frac)


def _fill_holes_flood(binary_mask: np.ndarray) -> np.ndarray:
    h, w = binary_mask.shape
    padded = np.zeros((h + 2, w + 2), dtype=np.uint8)
    padded[1:-1, 1:-1] = (binary_mask > 127).astype(np.uint8)
    outside = np.zeros_like(padded, dtype=np.uint8)
    q: deque[tuple[int, int]] = deque([(0, 0)])
    outside[0, 0] = 1
    while q:
        r, c = q.popleft()
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < h + 2 and 0 <= nc < w + 2 and not outside[nr, nc] and padded[nr, nc] == 0:
                outside[nr, nc] = 1
                q.append((nr, nc))
    return ((1 - outside[1:-1, 1:-1]) * 255).astype(np.uint8)


def _make_torn_cutout(
    in_path: Path,
    out_path: Path,
    target_h: int = 720,
    thresh: int = 20,
    border_px: int = 9,
    seed: int = 11,
) -> Image.Image:
    im = Image.open(in_path).convert("RGB")
    w, h = im.size
    arr = np.array(im, dtype=np.float32)
    border = np.concatenate([arr[0, :], arr[-1, :], arr[:, 0], arr[:, -1]], axis=0)
    bg_col = np.median(border, axis=0)
    dist = np.linalg.norm(arr - bg_col, axis=2)
    lum = arr.max(axis=2)
    bg_lum = float(bg_col.max())
    fg = (dist > 34.0) & (lum > max(float(thresh), bg_lum + 18.0))
    mask = fg.astype(np.uint8) * 255
    mask_img = Image.fromarray(mask, mode="L").filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(5))
    filled = _fill_holes_flood(np.array(mask_img))
    mask_img = Image.fromarray(filled, mode="L")
    bbox = mask_img.getbbox()
    if not bbox:
        rgba = im.convert("RGBA").resize((int(w * target_h / h), target_h), Image.Resampling.LANCZOS)
        rgba.save(out_path, format="PNG", optimize=True)
        return rgba

    pad = 24
    x0, y0 = max(0, bbox[0] - pad), max(0, bbox[1] - pad)
    x1, y1 = min(w, bbox[2] + pad), min(h, bbox[3] + pad)
    sub_rgb = im.crop((x0, y0, x1, y1))
    sub_mask = mask_img.crop((x0, y0, x1, y1))

    sw, sh = sub_rgb.size
    scale = target_h / max(1, sh)
    nw, nh = max(1, int(sw * scale)), target_h
    sub_rgb = sub_rgb.resize((nw, nh), Image.Resampling.LANCZOS)
    sub_mask = sub_mask.resize((nw, nh), Image.Resampling.LANCZOS)

    halo = sub_mask.filter(ImageFilter.MaxFilter(border_px * 2 + 1))
    rng = np.random.default_rng(seed)
    h_arr = np.array(halo, dtype=np.float32)
    noise = rng.normal(0, 26, size=h_arr.shape).astype(np.float32)
    n_img = Image.fromarray(np.clip(noise + 128, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.4))
    n_arr = (np.array(n_img, dtype=np.float32) - 128.0) * 1.35
    ragged = np.clip((h_arr + n_arr) > 120, 0, 1).astype(np.uint8) * 255
    ragged_mask = Image.fromarray(_fill_holes_flood(ragged), mode="L").filter(ImageFilter.GaussianBlur(0.6))

    canvas = Image.new("RGBA", (nw, nh), (0, 0, 0, 0))
    paper = Image.new("RGBA", (nw, nh), (236, 231, 219, 255))
    canvas.paste(paper, (0, 0), ragged_mask)

    s_arr = np.array(sub_rgb, dtype=np.float32)
    s_arr[:, :, 1] = np.clip(s_arr[:, :, 1] * 0.98, 0, 255)
    s_arr[:, :, 2] = np.clip(s_arr[:, :, 2] * 0.93, 0, 255)
    tinted = Image.fromarray(s_arr.astype(np.uint8), mode="RGB").convert("RGBA")
    canvas.paste(tinted, (0, 0), sub_mask.filter(ImageFilter.GaussianBlur(0.8)))
    canvas.save(out_path, format="PNG", optimize=True)
    return canvas


def _build_bespoke_thumbnail(media_dst: Path, out_thumb: Path) -> None:
    """Build custom 1280x720 Shonen-Growth thumbnail from Cloudflare-generated Newton cutout."""
    top_p = media_dst / "cut_newton_top.png"
    eye_p = media_dst / "cut_newton_eyes.png"
    bot_p = media_dst / "cut_newton_bottom.png"
    if not (top_p.exists() and eye_p.exists() and bot_p.exists()):
        return

    yy, xx = np.mgrid[0:720, 0:1280]
    dist = np.sqrt(((xx - 640) / 760.0) ** 2 + ((yy - 360) / 460.0) ** 2)
    rng = np.random.default_rng(7)
    grain = rng.normal(0, 4.2, (720, 1280))
    base_v = np.clip(25 - 13 * dist + grain, 6, 35).astype(np.uint8)
    thumb = Image.fromarray(np.stack([base_v, base_v, np.clip(base_v + 2, 0, 255)], axis=2), mode="RGB")

    draw = ImageDraw.Draw(thumb)
    cx, cy, r = 965, 365, 245
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(217, 43, 33))

    scale_t = 0.88

    def _rs(p: Path) -> Image.Image:
        im = Image.open(p).convert("RGBA")
        return im.resize((max(1, int(im.width * scale_t)), max(1, int(im.height * scale_t))), Image.Resampling.LANCZOS)

    top_s, eye_s, bot_s = _rs(top_p), _rs(eye_p), _rs(bot_p)
    px = cx - top_s.width // 2 + 6
    py = 52
    thumb.paste(top_s, (px - 10, py - 6), top_s)
    thumb.paste(eye_s, (px + 26, py + top_s.height + 8), eye_s)
    thumb.paste(bot_s, (px - 4, py + top_s.height + eye_s.height + 18), bot_s)

    font_candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSansNarrow-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    font_path = next((f for f in font_candidates if Path(f).exists()), None)
    if font_path:
        f_sm = ImageFont.truetype(font_path, 58)
        f_lg = ImageFont.truetype(font_path, 124)
        f_md = ImageFont.truetype(font_path, 74)
        f_md_red = ImageFont.truetype(font_path, 86)
        cream = (238, 233, 220)
        red = (224, 48, 36)
        draw.text((70, 122), "NOTHING ABOUT", font=f_sm, fill=cream)
        draw.rectangle((70, 190, 240, 197), fill=red)
        draw.text((66, 206), "ISAAC", font=f_lg, fill=cream)
        draw.text((66, 326), "NEWTON", font=f_lg, fill=cream)
        draw.text((70, 482), "FEELS", font=f_md, fill=cream)
        box = draw.textbbox((70, 482), "FEELS", font=f_md)
        draw.text((box[2] + 22, 472), "NORMAL", font=f_md_red, fill=red)

    out_thumb.parent.mkdir(parents=True, exist_ok=True)
    thumb.save(out_thumb, format="JPEG", quality=94)


def ensure_ep8_cloudflare_assets() -> Path:
    """Generate and cache all watermark-free Cloudflare Workers AI plates & cutouts once."""
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    raw_dir = MEDIA_DIR / "_raw_cf"
    raw_dir.mkdir(parents=True, exist_ok=True)

    seeds = {"cut_newton": 11, "cut_alchemy": 22, "cut_coins": 33, "cut_apple": 44}
    for key, (kind, prompt) in CF_PLATES.items():
        final_png = MEDIA_DIR / f"{key}.png"
        if not final_png.exists():
            raw_jpg = raw_dir / f"{key}.jpg"
            if not raw_jpg.exists():
                ok = generate_cloudflare_flux_image(prompt, raw_jpg, steps=6, timeout=60)
                if not ok:
                    # Fallback procedural dark archival plate if offline/smoke-test without CF creds
                    fb = Image.new("RGB", (1280, 720) if kind == "plate" else (768, 768), (22, 22, 24))
                    fb.save(raw_jpg, format="JPEG", quality=90)
            if kind == "plate":
                im = Image.open(raw_jpg).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
                im.save(final_png, format="PNG", optimize=True)
            else:
                _make_torn_cutout(
                    raw_jpg,
                    final_png,
                    target_h=720 if key == "cut_newton" else 640,
                    seed=seeds.get(key, 19),
                )

    newton_png = MEDIA_DIR / "cut_newton.png"
    top_png = MEDIA_DIR / "cut_newton_top.png"
    if newton_png.exists() and not top_png.exists():
        n_im = Image.open(newton_png).convert("RGBA")
        nw, nh = n_im.size
        y1, y2 = int(nh * 0.25), int(nh * 0.39)
        n_im.crop((0, 0, nw, y1)).save(MEDIA_DIR / "cut_newton_top.png", format="PNG", optimize=True)
        n_im.crop((0, y1, nw, y2)).save(MEDIA_DIR / "cut_newton_eyes.png", format="PNG", optimize=True)
        n_im.crop((0, y2, nw, nh)).save(MEDIA_DIR / "cut_newton_bottom.png", format="PNG", optimize=True)

    thumb_path = EP_DIR / "thumbnail.jpg"
    if not thumb_path.exists():
        _build_bespoke_thumbnail(MEDIA_DIR, thumb_path)

    return MEDIA_DIR


def stage_ep8_media(proj_dir: Path) -> None:
    """Copy GSAP and all watermark-free Cloudflare-generated PNGs into `proj_dir/assets/`."""
    ensure_ep8_cloudflare_assets()
    vendor_dir = proj_dir / "assets" / "vendor"
    media_dst = proj_dir / "assets" / "media"
    vendor_dir.mkdir(parents=True, exist_ok=True)
    media_dst.mkdir(parents=True, exist_ok=True)

    if GSAP_SRC.exists():
        shutil.copy2(GSAP_SRC, vendor_dir / "gsap.min.js")

    for f in MEDIA_DIR.iterdir():
        if f.is_file() and f.suffix.lower() in {".png", ".jpg", ".webp"}:
            shutil.copy2(f, media_dst / f.name)


def build_caption_js(timings: list[BeatTiming], seg_start: float) -> str:
    """Build crisp editorial captions synced to Whisper word timestamps."""
    cues: list[tuple[float, float, str]] = []
    for bt in timings:
        words = bt.words or []
        if words:
            chunk: list[Any] = []
            for w in words:
                chunk.append(w)
                if len(chunk) >= 7 or w.text.endswith((".", "!", "?", "—")):
                    t0 = max(0.0, chunk[0].start - seg_start)
                    t1 = max(t0 + 0.28, chunk[-1].end - seg_start)
                    txt = " ".join(x.text.strip() for x in chunk).strip()
                    if txt:
                        cues.append((t0, t1, txt))
                    chunk = []
            if chunk:
                t0 = max(0.0, chunk[0].start - seg_start)
                t1 = max(t0 + 0.28, chunk[-1].end - seg_start)
                txt = " ".join(x.text.strip() for x in chunk).strip()
                if txt:
                    cues.append((t0, t1, txt))
        else:
            t0 = max(0.0, bt.speech_start - seg_start)
            t1 = max(t0 + 0.4, bt.speech_end - seg_start)
            txt = (getattr(bt, "narration", "") or "").strip()
            if txt:
                cues.append((t0, t1, txt))

    lines = ["const CAPTION_CUES = ["]
    for t0, t1, txt in cues:
        esc = txt.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
        lines.append(f'  [{t0:.3f}, {t1:.3f}, "{esc}"],')
    lines.append("];")
    lines.append(
        """
const capEl = document.getElementById('ep8-caption');
if (capEl) {
  CAPTION_CUES.forEach(([t0, t1, txt]) => {
    tl.call(() => { capEl.textContent = txt; capEl.style.opacity = '1'; }, null, t0);
    tl.call(() => { if (capEl.textContent === txt) capEl.style.opacity = '0'; }, null, t1);
  });
}
"""
    )
    return "\n".join(lines)


def wrap_ep8_html(
    title: str,
    duration_s: float,
    scenes_html: str,
    timeline_js: str,
) -> str:
    """Wrap Episode 8 Shonen-Growth archival collage composition for HyperFrames 0.10.82."""
    esc_title = html.escape(title)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>{esc_title}</title>
<style>
  :root {{
    --bg: #111214;
    --cream: #EAE5D9;
    --paper: #DFD8C8;
    --ink: #171614;
    --red: #D92B21;
    --red-hi: rgba(217, 43, 33, 0.72);
    --amber: #E0A458;
    --font-display: 'DejaVu Sans Condensed', 'Liberation Sans Narrow', 'Arial Narrow', Impact, sans-serif;
    --font-serif: 'DejaVu Serif', Georgia, 'Times New Roman', serif;
    --font-mono: 'DejaVu Sans Mono', 'Courier New', monospace;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1920px; height: 1080px; overflow: hidden;
    background: var(--bg); color: var(--cream);
    font-family: var(--font-display);
    -webkit-font-smoothing: antialiased;
  }}
  #root {{
    position: relative; width: 1920px; height: 1080px; overflow: hidden;
    background: radial-gradient(ellipse at 50% 45%, #1d1e22 0%, #0d0e10 82%);
  }}
  .chalk-grid {{
    position: absolute; inset: 0; pointer-events: none; z-index: 2; opacity: 0.22;
    background-image:
      linear-gradient(rgba(234,229,217,0.12) 1px, transparent 1px),
      linear-gradient(90deg, rgba(234,229,217,0.12) 1px, transparent 1px);
    background-size: 64px 64px;
  }}
  .vignette {{
    position: absolute; inset: 0; pointer-events: none; z-index: 80;
    background: radial-gradient(ellipse at 50% 50%, transparent 56%, rgba(0,0,0,0.62) 100%);
  }}
  .cut {{
    position: absolute; inset: 0; width: 1920px; height: 1080px;
    opacity: 0; visibility: hidden; overflow: hidden; z-index: 10;
  }}
  .bg-plate {{
    position: absolute; inset: -3%; width: 106%; height: 106%;
    object-fit: cover; filter: contrast(1.06);
  }}
  .bg-plate.dark {{ filter: brightness(0.42) contrast(1.14) saturate(0.75); }}
  .red-circle {{
    position: absolute; border-radius: 50%; background: var(--red);
    box-shadow: 0 28px 80px rgba(0,0,0,0.55);
  }}
  .cutout {{
    position: absolute; object-fit: contain;
    filter: drop-shadow(0 26px 42px rgba(0,0,0,0.68));
  }}
  .part-badge {{
    display: inline-block; background: var(--red); color: var(--cream);
    font-family: var(--font-display); font-weight: 800; font-size: 32px;
    letter-spacing: 3px; padding: 8px 22px; text-transform: uppercase;
    margin-bottom: 18px;
  }}
  .display-h1 {{
    font-family: var(--font-display); font-weight: 900; font-size: 138px;
    line-height: 0.94; letter-spacing: -1px; color: var(--cream);
    text-transform: uppercase;
  }}
  .display-h2 {{
    font-family: var(--font-display); font-weight: 800; font-size: 82px;
    line-height: 1.04; color: var(--cream); text-transform: uppercase;
  }}
  .red-txt {{ color: var(--red); }}
  .chyron {{
    position: absolute; left: 72px; bottom: 138px; z-index: 45;
    background: rgba(14, 15, 17, 0.92); border-left: 7px solid var(--red);
    padding: 14px 24px; box-shadow: 0 12px 32px rgba(0,0,0,0.55);
  }}
  .chyron-title {{
    font-family: var(--font-display); font-weight: 800; font-size: 28px;
    letter-spacing: 2px; color: var(--cream); text-transform: uppercase;
  }}
  .chyron-sub {{
    font-family: var(--font-serif); font-style: italic; font-size: 22px;
    color: #C7C0B0; margin-top: 3px;
  }}
  .red-tag {{
    position: absolute; background: var(--red); color: var(--cream);
    font-family: var(--font-display); font-weight: 900; font-size: 46px;
    letter-spacing: 1px; padding: 10px 24px;
    box-shadow: 0 14px 32px rgba(0,0,0,0.52);
  }}
  .stamp-box {{
    position: absolute; border: 7px solid var(--red); background: var(--red);
    color: var(--cream); font-family: var(--font-display); font-weight: 900;
    font-size: 64px; letter-spacing: 4px; padding: 18px 42px;
    text-transform: uppercase; box-shadow: 0 22px 54px rgba(0,0,0,0.68);
  }}
  .page-sheet {{
    position: absolute; width: 1220px; background: var(--paper); color: var(--ink);
    padding: 62px 74px; box-shadow: 0 36px 96px rgba(0,0,0,0.75);
    font-family: var(--font-serif); font-size: 40px; line-height: 1.48;
  }}
  .hi-line {{
    position: relative; display: inline; padding: 2px 6px;
    background: linear-gradient(90deg, var(--red-hi) 0%, var(--red-hi) 100%);
    background-repeat: no-repeat; background-size: 0% 100%;
    color: var(--ink);
  }}
  .spotlight-mask {{
    position: absolute; inset: 0; pointer-events: none; z-index: 30;
    background: radial-gradient(ellipse 720px 380px at 50% 48%, transparent 34%, rgba(8,9,11,0.82) 100%);
  }}
  .chalk-note {{
    position: absolute; font-family: var(--font-serif); font-style: italic;
    font-size: 38px; color: var(--cream); text-shadow: 0 3px 12px rgba(0,0,0,0.8);
  }}
  .my-take-pill {{
    display: inline-block; border: 2px solid var(--red); color: var(--red);
    font-family: var(--font-mono); font-size: 26px; font-weight: 700;
    letter-spacing: 3px; padding: 6px 18px; text-transform: uppercase;
    margin-bottom: 24px;
  }}
  .caption-bar {{
    position: absolute; left: 50%; bottom: 44px; transform: translateX(-50%);
    max-width: 1460px; padding: 10px 26px; border-radius: 6px;
    background: rgba(12, 13, 15, 0.84); border-bottom: 3px solid var(--red);
    color: var(--cream); font-family: var(--font-serif); font-size: 34px;
    line-height: 1.28; text-align: center; opacity: 0; z-index: 95;
    box-shadow: 0 10px 28px rgba(0,0,0,0.6);
  }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-duration="{duration_s:.3f}" data-fps="30" data-width="1920" data-height="1080">
  <div class="chalk-grid"></div>
  {scenes_html}
  <div class="vignette"></div>
  <div class="caption-bar" id="ep8-caption"></div>
</div>
<script src="assets/vendor/gsap.min.js"></script>
<script>
window.__timelines = window.__timelines || {{}};
const tl = gsap.timeline({{ paused: true }});
{timeline_js}
window.__timelines["main"] = tl;
</script>
</body>
</html>
"""
