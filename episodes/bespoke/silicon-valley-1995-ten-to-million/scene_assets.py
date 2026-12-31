from __future__ import annotations

import html
import shutil
from pathlib import Path
from typing import Any

from src.media import generate_cloudflare_flux_image
from src.schema import BeatTiming

REPO_ROOT = Path(__file__).resolve().parents[3]
GSAP_SRC = REPO_ROOT / "assets" / "vendor" / "gsap.min.js"

STYLE_SUFFIX = (
    "2D editorial cartoon illustration, hand-inked slightly wobbly charcoal-black outlines, "
    "flat-to-lightly-textured matte gouache and risograph paper grain, muted 1995 California "
    "analog palette of dusty slate-teal, warm parchment cream, faded oak wood, and soft amber "
    "light, cinematic editorial framing"
)

# Bespoke Cloudflare Workers AI FLUX prompts for all 6 chapters (100% watermark-free, zero text)
EP7_PLATES: dict[str, str] = {
    # Chapter 1: Trap #1 — The Worthless $10 Bill
    "ch1_palo_alto_street": (
        "Wide establishing view of sunny 1995 University Avenue in Palo Alto California, "
        "vintage 1990s sedans parked along palm-lined sidewalk, warm morning sun, "
        + STYLE_SUFFIX
    ),
    "ch1_hero_street": (
        "Medium shot of a stylized young man in his early 20s with messy dark brown hair "
        "wearing an electric cobalt-blue 1990s bomber jacket with warm amber inner collar, "
        "standing on a sunny Palo Alto street looking surprised, " + STYLE_SUFFIX
    ),
    "ch1_hand_bill": (
        "Tight over-the-shoulder close-up of a young man's hand in a cobalt-blue jacket cuff "
        "pulling a crisp folded green US paper bill from his pocket, " + STYLE_SUFFIX
    ),
    "ch1_cafe_ext": (
        "Cozy 1995 Palo Alto corner coffee shop exterior with faded forest-green awning, "
        "wooden framed glass door, sunny California sidewalk, " + STYLE_SUFFIX
    ),
    "ch1_cafe_int": (
        "Wide theatrical side-view interior of a 1995 Palo Alto coffee shop, warm oak counter "
        "across lower foreground, chunky retro beige CRT cash register on the right, dark green "
        "blank chalkboard on left wall, empty of people, " + STYLE_SUFFIX
    ),
    "ch1_barista_squint": (
        "Tight dramatic close-up of a skeptical 1995 coffee shop barista with round wire-frame "
        "glasses, raised eyebrow, faded olive apron, squinting sharply downward, " + STYLE_SUFFIX
    ),
    "ch1_lamp_inspect": (
        "Low-angle shot of a barista holding a green paper bill up toward a glowing green-shaded "
        "pendant café lamp in a dim warm pool of light, " + STYLE_SUFFIX
    ),
    "ch1_monopoly_gag": (
        "Overhead close-up of pastel-colored toy board-game play money resting on a varnished "
        "oak café counter next to a shiny silver coin, comedic editorial tone, " + STYLE_SUFFIX
    ),
    "ch1_hero_shock": (
        "Tight close-up of the young man in the cobalt-blue bomber jacket with amber collar, "
        "eyes wide in stunned disbelief, hand clutching his messy hair, " + STYLE_SUFFIX
    ),
    "ch1_empty_pockets": (
        "Close-up of a young man in a cobalt-blue jacket turning both charcoal trouser pockets "
        "inside out showing them completely empty with a tiny puff of lint, " + STYLE_SUFFIX
    ),
    "ch1_bank_closed": (
        "Close-up of a heavy brass-and-glass 1995 bank entrance door firmly shut, faint reflection "
        "of a young man in a cobalt jacket standing outside on the sidewalk, " + STYLE_SUFFIX
    ),
    "ch1_sunset_curb": (
        "Golden-hour wide pull-back shot of a lone young man in a cobalt-blue jacket standing "
        "on a quiet Palo Alto curb beneath tall palm trees with long evening shadows, " + STYLE_SUFFIX
    ),
    # Chapter 2: Survival Cash — The Sunnyvale Hardware Flip
    "ch2_yard_work": (
        "Sunny suburban 1995 Palo Alto driveway with eucalyptus trees, stacked cardboard garage "
        "boxes and garden rake, young man in cobalt-blue jacket wiping his forehead, " + STYLE_SUFFIX
    ),
    "ch2_flea_market": (
        "Wide shot of a bustling 1995 outdoor electronics flea market in California at dawn, "
        "vintage station wagons with open tailgates, folding tables piled with beige PC parts, "
        + STYLE_SUFFIX
    ),
    "ch2_ram_box": (
        "Tight close-up inside a dusty open cardboard box filled with green circuit-board "
        "1990s SIMM RAM memory sticks and vintage PC sound cards, " + STYLE_SUFFIX
    ),
    "ch2_frys_board": (
        "Medium shot of a cork community bulletin board outside a 1995 Silicon Valley electronics "
        "superstore covered in blank pinned index cards and pushpins, " + STYLE_SUFFIX
    ),
    "ch2_cash_hand": (
        "Close-up of crisp green paper bills being handed over in a sunny parking lot between "
        "a college student and a young man in a cobalt-blue jacket cuff, " + STYLE_SUFFIX
    ),
    # Chapter 3: Trap #2 — Why You Can't Just Buy Amazon
    "ch3_garage_books": (
        "Warm 1995 Pacific Northwest suburban garage filled with stacked cardboard shipping boxes "
        "and an improvised wooden door desk with a chunky beige desktop computer, " + STYLE_SUFFIX
    ),
    "ch3_library_pc": (
        "Quiet 1995 Palo Alto public library study carrel with a humming chunky beige desktop "
        "CRT computer and mechanical keyboard under warm oak bookshelves, " + STYLE_SUFFIX
    ),
    "ch3_local_shops": (
        "Wide illustration of a sunny 1995 California strip mall along El Camino Real with a "
        "dentist office, vintage auto repair garage, and neighborhood storefront, " + STYLE_SUFFIX
    ),
    "ch3_handshake": (
        "Medium shot of a smiling local auto-shop owner in work coveralls shaking hands with "
        "the young man in the cobalt-blue bomber jacket over a wooden counter, " + STYLE_SUFFIX
    ),
    # Chapter 4: The 90-Day Free .com Window
    "ch4_server_room": (
        "Retro 1995 telecom server rack with blinking amber and green LED lights, beige cables, "
        "and chunky CRT terminal on a metal desk, " + STYLE_SUFFIX
    ),
    "ch4_po_box": (
        "Close-up of a wall of vintage brushed-brass post office boxes in a 1995 California "
        "post office with a single small brass key turning in a lock, " + STYLE_SUFFIX
    ),
    "ch4_sand_hill": (
        "Wide architectural illustration of 1995 Sand Hill Road Menlo Park glass-and-redwood "
        "venture capital offices nestled among California oak trees, " + STYLE_SUFFIX
    ),
    "ch4_voicemail_phone": (
        "Close-up of a classic 1995 beige desk answering machine with a glowing red blinking "
        "message light and coiled handset cord on a wooden desk, " + STYLE_SUFFIX
    ),
    # Chapter 5: The Netscape Shockwave & The Identity Key
    "ch5_trading_floor": (
        "Dynamic wide illustration of a 1995 stock exchange trading floor with excited brokers "
        "in rolled-up shirtsleeves holding paper order slips beneath glowing amber boards, "
        + STYLE_SUFFIX
    ),
    "ch5_stanford_cafe": (
        "Cozy 1995 Palo Alto coffee shop table near Stanford with two young men—one in a cobalt "
        "bomber jacket and a sharp glasses-wearing grad student—leaning over a paper notebook, "
        + STYLE_SUFFIX
    ),
    "ch5_blazer_upgrade": (
        "Confident medium shot of the same young man with messy dark brown hair now upgraded "
        "from his bomber jacket into a crisp charcoal 1990s blazer over a cream turtleneck, "
        + STYLE_SUFFIX
    ),
    # Chapter 6: The Dot-Com Multiplier & The March 2000 Exit Trap
    "ch6_crt_chart": (
        "Over-the-shoulder close-up of a glowing 1999 beige CRT monitor displaying a steep "
        "green upward glowing line graph in a dimly lit modern Silicon Valley office, "
        + STYLE_SUFFIX
    ),
    "ch6_magazine_rack": (
        "Editorial close-up of a 1999 newsstand rack packed with colorful glossy business "
        "magazines with blank covers and bold geometric graphic layouts, " + STYLE_SUFFIX
    ),
    "ch6_crash_storm": (
        "Dramatic moody illustration of a towering glass financial district skyline under dark "
        "storm clouds as glowing red ticker reflections wash over wet pavement, " + STYLE_SUFFIX
    ),
    "ch6_final_phone": (
        "Calm golden-afternoon medium shot of the young man in his charcoal blazer holding a "
        "classic office telephone receiver by a sunny window overlooking Palo Alto palms, "
        + STYLE_SUFFIX
    ),
}


