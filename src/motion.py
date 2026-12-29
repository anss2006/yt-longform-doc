from __future__ import annotations

import base64
import hashlib
import html
import json
import subprocess
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from src.schema import MotionGraphicSpec

W, H = 1920, 1080
OUT_FPS = 30
_UA = "Mozilla/5.0 (compatible; CoreplaneBot/2.0; +https://github.com/anss2006/yt-longform-doc)"


def _esc(text: str) -> str:
    return html.escape(text or "", quote=True)


def _fetch_image_data_uri(url: str, cache_dir: Path | None = None) -> str:
    """Fetch a verified archival image and return a base64 data URI for zero-latency Playwright rendering."""
    if not url or not url.startswith(("http://", "https://")):
        return ""
    try:
        key = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
        raw: bytes | None = None
        if cache_dir is not None:
            cache_dir.mkdir(parents=True, exist_ok=True)
            cfile = cache_dir / f"mg_img_{key}.bin"
            if cfile.exists() and cfile.stat().st_size > 1000:
                raw = cfile.read_bytes()
        if raw is None:
            req = urllib.request.Request(url, headers={"User-Agent": _UA})
            with urllib.request.urlopen(req, timeout=15) as resp:
                raw = resp.read()
            if cache_dir is not None and len(raw) > 1000:
                (cache_dir / f"mg_img_{key}.bin").write_bytes(raw)
        if not raw or len(raw) < 500:
            return ""
        mime = "image/png" if url.lower().endswith(".png") else "image/jpeg"
        b64 = base64.b64encode(raw).decode("ascii")
        return f"data:{mime};base64,{b64}"
    except Exception:
        return ""


def _enrich_items_with_images(spec: MotionGraphicSpec, cache_dir: Path | None = None) -> list[dict]:
    enriched: list[dict] = []
    for it in spec.items:
        d = it.model_dump()
        d["image_data_uri"] = _fetch_image_data_uri(it.image_url, cache_dir=cache_dir) if it.image_url else ""
        enriched.append(d)
    return enriched


def _build_intel_or_board_html(spec: MotionGraphicSpec, items_data: list[dict]) -> str:
    """V9 Sleek Dark-Cinema Continuous 2.5D Card-to-Card Camera World.

    Restores the continuous 2.5D camera gliding from one connected card to the next
    along glowing amber/crimson threads, with kinetic 3D perspective card-drop reveals,
    sleek matte obsidian editorial cards (zero cheap corkboard/Polaroid/AI look),
    zero dark #vignette, and zero bottom red #timeline-bar.
    """
    accent = spec.accent_hex or "#F5B841"
    items_json = json.dumps(items_data)

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {W}px; height: {H}px; overflow: hidden;
    background: #080b10; color: #f4f1ea;
    font-family: "Inter", "Liberation Sans", "DejaVu Sans", sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  #viewport {{
    position: relative; width: {W}px; height: {H}px; overflow: hidden;
    perspective: 1400px;
  }}
  #world {{
    position: absolute; top: 0; left: 0;
    width: 4400px; height: 2200px;
    transform-origin: 0 0;
    will-change: transform;
    background-color: #080b10;
    background-image:
      linear-gradient(rgba(165, 195, 215, 0.045) 1px, transparent 1px),
      linear-gradient(90deg, rgba(165, 195, 215, 0.045) 1px, transparent 1px);
    background-size: 96px 96px, 96px 96px;
  }}
  #map-svg {{
    position: absolute; inset: 0; width: 4400px; height: 2200px; pointer-events: none;
  }}
  .station {{
    position: absolute;
    transform-origin: center center;
    transform-style: preserve-3d;
  }}
  .node-card {{
    background: #11161f;
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-top: 4px solid {accent};
    width: 680px;
    border-radius: 6px;
    overflow: hidden;
    box-shadow: 0 32px 72px rgba(0,0,0,0.68), 0 6px 18px rgba(0,0,0,0.45);
    position: relative;
  }}
  .node-img-wrap {{
    position: relative; width: 100%; height: 370px; overflow: hidden; background: #0c1016;
  }}
  .node-img-wrap img {{
    display: block; width: 100%; height: 100%; object-fit: cover; object-position: center 24%;
    filter: contrast(1.12) saturate(0.84);
  }}
  .node-body {{
    padding: 30px 36px 34px 36px;
  }}
  .node-kicker {{
    font-family: "Courier New", monospace;
    font-size: 18px; font-weight: 700; letter-spacing: 0.22em; text-transform: uppercase;
    color: {accent}; margin-bottom: 12px;
  }}
  .node-title {{
    font-family: "EB Garamond", "Georgia", serif;
    font-size: 46px; line-height: 1.08; font-weight: 700; color: #ffffff;
    margin-bottom: 14px;
  }}
  .node-detail {{
    font-size: 24px; line-height: 1.48; color: rgba(244, 241, 234, 0.84);
  }}
  .hl {{
    color: {accent};
    border-bottom: 2px solid {accent};
    padding-bottom: 1px;
  }}
  .node-dot {{
    position: absolute; top: -12px; left: 50%; transform: translateX(-50%);
    width: 20px; height: 20px; border-radius: 50%;
    background: {accent};
    box-shadow: 0 0 18px {accent};
    z-index: 6;
  }}
  #hero-header {{
    position: absolute; left: 78px; top: 54px;
    font-family: "Courier New", monospace;
    font-size: 20px; letter-spacing: 0.24em; text-transform: uppercase;
    color: rgba(244, 241, 234, 0.80);
    z-index: 20; pointer-events: none;
  }}
  #hero-header span {{ color: {accent}; font-weight: 700; }}
  #grain {{
    position: absolute; inset: 0; pointer-events: none; z-index: 19; opacity: 0.035;
  }}
