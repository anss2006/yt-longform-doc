from __future__ import annotations

import html
import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from src.schema import MotionGraphicSpec

W, H = 1920, 1080
OUT_FPS = 30


def _esc(text: str) -> str:
    return html.escape(text or "", quote=True)


def build_motion_html(spec: MotionGraphicSpec) -> str:
    """Build a self-contained 1920x1080 deterministic HTML/CSS/SVG editorial motion graphic.

    Every template exposes `window.__setFrame(frameIdx, totalFrames, tSec)` so Playwright
    steps animation deterministically frame-by-frame with zero dropped frames or timing jitter.
    """
    if spec.template == "custom_html" and spec.html_path:
        p = Path(spec.html_path)
        if p.exists():
            return p.read_text(encoding="utf-8")

    is_paper = spec.theme == "editorial_paper"
    bg = "#F4F0E6" if is_paper else "#12151B"
    fg = "#191B1F" if is_paper else "#F2EFE8"
    muted = "#5A5D66" if is_paper else "#9AA1AE"
    surface = "#EAE3D3" if is_paper else "#1B2029"
    border = "rgba(25,27,31,0.14)" if is_paper else "rgba(242,239,232,0.14)"
    accent = spec.accent_hex or "#C9A24D"
    items_json = json.dumps([it.model_dump() for it in spec.items])

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {W}px; height: {H}px; overflow: hidden;
    background: {bg}; color: {fg};
    font-family: "Inter", "Liberation Sans", "DejaVu Sans", sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  .stage {{
    position: relative; width: {W}px; height: {H}px;
    padding: 96px 128px 140px 128px;
    display: flex; flex-direction: column; justify-content: center;
    background-image: radial-gradient(circle at 18% 15%, rgba(201,162,77,0.08), transparent 45%),
                      radial-gradient(circle at 82% 85%, rgba(0,0,0,0.08), transparent 55%);
  }}
  .kicker {{
    font-size: 22px; letter-spacing: 0.16em; text-transform: uppercase;
    color: {accent}; font-weight: 600; margin-bottom: 18px;
    opacity: 0; transform: translateY(14px);
  }}
  .title {{
    font-family: "EB Garamond", "Georgia", serif;
    font-size: 74px; line-height: 1.06; font-weight: 500;
    max-width: 1480px; margin-bottom: 22px;
    opacity: 0; transform: translateY(18px);
  }}
  .rule {{
    height: 3px; width: 0px; background: {accent}; margin-bottom: 54px;
  }}
  .timeline {{
    display: flex; gap: 36px; align-items: stretch; position: relative;
  }}
  .t-card {{
    flex: 1; background: {surface}; border: 1px solid {border};
    border-top: 4px solid {accent}; padding: 34px 32px;
    opacity: 0; transform: translateY(28px);
  }}
  .t-label {{
    font-size: 22px; letter-spacing: 0.10em; text-transform: uppercase;
    color: {accent}; font-weight: 700; margin-bottom: 14px;
  }}
  .t-val {{
    font-family: "EB Garamond", "Georgia", serif;
    font-size: 56px; line-height: 1.05; margin-bottom: 12px;
  }}
  .t-detail {{ font-size: 24px; line-height: 1.4; color: {muted}; }}
  .bars {{ display: flex; flex-direction: column; gap: 30px; max-width: 1520px; }}
  .bar-row {{ opacity: 0; transform: translateX(-18px); }}
  .bar-head {{
    display: flex; justify-content: space-between; font-size: 28px;
    margin-bottom: 12px; font-weight: 500;
  }}
  .bar-track {{
    width: 100%; height: 28px; background: {surface};
    border: 1px solid {border}; overflow: hidden;
  }}
  .bar-fill {{ height: 100%; width: 0%; background: {accent}; }}
  .collage {{
    display: grid; grid-template-columns: repeat(2, 1fr); gap: 34px; max-width: 1520px;
  }}
  .c-note {{
    background: {surface}; border: 1px solid {border};
    padding: 36px 40px; box-shadow: 0 20px 44px rgba(0,0,0,0.16);
    opacity: 0; transform: translateY(24px) rotate(-0.6deg);
  }}
  .c-note.accent {{ border-left: 6px solid {accent}; transform: translateY(24px) rotate(0.4deg); }}
</style>
</head>
<body>
  <div class="stage" id="stage">
    <div class="kicker" id="kicker">{_esc(spec.subtitle)}</div>
    <div class="title" id="title">{_esc(spec.title)}</div>
    <div class="rule" id="rule"></div>
    <div id="content"></div>
  </div>
<script>
const TEMPLATE = {json.dumps(spec.template)};
const ITEMS = {items_json};
const content = document.getElementById("content");

function easeOutCubic(x) {{
  const c = Math.max(0, Math.min(1, x));
  return 1 - Math.pow(1 - c, 3);
}}