def word_time(
    bt: BeatTiming,
    cue: str,
    fallback_frac: float = 0.5,
) -> float:
    """Return absolute timestamp (s) where `cue` appears in a BeatTiming's word timings."""
    cue_low = cue.strip().lower()
    words = getattr(bt, "words", None) or []
    for w in words:
        token = str(getattr(w, "word", "") or "").strip(".,!?;:\"'()-").lower()
        if token == cue_low or (len(cue_low) >= 4 and cue_low in token):
            t_start = float(getattr(w, "start_s", 0.0))
            if t_start >= bt.start_s - 0.05:
                return t_start
            return bt.start_s + t_start
    return bt.start_s + bt.duration_s * fallback_frac


def ensure_ep7_plates(cache_dir: Path, plate_keys: list[str]) -> dict[str, Path | None]:
    """Generate (or reuse cached) Cloudflare FLUX plates for Episode 7."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    result: dict[str, Path | None] = {}
    for key in plate_keys:
        prompt = EP7_PLATES.get(key)
        if not prompt:
            result[key] = None
            continue
        out_path = cache_dir / f"{key}.jpg"
        if out_path.exists() and out_path.stat().st_size > 1024:
            result[key] = out_path
            continue
        ok = generate_cloudflare_flux_image(prompt=prompt, out_path=out_path, steps=4)
        result[key] = out_path if (ok and out_path.exists()) else None
    return result


def stage_ep7_assets(proj_dir: Path, plates: dict[str, Path | None]) -> dict[str, str]:
    """Copy GSAP + generated Cloudflare plates into `proj_dir/assets/` and return relative URLs."""
    vendor_dir = proj_dir / "assets" / "vendor"
    plates_dir = proj_dir / "assets" / "plates"
    vendor_dir.mkdir(parents=True, exist_ok=True)
    plates_dir.mkdir(parents=True, exist_ok=True)

    if GSAP_SRC.exists():
        shutil.copy2(GSAP_SRC, vendor_dir / "gsap.min.js")

    rel_map: dict[str, str] = {}
    for key, src_path in plates.items():
        if src_path and src_path.exists():
            dst = plates_dir / f"{key}{src_path.suffix}"
            shutil.copy2(src_path, dst)
            rel_map[key] = f"assets/plates/{dst.name}"
    return rel_map


def build_caption_js(timings: list[BeatTiming], seg_start: float) -> str:
    """Build clean word-chunked subtitle timeline JS relative to `seg_start`."""
    cues: list[tuple[float, float, str]] = []
    for bt in timings:
        words = getattr(bt, "words", None) or []
        if words:
            chunk: list[Any] = []
            for w in words:
                chunk.append(w)
                if len(chunk) >= 8 or str(getattr(w, "word", "")).endswith((".", "!", "?", "—")):
                    t0 = max(0.0, float(getattr(chunk[0], "start_s", bt.start_s)) - seg_start)
                    t1 = max(t0 + 0.3, float(getattr(chunk[-1], "end_s", bt.end_s)) - seg_start)
                    txt = " ".join(str(getattr(x, "word", "")).strip() for x in chunk).strip()
                    if txt:
                        cues.append((t0, t1, txt))
                    chunk = []
            if chunk:
                t0 = max(0.0, float(getattr(chunk[0], "start_s", bt.start_s)) - seg_start)
                t1 = max(t0 + 0.3, float(getattr(chunk[-1], "end_s", bt.end_s)) - seg_start)
                txt = " ".join(str(getattr(x, "word", "")).strip() for x in chunk).strip()
                if txt:
                    cues.append((t0, t1, txt))
        else:
            t0 = max(0.0, bt.start_s - seg_start)
            t1 = max(t0 + 0.4, bt.end_s - seg_start)
            txt = (bt.narration or "").strip()
            if txt:
                cues.append((t0, t1, txt))

    lines = ["const CAPTION_CUES = ["]
    for t0, t1, txt in cues:
        esc = txt.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
        lines.append(f'  [{t0:.3f}, {t1:.3f}, "{esc}"],')
    lines.append("];")
    lines.append(
        """