</style>
</head>
<body>
  <div id="viewport">
    <div id="world">
      <svg id="map-svg" viewBox="0 0 4400 2200" xmlns="http://www.w3.org/2000/svg"></svg>
      <div id="stations"></div>
    </div>
    <div id="hero-header">
      <span>●</span> {_esc(spec.subtitle or "COREPLANE CASE FILE")}
      &nbsp;·&nbsp; {_esc(spec.title)}
    </div>
    <canvas id="grain" width="480" height="270"></canvas>
  </div>
<script>
const ITEMS = {items_json};
const ACCENT = {json.dumps(accent)};
const world = document.getElementById("world");
const mapSvg = document.getElementById("map-svg");
const stationsRoot = document.getElementById("stations");

const COORDS = [
  {{ x: 680,  y: 740,  rot: -1.4 }},
  {{ x: 1680, y: 1120, rot:  1.2 }},
  {{ x: 2700, y: 700,  rot: -1.1 }},
  {{ x: 3620, y: 1120, rot:  1.4 }},
  {{ x: 2180, y: 1560, rot: -0.9 }},
];

function esc(s) {{
  const m = {{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}};
  return String(s || "").replace(/[&<>"']/g, c => m[c]);
}}

function highlightText(text, phrase) {{
  const safe = esc(text);
  if (!phrase) return safe;
  const pSafe = esc(phrase);
  const pos = safe.toLowerCase().indexOf(pSafe.toLowerCase());
  if (pos < 0) return safe;
  return safe.slice(0, pos) + `<span class="hl">${{safe.slice(pos, pos + pSafe.length)}}</span>`
    + safe.slice(pos + pSafe.length);
}}

const stationMeta = [];
ITEMS.forEach((it, idx) => {{
  const c = COORDS[idx % COORDS.length];
  const wrap = document.createElement("div");
  wrap.className = "station";
  wrap.id = "st_" + idx;
  wrap.style.left = (c.x - 340) + "px";
  wrap.style.top = (c.y - 260) + "px";

  const imgHtml = it.image_data_uri
    ? `<div class="node-img-wrap"><img src="${{it.image_data_uri}}" alt="" /></div>`
    : "";
  const kicker = esc(it.year_or_time ? `${{it.label}} · ${{it.year_or_time}}` : it.label);
  const detHtml = it.detail ? `<div class="node-detail">${{highlightText(it.detail, it.highlight_phrase)}}</div>` : "";
  wrap.innerHTML = `
    <div class="node-dot"></div>
    <div class="node-card">
      ${{imgHtml}}
      <div class="node-body">
        <div class="node-kicker">${{kicker}}</div>
        <div class="node-title">${{esc(it.value)}}</div>
        ${{detHtml}}
      </div>
    </div>`;
  stationsRoot.appendChild(wrap);
  stationMeta.push({{ x: c.x, y: c.y, rot: c.rot, it }});
}});

const threadPaths = [];
for (let i = 0; i < stationMeta.length - 1; i++) {{
  const a = stationMeta[i], b = stationMeta[i + 1];
  const mx = (a.x + b.x) / 2;
  const my = (a.y + b.y) / 2 - 90;
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  const d = `M ${{a.x}} ${{a.y - 260}} Q ${{mx}} ${{my}}, ${{b.x}} ${{b.y - 260}}`;
  path.setAttribute("d", d);
  path.setAttribute("fill", "none");
  path.setAttribute("stroke", ACCENT);
  path.setAttribute("stroke-width", "3.2");
  path.setAttribute("stroke-opacity", "0.86");
  mapSvg.appendChild(path);
  const len = path.getTotalLength ? path.getTotalLength() : 1400;
  path.setAttribute("stroke-dasharray", String(len));
  path.setAttribute("stroke-dashoffset", String(len));
  threadPaths.push({{ el: path, len }});
}}

const grainCanvas = document.getElementById("grain");
const gctx = grainCanvas.getContext("2d");
function drawGrain(seed) {{
  const img = gctx.createImageData(480, 270);
  const d = img.data;
  let x = (seed * 9301 + 49297) % 233280;
  for (let i = 0; i < d.length; i += 4) {{
    x = (x * 9301 + 49297) % 233280;
    const v = (x / 233280) * 255;
    d[i] = d[i+1] = d[i+2] = v;
    d[i+3] = 255;
  }}
  gctx.putImageData(img, 0, 0);
}}

function easeInOutCubic(x) {{
  const c = Math.max(0, Math.min(1, x));
  return c < 0.5 ? 4 * c * c * c : 1 - Math.pow(-2 * c + 2, 3) / 2;
}}

function easeOutBack(x) {{
  const c = Math.max(0, Math.min(1, x));
  const c1 = 1.70158;
  const c3 = c1 + 1;
  return 1 + c3 * Math.pow(c - 1, 3) + c1 * Math.pow(c - 1, 2);
}}

window.__setFrame = function(frameIdx, totalFrames, tSec) {{
  drawGrain(frameIdx + 1);
  const p = totalFrames > 1 ? frameIdx / (totalFrames - 1) : 1;
  const n = Math.max(1, stationMeta.length);
  const segFloat = p * n;
  const activeIdx = Math.min(n - 1, Math.floor(segFloat));
  const localP = segFloat - activeIdx;

  let camX = stationMeta[0].x, camY = stationMeta[0].y, camScale = 1.14;
  if (n > 1) {{
    const transStart = 0.72;
    if (localP > transStart && activeIdx < n - 1) {{
      const u = easeInOutCubic((localP - transStart) / (1 - transStart));
      camX = stationMeta[activeIdx].x + (stationMeta[activeIdx + 1].x - stationMeta[activeIdx].x) * u;
      camY = stationMeta[activeIdx].y + (stationMeta[activeIdx + 1].y - stationMeta[activeIdx].y) * u;
      camScale = 1.20 - 0.22 * Math.sin(Math.PI * u);
    }} else {{
      camX = stationMeta[activeIdx].x;
      camY = stationMeta[activeIdx].y;
      camScale = 1.12 + 0.08 * Math.min(1, localP / transStart);
    }}
  }} else {{
    camScale = 1.10 + 0.08 * p;
  }}

  const swayX = Math.sin(tSec * 1.1) * 7.0;
  const swayY = Math.cos(tSec * 0.8) * 5.0;
  const swayRot = Math.sin(tSec * 0.55) * 0.25;

  const tx = (1920 / 2) - camX * camScale + swayX;
  const ty = (1080 / 2) - camY * camScale + swayY;
  const tf = `translate3d(${{tx.toFixed(1)}}px, ${{ty.toFixed(1)}}px, 0) `;
  world.style.transform = tf + `scale(${{camScale.toFixed(4)}}) rotate(${{swayRot.toFixed(3)}}deg)`;

  stationMeta.forEach((st, idx) => {{
    const el = document.getElementById("st_" + idx);
    if (!el) return;
    if (idx === activeIdx) {{
      const rev = Math.min(1, localP / 0.24);
      const spring = easeOutBack(rev);
      const dropY = 54 * (1 - spring);
      const tiltX = 20 * (1 - Math.min(1, rev * 1.2));
      const popScale = 0.88 + 0.12 * spring;
      const op = Math.min(1, 0.28 + rev * 0.92);
      const blurPx = Math.max(0, 2.8 * (1 - rev));
      el.style.opacity = op.toFixed(3);
      el.style.filter = `blur(${{blurPx.toFixed(2)}}px)`;
      el.style.transform =
        `perspective(1100px) translateY(${{dropY.toFixed(1)}}px) `
        + `rotateX(${{tiltX.toFixed(2)}}deg) rotate(${{st.rot}}deg) scale(${{popScale.toFixed(4)}})`;
    }} else if (idx < activeIdx) {{
      el.style.opacity = "0.46";
      el.style.filter = "blur(1.6px) brightness(0.80)";
      el.style.transform = `perspective(1100px) rotate(${{st.rot}}deg) scale(0.96)`;
    }} else {{
      el.style.opacity = "0.18";
      el.style.filter = "blur(3.2px) brightness(0.68)";
      el.style.transform = `perspective(1100px) translateY(54px) rotateX(20deg) rotate(${{st.rot}}deg) scale(0.88)`;
    }}
  }});

  threadPaths.forEach((tp, idx) => {{
    let drawP = 0;
    if (activeIdx > idx) drawP = 1;
    else if (activeIdx === idx && localP > 0.60) drawP = easeInOutCubic((localP - 0.60) / 0.38);
    tp.el.setAttribute("stroke-dashoffset", String((tp.len * (1 - drawP)).toFixed(1)));
  }});
}};
</script>
</body>
</html>"""


def _build_data_cascade_html(spec: MotionGraphicSpec, items_data: list[dict]) -> str:
    """V9 Stark Kinetic Counter / Voltage Meter (Lemmino / Aperture style, zero AI dots)."""
    accent = spec.accent_hex or "#F5B841"
    items_json = json.dumps(items_data)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {W}px; height: {H}px; overflow: hidden;
    background: #080a0d; color: #f5f2ea;
    font-family: "Inter", "Liberation Sans", sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  #stage {{
    position: relative; width: {W}px; height: {H}px;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    text-align: center; padding: 80px 160px;
    background: radial-gradient(circle at 50% 48%, #12161f 0%, #080a0d 72%);
  }}
  .kicker {{
    font-family: "Courier New", monospace; font-size: 22px; font-weight: 700;
    letter-spacing: 0.32em; text-transform: uppercase; color: {accent};
    margin-bottom: 28px;
  }}
  .counter {{
    font-family: "EB Garamond", "Georgia", serif;
    font-size: 204px; font-weight: 700; line-height: 0.92;
    color: #ffffff; letter-spacing: -0.025em; margin-bottom: 34px;
  }}
  .meter-track {{
    width: 620px; height: 6px; background: rgba(255,255,255,0.14);
    border-radius: 3px; overflow: hidden; margin-bottom: 36px;
  }}
  .meter-fill {{
    height: 100%; width: 0%; background: {accent};
    box-shadow: 0 0 22px {accent};
  }}
  .headline {{
    font-family: "EB Garamond", "Georgia", serif;
    font-size: 52px; line-height: 1.15; color: #f5f2ea; font-weight: 600;
    margin-bottom: 18px; max-width: 1200px;
  }}
  .sub {{
    font-size: 28px; line-height: 1.5; color: rgba(245,242,234,0.78);
    max-width: 1020px;
  }}
</style>
</head>
<body>
  <div id="stage">
    <div class="kicker" id="kicker">{_esc(spec.subtitle or "HISTORICAL RECORD")}</div>
    <div class="counter" id="counter">0</div>
    <div class="meter-track"><div class="meter-fill" id="meter-fill"></div></div>
    <div class="headline" id="headline">{_esc(spec.title)}</div>
    <div class="sub" id="sub"></div>
  </div>
<script>
const ITEMS = {items_json};
const counterEl = document.getElementById("counter");
const fillEl = document.getElementById("meter-fill");
const subEl = document.getElementById("sub");
const headlineEl = document.getElementById("headline");

const primary = ITEMS[0] || {{ label: "METRIC", value: "450V", detail: "" }};
const rawStr = String(primary.value || "450V");
const rawNum = parseFloat(rawStr.replace(/[^0-9.]/g, "")) || 450;
const prefix = rawStr.startsWith("$") ? "$" : "";
const suffix = rawStr.endsWith("V") ? "V" : (rawStr.endsWith("%") ? "%" : (rawStr.endsWith("M") ? "M" : ""));
const stampFinal = (ITEMS[1] && ITEMS[1].stamp_text) || primary.stamp_text || "";

function easeOutExpo(x) {{
  const c = Math.max(0, Math.min(1, x));
  return c === 1 ? 1 : 1 - Math.pow(2, -10 * c);
}}

function easeOutCubic(x) {{
  const c = Math.max(0, Math.min(1, x));
  return 1 - Math.pow(1 - c, 3);
}}

window.__setFrame = function(frameIdx, totalFrames, tSec) {{
  const p = totalFrames > 1 ? frameIdx / (totalFrames - 1) : 1;
  const countP = easeOutExpo(Math.min(1, p / 0.56));
  const curVal = Math.round(rawNum * countP);

  if (p > 0.70 && stampFinal) {{
    counterEl.textContent = stampFinal;
  }} else if (/[0-9]/.test(rawStr)) {{
    counterEl.textContent = prefix + curVal.toLocaleString("en-US") + suffix;
  }} else {{
    counterEl.textContent = rawStr;
  }}

  fillEl.style.width = (countP * 100).toFixed(1) + "%";
  const tp = easeOutCubic(Math.min(1, Math.max(0, (p - 0.10) / 0.30)));
  headlineEl.style.opacity = tp.toFixed(3);
  subEl.style.opacity = tp.toFixed(3);
  subEl.textContent = (p > 0.70 && ITEMS[1] && ITEMS[1].detail) ? ITEMS[1].detail : (primary.detail || "");
}};
</script>
</body>
</html>"""


def _build_doc_highlight_html(spec: MotionGraphicSpec, items_data: list[dict]) -> str:
    """V9 Full-Bleed Declassified Quote / Script (zero floating paper card, zero vignette)."""
    accent = spec.accent_hex or "#F5B841"
    items_json = json.dumps(items_data)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {W}px; height: {H}px; overflow: hidden;
    background: #0a0c10; color: #f4f1ea;
    display: flex; align-items: center; justify-content: center;
    -webkit-font-smoothing: antialiased;
  }}
  #wrap {{
    width: 1420px; padding: 0 40px;
  }}
  .meta {{
    font-family: "Courier New", monospace;
    font-size: 21px; letter-spacing: 0.28em; text-transform: uppercase;
    color: {accent}; margin-bottom: 34px;
  }}
  .quote {{
    font-family: "EB Garamond", "Georgia", serif;
    font-size: 56px; line-height: 1.32; color: #f5f2ea;
    margin-bottom: 34px;
  }}
  .hl {{
    color: {accent};
    border-bottom: 3px solid {accent};
    padding-bottom: 2px;
  }}
  .attr {{
    font-family: "Courier New", monospace;
    font-size: 22px; letter-spacing: 0.16em; text-transform: uppercase;
    color: rgba(244,241,234,0.62);
  }}
