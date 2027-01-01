from __future__ import annotations

import html
import re
import shutil
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont
from src.schema import BeatTiming

EP_DIR = Path(__file__).resolve().parent
MEDIA_DIR = EP_DIR / "media"
RAW_DIR = MEDIA_DIR / "_raw_cf"
REPO_ROOT = EP_DIR.parents[2]
GSAP_SRC = REPO_ROOT / "assets" / "vendor" / "gsap.min.js"

# All 48 unique Kaggle T4 GPU plates (100% watermark-free)
V2_PLATE_IDS: tuple[str, ...] = (
    "p01_bodkin_eye",
    "p02_quill_notebook",
    "p03_cambridge_manuscript",
    "p04_sun_mirror",
    "p05_dark_room",
    "p06_orbital_spacecraft",
    "p07_archive_papers",
    "p08_newton_portrait",
    "p09_trinity_courtyard",
    "p10_midnight_study",
    "p11_euclid_geometry",
    "p12_untouched_supper",
    "p13_empty_dining_hall",
    "p14_solitary_figure",
    "p15_diary_ink",
    "p16_clockwork_gears",
    "p17_plague_london",
    "p18_woolsthorpe_manor",
    "p19_calculus_parchment",
    "p20_prism_shutter",
    "p21_prism_spectrum",
    "p22_moon_orbit",
    "p23_locked_drawer",
    "p24_principia_book",
    "p25_locked_chest",
    "p26_hidden_manuscripts",
    "p27_alchemy_lab",
    "p28_brick_furnace",
    "p29_mercury_flask",
    "p30_prophecy_scroll",
    "p31_keynes_auction",
    "p32_armillary_sphere",
    "p33_tower_london",
    "p34_clipped_coins",
    "p35_mint_furnace",
    "p36_london_tavern",
    "p37_interrogation_table",
    "p38_newgate_alley",
    "p39_leibniz_portrait",
    "p40_wax_seal_dossier",
    "p41_orchard_apple",
    "p42_falling_apple",
    "p43_tea_garden",
    "p44_newton_elder",
    "p45_prism_starlight",
    "p46_bridge_engineering",
    "p47_rocket_launch",
    "p48_cosmos_finale",
)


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
                return max(0.0, words[i].start - 0.06 - ch_start)
    rel_s = bt.speech_start - ch_start
    rel_e = bt.speech_end - ch_start
    return max(0.0, rel_s + max(0.2, rel_e - rel_s) * fallback_frac)


def _build_bespoke_thumbnail(raw_dir: Path, out_thumb: Path) -> None:
    """Build crisp 1280x720 cinematic documentary thumbnail from Kaggle portrait plate."""
    portrait_p = raw_dir / "p08_newton_portrait.jpg"
    if not portrait_p.exists():
        portrait_p = raw_dir / "cut_newton.jpg"
    if not portrait_p.exists():
        return

    src = Image.open(portrait_p).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
    src = ImageEnhance.Contrast(src).enhance(1.14)
    src = ImageEnhance.Sharpness(src).enhance(1.18)

    # Shift portrait slightly right and apply smooth left-side dark editorial gradient
    canvas = Image.new("RGB", (1280, 720), (14, 15, 18))
    canvas.paste(src, (180, 0))
    arr = np.array(canvas, dtype=np.float32)

    xx = np.linspace(0.0, 1.0, 1280)[None, :, None]
    # Strong dark scrim on left 45%, smoothly fading to clear portrait on right
    fade = np.clip((xx - 0.24) / 0.36, 0.0, 1.0)
    scrim = 0.14 + 0.86 * (fade**1.35)
    arr = arr * scrim

    # Subtle warm film grain
    rng = np.random.default_rng(1687)
    arr = np.clip(arr + rng.normal(0, 3.2, arr.shape), 0, 255).astype(np.uint8)
    thumb = Image.fromarray(arr, mode="RGB")
    draw = ImageDraw.Draw(thumb)

    font_candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSansNarrow-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    font_path = next((f for f in font_candidates if Path(f).exists()), None)
    if font_path:
        f_sm = ImageFont.truetype(font_path, 52)
        f_lg = ImageFont.truetype(font_path, 126)
        f_md = ImageFont.truetype(font_path, 76)
        f_red = ImageFont.truetype(font_path, 86)
        cream = (242, 237, 224)
        red = (224, 46, 36)
        shadow = (8, 8, 10)

        def _txt(xy: tuple[int, int], text: str, font: ImageFont.FreeTypeFont, fill: tuple[int, int, int]) -> None:
            draw.text((xy[0] + 4, xy[1] + 5), text, font=font, fill=shadow)
            draw.text(xy, text, font=font, fill=fill)

        _txt((64, 118), "NOTHING ABOUT", f_sm, cream)
        draw.rectangle((64, 184, 248, 192), fill=red)
        _txt((60, 202), "ISAAC", f_lg, cream)
        _txt((60, 326), "NEWTON", f_lg, cream)
        _txt((64, 486), "FEELS", f_md, cream)
        box = draw.textbbox((64, 486), "FEELS", font=f_md)
        _txt((box[2] + 20, 476), "NORMAL", f_red, red)

    out_thumb.parent.mkdir(parents=True, exist_ok=True)
    thumb.save(out_thumb, format="JPEG", quality=94)


