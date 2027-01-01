from __future__ import annotations

import html
import re
import shutil
from pathlib import Path
from typing import Any

from src.schema import BeatTiming

EP_DIR = Path(__file__).resolve().parent
MEDIA_DIR = EP_DIR / "media"
REPO_ROOT = EP_DIR.parents[2]
GSAP_SRC = REPO_ROOT / "assets" / "vendor" / "gsap.min.js"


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


def stage_ep7_media(proj_dir: Path) -> None:
    """Copy GSAP and all watermark-free studio WebP assets into `proj_dir/assets/`."""
    vendor_dir = proj_dir / "assets" / "vendor"
    media_dst = proj_dir / "assets" / "media"
    vendor_dir.mkdir(parents=True, exist_ok=True)
    media_dst.mkdir(parents=True, exist_ok=True)

    if GSAP_SRC.exists():
        shutil.copy2(GSAP_SRC, vendor_dir / "gsap.min.js")

    if MEDIA_DIR.exists():
        for f in MEDIA_DIR.iterdir():
            if f.is_file() and f.suffix.lower() in {".webp", ".png", ".jpg"}:
                shutil.copy2(f, media_dst / f.name)


def build_caption_js(timings: list[BeatTiming], seg_start: float) -> str:
    """Build crisp word-chunked captions synced to Whisper word timestamps."""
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
    """Wrap an Episode 7 paper-cutout chapter for HyperFrames 0.10.82 (1920x1080@30)."""
    zero_cls = " zero" if initial_zero else ""
    dot_color = "#C92A2A" if initial_zero else "#2F9E44"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>{html.escape(title)}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1920px;
    height: 1080px;
    overflow: hidden;
    background: #14181E;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  }}
  #root {{
    position: relative;
    width: 1920px;
    height: 1080px;
    overflow: hidden;
    background: #EAE2CE;
  }}
  .cut {{
    position: absolute;
    inset: 0;
    opacity: 0;
    overflow: hidden;
    will-change: transform, opacity;
  }}
  .bg-img {{
    position: absolute;
    inset: -3.5%;
    width: 107%;
    height: 107%;
    object-fit: cover;
    will-change: transform;
  }}
  .bg-blur {{
    position: absolute;
    inset: -5%;
    width: 110%;
    height: 110%;
    object-fit: cover;
    filter: blur(8px) brightness(0.68);
  }}
  .sprite {{
    position: absolute;
    object-fit: contain;
    filter: drop-shadow(0 18px 28px rgba(12, 16, 20, 0.45));
    will-change: transform, opacity;
  }}
  .parchment-bg {{
    position: absolute;
    inset: 0;
    background: radial-gradient(circle at 50% 48%, #F6EFE2 0%, #DFD3B8 100%);
    display: flex;
    align-items: center;
    justify-content: center;
  }}

  /* Diegetic Chalkboard */
  .chalk {{
    position: absolute;
    left: 392px;
    top: 252px;
    width: 374px;
    height: 318px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    padding: 16px 24px;
    color: rgba(248, 244, 232, 0.92);
    font-family: "Comic Sans MS", "Chalkboard SE", cursive, sans-serif;
  }}
  .chalk-h {{
    font-size: 26px; font-weight: 900; text-align: center; color: #F5E0A3;
    border-bottom: 3px dashed rgba(255,255,255,0.45); padding-bottom: 8px; margin-bottom: 12px;
  }}
  .chalk-r {{ display: flex; justify-content: space-between; font-size: 22px; line-height: 1.6; }}
  .chalk-f {{ margin-top: 12px; font-size: 18px; text-align: center; color: #F2B2A2; }}

  /* Barista clipped behind oak counter */
  .barista-clip {{
    position: absolute;
    left: 825px;
    top: 140px;
    width: 650px;
    height: 594px;
    overflow: hidden;
  }}

  /* Thought / Metric Editorial Cards */
  .card-stack {{
    position: absolute;
    right: 110px;
    top: 190px;
    width: 820px;
    display: flex;
    flex-direction: column;
    gap: 24px;
    z-index: 15;
  }}
  .e-card {{
    background: rgba(250, 245, 232, 0.96);
    border: 5px solid #22201E;
    border-left: 18px solid #2D6CDF;
    border-radius: 16px;
    padding: 22px 32px;
    box-shadow: 0 20px 44px rgba(0,0,0,0.42);
    opacity: 0;
  }}
  .e-card.amber {{ border-left-color: #E5A23C; }}
  .e-card.green {{ border-left-color: #2F9E44; }}
  .e-card.red {{ border-left-color: #C92A2A; }}
  .e-k {{ font-size: 20px; font-weight: 900; letter-spacing: 0.14em; color: #57534E; text-transform: uppercase; }}
  .e-v {{ font-family: "Courier New", monospace; font-size: 48px; font-weight: 900; color: #1C1917; margin-top: 4px; }}

  /* Retro Terminal / Notepad Card */
  .term-box {{
    width: 1120px;
    background: #1B2128;
    border: 6px solid #FAF5E8;
    border-radius: 16px;
    box-shadow: 0 28px 64px rgba(0,0,0,0.55);
    overflow: hidden;
  }}
  .term-bar {{
    background: #2D6CDF;
    color: #fff;
    padding: 14px 26px;
    font-family: "Courier New", monospace;
    font-size: 24px;
    font-weight: 900;
    letter-spacing: 0.08em;
  }}
  .term-body {{
    padding: 32px 38px;
    font-family: "Courier New", monospace;
    font-size: 32px;
    line-height: 1.6;
    color: #A7F3D0;
  }}

  /* Rubber Stamp */
  .stamp {{
    position: absolute;
    left: 50%;
    top: 45%;
    transform: translate(-50%, -50%) rotate(-9deg) scale(2.3);
    opacity: 0;
    border: 8px solid #C92A2A;
    background: rgba(250, 245, 232, 0.96);
    color: #C92A2A;
    padding: 14px 36px;
    border-radius: 12px;
    font-size: 62px;
    font-weight: 900;
    letter-spacing: 0.08em;
    box-shadow: 0 22px 48px rgba(0,0,0,0.45);
    z-index: 65;
    white-space: nowrap;
  }}

  /* Top-Left 1995 Split-Flap NET WORTH HUD */
  #hud-counter {{
    position: absolute;
    left: 44px;
    top: 38px;
    z-index: 80;
    width: 324px;
    background: #20242A;
    border: 4px solid #FAF5E8;
    border-radius: 14px;
    box-shadow: 0 16px 36px rgba(0,0,0,0.48), 0 0 0 2px #14171B;
    overflow: hidden;
    transform-origin: top left;
  }}
  .hud-top {{
    background: #15181D;
    padding: 8px 16px 6px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-bottom: 1px solid rgba(255,255,255,0.12);
  }}
  .hud-label {{ font-size: 15px; font-weight: 800; letter-spacing: 0.16em; color: #B4BDC8; }}
  #hud-dot {{
    width: 11px; height: 11px; border-radius: 50%;
    background: {dot_color}; box-shadow: 0 0 10px {dot_color};
  }}
  .hud-val-wrap {{
    padding: 10px 16px 8px;
    background: linear-gradient(180deg, #FAF5E8 0%, #EFE8D5 49%, #E3DBC6 50%, #F5EFE0 100%);
    position: relative;
    text-align: center;
  }}
  .hud-val-wrap::after {{
    content: ""; position: absolute; left: 0; right: 0; top: 50%; height: 2px;
    background: rgba(20, 20, 20, 0.15);
  }}
  #hud-amount {{
    font-family: "Courier New", Courier, monospace;
    font-size: 46px; font-weight: 900; color: #1F5E3B; letter-spacing: 0.01em;
  }}
  #hud-amount.zero {{ color: #C92A2A; }}
  #hud-date {{
    background: #E5A23C; color: #1B1814;
    font-size: 14px; font-weight: 900; letter-spacing: 0.14em;
    text-align: center; padding: 6px 12px;
  }}

  #flash {{
    position: absolute; inset: 0; background: #FFFDF7; opacity: 0; z-index: 75; pointer-events: none;
  }}
  .vignette {{
    position: absolute; inset: 0;
    background: radial-gradient(ellipse at center, transparent 58%, rgba(14, 17, 22, 0.34) 100%);
    z-index: 72; pointer-events: none;
  }}
  #ep7-caption {{
    position: absolute; left: 50%; bottom: 48px; transform: translateX(-50%);
    z-index: 90; max-width: 1520px;
    background: rgba(16, 19, 24, 0.88);
    border: 2px solid rgba(250, 245, 232, 0.22);
    color: #FAF5E8; padding: 14px 28px; border-radius: 12px;
    font-size: 32px; font-weight: 700; text-align: center; opacity: 0;
  }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-duration="{duration_s:.3f}" data-fps="30" data-width="1920" data-height="1080">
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

<script src="assets/vendor/gsap.min.js"></script>
<script>
gsap.defaults({{ overwrite: "auto" }});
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
    gsap.fromTo(box, {{ scale: 1.13 }}, {{ scale: 1.0, duration: 0.26, ease: 'back.out(2)' }});
  }}
}}

function flashImpact(atTime) {{
  tl.fromTo('#flash', {{ opacity: 0.76 }}, {{ opacity: 0, duration: 0.20, ease: 'power2.out' }}, atTime);
  tl.to('#root', {{ x: 10, y: -6, duration: 0.04 }}, atTime);
  tl.to('#root', {{ x: -8, y: 5, duration: 0.04 }}, atTime + 0.04);
  tl.to('#root', {{ x: 0, y: 0, duration: 0.07 }}, atTime + 0.08);
}}

{timeline_js}

tl.to({{}}, {{ duration: 0.001 }}, {duration_s:.3f});
window.__timelines = window.__timelines || {{}};
window.__timelines["main"] = tl;
</script>
</body>
</html>
"""
