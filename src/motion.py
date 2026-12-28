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
    """V6 Continuous 2.5D Camera World: 'intel_desk' (dark tactical map) or 'evidence_board' (warm corkboard)."""
    is_board = spec.template == "evidence_board"
    accent = spec.accent_hex or "#D93829"
    items_json = json.dumps(items_data)

    bg_css = (
        """
        background-color: #3d2c1e;
        background-image:
          radial-gradient(ellipse at 50% 45%, rgba(215, 168, 114, 0.24) 0%, rgba(45, 29, 17, 0.88) 72%),
          repeating-radial-gradient(circle at 17% 29%, rgba(255,220,180,0.03) 0 2px, transparent 2px 6px),
          repeating-linear-gradient(45deg, rgba(0,0,0,0.06) 0 2px, transparent 2px 5px);
        """
        if is_board
        else """
        background-color: #070c10;
        background-image:
          radial-gradient(ellipse at 50% 42%, rgba(24, 48, 60, 0.55) 0%, rgba(7, 12, 16, 0.96) 72%),
          linear-gradient(rgba(140, 185, 200, 0.045) 1px, transparent 1px),
          linear-gradient(90deg, rgba(140, 185, 200, 0.045) 1px, transparent 1px);
        background-size: 100% 100%, 90px 90px, 90px 90px;
        """
    )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {W}px; height: {H}px; overflow: hidden;
    background: #06090c; color: #f3efe6;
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
    {bg_css}
  }}
  #map-svg {{
    position: absolute; inset: 0; width: 4400px; height: 2200px; pointer-events: none;
  }}
  .station {{
    position: absolute;
    transition: none;
    transform-origin: center center;
  }}
  .polaroid {{
    background: #f4f0e4;
    padding: 20px 20px 64px 20px;
    width: 620px;
    box-shadow: 0 34px 70px rgba(0,0,0,0.68), 0 8px 20px rgba(0,0,0,0.45);
    position: relative;
  }}
  .polaroid img {{
    display: block; width: 100%; height: 410px; object-fit: cover;
    filter: contrast(1.08) saturate(0.86);
    background: #161b20;
  }}
  .polaroid-cap {{
    position: absolute; left: 24px; right: 24px; bottom: 16px;
    display: flex; justify-content: space-between; align-items: baseline;
    color: #181a1e;
  }}
  .polaroid-title {{
    font-family: "Courier New", monospace;
    font-size: 24px; font-weight: 700; letter-spacing: 0.12em; text-transform: uppercase;
  }}
  .polaroid-year {{
    font-family: "Courier New", monospace;
    font-size: 20px; color: {accent}; font-weight: 700;
  }}
  .pin {{
    position: absolute; top: -16px; left: 50%; transform: translateX(-50%);
    width: 26px; height: 26px; border-radius: 50%;
    background: radial-gradient(circle at 35% 32%, #ff6b5b, {accent} 62%, #6e120b 100%);
    box-shadow: 0 8px 14px rgba(0,0,0,0.65);
    z-index: 6;
  }}
  .clip-paper {{
    background: #ece5d5;
    color: #1b1a17;
    width: 680px;
    padding: 44px 48px 46px 48px;
    box-shadow: 0 34px 74px rgba(0,0,0,0.66);
    position: relative;
    border-top: 5px solid #2b2722;
  }}
  .clip-kicker {{
    font-family: "Courier New", monospace;
    font-size: 19px; letter-spacing: 0.18em; text-transform: uppercase;
    color: #6b6154; margin-bottom: 14px; border-bottom: 1px solid rgba(27,26,23,0.22);
    padding-bottom: 10px;
  }}
  .clip-head {{
    font-family: "EB Garamond", "Georgia", serif;
    font-size: 50px; line-height: 1.08; font-weight: 700;
    color: #141311; margin-bottom: 20px;
  }}
  .clip-body {{
    font-family: "EB Garamond", "Georgia", serif;
    font-size: 31px; line-height: 1.44; color: #2b2824;
  }}
  .red-circle-wrap {{
    position: relative; display: inline-block; padding: 0 6px;
  }}
  .red-circle-svg {{
    position: absolute; left: -12px; top: -10px;
    width: calc(100% + 24px); height: calc(100% + 20px);
    overflow: visible; pointer-events: none;
  }}
  .stamp {{
    position: absolute; right: 26px; bottom: 26px;
    border: 6px solid rgba(205, 36, 28, 0.88);
    color: rgba(205, 36, 28, 0.90);
    font-family: "Courier New", monospace;
    font-size: 36px; font-weight: 900; letter-spacing: 0.14em;
    padding: 8px 20px; text-transform: uppercase;
    transform: rotate(-11deg) scale(2.1);
    opacity: 0;
    box-shadow: inset 0 0 0 2px rgba(205, 36, 28, 0.45);
  }}
  #hero-year {{
    position: absolute; left: 86px; top: 64px;
    font-family: "Courier New", monospace;
    font-size: 22px; letter-spacing: 0.24em; text-transform: uppercase;
    color: rgba(243, 239, 230, 0.72);
    z-index: 20; pointer-events: none;
  }}
  #hero-year span {{ color: {accent}; font-weight: 700; }}
  #grain {{
    position: absolute; inset: 0; pointer-events: none; z-index: 19; opacity: 0.055;
  }}