def ensure_ep8_cloudflare_assets() -> Path:
    """Prepare all 48 Kaggle GPU plates and custom thumbnail (no blank placeholders)."""
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    for pid in V2_PLATE_IDS:
        src = RAW_DIR / f"{pid}.jpg"
        dst = MEDIA_DIR / f"{pid}.jpg"
        if src.exists() and not dst.exists():
            im = Image.open(src).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
            im.save(dst, format="JPEG", quality=92, optimize=True)

    thumb_path = EP_DIR / "thumbnail.jpg"
    _build_bespoke_thumbnail(RAW_DIR, thumb_path)
    return MEDIA_DIR


def stage_ep8_media(proj_dir: Path) -> None:
    """Copy GSAP and all 48 watermark-free Kaggle plates into `proj_dir/assets/`."""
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
    """Build tight, word-synced documentary captions (max 6 words per cue)."""
    cues: list[tuple[float, float, str]] = []
    for bt in timings:
        words = bt.words or []
        if words:
            chunk: list[Any] = []
            for w in words:
                chunk.append(w)
                if len(chunk) >= 6 or w.text.endswith((".", "!", "?", "—")):
                    t0 = max(0.0, chunk[0].start - seg_start)
                    t1 = max(t0 + 0.24, chunk[-1].end - seg_start)
                    txt = " ".join(x.text.strip() for x in chunk).strip()
                    if txt:
                        cues.append((t0, t1, txt))
                    chunk = []
            if chunk:
                t0 = max(0.0, chunk[0].start - seg_start)
                t1 = max(t0 + 0.24, chunk[-1].end - seg_start)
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
    """Wrap Episode 8 V2 cinematic documentary chapter for HyperFrames 0.10.82 (1920x1080@30)."""
    esc_title = html.escape(title)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>{esc_title}</title>
