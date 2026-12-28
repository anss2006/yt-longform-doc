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
    """V8 Full-Bleed Cinema Sequence (Lemmino / Aperture / James Jani style).

    Zero floating CSS cards, zero Polaroids, zero corkboards, zero pushpins, zero vignette.
    Each item renders as a full-bleed 1920x1080 darkened archival photograph with smooth
    Ken Burns push-in, subtle film grain, and stark editorial cinema typography.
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
    background: #080a0d; color: #f4f1ea;
    font-family: "Inter", "Liberation Sans", "DejaVu Sans", sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  #stage {{ position: relative; width: {W}px; height: {H}px; overflow: hidden; background: #080a0d; }}
  .slide {{
    position: absolute; inset: 0; width: {W}px; height: {H}px;
    opacity: 0; overflow: hidden;
  }}
  .bg-img {{
    position: absolute; inset: -4%; width: 108%; height: 108%;
    object-fit: cover; object-position: center 28%;
    filter: brightness(0.42) contrast(1.16) saturate(0.75);
    transform-origin: center center;
  }}
  .bg-matte {{
    position: absolute; inset: 0;
    background: linear-gradient(135deg, #0b0e14 0%, #11161f 55%, #090b0f 100%);
  }}
  .scrim {{
    position: absolute; inset: 0;
    background: linear-gradient(0deg, rgba(8,10,13,0.88) 0%, rgba(8,10,13,0.34) 48%, rgba(8,10,13,0.52) 100%);
  }}
  .copy {{
    position: absolute; left: 132px; right: 132px; bottom: 136px; z-index: 5;
    max-width: 1280px;
  }}
  .kicker {{
    font-family: "Courier New", monospace;
    font-size: 22px; font-weight: 700; letter-spacing: 0.28em; text-transform: uppercase;
    color: {accent}; margin-bottom: 18px;
  }}
  .rule {{
    height: 3px; width: 0px; background: {accent}; margin-bottom: 26px;
  }}
  .headline {{
    font-family: "EB Garamond", "Georgia", serif;
    font-size: 76px; line-height: 1.06; font-weight: 700; color: #ffffff;
    letter-spacing: -0.01em; margin-bottom: 20px;
    text-shadow: 0 6px 28px rgba(0,0,0,0.65);
  }}
  .detail {{
    font-size: 31px; line-height: 1.48; color: rgba(244,241,234,0.86);
    max-width: 1040px;
  }}
  .hl {{ color: {accent}; font-weight: 600; }}
  #grain {{
    position: absolute; inset: 0; pointer-events: none; z-index: 15; opacity: 0.04;
  }}
</style>
</head>
<body>
  <div id="stage">
    <div id="slides"></div>
    <canvas id="grain" width="480" height="270"></canvas>
  </div>
<script>
const ITEMS = {items_json};
const FALLBACK_TITLE = {json.dumps(spec.title or "")};
const FALLBACK_SUB = {json.dumps(spec.subtitle or "")};
const root = document.getElementById("slides");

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

const slideEls = [];
let lastUri = "";
ITEMS.forEach((it, idx) => {{
  if (it.image_data_uri) lastUri = it.image_data_uri;
  const uri = it.image_data_uri || lastUri;
  const div = document.createElement("div");
  div.className = "slide";
  const bg = uri
    ? `<img class="bg-img" id="bg_${{idx}}" src="${{uri}}" alt="" />`
    : `<div class="bg-matte" id="bg_${{idx}}"></div>`;
  const kicker = esc(it.year_or_time ? `${{it.label}} · ${{it.year_or_time}}` : (it.label || FALLBACK_SUB));
  const head = esc(it.value || FALLBACK_TITLE);
  const det = it.detail ? highlightText(it.detail, it.highlight_phrase) : "";
  div.innerHTML = `${{bg}}<div class="scrim"></div>
    <div class="copy" id="cp_${{idx}}">
      <div class="kicker">${{kicker}}</div>
      <div class="rule" id="rl_${{idx}}"></div>
      <div class="headline">${{head}}</div>
      ${{det ? `<div class="detail">${{det}}</div>` : ""}}
    </div>`;
  root.appendChild(div);
  slideEls.push({{
    el: div,
    bg: document.getElementById("bg_" + idx),
    cp: document.getElementById("cp_" + idx),
    rl: document.getElementById("rl_" + idx),
  }});
}});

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

function easeOutCubic(x) {{
  const c = Math.max(0, Math.min(1, x));
  return 1 - Math.pow(1 - c, 3);
}}

window.__setFrame = function(frameIdx, totalFrames, tSec) {{
  drawGrain(frameIdx + 1);
  const p = totalFrames > 1 ? frameIdx / (totalFrames - 1) : 1;
  const n = Math.max(1, slideEls.length);
  const seg = p * n;
  const activeIdx = Math.min(n - 1, Math.floor(seg));
  const localP = seg - activeIdx;

  slideEls.forEach((s, idx) => {{
    if (idx === activeIdx) {{
      const fadeIn = Math.min(1, localP / 0.14);
      s.el.style.opacity = fadeIn.toFixed(3);
      if (s.bg) {{
        const sc = 1.02 + 0.08 * localP;
        const tx = (idx % 2 === 0 ? -1 : 1) * (14 * localP);
        s.bg.style.transform = `translate3d(${{tx.toFixed(1)}}px, 0, 0) scale(${{sc.toFixed(4)}})`;
      }}
      const rev = easeOutCubic(Math.min(1, localP / 0.30));
      s.cp.style.opacity = rev.toFixed(3);
      s.cp.style.transform = `translateY(${{((1 - rev) * 28).toFixed(1)}}px)`;
      s.rl.style.width = (rev * 120).toFixed(1) + "px";
    }} else {{
      s.el.style.opacity = "0";
    }}
  }});
}};
</script>
</body>
</html>"""