const capEl = document.getElementById('ep7-caption');
if (capEl) {
  CAPTION_CUES.forEach(([t0, t1, txt]) => {
    tl.call(() => { capEl.textContent = txt; capEl.style.opacity = '1'; }, null, t0);
    tl.call(() => { if (capEl.textContent === txt) capEl.style.opacity = '0'; }, null, t1);
  });
}
"""
    )
    return "\n".join(lines)


def wrap_ep7_html(
    title: str,
    duration_s: float,
    scenes_html: str,
    timeline_js: str,
    initial_amount: str,
    initial_date: str,
    initial_zero: bool = False,
) -> str:
    """Wrap an Episode 7 chapter in Coreplane's Risograph 1995 Silicon Valley frame."""
    zero_cls = " zero" if initial_zero else ""
    dot_color = "#C92A2A" if initial_zero else "#2F9E44"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>{html.escape(title)}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1920px;
    height: 1080px;
    overflow: hidden;
    background: #1B2026;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  }}
  #stage {{
    position: relative;
    width: 1920px;
    height: 1080px;
    overflow: hidden;
    background: #EAE2CE;
  }}
  .scene {{
    position: absolute;
    inset: 0;
    opacity: 0;
    overflow: hidden;
    will-change: transform, opacity;
  }}
  .scene-bg {{
    position: absolute;
    inset: -4%;
    width: 108%;
    height: 108%;
    object-fit: cover;
    will-change: transform;
  }}
  .fallback-plate {{
    position: absolute;
    inset: 0;
    background: radial-gradient(circle at 45% 40%, #F4EDE0 0%, #D9CDB4 100%);
  }}

  /* Coreplane Top-Left 1995 Retro Split-Flap NET WORTH HUD */
  #hud-counter {{
    position: absolute;
    left: 44px;
    top: 38px;
    z-index: 80;
    width: 310px;
    background: #23272D;
    border: 4px solid #FAF5E8;
    border-radius: 14px;
    box-shadow: 0 16px 36px rgba(0,0,0,0.45), 0 0 0 2px #14171B;
    overflow: hidden;
    transform-origin: top left;
  }}
  .hud-top {{
    background: #181B20;
    padding: 8px 16px 6px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-bottom: 1px solid rgba(255,255,255,0.12);
  }}
  .hud-label {{
    font-size: 14px;
    font-weight: 800;
    letter-spacing: 0.16em;
    color: #B4BDC8;
  }}
  #hud-dot {{
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: {dot_color};
    box-shadow: 0 0 10px {dot_color};
  }}
  .hud-val-wrap {{
    padding: 10px 16px 8px;
    background: linear-gradient(180deg, #FAF5E8 0%, #EFE8D5 49%, #E3DBC6 50%, #F5EFE0 100%);
    position: relative;
    text-align: center;
  }}
  .hud-val-wrap::after {{
    content: "";
    position: absolute;
    left: 0; right: 0; top: 50%;
    height: 2px;
    background: rgba(20, 20, 20, 0.15);
  }}
  #hud-amount {{
    font-family: "Courier New", Courier, monospace;
    font-size: 44px;
    font-weight: 900;
    color: #1F5E3B;
    letter-spacing: 0.01em;
  }}
  #hud-amount.zero {{ color: #C92A2A; }}
  #hud-date {{
    background: #E5A23C;
    color: #1B1814;
    font-size: 14px;
    font-weight: 900;
    letter-spacing: 0.14em;
    text-align: center;
    padding: 6px 12px;
  }}

  /* Diegetic Rubber Stamp */
  .stamp {{
    position: absolute;
    left: 50%;
    top: 50%;
    transform: translate(-50%, -50%) rotate(-8deg) scale(2.2);
    opacity: 0;
    border: 8px solid #C92A2A;
    background: rgba(250, 245, 232, 0.94);
    color: #C92A2A;
    padding: 14px 34px;
    border-radius: 10px;
    font-size: 56px;
    font-weight: 900;
    letter-spacing: 0.08em;
    box-shadow: 0 18px 40px rgba(0,0,0,0.35);
    z-index: 65;
  }}

  /* Flash & Vignette */
  #flash {{
    position: absolute;
    inset: 0;
    background: #FFFDF7;
    opacity: 0;
    z-index: 75;
    pointer-events: none;
  }}
  .vignette {{
    position: absolute;
    inset: 0;
    background: radial-gradient(ellipse at center, transparent 58%, rgba(16, 18, 22, 0.34) 100%);
    z-index: 72;
    pointer-events: none;
  }}

  /* Clean Bottom Subtitle Pill */
  #ep7-caption {{
    position: absolute;
    left: 50%;
    bottom: 54px;
    transform: translateX(-50%);
    z-index: 90;
    max-width: 1460px;
    background: rgba(18, 21, 26, 0.86);
    border: 2px solid rgba(250, 245, 232, 0.22);
    color: #FAF5E8;
    padding: 14px 28px;
    border-radius: 12px;
    font-size: 32px;
    font-weight: 700;
    letter-spacing: 0.01em;
    text-align: center;
    opacity: 0;
  }}