<style>
  :root {{
    --bg: #0c0d10;
    --cream: #EFEAE0;
    --paper: #E5DEC9;
    --ink: #161513;
    --red: #D92B21;
    --red-hi: rgba(217, 43, 33, 0.72);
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
    background: #0b0c0e;
  }}
  .cut {{
    position: absolute; inset: 0; width: 1920px; height: 1080px;
    opacity: 0; visibility: hidden; overflow: hidden; z-index: 10;
    background: #0b0c0e;
  }}
  .plate {{
    position: absolute; inset: -6%; width: 112%; height: 112%;
    object-fit: cover; will-change: transform;
    filter: contrast(1.07) saturate(0.94);
  }}
  .plate.moody {{ filter: brightness(0.62) contrast(1.14) saturate(0.86); }}
  .plate.scrim-left {{ filter: brightness(0.76) contrast(1.10); }}
  .grad-left {{
    position: absolute; inset: 0; pointer-events: none; z-index: 18;
    background: linear-gradient(90deg, rgba(8,9,12,0.88) 0%, rgba(8,9,12,0.52) 44%, rgba(8,9,12,0.08) 100%);
  }}
  .grad-bottom {{
    position: absolute; inset: 0; pointer-events: none; z-index: 18;
    background: linear-gradient(0deg, rgba(6,7,9,0.82) 0%, rgba(6,7,9,0.22) 28%, transparent 55%);
  }}
  .vignette {{
    position: absolute; inset: 0; pointer-events: none; z-index: 75;
    background: radial-gradient(ellipse at 50% 48%, transparent 52%, rgba(0,0,0,0.68) 100%);
  }}
  .letterbox-top, .letterbox-bot {{
    position: absolute; left: 0; right: 0; height: 24px;
    background: #050607; pointer-events: none; z-index: 82;
  }}
  .letterbox-top {{ top: 0; }}
  .letterbox-bot {{ bottom: 0; }}
  .chyron {{
    position: absolute; left: 74px; bottom: 136px; z-index: 42;
    background: rgba(11, 12, 15, 0.86); border-left: 6px solid var(--red);
    padding: 13px 24px; box-shadow: 0 14px 36px rgba(0,0,0,0.58);
    backdrop-filter: blur(4px);
  }}
  .chyron-title {{
    font-family: var(--font-display); font-weight: 800; font-size: 27px;
    letter-spacing: 2.5px; color: var(--cream); text-transform: uppercase;
  }}
  .chyron-sub {{
    font-family: var(--font-serif); font-style: italic; font-size: 21px;
    color: #C9C2B2; margin-top: 3px;
  }}
  .hero-overlay {{
    position: absolute; left: 88px; top: 50%; transform: translateY(-54%);
    max-width: 980px; z-index: 35;
  }}
  .kicker {{
    display: inline-block; background: var(--red); color: var(--cream);
    font-family: var(--font-display); font-weight: 800; font-size: 26px;
    letter-spacing: 3.2px; padding: 7px 18px; text-transform: uppercase;
    margin-bottom: 18px;
  }}
  .hero-h1 {{
    font-family: var(--font-display); font-weight: 900; font-size: 112px;
    line-height: 0.96; letter-spacing: -0.5px; color: var(--cream);
    text-transform: uppercase; text-shadow: 0 10px 34px rgba(0,0,0,0.85);
  }}
  .hero-sub {{
    font-family: var(--font-serif); font-style: italic; font-size: 34px;
    color: #D8D1C2; margin-top: 18px; text-shadow: 0 4px 18px rgba(0,0,0,0.85);
  }}
  .red-txt {{ color: var(--red); }}
  .stat-callout {{
    position: absolute; left: 88px; top: 50%; transform: translateY(-54%);
    z-index: 36;
  }}
  .stat-num {{
    font-family: var(--font-display); font-weight: 900; font-size: 132px;
    line-height: 0.92; color: var(--cream); letter-spacing: -1px;
    text-shadow: 0 12px 36px rgba(0,0,0,0.88);
  }}
  .stat-label {{
    display: inline-block; margin-top: 14px; padding: 8px 20px;
    background: var(--red); color: var(--cream);
    font-family: var(--font-display); font-weight: 800; font-size: 32px;
    letter-spacing: 2.5px; text-transform: uppercase;
    box-shadow: 0 10px 28px rgba(0,0,0,0.58);
  }}
  .quote-card {{
    position: absolute; left: 50%; top: 47%; transform: translate(-50%, -50%) rotate(-1.2deg);
    width: 1220px; background: rgba(229, 222, 201, 0.95); color: var(--ink);
    padding: 52px 66px; box-shadow: 0 34px 90px rgba(0,0,0,0.78);
    border-top: 6px solid var(--red); z-index: 36;
  }}
  .quote-meta {{
    font-family: var(--font-mono); font-size: 20px; letter-spacing: 2.5px;
    color: #5A5347; text-transform: uppercase; margin-bottom: 18px;
  }}
  .quote-body {{
    font-family: var(--font-serif); font-size: 39px; line-height: 1.44;
    color: var(--ink);
  }}
  .hi-line {{
    display: inline; padding: 2px 6px;
    background: linear-gradient(90deg, var(--red-hi) 0%, var(--red-hi) 100%);
    background-repeat: no-repeat; background-size: 0% 100%;
    color: var(--ink);
  }}
  .caption-bar {{
    position: absolute; left: 50%; bottom: 42px; transform: translateX(-50%);
    max-width: 1420px; padding: 9px 24px; border-radius: 5px;
    background: rgba(10, 11, 14, 0.84); border-bottom: 3px solid var(--red);
    color: var(--cream); font-family: var(--font-serif); font-size: 33px;
    line-height: 1.25; text-align: center; opacity: 0; z-index: 95;
    box-shadow: 0 10px 28px rgba(0,0,0,0.65);
  }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-duration="{duration_s:.3f}"
     data-fps="30" data-width="1920" data-height="1080">
  {scenes_html}
  <div class="vignette"></div>
  <div class="letterbox-top"></div>
  <div class="letterbox-bot"></div>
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