</style>
</head>
<body>
  <div id="viewport">
    <div id="world">
      <svg id="map-svg" viewBox="0 0 4400 2200" xmlns="http://www.w3.org/2000/svg"></svg>
      <div id="stations"></div>
    </div>
    <div id="hero-year">
      <span>●</span> {_esc(spec.subtitle or "COREPLANE DOSSIER")}
      &nbsp;·&nbsp; {_esc(spec.title)}
    </div>
    <canvas id="grain" width="480" height="270"></canvas>
  </div>
<script>
const ITEMS = {items_json};
const IS_BOARD = {"true" if is_board else "false"};
const ACCENT = {json.dumps(accent)};
const world = document.getElementById("world");
const mapSvg = document.getElementById("map-svg");
const stationsRoot = document.getElementById("stations");

if (!IS_BOARD) {{
  for (let i = 0; i < 14; i++) {{
    const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
    const y0 = 180 + i * 145;
    p.setAttribute("d", `M 0 ${{y0}} Q 1100 ${{y0 - 110 + (i%3)*70}}, 2200 ${{y0 + 50}} T 4400 ${{y0 - 40}}`);
    p.setAttribute("fill", "none");
    p.setAttribute("stroke", "rgba(130, 180, 195, 0.07)");
    p.setAttribute("stroke-width", "1.6");
    mapSvg.appendChild(p);
  }}
}}

const COORDS = [
  {{ x: 640,  y: 740,  rot: -2.4 }},
  {{ x: 1620, y: 1120, rot:  1.8 }},
  {{ x: 2660, y: 690,  rot: -1.6 }},
  {{ x: 3580, y: 1140, rot:  2.2 }},
  {{ x: 2150, y: 1580, rot: -1.2 }},
];