def _build_data_cascade_html(spec: MotionGraphicSpec, items_data: list[dict]) -> str:
    """V8 Stark Kinetic Counter (Lemmino / Aperture style).

    Zero boxes, zero progress bars, zero glowing AI dots, zero vignette.
    One monumental centered serif metric with animated count-up, expanding gold hairline,
    and clean editorial context line on matte obsidian charcoal.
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
  .rule {{
    height: 3px; width: 0px; background: {accent}; margin-bottom: 36px;
  }}
  .headline {{
    font-family: "EB Garamond", "Georgia", serif;
    font-size: 52px; line-height: 1.15; color: #f5f2ea; font-weight: 600;
    margin-bottom: 18px; max-width: 1200px;
  }}
  .sub {{
    font-size: 28px; line-height: 1.5; color: rgba(245,242,234,0.74);
    max-width: 1020px;
  }}
</style>
</head>
<body>
  <div id="stage">
    <div class="kicker" id="kicker">{_esc(spec.subtitle or "HISTORICAL RECORD")}</div>
    <div class="counter" id="counter">0</div>
    <div class="rule" id="rule"></div>
    <div class="headline" id="headline">{_esc(spec.title)}</div>
    <div class="sub" id="sub"></div>
  </div>
<script>
const ITEMS = {items_json};
const counterEl = document.getElementById("counter");
const ruleEl = document.getElementById("rule");
const subEl = document.getElementById("sub");
const headlineEl = document.getElementById("headline");

const primary = ITEMS[0] || {{ label: "METRIC", value: "27", detail: "" }};
const rawStr = String(primary.value || "27");
const rawNum = parseFloat(rawStr.replace(/[^0-9.]/g, "")) || 27;
const prefix = rawStr.startsWith("$") ? "$" : "";
const suffix = rawStr.endsWith("M") ? "M" : (rawStr.endsWith("%") ? "%" : (rawStr.endsWith("K") ? "K" : ""));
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
  const countP = easeOutExpo(Math.min(1, p / 0.52));
  const curVal = Math.round(rawNum * countP);

  if (p > 0.68 && stampFinal) {{
    counterEl.textContent = stampFinal;
  }} else if (/[0-9]/.test(rawStr)) {{
    counterEl.textContent = prefix + curVal.toLocaleString("en-US") + suffix;
  }} else {{
    counterEl.textContent = rawStr;
  }}

  const rp = easeOutCubic(Math.min(1, p / 0.36));
  ruleEl.style.width = (rp * 180).toFixed(1) + "px";
  const tp = easeOutCubic(Math.min(1, Math.max(0, (p - 0.10) / 0.30)));
  headlineEl.style.opacity = tp.toFixed(3);
  subEl.style.opacity = tp.toFixed(3);
  subEl.textContent = (p > 0.68 && ITEMS[1] && ITEMS[1].detail) ? ITEMS[1].detail : (primary.detail || "");
}};
</script>
</body>
</html>"""


def _build_doc_highlight_html(spec: MotionGraphicSpec, items_data: list[dict]) -> str:
    """V8 Full-Bleed Declassified Quote / Cable (zero floating paper card, zero vignette)."""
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
    <div class="meta">{_esc(spec.subtitle or "ARCHIVAL CABLE")}</div>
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
    bg = (8, 10, 13)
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