</style>
<script src="assets/vendor/gsap.min.js"></script>
</head>
<body>
<div id="stage" data-composition-id="ep7-chapter" data-duration="{duration_s:.3f}" data-width="1920" data-height="1080">
  {scenes_html}

  <div id="hud-counter">
    <div class="hud-top">
      <span class="hud-label">NET WORTH</span>
      <span id="hud-dot"></span>
    </div>
    <div class="hud-val-wrap">
      <div id="hud-amount" class="{zero_cls}">{html.escape(initial_amount)}</div>
    </div>
    <div id="hud-date">{html.escape(initial_date)}</div>
  </div>

  <div class="vignette"></div>
  <div id="flash"></div>
  <div id="ep7-caption"></div>
</div>

<script>
const tl = gsap.timeline({{ paused: true }});

function setHud(amount, dateStr, isZero) {{
  const amt = document.getElementById('hud-amount');
  const dt = document.getElementById('hud-date');
  const dot = document.getElementById('hud-dot');
  const box = document.getElementById('hud-counter');
  if (amt) {{
    amt.textContent = amount;
    amt.classList.toggle('zero', !!isZero);
  }}
  if (dt && dateStr) dt.textContent = dateStr;
  if (dot) {{
    const col = isZero ? '#C92A2A' : '#2F9E44';
    dot.style.background = col;
    dot.style.boxShadow = '0 0 10px ' + col;
  }}
  if (box) {{
    gsap.fromTo(box, {{ scale: 1.12 }}, {{ scale: 1.0, duration: 0.28, ease: 'back.out(2)' }});
  }}
}}

function flashImpact(atTime) {{
  tl.fromTo('#flash', {{ opacity: 0.78 }}, {{ opacity: 0, duration: 0.2, ease: 'power2.out' }}, atTime);
  tl.to('#stage', {{ x: 10, y: -6, duration: 0.05 }}, atTime);
  tl.to('#stage', {{ x: -8, y: 5, duration: 0.05 }}, atTime + 0.05);
  tl.to('#stage', {{ x: 0, y: 0, duration: 0.08 }}, atTime + 0.10);
}}

{timeline_js}

// HyperFrames deterministic seek contract
window.__hf_duration = {duration_s:.3f};
window.__hf_seek = (t) => tl.seek(Math.max(0, Math.min(t, {duration_s:.3f})), false);
if (window.hyperframes && typeof window.hyperframes.registerTimeline === 'function') {{
  window.hyperframes.registerTimeline(tl);
}}
</script>
</body>
</html>
"""