function escapeHtml(s) {{
  return String(s || "").replace(/[&<>"']/g, m => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[m]));
}}

function formatWithRedCircle(text, phrase, idx) {{
  const safe = escapeHtml(text);
  if (!phrase) return safe;
  const pSafe = escapeHtml(phrase);
  const pos = safe.toLowerCase().indexOf(pSafe.toLowerCase());
  if (pos < 0) return safe;
  const before = safe.slice(0, pos);
  const mid = safe.slice(pos, pos + pSafe.length);
  const after = safe.slice(pos + pSafe.length);
  return (
    `${{before}}<span class="red-circle-wrap">${{mid}}`
    + `<svg class="red-circle-svg" viewBox="0 0 200 70" preserveAspectRatio="none">`
    + `<ellipse id="circle_${{idx}}" cx="100" cy="35" rx="94" ry="28" fill="none" `
    + `stroke="${{ACCENT}}" stroke-width="4.5" stroke-dasharray="460" stroke-dashoffset="460" />`
    + `</svg></span>${{after}}`
  );
}}

const stationMeta = [];
ITEMS.forEach((it, idx) => {{
  const c = COORDS[idx % COORDS.length];
  const wrap = document.createElement("div");
  wrap.className = "station";
  wrap.id = "st_" + idx;
  wrap.style.left = (c.x - 320) + "px";
  wrap.style.top = (c.y - 250) + "px";
  wrap.style.transform = `rotate(${{c.rot}}deg)`;

  if (it.image_data_uri) {{
    wrap.innerHTML = `
      <div class="polaroid">
        <div class="pin"></div>
        <img src="${{it.image_data_uri}}" alt="" />
        <div class="polaroid-cap">
          <span class="polaroid-title">${{escapeHtml(it.label)}}</span>
          <span class="polaroid-year">${{escapeHtml(it.year_or_time || it.value)}}</span>
        </div>
        ${{it.stamp_text ? `<div class="stamp" id="stamp_${{idx}}">${{escapeHtml(it.stamp_text)}}</div>` : ""}}
      </div>`;
  }} else {{
    const bodyHtml = formatWithRedCircle(it.detail || it.value, it.highlight_phrase, idx);
    wrap.innerHTML = `
      <div class="clip-paper">
        <div class="pin"></div>
        <div class="clip-kicker">
          ${{escapeHtml(it.label)}} · ${{escapeHtml(it.year_or_time || "ARCHIVAL RECORD")}}
        </div>
        <div class="clip-head">${{escapeHtml(it.value)}}</div>
        <div class="clip-body">${{bodyHtml}}</div>
        ${{it.stamp_text ? `<div class="stamp" id="stamp_${{idx}}">${{escapeHtml(it.stamp_text)}}</div>` : ""}}
      </div>`;
  }}
  stationsRoot.appendChild(wrap);
  stationMeta.push({{ x: c.x, y: c.y, rot: c.rot, it }});
}});

const threadPaths = [];
for (let i = 0; i < stationMeta.length - 1; i++) {{
  const a = stationMeta[i], b = stationMeta[i + 1];
  const mx = (a.x + b.x) / 2;
  const my = (a.y + b.y) / 2 + (IS_BOARD ? 130 : -70);
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  const d = `M ${{a.x}} ${{a.y - 230}} Q ${{mx}} ${{my}}, ${{b.x}} ${{b.y - 230}}`;
  path.setAttribute("d", d);
  path.setAttribute("fill", "none");
  path.setAttribute("stroke", ACCENT);
  path.setAttribute("stroke-width", IS_BOARD ? "4" : "3");
  path.setAttribute("stroke-opacity", "0.85");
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

  let camX = stationMeta[0].x, camY = stationMeta[0].y, camScale = 1.18;
  if (n > 1) {{
    const transStart = 0.72;
    if (localP > transStart && activeIdx < n - 1) {{
      const u = easeInOutCubic((localP - transStart) / (1 - transStart));
      camX = stationMeta[activeIdx].x + (stationMeta[activeIdx + 1].x - stationMeta[activeIdx].x) * u;
      camY = stationMeta[activeIdx].y + (stationMeta[activeIdx + 1].y - stationMeta[activeIdx].y) * u;
      camScale = 1.24 - 0.24 * Math.sin(Math.PI * u);
    }} else {{
      camX = stationMeta[activeIdx].x;
      camY = stationMeta[activeIdx].y;
      camScale = 1.16 + 0.08 * Math.min(1, localP / transStart);
    }}
  }} else {{
    camScale = 1.12 + 0.10 * p;
  }}

  const swayX = Math.sin(tSec * 1.15) * 9.0;
  const swayY = Math.cos(tSec * 0.85) * 6.0;
  const swayRot = Math.sin(tSec * 0.6) * 0.35;

  const tx = (1920 / 2) - camX * camScale + swayX;
  const ty = (1080 / 2) - camY * camScale + swayY;
  const tf = `translate3d(${{tx.toFixed(1)}}px, ${{ty.toFixed(1)}}px, 0) `;
  world.style.transform = tf + `scale(${{camScale.toFixed(4)}}) rotate(${{swayRot.toFixed(3)}}deg)`;

  stationMeta.forEach((st, idx) => {{
    const el = document.getElementById("st_" + idx);
    if (!el) return;
    const isAct = idx === activeIdx;
    if (isAct) {{
      const rev = Math.min(1, localP / 0.24);
      const spring = easeOutBack(rev);
      const dropY = 58 * (1 - spring);
      const tiltX = 24 * (1 - Math.min(1, rev * 1.2));
      const popScale = 0.86 + 0.14 * spring;
      const op = Math.min(1, 0.25 + rev * 0.95);
      const blurPx = Math.max(0, 3.2 * (1 - rev));
      el.style.opacity = op.toFixed(3);
      el.style.filter = `blur(${{blurPx.toFixed(2)}}px)`;
      el.style.transform =
        `perspective(1100px) translateY(${{dropY.toFixed(1)}}px) `
        + `rotateX(${{tiltX.toFixed(2)}}deg) rotate(${{st.rot}}deg) scale(${{popScale.toFixed(4)}})`;
    }} else if (idx < activeIdx) {{
      el.style.opacity = "0.48";
      el.style.filter = "blur(1.4px) brightness(0.84)";
      el.style.transform = `perspective(1100px) rotate(${{st.rot}}deg) scale(0.96)`;
    }} else {{
      el.style.opacity = "0.18";
      el.style.filter = "blur(3.2px) brightness(0.70)";
      el.style.transform = `perspective(1100px) translateY(58px) rotateX(24deg) rotate(${{st.rot}}deg) scale(0.86)`;
    }}

    const circle = document.getElementById("circle_" + idx);
    if (circle) {{
      const cp = idx < activeIdx ? 1 : (isAct ? easeInOutCubic((localP - 0.18) / 0.34) : 0);
      circle.setAttribute("stroke-dashoffset", String((460 * (1 - cp)).toFixed(1)));
    }}
    const stamp = document.getElementById("stamp_" + idx);
    if (stamp) {{
      const sp = idx < activeIdx ? 1 : (isAct ? easeInOutCubic((localP - 0.45) / 0.18) : 0);
      stamp.style.opacity = sp > 0.02 ? String(Math.min(0.92, sp * 1.2).toFixed(2)) : "0";
      const sc = 2.0 - 1.0 * sp;
      stamp.style.transform = `rotate(-11deg) scale(${{sc.toFixed(3)}})`;
    }}
  }});

  threadPaths.forEach((tp, idx) => {{
    let drawP = 0;
    if (activeIdx > idx) drawP = 1;
    else if (activeIdx === idx && localP > 0.62) drawP = easeInOutCubic((localP - 0.62) / 0.36);
    tp.el.setAttribute("stroke-dashoffset", String((tp.len * (1 - drawP)).toFixed(1)));
  }});

}};
</script>
</body>
</html>"""


def _build_data_cascade_html(spec: MotionGraphicSpec, items_data: list[dict]) -> str:
    """V7 Studio Editorial 2-Column Data Cascade + Live Counter + Progress Bars."""
    accent = spec.accent_hex or "#D93829"
    items_json = json.dumps(items_data)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {W}px; height: {H}px; overflow: hidden;
    background: #0c0e13; color: #f3efe6;
    font-family: "Inter", "Liberation Sans", sans-serif;
  }}
  #stage {{
    position: relative; width: {W}px; height: {H}px;
    background-color: #0c0e13;
    background-image:
      linear-gradient(to right, rgba(243,239,230,0.04) 1px, transparent 1px),
      linear-gradient(to bottom, rgba(243,239,230,0.04) 1px, transparent 1px);
    background-size: 120px 120px;
    display: grid;
    grid-template-columns: 1.05fr 0.95fr;
    gap: 88px;
    align-items: center;
    padding: 96px 112px;
  }}
  .left-col {{
    display: flex; flex-direction: column; justify-content: center;
  }}
  .kicker {{
    font-family: "Courier New", monospace; font-size: 20px; font-weight: 700;
    letter-spacing: 0.24em; text-transform: uppercase; color: {accent};
    margin-bottom: 20px;
  }}
  .counter {{
    font-family: "EB Garamond", "Georgia", serif; font-size: 158px; font-weight: 700;
    line-height: 0.95; color: #f3efe6; letter-spacing: -0.025em;
    margin-bottom: 26px;
  }}
  .accent-rule {{
    height: 4px; width: 0px; background: {accent}; margin-bottom: 28px;
  }}
  .headline {{
    font-family: "EB Garamond", "Georgia", serif;
    font-size: 56px; line-height: 1.1; color: #f3efe6; margin-bottom: 18px;
  }}
  .sub {{
    font-size: 26px; line-height: 1.48; color: rgba(243,239,230,0.72);
    max-width: 720px;
  }}
  .right-col {{
    display: flex; flex-direction: column; gap: 24px;
  }}
  .row {{
    background: rgba(255,255,255,0.03);
    border: 1px solid rgba(243,239,230,0.10);
    border-radius: 6px;
    padding: 24px 28px;
    opacity: 0; transform: translateY(18px);
  }}
  .row-top {{
    display: flex; justify-content: space-between; align-items: baseline;
    gap: 16px; margin-bottom: 8px;
  }}
  .row-label {{
    font-family: "Courier New", monospace; font-size: 18px;
    letter-spacing: 0.14em; text-transform: uppercase; color: rgba(243,239,230,0.62);
  }}
  .row-value {{
    font-family: "Inter", "Liberation Sans", sans-serif; font-size: 30px;
    font-weight: 700; color: #f3efe6;
  }}
  .row-detail {{
    font-size: 20px; line-height: 1.38; color: rgba(243,239,230,0.68);
    margin-bottom: 16px;
  }}
  .bar-track {{
    width: 100%; height: 6px; background: rgba(243,239,230,0.10); border-radius: 3px;
    overflow: hidden;
  }}
  .bar-fill {{
    height: 100%; width: 0%; background: {accent}; border-radius: 3px;
  }}
</style>
</head>
<body>
  <div id="stage">
    <div class="left-col">
      <div class="kicker" id="kicker">{_esc(spec.subtitle or "DATA DOSSIER")}</div>
      <div class="counter" id="counter">0</div>
      <div class="accent-rule" id="accent-rule"></div>
      <div class="headline" id="headline">{_esc(spec.title)}</div>
      <div class="sub" id="sub"></div>
    </div>
    <div class="right-col" id="rows"></div>
  </div>
<script>
const ITEMS = {items_json};
const counterEl = document.getElementById("counter");
const ruleEl = document.getElementById("accent-rule");
const subEl = document.getElementById("sub");
const rowsEl = document.getElementById("rows");

function esc(s) {{
  return String(s || "").replace(/[&<>"']/g, m => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[m]));
}}
function easeOutExpo(x) {{
  const c = Math.max(0, Math.min(1, x));
  return c === 1 ? 1 : 1 - Math.pow(2, -10 * c);
}}

const displayItems = ITEMS.slice(0, 4);
const maxNum = Math.max(1, ...displayItems.map(it => Number(it.numeric_value) || 
parseFloat(String(it.value || "").replace(/[^0-9.]/g, "")) || 0));
displayItems.forEach((it, idx) => {{
  const row = document.createElement("div");
  row.className = "row";
  row.id = "row_" + idx;
  row.innerHTML =
    `<div class="row-top">` +
      `<div class="row-label">${{esc(it.label || it.year_or_time || ("ITEM " + (idx + 1)))}}</div>` +
      `<div class="row-value">${{esc(it.value || "")}}</div>` +
    `</div>` +
    `<div class="row-detail">${{esc(it.detail || "")}}</div>` +
    `<div class="bar-track"><div class="bar-fill" id="bar_${{idx}}"></div></div>`;
  rowsEl.appendChild(row);
}});

const primary = ITEMS[0] || {{ label: "LIMIT", value: "32,767", detail: "", numeric_value: 100 }};
const rawNum = parseFloat(String(primary.value).replace(/[^0-9.]/g, "")) || 32767;
const prefix = String(primary.value).startsWith("$") ? "$" : "";
const suffix = String(primary.value).endsWith("M") ? "M" : (String(primary.value).endsWith("%") ? "%" : "");
const stampFinal = (ITEMS[1] && ITEMS[1].value) || primary.stamp_text || "";

window.__setFrame = function(frameIdx, totalFrames, tSec) {{
  const p = totalFrames > 1 ? frameIdx / (totalFrames - 1) : 1;
  const overload = p > 0.78;
  const countP = easeOutExpo(Math.min(1, p / 0.70));
  const curVal = Math.round(rawNum * countP);
  if (overload && stampFinal) {{
    counterEl.textContent = stampFinal;
  }} else {{
    counterEl.textContent = prefix + curVal.toLocaleString("en-US") + suffix;
  }}
  ruleEl.style.width = (148 * easeOutExpo(Math.min(1, p / 0.45))).toFixed(1) + "px";
  subEl.textContent = overload && ITEMS[1] ? (ITEMS[1].detail || primary.detail) : (primary.detail || "");

  displayItems.forEach((it, idx) => {{
    const row = document.getElementById("row_" + idx);
    const bar = document.getElementById("bar_" + idx);
    const start = 0.08 + idx * 0.14;
    const rp = easeOutExpo(Math.max(0, Math.min(1, (p - start) / 0.42)));
    if (row) {{
      row.style.opacity = rp.toFixed(3);
      row.style.transform = `translateY(${{(18 * (1 - rp)).toFixed(1)}}px)`;
    }}
    if (bar) {{
      const val = Number(it.numeric_value) || parseFloat(String(it.value || "").replace(/[^0-9.]/g, "")) || 0;
      const targetPct = Math.max(12, Math.min(100, (val / maxNum) * 100));
      bar.style.width = (targetPct * rp).toFixed(2) + "%";
    }}
  }});
}};
</script>
</body>
</html>"""


def _build_doc_highlight_html(spec: MotionGraphicSpec, items_data: list[dict]) -> str:
    """V6 Tactile Archival Primary Document with Animated Yellow Highlighter Sweep."""
    items_json = json.dumps(items_data)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {W}px; height: {H}px; overflow: hidden;
    background: #0a0c0f;
    display: flex; align-items: center; justify-content: center;
  }}
  #sheet {{
    width: 1260px; min-height: 760px;
    background: #f2ede2; color: #161614;
    padding: 68px 82px;
    box-shadow: 0 42px 96px rgba(0,0,0,0.78);
    font-family: "Courier New", "Liberation Mono", monospace;
    transform-origin: center center;
  }}
  .meta {{
    font-size: 21px; color: #5c564c; line-height: 1.55;
    border-bottom: 2px solid rgba(22,22,20,0.18);
    padding-bottom: 18px; margin-bottom: 34px;
  }}
  .doc-title {{
    font-family: "EB Garamond", "Georgia", serif;
    font-size: 46px; font-weight: 700; color: #121210;
    margin-bottom: 28px; line-height: 1.12;
  }}
  .para {{
    font-size: 27px; line-height: 1.62; color: #22211e; margin-bottom: 24px;
  }}
  .hl {{
    background: linear-gradient(90deg, rgba(246, 206, 70, 0.78) 0%, rgba(246, 206, 70, 0.78) 100%);
    background-repeat: no-repeat;
    background-size: 0% 100%;
    padding: 2px 5px;
    border-radius: 3px;
  }}
