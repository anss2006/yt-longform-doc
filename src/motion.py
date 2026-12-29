from __future__ import annotations

import base64
import hashlib
import html
import json
import subprocess
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from src.hyperframes_motion import build_annotated_scene_html
from src.motion_hux import (
    build_lab_schematic_html,
    build_newspaper_clip_html,
    build_obedience_grid_html,
    build_rigged_slips_html,
    build_shock_switchboard_html,
    build_tape_waveform_html,
)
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
            with urllib.request.urlopen(req, timeout=14) as resp:
                raw = resp.read()
            if cache_dir is not None and len(raw) > 1000:
                (cache_dir / f"mg_img_{key}.bin").write_bytes(raw)
        if not raw or len(raw) < 500:
            return ""
        mime = "image/png" if raw[:4] == b"\x89PNG" else "image/jpeg"
        return f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"
    except Exception:
        return ""


def _build_hux_timeline_html(spec: MotionGraphicSpec, image_map: dict[int, str]) -> str:
    """V11 hux-grade architectural graph-paper canvas with HyperFrames spring-physics cards & curve traveler."""
    accent = spec.accent_hex or "#C91D2B"
    if accent.upper() in {"#F5B841", "#C9A24D", "#D6B26B"}:
        accent = "#C91D2B"

    items = list(spec.items[:5])
    if not items:
        return ""

    n = len(items)
    spacing = 680
    start_x = 560
    stage_w = max(W + 400, start_x + (n - 1) * spacing + 720)
    curve_y = 760

    stations: list[dict] = []
    for idx, it in enumerate(items):
        cx = start_x + idx * spacing
        cy = 445 + (-28 if idx % 2 == 0 else 18)
        stations.append(
            {
                "idx": idx,
                "cx": cx,
                "cy": cy,
                "node_x": cx,
                "node_y": curve_y - int((idx / max(1, n - 1)) ** 2 * 190),
                "label": it.label,
                "value": it.value,
                "detail": it.detail,
                "year": it.year_or_time or f"0{idx + 1}",
                "stamp": it.stamp_text,
                "accent": bool(it.accent),
                "img": image_map.get(idx, ""),
            }
        )

    pts = [(s["node_x"], s["node_y"]) for s in stations]
    path_d = f"M {pts[0][0] - 260} {curve_y + 12} L {pts[0][0]} {pts[0][1]}"
    for i in range(1, len(pts)):
        x0, y0 = pts[i - 1]
        x1, y1 = pts[i]
        mx = (x0 + x1) / 2
        path_d += f" C {mx} {y0}, {mx} {y1}, {x1} {y1}"
    last_x, last_y = pts[-1]
    path_d += f" Q {last_x + 190} {last_y - 20}, {last_x + 310} {last_y - 190}"

    cards_html = []
    nodes_html = []
    for s in stations:
        img_block = f'<div class="card-photo"><img src="{s["img"]}" /></div>' if s["img"] else ""
        stamp_block = f'<span class="card-pill">{_esc(s["stamp"])}</span>' if s["stamp"] else ""
        accent_cls = " is-accent" if s["accent"] else ""
        cards_html.append(
            f'<div class="card{accent_cls}" id="card-{s["idx"]}" '
            f'style="left:{s["cx"] - 250}px; top:{s["cy"] - 210}px;">'
            f'<div class="card-top st-item"><span class="card-step">{_esc(s["year"])}</span>{stamp_block}</div>'
            f'{img_block}'
            f'<div class="card-label st-item">{_esc(s["label"])}</div>'
            f'<div class="card-value st-item">{_esc(s["value"])}</div>'
            f'<div class="card-detail st-item">{_esc(s["detail"])}</div>'
            f'</div>'
        )
        nodes_html.append(
            f'<g class="node" id="node-{s["idx"]}" transform="translate({s["node_x"]},{s["node_y"]})">'
            f'<circle class="node-halo" r="24" /><circle class="node-dot" r="10" />'
            f'<line class="node-stem" x1="0" y1="-12" x2="0" y2="{s["cy"] + 165 - s["node_y"]}" />'
            f'</g>'
        )

    stations_json = json.dumps(
        [{"cx": s["cx"], "cy": s["cy"], "nx": s["node_x"], "ny": s["node_y"]} for s in stations]
    )

    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ width: {W}px; height: {H}px; overflow: hidden; background: #EFEFEB;
    font-family: "Inter", "Liberation Sans", "DejaVu Sans", sans-serif; color: #141518;
    -webkit-font-smoothing: antialiased; }}
  #root {{ position: relative; width: {W}px; height: {H}px; overflow: hidden;
    background: radial-gradient(ellipse 90% 80% at 50% 45%,
      rgba(255,255,255,0.68) 0%, rgba(226,226,220,0.45) 100%), #EFEFEB;
    }}
  #stage {{ position: absolute; left: 0; top: 0; width: {stage_w}px; height: {H}px; transform-origin: 0 0;
    background-image:
      linear-gradient(to right, rgba(24,26,32,0.065) 1px, transparent 1px),
      linear-gradient(to bottom, rgba(24,26,32,0.065) 1px, transparent 1px);
    background-size: 44px 44px; will-change: transform; }}
  .header {{ position: fixed; left: 86px; top: 56px; z-index: 40; display: flex; flex-direction: column; gap: 6px;
    overflow: hidden; }}
  .sub {{ font-size: 15px; font-weight: 700; letter-spacing: 0.22em; color: {accent}; text-transform: uppercase; }}
  .title {{ font-family: "EB Garamond", "Georgia", serif; font-size: 52px; font-weight: 700;
    letter-spacing: -0.015em; color: #141518; line-height: 1.04; }}
  .header-rule {{ width: 92px; height: 3px; background: {accent}; transform-origin: left center; margin-top: 6px; }}
  svg#curve-layer {{ position: absolute; left: 0; top: 0; width: {stage_w}px; height: {H}px;
    pointer-events: none; overflow: visible; }}
  .curve-shadow {{ fill: none; stroke: rgba(20,20,26,0.10); stroke-width: 10; stroke-linecap: round;
    filter: blur(4px); }}
  .curve-base {{ fill: none; stroke: rgba(20,20,26,0.14); stroke-width: 5; stroke-linecap: round;
    stroke-dasharray: 10 10; }}
  .curve-active {{ fill: none; stroke: {accent}; stroke-width: 7; stroke-linecap: round; }}
  #traveler-ring {{ fill: #FFFFFF; stroke: {accent}; stroke-width: 4; }}
  #traveler-core {{ fill: {accent}; }}
  .node-halo {{ fill: {accent}; opacity: 0.0; }}
  .node-dot {{ fill: #FFFFFF; stroke: {accent}; stroke-width: 4.5; }}
  .node-stem {{ stroke: rgba(20,20,26,0.16); stroke-width: 2; stroke-dasharray: 5 5; }}
  .card {{ position: absolute; width: 500px; background: #FFFFFF; border-radius: 22px;
    border: 1px solid rgba(20,22,28,0.08); padding: 28px 32px 30px 32px;
    box-shadow: 0 26px 56px rgba(15,16,22,0.13), 0 6px 16px rgba(15,16,22,0.07); opacity: 0;
    transform-origin: center 75%; will-change: transform, opacity; }}
  .card.is-accent {{ background: #14161B; color: #F6F5F0; border: 1px solid rgba(201,29,43,0.45);
    box-shadow: 0 30px 64px rgba(15,16,22,0.28), 0 8px 20px rgba(201,29,43,0.16); }}
  .card-top {{ display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px; }}
  .card-step {{ font-size: 14px; font-weight: 800; letter-spacing: 0.16em; color: {accent};
    text-transform: uppercase; }}
  .card-pill {{ font-size: 12px; font-weight: 800; letter-spacing: 0.14em; padding: 5px 11px; border-radius: 999px;
    background: {accent}; color: #FFFFFF; text-transform: uppercase; }}
  .card-photo {{ width: 100%; height: 162px; border-radius: 14px; overflow: hidden; margin-bottom: 16px;
    background: #E4E4DE; }}
  .card-photo img {{ width: 100%; height: 100%; object-fit: cover; object-position: center 22%;
    filter: grayscale(100%) contrast(1.12); transform-origin: center center; }}
  .card-label {{ font-size: 13px; font-weight: 700; letter-spacing: 0.14em; color: #6B6E78;
    text-transform: uppercase; margin-bottom: 6px; }}
  .card.is-accent .card-label {{ color: #A6AAB5; }}
  .card-value {{ font-family: "EB Garamond", "Georgia", serif; font-size: 40px; font-weight: 700; line-height: 1.08;
    color: #141518; margin-bottom: 10px; }}
  .card.is-accent .card-value {{ color: #FFFFFF; }}
  .card-detail {{ font-size: 18px; line-height: 1.46; color: #4A4D57; }}
  .card.is-accent .card-detail {{ color: #D2D5DE; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main">
  <div class="header">
    <div class="sub" id="hdr-sub">{_esc(spec.subtitle)}</div>
    <div class="title" id="hdr-title">{_esc(spec.title)}</div>
    <div class="header-rule" id="hdr-rule"></div>
  </div>
  <div id="stage">
    <svg id="curve-layer" viewBox="0 0 {stage_w} {H}">
      <path class="curve-shadow" d="{path_d}" />
      <path class="curve-base" d="{path_d}" />
      <path id="curve-active" class="curve-active" d="{path_d}" />
      {"".join(nodes_html)}
      <g id="traveler" transform="translate(0,0)">
        <circle id="traveler-ring" r="11" /><circle id="traveler-core" r="4.5" />
      </g>
    </svg>
    {"".join(cards_html)}
  </div>
</div>
<script>
const STATIONS = {stations_json};
const stage = document.getElementById("stage");
const curve = document.getElementById("curve-active");
const traveler = document.getElementById("traveler");
const hdrSub = document.getElementById("hdr-sub");
const hdrTitle = document.getElementById("hdr-title");
const hdrRule = document.getElementById("hdr-rule");
const pathLen = curve.getTotalLength();
curve.style.strokeDasharray = pathLen;
curve.style.strokeDashoffset = pathLen;

function clamp(v, lo, hi) {{ return Math.max(lo, Math.min(hi, v)); }}
function power4Out(x) {{ const c = clamp(x, 0, 1); return 1 - Math.pow(1 - c, 4); }}
function expoOut(x) {{ const c = clamp(x, 0, 1); return c >= 1 ? 1 : 1 - Math.pow(2, -10 * c); }}
function power3InOut(x) {{
  const c = clamp(x, 0, 1);
  return c < 0.5 ? 4 * c * c * c : 1 - Math.pow(-2 * c + 2, 3) / 2;
}}
function backOut(x, s = 1.45) {{
  const c = clamp(x, 0, 1) - 1;
  return 1 + c * c * ((s + 1) * c + s);
}}

function setFrame(p) {{
  const n = STATIONS.length;
  const f = clamp(p, 0, 1);

  // Waterfall header entry (power4Out, no idle motion).
  const hs = power4Out(clamp(f / 0.14, 0, 1));
  const ht = power4Out(clamp((f - 0.04) / 0.16, 0, 1));
  const hr = expoOut(clamp((f - 0.08) / 0.22, 0, 1));
  hdrSub.style.opacity = hs.toFixed(3);
  hdrSub.style.transform = `translateY(${{((1 - hs) * 20).toFixed(1)}}px)`;
  hdrTitle.style.opacity = ht.toFixed(3);
  hdrTitle.style.transform = `translateY(${{((1 - ht) * 30).toFixed(1)}}px)`;
  hdrRule.style.transform = `scaleX(${{hr.toFixed(4)}})`;

  // Camera with intent: establish -> glide along crimson Bezier -> crisp zoom arrive on final node.
  const firstX = STATIONS[0].cx;
  const lastX = STATIONS[n - 1].cx;
  const panP = power3InOut(clamp((f - 0.06) / 0.84, 0, 1));
  const focusX = firstX + (lastX - firstX) * panP;
  const camX = Math.min(0, Math.max({W - stage_w}, ({W} * 0.5) - focusX));
  const arriveZoom = n > 1 ? 1.0 + 0.045 * expoOut(clamp((f - 0.72) / 0.28, 0, 1)) : 1.0 + 0.03 * expoOut(f);
  const camY = (1 - arriveZoom) * 420;
  stage.style.transform =
    `translate3d(${{camX.toFixed(1)}}px, ${{camY.toFixed(1)}}px, 0) scale(${{arriveZoom.toFixed(4)}})`;

  // Active crimson curve + leading traveler bead riding the exact tip.
  const drawP = power3InOut(clamp(f / 0.92, 0, 1));
  const drawnLen = pathLen * drawP;
  curve.style.strokeDashoffset = (pathLen - drawnLen).toFixed(1);
  if (curve.getPointAtLength) {{
    const pt = curve.getPointAtLength(Math.min(pathLen, Math.max(0, drawnLen)));
    traveler.setAttribute("transform", `translate(${{pt.x.toFixed(1)}}, ${{pt.y.toFixed(1)}})`);
    traveler.style.opacity = f > 0.01 ? "1" : "0";
  }}

  // Kinetic spring-drop cards with staggered inner micro-motion.
  for (let i = 0; i < n; i++) {{
    const card = document.getElementById("card-" + i);
    const node = document.getElementById("node-" + i);
    const trigger = (i / Math.max(1, n)) * 0.74;
    const raw = clamp((f - trigger) / 0.19, 0, 1);
    const sp = backOut(raw, 1.45);
    const op = clamp(raw / 0.45, 0, 1);
    const rot = ((i % 2 === 0 ? -1.6 : 1.6) * (1 - power4Out(raw)));
    card.style.opacity = op.toFixed(3);
    card.style.transform =
      `translate3d(0, ${{((1 - sp) * 44).toFixed(1)}}px, 0) `
      + `scale(${{(0.92 + 0.08 * sp).toFixed(4)}}) rotate(${{rot.toFixed(2)}}deg)`;

    const subs = card.querySelectorAll(".st-item");
    subs.forEach((el, k) => {{
      const ip = power4Out(clamp((f - trigger - 0.03 - k * 0.025) / 0.12, 0, 1));
      el.style.opacity = ip.toFixed(3);
      el.style.transform = `translateY(${{((1 - ip) * 14).toFixed(1)}}px)`;
    }});
    const img = card.querySelector(".card-photo img");
    if (img) {{
      const imgScale = 1.08 - 0.08 * expoOut(clamp((f - trigger) / 0.30, 0, 1));
      img.style.transform = `scale(${{imgScale.toFixed(4)}})`;
    }}

    if (node) {{
      const dot = node.querySelector(".node-dot");
      const halo = node.querySelector(".node-halo");
      const stem = node.querySelector(".node-stem");
      const np = backOut(clamp((f - Math.max(0, trigger - 0.04)) / 0.14, 0, 1), 1.65);
      if (dot) dot.setAttribute("r", (10 * Math.max(0.01, np)).toFixed(2));
      if (stem) stem.style.opacity = power4Out(clamp((f - trigger) / 0.14, 0, 1)).toFixed(3);
      const active = clamp(1 - Math.abs(STATIONS[i].cx - focusX) / 380, 0, 1);
      if (halo) {{
        halo.style.opacity = (active * 0.28).toFixed(3);
        halo.setAttribute("r", (16 + active * 12).toFixed(1));
      }}
    }}
  }}
}}

window.__setFrame = setFrame;
window.__timelines = {{
  main: {{
    paused: true,
    progress: (p) => {{ if (typeof p === "number") setFrame(p); }},
  }},
}};
setFrame(0);
</script>
</body>
</html>"""


def _build_hux_quote_html(spec: MotionGraphicSpec) -> str:
    """V11 hux-grade cream paper quote with waterfall entry, stillness beat, and power4 crimson bar wipe."""
    accent = "#C91D2B"
    it = spec.items[0] if spec.items else None
    quote_body = (it.detail or it.value) if it else spec.title
    highlight = (it.highlight_phrase or "") if it else ""
    attrib = f"{spec.title} — {spec.subtitle}" if spec.subtitle else spec.title
    escaped = _esc(quote_body)
    if highlight and _esc(highlight) in escaped:
        hl_esc = _esc(highlight)
        escaped = escaped.replace(
            hl_esc,
            f'<span class="hl-wrap"><span class="hl-bg" id="hl-bg"></span>'
            f'<span class="hl-txt" id="hl-txt">{hl_esc}</span></span>',
            1,
        )
    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ width: {W}px; height: {H}px; overflow: hidden; background: #F4F3EE; color: #141518;
    font-family: "EB Garamond", "Georgia", serif; -webkit-font-smoothing: antialiased; }}
  #root {{ position: relative; width: {W}px; height: {H}px; overflow: hidden; background: #F4F3EE; }}
  .top-band {{ position: absolute; top: 0; left: 0; right: 0; height: 96px;
    background: linear-gradient(180deg, #4A070D 0%, #1F0306 100%); box-shadow: 0 12px 32px rgba(20,4,6,0.22); }}
  .band-rule {{ position: absolute; top: 96px; left: 0; right: 0; height: 4px; background: {accent};
    transform-origin: left center; transform: scaleX(0); }}
  .wrap {{ position: absolute; inset: 96px 150px 80px 150px; display: flex; flex-direction: column;
    justify-content: center; }}
  .q-mark {{ font-size: 164px; line-height: 0.55; color: {accent}; opacity: 0; transform-origin: left bottom;
    margin-bottom: 18px; user-select: none; }}
  .clip-row {{ overflow: hidden; padding-bottom: 14px; }}
  .attrib {{ font-size: 30px; font-style: italic; font-weight: 600; color: {accent}; margin-bottom: 26px; opacity: 0;
    transform: translateY(28px); }}
  .quote {{ font-size: 62px; font-weight: 600; line-height: 1.36; color: #16171C; opacity: 0;
    transform: translateY(38px); }}
  .hl-wrap {{ position: relative; display: inline-block; padding: 2px 14px 4px 14px; margin: 0 2px; }}
  .hl-bg {{ position: absolute; inset: 4px 0 2px 0; background: {accent}; border-radius: 6px;
    transform-origin: left center; transform: scaleX(0); z-index: 1; }}
  .hl-txt {{ position: relative; z-index: 2; font-style: italic; color: #16171C; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main">
  <div class="top-band"></div>
  <div class="band-rule" id="band-rule"></div>
  <div class="wrap">
    <div class="q-mark" id="q-mark">&ldquo;</div>
    <div class="clip-row"><div class="attrib" id="attrib">{_esc(attrib)}</div></div>
    <div class="clip-row"><div class="quote" id="quote">{escaped}</div></div>
  </div>
</div>
<script>
const rule = document.getElementById("band-rule");
const qMark = document.getElementById("q-mark");
const attrib = document.getElementById("attrib");
const quote = document.getElementById("quote");
const hlBg = document.getElementById("hl-bg");
const hlTxt = document.getElementById("hl-txt");
function clamp(v, lo, hi) {{ return Math.max(lo, Math.min(hi, v)); }}
function power4Out(x) {{ const c = clamp(x, 0, 1); return 1 - Math.pow(1 - c, 4); }}
function expoOut(x) {{ const c = clamp(x, 0, 1); return c >= 1 ? 1 : 1 - Math.pow(2, -10 * c); }}
function backOut(x, s = 1.55) {{ const c = clamp(x, 0, 1) - 1; return 1 + c * c * ((s + 1) * c + s); }}

function setFrame(p) {{
  const f = clamp(p, 0, 1);
  // Crisp burgundy accent rule draw.
  rule.style.transform = `scaleX(${{expoOut(clamp(f / 0.24, 0, 1)).toFixed(4)}})`;
  // Tactile spring settle on opening quote glyph.
  const qm = backOut(clamp(f / 0.20, 0, 1), 1.55);
  qMark.style.opacity = clamp(f / 0.08, 0, 1).toFixed(3);
  qMark.style.transform = `scale(${{(0.72 + 0.28 * qm).toFixed(4)}})`;
  // Waterfall entry on attribution & quote (0.04..0.34), followed by stillness beat (0.34..0.46).
  const aP = power4Out(clamp((f - 0.04) / 0.18, 0, 1));
  attrib.style.opacity = aP > 0.02 ? "1" : "0";
  attrib.style.transform = `translateY(${{((1 - aP) * 30).toFixed(1)}}px)`;
  const qP = power4Out(clamp((f - 0.10) / 0.24, 0, 1));
  quote.style.opacity = qP > 0.02 ? "1" : "0";
  quote.style.transform = `translateY(${{((1 - qP) * 42).toFixed(1)}}px)`;
  // Dramatic stillness-before-climax ends at f=0.46 -> snappy crimson wipe.
  if (hlBg && hlTxt) {{
    const hP = expoOut(clamp((f - 0.46) / 0.28, 0, 1));
    hlBg.style.transform = `scaleX(${{hP.toFixed(4)}})`;
    hlTxt.style.color = hP > 0.32 ? "#FFFFFF" : "#16171C";
  }}
}}

window.__setFrame = setFrame;
window.__timelines = {{
  main: {{
    paused: true,
    progress: (p) => {{ if (typeof p === "number") setFrame(p); }},
  }},
}};
setFrame(0);
</script>
</body>
</html>"""


def _build_hux_dial_html(spec: MotionGraphicSpec) -> str:
    """V11 hux-grade matte-black radial dial with HyperFrames spring settle, tick illumination & needle tip."""
    accent = "#C91D2B"
    items = list(spec.items[:4])
    if not items:
        return ""
    hero = next((it for it in items if it.accent), items[min(1, len(items) - 1)])
    hero_val = float(hero.numeric_value or 65.0)
    hero_suffix = "%" if "%" in hero.value else ""
    rows_html = []
    for idx, it in enumerate(items):
        is_hi = " is-hi" if it is hero else ""
        rows_html.append(
            f'<div class="metric-card{is_hi}" id="row-{idx}">'
            f'<div class="m-top"><span class="m-label">{_esc(it.label)}</span>'
            f'<span class="m-val">{_esc(it.value)}</span></div>'
            f'<div class="m-bar-bg"><div class="m-bar-fill" id="bar-{idx}" '
            f'data-pct="{float(it.numeric_value):.1f}"></div></div>'
            f'<div class="m-detail">{_esc(it.detail)}</div></div>'
        )
    ticks = []
    for deg in range(0, 360, 15):
        major = deg % 45 == 0
        r1 = 232 if major else 242
        ticks.append(
            f'<line class="dial-tick" data-deg="{deg}" x1="0" y1="-{r1}" x2="0" y2="-254" '
            f'stroke="rgba(255,255,255,{0.65 if major else 0.22})" '
            f'stroke-width="{3.2 if major else 1.5}" transform="rotate({deg})" />'
        )
    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ width: {W}px; height: {H}px; overflow: hidden; background: #EFEFEB;
    font-family: "Inter", "Liberation Sans", "DejaVu Sans", sans-serif; color: #141518;
    -webkit-font-smoothing: antialiased; }}
  #root {{ position: relative; width: {W}px; height: {H}px; background-color: #EFEFEB;
    background-image:
      linear-gradient(to right, rgba(24,26,32,0.065) 1px, transparent 1px),
      linear-gradient(to bottom, rgba(24,26,32,0.065) 1px, transparent 1px);
    background-size: 44px 44px; overflow: hidden; }}
  .header {{ position: absolute; left: 96px; top: 64px; overflow: hidden; }}
  .sub {{ font-size: 15px; font-weight: 700; letter-spacing: 0.22em; color: {accent}; text-transform: uppercase;
    margin-bottom: 6px; }}
  .title {{ font-family: "EB Garamond", "Georgia", serif; font-size: 54px; font-weight: 700; color: #141518; }}
  .layout {{ position: absolute; left: 96px; right: 96px; top: 220px; bottom: 84px; display: flex;
    align-items: center; justify-content: space-between; gap: 84px; }}
  .dial-box {{ position: relative; width: 620px; height: 620px; flex-shrink: 0; display: flex; align-items: center;
    justify-content: center; transform-origin: center center; will-change: transform; }}
  .dial-bg {{ position: absolute; width: 580px; height: 580px; border-radius: 50%;
    background: radial-gradient(circle at 35% 30%, #1F222A 0%, #0D0E12 100%);
    box-shadow: 0 36px 80px rgba(15,16,22,0.34), 0 8px 22px rgba(15,16,22,0.18); }}
  svg#dial-svg {{ position: relative; z-index: 2; width: 620px; height: 620px; }}
  .dial-center {{ position: absolute; z-index: 3; text-align: center; color: #FFFFFF; }}
  .dial-kicker {{ font-family: "EB Garamond", "Georgia", serif; font-size: 26px; font-style: italic; color: #B8BDC9;
    margin-bottom: 4px; }}
  .dial-num {{ font-size: 126px; font-weight: 900; letter-spacing: -0.04em; line-height: 0.96;
    font-variant-numeric: tabular-nums; will-change: transform; }}
  .metrics {{ flex: 1; display: flex; flex-direction: column; gap: 26px; }}
  .metric-card {{ background: #FFFFFF; border-radius: 20px; padding: 26px 30px;
    border: 1px solid rgba(20,22,28,0.08); box-shadow: 0 18px 40px rgba(15,16,22,0.10); opacity: 0;
    transform: translateX(40px); will-change: transform, opacity; }}
  .metric-card.is-hi {{ background: #14161B; color: #FFFFFF; border: 1px solid rgba(201,29,43,0.45);
    box-shadow: 0 24px 52px rgba(15,16,22,0.26); }}
  .m-top {{ display: flex; align-items: baseline; justify-content: space-between; margin-bottom: 12px; }}
  .m-label {{ font-size: 15px; font-weight: 800; letter-spacing: 0.16em; color: #6B6E78; text-transform: uppercase; }}
  .metric-card.is-hi .m-label {{ color: #D8747C; }}
  .m-val {{ font-size: 38px; font-weight: 900; letter-spacing: -0.02em; font-variant-numeric: tabular-nums; }}
  .m-bar-bg {{ width: 100%; height: 9px; border-radius: 999px; background: rgba(20,22,28,0.09); overflow: hidden;
    margin-bottom: 12px; }}
  .metric-card.is-hi .m-bar-bg {{ background: rgba(255,255,255,0.14); }}
  .m-bar-fill {{ height: 100%; width: 0%; border-radius: 999px; background: #2D313B; }}
  .metric-card.is-hi .m-bar-fill {{ background: {accent}; }}
  .m-detail {{ font-size: 17px; line-height: 1.44; color: #545864; }}
  .metric-card.is-hi .m-detail {{ color: #D0D4DE; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main">
  <div class="header" id="hdr"><div class="sub">{_esc(spec.subtitle)}</div>
    <div class="title">{_esc(spec.title)}</div></div>
  <div class="layout">
    <div class="dial-box" id="dial-box">
      <div class="dial-bg"></div>
      <svg id="dial-svg" viewBox="-310 -310 620 620">
        {"".join(ticks)}
        <circle r="205" fill="none" stroke="rgba(255,255,255,0.12)" stroke-width="10" />
        <circle id="dial-arc" r="205" fill="none" stroke="{accent}"
          stroke-width="12" stroke-linecap="round" transform="rotate(-90)" />
        <g id="dial-tip" transform="rotate(0) translate(0,-205)">
          <circle r="9" fill="#FFFFFF" stroke="{accent}" stroke-width="4" />
        </g>
      </svg>
      <div class="dial-center">
        <div class="dial-kicker">{_esc(hero.label.title())}</div>
        <div class="dial-num" id="dial-num">0{hero_suffix}</div>
      </div>
    </div>
    <div class="metrics">{"".join(rows_html)}</div>
  </div>
</div>
<script>
const hdr = document.getElementById("hdr");
const dialBox = document.getElementById("dial-box");
const arc = document.getElementById("dial-arc");
const tip = document.getElementById("dial-tip");
const dialNum = document.getElementById("dial-num");
const ticks = Array.from(document.querySelectorAll(".dial-tick"));
const C = 2 * Math.PI * 205;
arc.style.strokeDasharray = C;
arc.style.strokeDashoffset = C;
const HERO_TARGET = {hero_val:.2f};
const HERO_SUFFIX = {json.dumps(hero_suffix)};
const ROW_COUNT = {len(items)};

function clamp(v, lo, hi) {{ return Math.max(lo, Math.min(hi, v)); }}
function power4Out(x) {{ const c = clamp(x, 0, 1); return 1 - Math.pow(1 - c, 4); }}
function expoOut(x) {{ const c = clamp(x, 0, 1); return c >= 1 ? 1 : 1 - Math.pow(2, -10 * c); }}
function backOut(x, s = 1.55) {{ const c = clamp(x, 0, 1) - 1; return 1 + c * c * ((s + 1) * c + s); }}

function setFrame(p) {{
  const f = clamp(p, 0, 1);

  // Header waterfall settle.
  const hp = power4Out(clamp(f / 0.16, 0, 1));
  hdr.style.opacity = hp.toFixed(3);
  hdr.style.transform = `translateY(${{((1 - hp) * 24).toFixed(1)}}px)`;

  // Matte-black dial spring settle (0.90 -> 1.0 with backOut).
  const db = backOut(clamp(f / 0.22, 0, 1), 1.55);
  dialBox.style.transform = `scale(${{(0.90 + 0.10 * db).toFixed(4)}})`;

  // Radial crimson arc sweep (expoOut) + leading needle tip + live tick illumination.
  const dp = expoOut(clamp((f - 0.08) / 0.56, 0, 1));
  const cur = HERO_TARGET * dp;
  const sweepDeg = (cur / 100) * 360;
  arc.style.strokeDashoffset = (C * (1 - (cur / 100))).toFixed(1);
  tip.setAttribute("transform", `rotate(${{sweepDeg.toFixed(2)}}) translate(0,-205)`);
  tip.style.opacity = dp > 0.01 ? "1" : "0";
  dialNum.textContent = Math.round(cur) + HERO_SUFFIX;

  // Brief tactile lock-in pulse once the hero number settles (causal arrival, not idle loop).
  const lockP = clamp((f - 0.60) / 0.16, 0, 1);
  const pop = lockP > 0 && lockP < 1 ? 1 + 0.055 * Math.sin(lockP * Math.PI) : 1;
  dialNum.style.transform = `scale(${{pop.toFixed(4)}})`;

  ticks.forEach((tk) => {{
    const deg = parseFloat(tk.getAttribute("data-deg") || "0");
    if (deg <= sweepDeg && dp > 0.02) {{
      tk.setAttribute("stroke", "#C91D2B");
    }} else {{
      const major = deg % 45 === 0;
      tk.setAttribute("stroke", `rgba(255,255,255,${{major ? 0.65 : 0.22}})`);
    }}
  }});

  // Causal staggered cards: card springs in first, then bar sweeps immediately after.
  for (let i = 0; i < ROW_COUNT; i++) {{
    const row = document.getElementById("row-" + i);
    const bar = document.getElementById("bar-" + i);
    const raw = clamp((f - 0.04 - i * 0.08) / 0.18, 0, 1);
    const sp = backOut(raw, 1.38);
    row.style.opacity = clamp(raw / 0.35, 0, 1).toFixed(3);
    row.style.transform = `translateX(${{((1 - sp) * 42).toFixed(1)}}px)`;
    const bp = power4Out(clamp((f - 0.10 - i * 0.08) / 0.24, 0, 1));
    bar.style.width = (parseFloat(bar.getAttribute("data-pct") || "50") * bp).toFixed(1) + "%";
  }}
}}

window.__setFrame = setFrame;
window.__timelines = {{
  main: {{
    paused: true,
    progress: (p) => {{ if (typeof p === "number") setFrame(p); }},
  }},
}};
setFrame(0);
</script>
</body>
</html>"""


def build_motion_html(spec: MotionGraphicSpec, image_cache_dir: Path | None = None) -> str:
    """Build deterministic 1080p V11 HyperFrames hux-grade HTML5/SVG motion graphic."""
    if spec.template == "custom_html" and spec.html_path:
        p = Path(spec.html_path)
        if p.exists():
            return p.read_text(encoding="utf-8")
    if spec.template == "annotated_scene":
        it = spec.items[0] if spec.items else None
        img_path = Path(it.image_url) if (it and it.image_url and Path(it.image_url).exists()) else Path("")
        return build_annotated_scene_html(
            image_path=img_path,
            label=spec.title,
            sublabel=spec.subtitle,
            variant="corner_brackets",
            motion="push_in",
        )
    if spec.template == "doc_highlight":
        return _build_hux_quote_html(spec)
    if spec.template in {"data_cascade", "chart_bar"}:
        return _build_hux_dial_html(spec)
    if spec.template == "lab_schematic":
        return build_lab_schematic_html(spec)
    if spec.template == "rigged_slips":
        return build_rigged_slips_html(spec)
    if spec.template == "shock_switchboard":
        return build_shock_switchboard_html(spec)
    if spec.template == "tape_waveform":
        return build_tape_waveform_html(spec)
    if spec.template == "newspaper_clip":
        return build_newspaper_clip_html(spec)
    if spec.template == "obedience_grid":
        return build_obedience_grid_html(spec)
    image_map: dict[int, str] = {}
    for idx, it in enumerate(spec.items[:5]):
        if it.image_url:
            uri = _fetch_image_data_uri(it.image_url, cache_dir=image_cache_dir)
            if uri:
                image_map[idx] = uri
    return _build_hux_timeline_html(spec, image_map)


def _render_pillow_fallback(spec: MotionGraphicSpec, duration: float, out_mp4: Path) -> Path:
    """Clean architectural graph-paper Pillow fallback when Playwright is unavailable (e.g., local unit tests)."""
    img = Image.new("RGB", (W, H), (239, 239, 235))
    draw = ImageDraw.Draw(img)
    for x in range(0, W, 44):
        draw.line([(x, 0), (x, H)], fill=(224, 224, 218), width=1)
    for y in range(0, H, 44):
        draw.line([(0, y), (W, y)], fill=(224, 224, 218), width=1)
    try:
        font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 52)
        font_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
        font_body = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 24)
    except Exception:
        font_title = font_sub = font_body = ImageFont.load_default()
    draw.text((96, 64), (spec.subtitle or "").upper(), fill=(201, 29, 43), font=font_sub)
    draw.text((96, 102), spec.title or "", fill=(20, 21, 24), font=font_title)
    y = 240
    for it in spec.items[:4]:
        draw.rounded_rectangle([96, y, W - 96, y + 150], radius=18, fill=(255, 255, 255), outline=(215, 215, 210))
        draw.text((132, y + 24), f"{it.label}  —  {it.value}", fill=(20, 21, 24), font=font_sub)
        draw.text((132, y + 72), (it.detail or "")[:110], fill=(78, 82, 92), font=font_body)
        y += 176
    png_path = out_mp4.with_suffix(".fallback.png")
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    img.save(png_path, format="PNG")
    cmd = [
        "ffmpeg", "-y", "-loop", "1", "-i", str(png_path),
        "-t", f"{max(0.5, duration):.3f}", "-r", str(OUT_FPS),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", str(out_mp4),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    png_path.unlink(missing_ok=True)
    return out_mp4


def render_motion_graphic_mp4(
    spec: MotionGraphicSpec,
    out_mp4: Path,
    duration: float,
    work_dir: Path | None = None,
    tag: str = "mg",
) -> tuple[Path, bool]:
    """Render a 1080p V11 HyperFrames motion graphic via fast JPEG-pipe Playwright + FFmpeg."""
    dur = max(0.8, float(duration))
    is_light = spec.template != "annotated_scene"
    cache_dir = (work_dir or out_mp4.parent) / "mg_cache"
    html_doc = build_motion_html(spec, image_cache_dir=cache_dir)
    if not html_doc:
        return _render_pillow_fallback(spec, dur, out_mp4), is_light
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        return _render_pillow_fallback(spec, dur, out_mp4), is_light
    fps = int(spec.fps or OUT_FPS)
    total_frames = max(2, int(round(dur * fps)))
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    tmp_html = (work_dir or out_mp4.parent) / f"{tag}_mg.html"
    tmp_html.write_text(html_doc, encoding="utf-8")
    ff_cmd = [
        "ffmpeg", "-y", "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(fps),
        "-i", "-", "-r", str(OUT_FPS), "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-crf", "19", "-preset", "veryfast", str(out_mp4),
    ]
    try:
        proc = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        assert proc.stdin is not None
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": W, "height": H})
            page.goto(tmp_html.resolve().as_uri(), wait_until="load")
            for idx in range(total_frames):
                prog = idx / max(1, total_frames - 1)
                page.evaluate(f"window.__setFrame({prog:.6f})")
                proc.stdin.write(page.screenshot(type="jpeg", quality=92))
            browser.close()
        proc.stdin.close()
        ret = proc.wait(timeout=120)
        tmp_html.unlink(missing_ok=True)
        if ret == 0 and out_mp4.exists() and out_mp4.stat().st_size > 10_000:
            return out_mp4, is_light
    except Exception as exc:
        print(f"[motion] Playwright render fallback ({exc})", flush=True)
    tmp_html.unlink(missing_ok=True)
    return _render_pillow_fallback(spec, dur, out_mp4), is_light
