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
    """V10 hux-grade architectural graph-paper canvas with sweeping crimson SVG curve and tactile white cards."""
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
            f'<div class="card-top"><span class="card-step">{_esc(s["year"])}</span>{stamp_block}</div>'
            f'{img_block}'
            f'<div class="card-label">{_esc(s["label"])}</div>'
            f'<div class="card-value">{_esc(s["value"])}</div>'
            f'<div class="card-detail">{_esc(s["detail"])}</div>'
            f'</div>'
        )
        nodes_html.append(
            f'<g class="node" id="node-{s["idx"]}" transform="translate({s["node_x"]},{s["node_y"]})">'
            f'<circle class="node-halo" r="22" /><circle class="node-dot" r="10" />'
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
  html, body {{ width: {W}px; height: {H}px; overflow: hidden; background: #EFEFEB; font-family: "Inter", "Liberation Sans", "DejaVu Sans", sans-serif; color: #141518; -webkit-font-smoothing: antialiased; }}
  #viewport {{ position: relative; width: {W}px; height: {H}px; overflow: hidden; background: radial-gradient(ellipse 90% 80% at 50% 45%, rgba(255,255,255,0.68) 0%, rgba(226,226,220,0.45) 100%), #EFEFEB; }}
  #stage {{ position: absolute; left: 0; top: 0; width: {stage_w}px; height: {H}px; transform-origin: 0 0; background-image: linear-gradient(to right, rgba(24,26,32,0.065) 1px, transparent 1px), linear-gradient(to bottom, rgba(24,26,32,0.065) 1px, transparent 1px); background-size: 44px 44px; }}
  .header {{ position: fixed; left: 86px; top: 56px; z-index: 40; display: flex; flex-direction: column; gap: 6px; }}
  .sub {{ font-size: 15px; font-weight: 700; letter-spacing: 0.22em; color: {accent}; text-transform: uppercase; }}
  .title {{ font-family: "EB Garamond", "Georgia", serif; font-size: 52px; font-weight: 700; letter-spacing: -0.015em; color: #141518; line-height: 1.04; }}
  svg#curve-layer {{ position: absolute; left: 0; top: 0; width: {stage_w}px; height: {H}px; pointer-events: none; overflow: visible; }}
  .curve-shadow {{ fill: none; stroke: rgba(20,20,26,0.12); stroke-width: 10; stroke-linecap: round; filter: blur(4px); }}
  .curve-base {{ fill: none; stroke: rgba(20,20,26,0.14); stroke-width: 5; stroke-linecap: round; stroke-dasharray: 10 10; }}
  .curve-active {{ fill: none; stroke: {accent}; stroke-width: 7; stroke-linecap: round; }}
  .node-halo {{ fill: {accent}; opacity: 0.0; }}
  .node-dot {{ fill: #FFFFFF; stroke: {accent}; stroke-width: 4.5; }}
  .node-stem {{ stroke: rgba(20,20,26,0.16); stroke-width: 2; stroke-dasharray: 5 5; }}
  .card {{ position: absolute; width: 500px; background: #FFFFFF; border-radius: 22px; border: 1px solid rgba(20,22,28,0.08); padding: 28px 32px 30px 32px; box-shadow: 0 26px 56px rgba(15,16,22,0.13), 0 6px 16px rgba(15,16,22,0.07); opacity: 0; transform: translateY(34px) scale(0.95); }}
  .card.is-accent {{ background: #14161B; color: #F6F5F0; border: 1px solid rgba(201,29,43,0.45); box-shadow: 0 30px 64px rgba(15,16,22,0.28), 0 8px 20px rgba(201,29,43,0.16); }}
  .card-top {{ display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px; }}
  .card-step {{ font-size: 14px; font-weight: 800; letter-spacing: 0.16em; color: {accent}; text-transform: uppercase; }}
  .card-pill {{ font-size: 12px; font-weight: 800; letter-spacing: 0.14em; padding: 5px 11px; border-radius: 999px; background: {accent}; color: #FFFFFF; text-transform: uppercase; }}
  .card-photo {{ width: 100%; height: 162px; border-radius: 14px; overflow: hidden; margin-bottom: 16px; background: #E4E4DE; }}
  .card-photo img {{ width: 100%; height: 100%; object-fit: cover; object-position: center 22%; filter: grayscale(100%) contrast(1.12); }}
  .card-label {{ font-size: 13px; font-weight: 700; letter-spacing: 0.14em; color: #6B6E78; text-transform: uppercase; margin-bottom: 6px; }}
  .card.is-accent .card-label {{ color: #A6AAB5; }}
  .card-value {{ font-family: "EB Garamond", "Georgia", serif; font-size: 40px; font-weight: 700; line-height: 1.08; color: #141518; margin-bottom: 10px; }}
  .card.is-accent .card-value {{ color: #FFFFFF; }}
  .card-detail {{ font-size: 18px; line-height: 1.46; color: #4A4D57; }}
  .card.is-accent .card-detail {{ color: #D2D5DE; }}
</style>
</head>
<body>
<div id="viewport">
  <div class="header"><div class="sub">{_esc(spec.subtitle)}</div><div class="title">{_esc(spec.title)}</div></div>
  <div id="stage">
    <svg id="curve-layer" viewBox="0 0 {stage_w} {H}">
      <path class="curve-shadow" d="{path_d}" /><path class="curve-base" d="{path_d}" /><path id="curve-active" class="curve-active" d="{path_d}" />
      {"".join(nodes_html)}
    </svg>
    {"".join(cards_html)}
  </div>
</div>
<script>
const STATIONS = {stations_json};
const stage = document.getElementById("stage");
const curve = document.getElementById("curve-active");
const pathLen = curve.getTotalLength();
curve.style.strokeDasharray = pathLen;
curve.style.strokeDashoffset = pathLen;
function clamp(v, lo, hi) {{ return Math.max(lo, Math.min(hi, v)); }}
function easeOutCubic(x) {{ return 1 - Math.pow(1 - x, 3); }}
function easeInOutCubic(x) {{ return x < 0.5 ? 4*x*x*x : 1 - Math.pow(-2*x + 2, 3)/2; }}
window.__setFrame = function(p) {{
  const n = STATIONS.length;
  const f = clamp(p, 0, 1);
  const firstX = STATIONS[0].cx;
  const lastX = STATIONS[n - 1].cx;
  const panP = easeInOutCubic(clamp((f - 0.06) / 0.86, 0, 1));
  const focusX = firstX + (lastX - firstX) * panP;
  const camX = Math.min(0, Math.max({W - stage_w}, ({W} * 0.5) - focusX));
  const zoom = 1.0 + 0.025 * Math.sin(f * Math.PI);
  stage.style.transform = `translate3d(${{camX.toFixed(1)}}px, 0px, 0) scale(${{zoom.toFixed(4)}})`;
  const drawP = easeInOutCubic(clamp(f / 0.94, 0, 1));
  curve.style.strokeDashoffset = (pathLen * (1 - drawP)).toFixed(1);
  for (let i = 0; i < n; i++) {{
    const card = document.getElementById("card-" + i);
    const node = document.getElementById("node-" + i);
    const trigger = (i / Math.max(1, n)) * 0.78;
    const lp = easeOutCubic(clamp((f - trigger) / 0.16, 0, 1));
    card.style.opacity = lp.toFixed(3);
    card.style.transform = `translate3d(0, ${{((1 - lp) * 36).toFixed(1)}}px, 0) scale(${{(0.94 + 0.06 * lp).toFixed(4)}})`;
    if (node) {{
      const halo = node.querySelector(".node-halo");
      const active = clamp(1 - Math.abs(STATIONS[i].cx - focusX) / 420, 0, 1);
      if (halo) halo.style.opacity = (active * 0.24).toFixed(3);
    }}
  }}
}};
window.__setFrame(0);
</script>
</body>
</html>"""


def _build_hux_quote_html(spec: MotionGraphicSpec) -> str:
    """V10 hux-grade editorial cream paper quote with animated crimson highlight bar wipe."""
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
  html, body {{ width: {W}px; height: {H}px; overflow: hidden; background: #F4F3EE; color: #141518; font-family: "EB Garamond", "Georgia", serif; -webkit-font-smoothing: antialiased; }}
  .top-band {{ position: absolute; top: 0; left: 0; right: 0; height: 96px; background: linear-gradient(180deg, #4A070D 0%, #1F0306 100%); box-shadow: 0 12px 32px rgba(20,4,6,0.22); }}
  .wrap {{ position: absolute; inset: 96px 150px 80px 150px; display: flex; flex-direction: column; justify-content: center; }}
  .attrib {{ font-size: 30px; font-style: italic; font-weight: 600; color: {accent}; margin-bottom: 34px; opacity: 0; transform: translateY(14px); }}
  .quote {{ font-size: 62px; font-weight: 600; line-height: 1.36; color: #16171C; opacity: 0; transform: translateY(18px); }}
  .hl-wrap {{ position: relative; display: inline-block; padding: 2px 14px 4px 14px; margin: 0 2px; }}
  .hl-bg {{ position: absolute; inset: 4px 0 2px 0; background: {accent}; border-radius: 6px; transform-origin: left center; transform: scaleX(0); z-index: 1; }}
  .hl-txt {{ position: relative; z-index: 2; font-style: italic; color: #16171C; }}
</style>
</head>
<body>
  <div class="top-band"></div>
  <div class="wrap"><div class="attrib" id="attrib">{_esc(attrib)}</div><div class="quote" id="quote">{escaped}</div></div>
<script>
const attrib = document.getElementById("attrib");
const quote = document.getElementById("quote");
const hlBg = document.getElementById("hl-bg");
const hlTxt = document.getElementById("hl-txt");
function clamp(v, lo, hi) {{ return Math.max(lo, Math.min(hi, v)); }}
function easeOut(x) {{ return 1 - Math.pow(1 - x, 3); }}
window.__setFrame = function(p) {{
  const f = clamp(p, 0, 1);
  const aP = easeOut(clamp(f / 0.18, 0, 1));
  attrib.style.opacity = aP.toFixed(3);
  attrib.style.transform = `translateY(${{((1 - aP) * 14).toFixed(1)}}px)`;
  const qP = easeOut(clamp((f - 0.10) / 0.28, 0, 1));
  quote.style.opacity = qP.toFixed(3);
  quote.style.transform = `translateY(${{((1 - qP) * 18).toFixed(1)}}px)`;
  if (hlBg && hlTxt) {{
    const hP = easeOut(clamp((f - 0.44) / 0.28, 0, 1));
    hlBg.style.transform = `scaleX(${{hP.toFixed(4)}})`;
    hlTxt.style.color = hP > 0.35 ? "#FFFFFF" : "#16171C";
  }}
}};
window.__setFrame(0);
</script>
</body>
</html>"""


def _build_hux_dial_html(spec: MotionGraphicSpec) -> str:
    """V10 hux-grade architectural graph-paper canvas with matte-black circular dial and crimson arc."""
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
            f'<line x1="0" y1="-{r1}" x2="0" y2="-254" '
            f'stroke="rgba(255,255,255,{0.65 if major else 0.22})" '
            f'stroke-width="{3 if major else 1.5}" transform="rotate({deg})" />'
        )
    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ width: {W}px; height: {H}px; overflow: hidden; background: #EFEFEB; font-family: "Inter", "Liberation Sans", "DejaVu Sans", sans-serif; color: #141518; -webkit-font-smoothing: antialiased; }}
  #bg {{ position: relative; width: {W}px; height: {H}px; background-color: #EFEFEB; background-image: linear-gradient(to right, rgba(24,26,32,0.065) 1px, transparent 1px), linear-gradient(to bottom, rgba(24,26,32,0.065) 1px, transparent 1px); background-size: 44px 44px; }}
  .header {{ position: absolute; left: 96px; top: 64px; }}
  .sub {{ font-size: 15px; font-weight: 700; letter-spacing: 0.22em; color: {accent}; text-transform: uppercase; margin-bottom: 6px; }}
  .title {{ font-family: "EB Garamond", "Georgia", serif; font-size: 54px; font-weight: 700; color: #141518; }}
  .layout {{ position: absolute; left: 96px; right: 96px; top: 220px; bottom: 84px; display: flex; align-items: center; justify-content: space-between; gap: 84px; }}
  .dial-box {{ position: relative; width: 620px; height: 620px; flex-shrink: 0; display: flex; align-items: center; justify-content: center; }}
  .dial-bg {{ position: absolute; width: 580px; height: 580px; border-radius: 50%; background: radial-gradient(circle at 35% 30%, #1F222A 0%, #0D0E12 100%); box-shadow: 0 36px 80px rgba(15,16,22,0.34), 0 8px 22px rgba(15,16,22,0.18); }}
  svg#dial-svg {{ position: relative; z-index: 2; width: 620px; height: 620px; }}
  .dial-center {{ position: absolute; z-index: 3; text-align: center; color: #FFFFFF; }}
  .dial-kicker {{ font-family: "EB Garamond", "Georgia", serif; font-size: 26px; font-style: italic; color: #B8BDC9; margin-bottom: 4px; }}
  .dial-num {{ font-size: 126px; font-weight: 900; letter-spacing: -0.04em; line-height: 0.96; font-variant-numeric: tabular-nums; }}
  .metrics {{ flex: 1; display: flex; flex-direction: column; gap: 26px; }}
  .metric-card {{ background: #FFFFFF; border-radius: 20px; padding: 26px 30px; border: 1px solid rgba(20,22,28,0.08); box-shadow: 0 18px 40px rgba(15,16,22,0.10); opacity: 0; transform: translateX(30px); }}
  .metric-card.is-hi {{ background: #14161B; color: #FFFFFF; border: 1px solid rgba(201,29,43,0.45); box-shadow: 0 24px 52px rgba(15,16,22,0.26); }}
  .m-top {{ display: flex; align-items: baseline; justify-content: space-between; margin-bottom: 12px; }}
  .m-label {{ font-size: 15px; font-weight: 800; letter-spacing: 0.16em; color: #6B6E78; text-transform: uppercase; }}
  .metric-card.is-hi .m-label {{ color: #D8747C; }}
  .m-val {{ font-size: 38px; font-weight: 900; letter-spacing: -0.02em; font-variant-numeric: tabular-nums; }}
  .m-bar-bg {{ width: 100%; height: 9px; border-radius: 999px; background: rgba(20,22,28,0.09); overflow: hidden; margin-bottom: 12px; }}
  .metric-card.is-hi .m-bar-bg {{ background: rgba(255,255,255,0.14); }}
  .m-bar-fill {{ height: 100%; width: 0%; border-radius: 999px; background: #2D313B; }}
  .metric-card.is-hi .m-bar-fill {{ background: {accent}; }}
  .m-detail {{ font-size: 17px; line-height: 1.44; color: #545864; }}
  .metric-card.is-hi .m-detail {{ color: #D0D4DE; }}
</style>
</head>
<body>
<div id="bg">
  <div class="header"><div class="sub">{_esc(spec.subtitle)}</div><div class="title">{_esc(spec.title)}</div></div>
  <div class="layout">
    <div class="dial-box">
      <div class="dial-bg"></div>
      <svg id="dial-svg" viewBox="-310 -310 620 620">
        {"".join(ticks)}
        <circle r="205" fill="none" stroke="rgba(255,255,255,0.12)" stroke-width="10" />
        <circle id="dial-arc" r="205" fill="none" stroke="{accent}" stroke-width="12" stroke-linecap="round" transform="rotate(-90)" />
      </svg>
      <div class="dial-center"><div class="dial-kicker">{_esc(hero.label.title())}</div><div class="dial-num" id="dial-num">0{hero_suffix}</div></div>
    </div>
    <div class="metrics">{"".join(rows_html)}</div>
  </div>
</div>
<script>
const arc = document.getElementById("dial-arc");
const dialNum = document.getElementById("dial-num");
const C = 2 * Math.PI * 205;
arc.style.strokeDasharray = C;
arc.style.strokeDashoffset = C;
const HERO_TARGET = {hero_val:.2f};
const HERO_SUFFIX = {json.dumps(hero_suffix)};
const ROW_COUNT = {len(items)};
function clamp(v, lo, hi) {{ return Math.max(lo, Math.min(hi, v)); }}
function easeOutCubic(x) {{ return 1 - Math.pow(1 - x, 3); }}
window.__setFrame = function(p) {{
  const f = clamp(p, 0, 1);
  const dp = easeOutCubic(clamp((f - 0.05) / 0.58, 0, 1));
  const cur = HERO_TARGET * dp;
  arc.style.strokeDashoffset = (C * (1 - (cur / 100))).toFixed(1);
  dialNum.textContent = Math.round(cur) + HERO_SUFFIX;
  for (let i = 0; i < ROW_COUNT; i++) {{
    const row = document.getElementById("row-" + i);
    const bar = document.getElementById("bar-" + i);
    const rp = easeOutCubic(clamp((f - 0.14 - i * 0.14) / 0.24, 0, 1));
    row.style.opacity = rp.toFixed(3);
    row.style.transform = `translateX(${{((1 - rp) * 30).toFixed(1)}}px)`;
    bar.style.width = (parseFloat(bar.getAttribute("data-pct") || "50") * rp).toFixed(1) + "%";
  }}
}};
window.__setFrame(0);
</script>
</body>
</html>"""


def build_motion_html(spec: MotionGraphicSpec, image_cache_dir: Path | None = None) -> str:
    """Build deterministic 1080p V10 hux-grade HTML5/SVG motion graphic controlled by window.__setFrame(p)."""
    if spec.template == "custom_html" and spec.html_path:
        p = Path(spec.html_path)
        if p.exists():
            return p.read_text(encoding="utf-8")
    if spec.template == "doc_highlight":
        return _build_hux_quote_html(spec)
    if spec.template in {"data_cascade", "chart_bar"}:
        return _build_hux_dial_html(spec)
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
    """Render a 1080p V10 hux-grade HTML5/SVG motion graphic via Playwright + FFmpeg rawvideo pipe."""
    dur = max(0.8, float(duration))
    is_light = True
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
        "ffmpeg", "-y", "-f", "image2pipe", "-vcodec", "png", "-framerate", str(fps),
        "-i", "-", "-r", str(OUT_FPS), "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-crf", "19", "-preset", "medium", str(out_mp4),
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
                proc.stdin.write(page.screenshot(type="png"))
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