</style>
</head>
<body>
  <div id="sheet">
    <div class="meta" id="meta">{_esc(spec.subtitle)}</div>
    <div class="doc-title">{_esc(spec.title)}</div>
    <div id="body"></div>
  </div>
<script>
const ITEMS = {items_json};
const body = document.getElementById("body");
const sheet = document.getElementById("sheet");

function esc(s) {{
  return String(s || "").replace(/[&<>"']/g, m => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[m]));
}}

const hlEls = [];
ITEMS.forEach((it, idx) => {{
  const p = document.createElement("p");
  p.className = "para";
  const text = esc(it.detail || it.value);
  const phr = esc(it.highlight_phrase || "");
  if (phr && text.toLowerCase().includes(phr.toLowerCase())) {{
    const pos = text.toLowerCase().indexOf(phr.toLowerCase());
    p.innerHTML = text.slice(0, pos)
      + `<span class="hl" id="hl_${{idx}}">${{text.slice(pos, pos + phr.length)}}</span>`
      + text.slice(pos + phr.length);
  }} else {{
    p.textContent = it.detail || it.value;
  }}
  body.appendChild(p);
  const h = document.getElementById("hl_" + idx);
  if (h) hlEls.push(h);
}});

function easeOutCubic(x) {{
  const c = Math.max(0, Math.min(1, x));
  return 1 - Math.pow(1 - c, 3);
}}

window.__setFrame = function(frameIdx, totalFrames, tSec) {{
  const p = totalFrames > 1 ? frameIdx / (totalFrames - 1) : 1;
  const sc = 0.98 + 0.065 * p;
  const rot = -0.6 + 0.5 * p;
  const ty = 12 - 22 * p;
  sheet.style.transform = `translateY(${{ty.toFixed(1)}}px) scale(${{sc.toFixed(4)}}) rotate(${{rot.toFixed(3)}}deg)`;
  hlEls.forEach((el, idx) => {{
    const startT = 0.55 + idx * 0.85;
    const hp = easeOutCubic((tSec - startT) / 0.72);
    el.style.backgroundSize = `${{(hp * 100).toFixed(1)}}% 100%`;
  }});
}};
</script>
</body>
</html>"""


def build_motion_html(spec: MotionGraphicSpec, cache_dir: Path | None = None) -> str:
    """Build a self-contained 1920x1080 deterministic HTML5 Canvas / CSS 3D cinematic motion graphic."""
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
    is_paper = spec.theme == "editorial_paper" or spec.template == "doc_highlight"
    bg = (242, 237, 226) if is_paper else (10, 14, 18)
    fg = (22, 22, 20) if is_paper else (243, 239, 230)
    accent = (217, 56, 41)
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
    d.rectangle((128, 320, 348, 324), fill=accent)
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
    is_light = spec.theme == "editorial_paper" or spec.template == "doc_highlight"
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