</style>
</head>
<body>
  <div id="wrap">
    <div class="meta">{_esc(spec.subtitle or "ARCHIVAL RECORD")}</div>
    <div class="quote" id="quote"></div>
    <div class="attr">{_esc(spec.title)}</div>
  </div>
<script>
const ITEMS = {items_json};
const quoteEl = document.getElementById("quote");

function esc(s) {{
  const m = {{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}};
  return String(s || "").replace(/[&<>"']/g, c => m[c]);
}}

const combined = ITEMS.map(it => it.detail || it.value).filter(Boolean).join(" ");
const phrase = (ITEMS.find(it => it.highlight_phrase) || {{}}).highlight_phrase || "";
const words = combined.split(/\\s+/).filter(Boolean);

window.__setFrame = function(frameIdx, totalFrames, tSec) {{
  const p = totalFrames > 1 ? frameIdx / (totalFrames - 1) : 1;
  const showCount = Math.max(1, Math.min(words.length, Math.ceil(words.length * Math.min(1, p / 0.72))));
  const partial = esc(words.slice(0, showCount).join(" "));
  if (phrase && partial.toLowerCase().includes(esc(phrase).toLowerCase())) {{
    const pSafe = esc(phrase);
    const pos = partial.toLowerCase().indexOf(pSafe.toLowerCase());
    quoteEl.innerHTML = "&ldquo;" + partial.slice(0, pos)
      + `<span class="hl">${{partial.slice(pos, pos + pSafe.length)}}</span>`
      + partial.slice(pos + pSafe.length) + "&rdquo;";
  }} else {{
    quoteEl.innerHTML = "&ldquo;" + partial + "&rdquo;";
  }}
}};
</script>
</body>
</html>"""


def build_motion_html(spec: MotionGraphicSpec, cache_dir: Path | None = None) -> str:
    """Build a self-contained 1920x1080 deterministic HTML5 cinema motion graphic."""
    if spec.template == "custom_html" and spec.html_path:
        p = Path(spec.html_path)
        if p.exists():
            return p.read_text(encoding="utf-8")

    items_data = _enrich_items_with_images(spec, cache_dir=cache_dir)

    if spec.template in {"intel_desk", "evidence_board"}:
        return _build_intel_or_board_html(spec, items_data)
    if spec.template == "data_cascade":
        return _build_data_cascade_html(spec, items_data)
    if spec.template == "doc_highlight":
        return _build_doc_highlight_html(spec, items_data)

    return _build_intel_or_board_html(spec, items_data)


def _render_fallback_png(spec: MotionGraphicSpec, out_png: Path) -> Path:
    """Clean Pillow editorial fallback when Playwright/Chromium is not available."""
    bg = (8, 11, 16)
    fg = (244, 241, 234)
    accent = (245, 184, 65)
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    try:
        font_lg = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", 64)
        font_sm = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 28)
    except Exception:
        font_lg = ImageFont.load_default()
        font_sm = ImageFont.load_default()
    if spec.subtitle:
        d.text((128, 160), spec.subtitle.upper(), fill=accent, font=font_sm)
    if spec.title:
        d.text((128, 220), spec.title, fill=fg, font=font_lg)
    d.rectangle((128, 320, 308, 324), fill=accent)
    y = 380
    for it in spec.items[:4]:
        line = f"{it.label}: {it.value}" + (f" - {it.detail}" if it.detail else "")
        d.text((128, y), line[:110], fill=fg, font=font_sm)
        y += 72
    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png, format="PNG")
    return out_png


def render_motion_graphic_mp4(
    spec: MotionGraphicSpec,
    out_mp4: Path,
    duration: float,
    work_dir: Path,
    tag: str = "mg",
) -> tuple[Path, bool]:
    """Render a MotionGraphicSpec to 1920x1080 30fps H.264 MP4 via Playwright + FFmpeg."""
    is_light = False
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    safe_dur = max(0.4, float(duration))

    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        png = _render_fallback_png(spec, work_dir / f"{tag}_fallback.png")
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-loop",
                "1",
                "-i",
                str(png),
                "-t",
                f"{safe_dur:.4f}",
                "-vf",
                f"scale={W}:{H},format=yuv420p",
                "-r",
                str(OUT_FPS),
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "19",
                "-an",
                str(out_mp4),
            ],
            check=True,
        )
        return out_mp4, is_light

    html_doc = build_motion_html(spec, cache_dir=work_dir / "mg_img_cache")
    html_file = work_dir / f"{tag}_motion.html"
    html_file.write_text(html_doc, encoding="utf-8")

    render_fps = int(spec.fps or 30)
    total_frames = max(2, int(round(safe_dur * render_fps)))

    ff_cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-f",
        "image2pipe",
        "-vcodec",
        "png",
        "-framerate",
        str(render_fps),
        "-i",
        "-",
        "-vf",
        f"fps={OUT_FPS},format=yuv420p",
        "-t",
        f"{safe_dur:.4f}",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "19",
        "-an",
        str(out_mp4),
    ]

    proc = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": W, "height": H})
            page.goto(html_file.resolve().as_uri(), wait_until="load")
            for idx in range(total_frames):
                t_sec = idx / float(render_fps)
                page.evaluate(
                    "([i, n, t]) => window.__setFrame && window.__setFrame(i, n, t)",
                    [idx, total_frames, t_sec],
                )
                frame_bytes = page.screenshot(type="png")
                proc.stdin.write(frame_bytes)
            browser.close()
    finally:
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg motion graphic encode failed with exit code {ret}")

    return out_mp4, is_light