if (TEMPLATE === "chart_bar") {{
  const wrap = document.createElement("div");
  wrap.className = "bars";
  ITEMS.forEach((it, idx) => {{
    const row = document.createElement("div");
    row.className = "bar-row";
    row.id = "item_" + idx;
    const pct = Math.max(4, Math.min(100, Number(it.numeric_value || 50)));
    row.innerHTML = `<div class="bar-head"><span>${{it.label}}</span><span>${{it.value}}</span></div>
      <div class="bar-track"><div class="bar-fill" id="fill_${{idx}}" data-pct="${{pct}}"></div></div>`;
    wrap.appendChild(row);
  }});
  content.appendChild(wrap);
}} else if (TEMPLATE === "callout_collage") {{
  const wrap = document.createElement("div");
  wrap.className = "collage";
  ITEMS.forEach((it, idx) => {{
    const card = document.createElement("div");
    card.className = "c-note" + (it.accent ? " accent" : "");
    card.id = "item_" + idx;
    card.innerHTML = `<div class="t-label">${{it.label}}</div>
      <div class="t-val">${{it.value}}</div>
      <div class="t-detail">${{it.detail || ""}}</div>`;
    wrap.appendChild(card);
  }});
  content.appendChild(wrap);
}} else {{
  const wrap = document.createElement("div");
  wrap.className = "timeline";
  ITEMS.forEach((it, idx) => {{
    const card = document.createElement("div");
    card.className = "t-card";
    card.id = "item_" + idx;
    card.innerHTML = `<div class="t-label">${{it.label}}</div>
      <div class="t-val">${{it.value}}</div>
      <div class="t-detail">${{it.detail || ""}}</div>`;
    wrap.appendChild(card);
  }});
  content.appendChild(wrap);
}}

window.__setFrame = function(frameIdx, totalFrames, tSec) {{
  const p = totalFrames > 1 ? frameIdx / (totalFrames - 1) : 1;
  const k = easeOutCubic(tSec / 0.35);
  const kicker = document.getElementById("kicker");
  const title = document.getElementById("title");
  const rule = document.getElementById("rule");
  const stage = document.getElementById("stage");

  stage.style.transform = `scale(${{(1.0 + 0.025 * p).toFixed(4)}})`;
  kicker.style.opacity = k;
  kicker.style.transform = `translateY(${{(14 * (1 - k)).toFixed(1)}}px)`;
  const ti = easeOutCubic((tSec - 0.08) / 0.42);
  title.style.opacity = ti;
  title.style.transform = `translateY(${{(18 * (1 - ti)).toFixed(1)}}px)`;
  rule.style.width = `${{(220 * easeOutCubic((tSec - 0.18) / 0.45)).toFixed(1)}}px`;

  ITEMS.forEach((it, idx) => {{
    const el = document.getElementById("item_" + idx);
    if (!el) return;
    const startT = 0.28 + idx * 0.28;
    const e = easeOutCubic((tSec - startT) / 0.42);
    el.style.opacity = e;
    if (TEMPLATE === "chart_bar") {{
      el.style.transform = `translateX(${{(-18 * (1 - e)).toFixed(1)}}px)`;
      const fill = document.getElementById("fill_" + idx);
      if (fill) {{
        const pct = Number(fill.dataset.pct || 50);
        fill.style.width = `${{(pct * easeOutCubic((tSec - startT - 0.08) / 0.65)).toFixed(2)}}%`;
      }}
    }} else {{
      el.style.transform = `translateY(${{(26 * (1 - e)).toFixed(1)}}px)`;
    }}
  }});
}};
</script>
</body>
</html>
"""


def _render_fallback_png(spec: MotionGraphicSpec, out_png: Path) -> Path:
    """Clean Pillow editorial fallback when Playwright/Chromium is not available."""
    is_paper = spec.theme == "editorial_paper"
    bg = (244, 240, 230) if is_paper else (18, 21, 27)
    fg = (25, 27, 31) if is_paper else (242, 239, 232)
    accent = (201, 162, 77)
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
        d.text((128, y), line, fill=fg, font=font_sm)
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
    """Render a MotionGraphicSpec to 1920x1080 30fps H.264 MP4 via Playwright + FFmpeg.

    Returns (out_mp4, is_light_bg). Falls back cleanly to Pillow + FFmpeg if Playwright
    is not installed in the current environment.
    """
    is_light = spec.theme == "editorial_paper"
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    render_fps = 12 if spec.fps == 12 else OUT_FPS
    n_frames = max(1, int(round(duration * render_fps)))
    exact_dur = max(0.25, duration)

    html_str = build_motion_html(spec)
    html_file = work_dir / f"{tag}_motion.html"
    html_file.parent.mkdir(parents=True, exist_ok=True)
    html_file.write_text(html_str, encoding="utf-8")

    try:
        from playwright.sync_api import sync_playwright

        ff_cmd = [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "image2pipe",
            "-vcodec",
            "png",
            "-r",
            str(render_fps),
            "-i",
            "-",
            "-r",
            str(OUT_FPS),
            "-t",
            f"{exact_dur:.4f}",
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "19",
            "-pix_fmt",
            "yuv420p",
            "-video_track_timescale",
            "15360",
            str(out_mp4),
        ]
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": W, "height": H})
            page.goto(html_file.resolve().as_uri(), wait_until="load")
            proc = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE)
            assert proc.stdin is not None
            try:
                for i in range(n_frames):
                    t_sec = i / float(render_fps)
                    page.evaluate(
                        "([i, n, t]) => window.__setFrame && window.__setFrame(i, n, t)",
                        [i, n_frames, t_sec],
                    )
                    png_bytes = page.screenshot(type="png")
                    proc.stdin.write(png_bytes)
            finally:
                proc.stdin.close()
                rc = proc.wait()
                browser.close()
            if rc != 0:
                raise RuntimeError(f"FFmpeg motion pipe failed with exit code {rc}")
        return out_mp4, is_light
    except Exception as exc:
        print(f"[motion] Playwright unavailable or failed ({exc}); using Pillow editorial fallback.", flush=True)
        fb_png = _render_fallback_png(spec, work_dir / f"{tag}_motion_fb.png")
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-loop",
                "1",
                "-i",
                str(fb_png),
                "-t",
                f"{exact_dur:.4f}",
                "-r",
                str(OUT_FPS),
                "-an",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "19",
                "-pix_fmt",
                "yuv420p",
                "-video_track_timescale",
                "15360",
                str(out_mp4),
            ],
            check=True,
        )
        return out_mp4, is_light
