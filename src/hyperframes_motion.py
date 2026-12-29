from __future__ import annotations

import base64
import html
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080
OUT_FPS = 30
CRIMSON = "#C91D2B"


def _esc(text: str) -> str:
    return html.escape(text or "", quote=True)


def _image_to_data_uri(image_path: Path) -> str:
    """Embed a local image as a base64 data URI (zero network fetches per HyperFrames contract)."""
    raw = image_path.read_bytes()
    if raw[:4] == b"\x89PNG":
        mime = "image/png"
    elif raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        mime = "image/webp"
    else:
        mime = "image/jpeg"
    return f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"


def _callout_svg_markup(variant: str) -> str:
    """Return subtle crimson SVG annotation markup matching Kind of Burgundy + hux style."""
    if variant == "ink_ring":
        # Hand-inked-feel offset crimson ellipse + short leader tick (never blocks center face).
        return (
            '<svg id="callout-svg" viewBox="0 0 1920 1080" aria-hidden="true">'
            '<path id="ring-main" class="draw-stroke" '
            'd="M 1220 270 C 1345 230, 1525 275, 1555 410 C 1585 550, 1450 655, 1295 645 '
            'C 1130 632, 1085 505, 1115 390 C 1138 308, 1192 276, 1248 268" '
            f'fill="none" stroke="{CRIMSON}" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round" />'
            '<path id="ring-leader" class="draw-stroke" '
            'd="M 1118 398 L 1030 330 L 950 330" '
            f'fill="none" stroke="{CRIMSON}" stroke-width="3.2" stroke-linecap="round" />'
            f'<circle id="ring-dot" cx="950" cy="330" r="6.5" fill="{CRIMSON}" />'
            "</svg>"
        )
    if variant == "arrow_arc":
        return (
            '<svg id="callout-svg" viewBox="0 0 1920 1080" aria-hidden="true">'
            '<path id="arc-sweep" class="draw-stroke" '
            'd="M 280 710 Q 520 500, 770 535" '
            f'fill="none" stroke="{CRIMSON}" stroke-width="5" stroke-linecap="round" />'
            '<path id="arc-head" class="draw-stroke" '
            'd="M 738 511 L 774 536 L 732 553" '
            f'fill="none" stroke="{CRIMSON}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" />'
            f'<circle id="arc-origin" cx="280" cy="710" r="7" fill="#FFFFFF" stroke="{CRIMSON}" stroke-width="4" />'
            "</svg>"
        )
    if variant == "accent_rule":
        return (
            '<svg id="callout-svg" viewBox="0 0 1920 1080" aria-hidden="true">'
            '<path id="rule-top" class="draw-stroke" d="M 88 94 L 390 94" '
            f'fill="none" stroke="{CRIMSON}" stroke-width="4" stroke-linecap="round" />'
            '<path id="rule-side" class="draw-stroke" d="M 1832 146 L 1832 340" '
            'fill="none" stroke="rgba(255,255,255,0.42)" stroke-width="2" stroke-linecap="round" />'
            f'<circle id="rule-pip" cx="390" cy="94" r="5" fill="{CRIMSON}" />'
            "</svg>"
        )
    # Default: clean architectural corner registration brackets (subtle hux precision).
    return (
        '<svg id="callout-svg" viewBox="0 0 1920 1080" aria-hidden="true">'
        '<path id="brk-tl" class="draw-stroke" d="M 64 134 L 64 64 L 134 64" '
        f'fill="none" stroke="{CRIMSON}" stroke-width="4" stroke-linecap="square" />'
        '<path id="brk-br" class="draw-stroke" d="M 1856 946 L 1856 1016 L 1786 1016" '
        f'fill="none" stroke="{CRIMSON}" stroke-width="4" stroke-linecap="square" />'
        '<path id="brk-tr" class="draw-stroke" d="M 1796 64 L 1856 64 L 1856 124" '
        'fill="none" stroke="rgba(255,255,255,0.45)" stroke-width="2.2" stroke-linecap="square" />'
        '<path id="brk-bl" class="draw-stroke" d="M 64 956 L 64 1016 L 124 1016" '
        'fill="none" stroke="rgba(255,255,255,0.45)" stroke-width="2.2" stroke-linecap="square" />'
        "</svg>"
    )


def build_annotated_scene_html(
    image_path: Path,
    label: str = "",
    sublabel: str = "",
    variant: str = "corner_brackets",
    motion: str = "push_in",
    duration_s: float = 5.2,
) -> str:
    """Build a deterministic 1080p HyperFrames living scene over a FLUX/archival illustration.

    Uses zero network fetches, zero dark vignette, zero bottom red bar, and zero idle wobble:
    camera moves with intent (expoOut / power3InOut), crimson SVG ink lines draw in via
    stroke-dashoffset, and optional kinetic corner labels enter with a clipped Y waterfall.
    Exposes both window.__setFrame(p) and window.__timelines['main'].
    """
    data_uri = _image_to_data_uri(image_path) if image_path.exists() else ""
    img_html = f'<img id="hero-img" src="{data_uri}" alt="" />' if data_uri else ""
    svg_html = _callout_svg_markup(variant)

    clean_label = label.strip()
    clean_sub = sublabel.strip()
    has_tag = bool(clean_label or clean_sub)
    tag_html = ""
    if has_tag:
        sub_div = f'<div class="tag-sub" id="tag-sub">{_esc(clean_sub)}</div>' if clean_sub else ""
        lbl_div = f'<div class="tag-main" id="tag-main">{_esc(clean_label)}</div>' if clean_label else ""
        tag_html = (
            '<div class="corner-scrim" id="corner-scrim"></div>'
            '<div class="corner-tag" id="corner-tag">'
            '<div class="tag-pip" id="tag-pip"></div>'
            '<div class="tag-clip">'
            f"{sub_div}{lbl_div}"
            "</div></div>"
        )

    motion_name = motion if motion in {"push_in", "pull_out", "pan_right", "pan_left", "reframe_tight"} else "push_in"
    dur = max(0.8, float(duration_s))

    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {W}px; height: {H}px; overflow: hidden;
    background: #14161B;
    font-family: "Inter", "Liberation Sans", "DejaVu Sans", sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  #root {{
    position: relative; width: {W}px; height: {H}px; overflow: hidden;
    background: #14161B;
  }}
  #cam-plane {{
    position: absolute; inset: -48px;
    transform-origin: 50% 44%;
    will-change: transform;
  }}
  #hero-img {{
    display: block; width: 100%; height: 100%;
    object-fit: cover; object-position: 50% 42%;
    filter: contrast(1.06) saturate(0.96);
  }}
  #callout-svg {{
    position: absolute; inset: 0; width: {W}px; height: {H}px;
    pointer-events: none; z-index: 6; overflow: visible;
    will-change: transform, opacity;
  }}
  .corner-scrim {{
    position: absolute; left: 0; top: 0; width: 760px; height: 220px;
    background: radial-gradient(ellipse at 0% 0%, rgba(12, 14, 18, 0.56) 0%, rgba(12, 14, 18, 0.0) 72%);
    pointer-events: none; z-index: 7; opacity: 0;
  }}
  .corner-tag {{
    position: absolute; left: 94px; top: 108px; z-index: 8;
    display: flex; align-items: stretch; gap: 16px;
  }}
  .tag-pip {{
    width: 4px; background: {CRIMSON}; transform-origin: top center;
    transform: scaleY(0);
  }}
  .tag-clip {{
    overflow: hidden; display: flex; flex-direction: column; gap: 4px;
    padding: 2px 0;
  }}
  .tag-sub {{
    font-size: 14px; font-weight: 800; letter-spacing: 0.22em;
    text-transform: uppercase; color: {CRIMSON};
    text-shadow: 0 1px 8px rgba(0, 0, 0, 0.55);
    transform: translateY(28px); opacity: 0;
  }}
  .tag-main {{
    font-family: "EB Garamond", "Georgia", serif;
    font-size: 38px; font-weight: 700; letter-spacing: 0.01em; line-height: 1.04;
    color: #F6F5F0;
    text-shadow: 0 2px 14px rgba(0, 0, 0, 0.62);
    transform: translateY(44px); opacity: 0;
  }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-duration="{dur:.3f}">
  <div id="cam-plane">{img_html}</div>
  {svg_html}
  {tag_html}
</div>
<script>
const MOTION = {motion_name!r};
const cam = document.getElementById("cam-plane");
const svg = document.getElementById("callout-svg");
const strokes = Array.from(document.querySelectorAll(".draw-stroke"));
const dots = Array.from(document.querySelectorAll("#ring-dot, #arc-origin, #rule-pip"));
const scrim = document.getElementById("corner-scrim");
const pip = document.getElementById("tag-pip");
const tagSub = document.getElementById("tag-sub");
const tagMain = document.getElementById("tag-main");

const strokeLengths = strokes.map((el) => {{
  const len = el.getTotalLength ? el.getTotalLength() : 400;
  el.style.strokeDasharray = String(len);
  el.style.strokeDashoffset = String(len);
  return len;
}});

function clamp(v, lo, hi) {{ return Math.max(lo, Math.min(hi, v)); }}
function power4Out(x) {{ const c = clamp(x, 0, 1); return 1 - Math.pow(1 - c, 4); }}
function expoOut(x) {{ const c = clamp(x, 0, 1); return c >= 1 ? 1 : 1 - Math.pow(2, -10 * c); }}
function power3InOut(x) {{
  const c = clamp(x, 0, 1);
  return c < 0.5 ? 4 * c * c * c : 1 - Math.pow(-2 * c + 2, 3) / 2;
}}
function backOut(x, s = 1.55) {{
  const c = clamp(x, 0, 1) - 1;
  return 1 + c * c * ((s + 1) * c + s);
}}

function setFrame(p) {{
  const f = clamp(p, 0, 1);
  const camEase = power3InOut(f);
  const entrySnap = expoOut(clamp(f / 0.22, 0, 1));
  let scale = 1.05, tx = 0, ty = 0;

  if (MOTION === "pull_out") {{
    scale = 1.15 - 0.10 * camEase;
    ty = -10 + 10 * camEase;
  }} else if (MOTION === "pan_right") {{
    scale = 1.09 + 0.02 * entrySnap;
    tx = -30 + 60 * camEase;
    ty = -4 + 8 * camEase;
  }} else if (MOTION === "pan_left") {{
    scale = 1.09 + 0.02 * entrySnap;
    tx = 30 - 60 * camEase;
    ty = 4 - 8 * camEase;
  }} else if (MOTION === "reframe_tight") {{
    scale = 1.06 + 0.13 * expoOut(clamp(f / 0.85, 0, 1));
    ty = -14 * camEase;
  }} else {{
    scale = 1.03 + 0.095 * camEase;
    ty = -8 * camEase;
  }}
  // Subtle opening velocity settle (no idle wobble).
  cam.style.transform = `translate3d(${{tx.toFixed(1)}}px, ${{ty.toFixed(1)}}px, 0) scale(${{scale.toFixed(4)}})`;

  // Slight counter-parallax on annotation SVG layer for genuine 2.5D depth.
  const sx = tx * 0.22;
  const sy = ty * 0.22;
  svg.style.transform = `translate3d(${{sx.toFixed(1)}}px, ${{sy.toFixed(1)}}px, 0)`;

  // Staggered crimson SVG stroke draw-in (power4Out).
  strokes.forEach((el, idx) => {{
    const start = 0.12 + idx * 0.09;
    const lp = power4Out(clamp((f - start) / 0.34, 0, 1));
    el.style.strokeDashoffset = (strokeLengths[idx] * (1 - lp)).toFixed(1);
    el.style.opacity = lp > 0.01 ? "1" : "0";
  }});

  dots.forEach((dot) => {{
    const dp = backOut(clamp((f - 0.36) / 0.22, 0, 1), 1.6);
    dot.style.transformBox = "fill-box";
    dot.style.transformOrigin = "center";
    dot.style.transform = `scale(${{Math.max(0, dp).toFixed(3)}})`;
    dot.style.opacity = clamp((f - 0.36) / 0.10, 0, 1).toFixed(3);
  }});

  // Kinetic corner stamp waterfall entry (clipped Y-slide, no box chrome).
  if (scrim) {{
    scrim.style.opacity = power4Out(clamp((f - 0.06) / 0.20, 0, 1)).toFixed(3);
  }}
  if (pip) {{
    const pp = power4Out(clamp((f - 0.06) / 0.20, 0, 1));
    pip.style.transform = `scaleY(${{pp.toFixed(4)}})`;
  }}
  if (tagSub) {{
    const sp = power4Out(clamp((f - 0.11) / 0.20, 0, 1));
    tagSub.style.opacity = sp > 0.02 ? "1" : "0";
    tagSub.style.transform = `translateY(${{((1 - sp) * 26).toFixed(1)}}px)`;
  }}
  if (tagMain) {{
    const mp = power4Out(clamp((f - 0.16) / 0.24, 0, 1));
    tagMain.style.opacity = mp > 0.02 ? "1" : "0";
    tagMain.style.transform = `translateY(${{((1 - mp) * 42).toFixed(1)}}px)`;
  }}

  // Quiet fade-out of tag near very end of long shots so exit stays uncluttered.
  if (f > 0.88 && (pip || tagSub || tagMain)) {{
    const fo = 1 - power4Out((f - 0.88) / 0.12);
    if (scrim) scrim.style.opacity = fo.toFixed(3);
    if (pip) pip.style.opacity = fo.toFixed(3);
    if (tagSub) tagSub.style.opacity = fo.toFixed(3);
    if (tagMain) tagMain.style.opacity = fo.toFixed(3);
  }} else if (pip) {{
    pip.style.opacity = "1";
  }}
}}

window.__setFrame = setFrame;
window.__timelines = {{
  main: {{
    paused: true,
    duration: () => {dur:.3f},
    progress: (p) => {{ if (typeof p === "number") setFrame(p); }},
  }},
}};
setFrame(0);
</script>
</body>
</html>"""


def _render_annotated_fallback_mp4(image_path: Path, out_mp4: Path, duration: float, label: str) -> Path:
    """Fast Pillow + FFmpeg fallback when Playwright is unavailable (e.g., unit test sandboxes)."""
    with Image.open(image_path) as im:
        rgb = im.convert("RGB")
        scale = max(W / rgb.width, H / rgb.height)
        nw, nh = int(rgb.width * scale) + 2, int(rgb.height * scale) + 2
        resized = rgb.resize((nw, nh), Image.Resampling.LANCZOS)
        x0, y0 = (nw - W) // 2, int((nh - H) * 0.42)
        canvas = resized.crop((x0, y0, x0 + W, y0 + H))
    draw = ImageDraw.Draw(canvas)
    draw.line([(64, 134), (64, 64), (134, 64)], fill=(201, 29, 43), width=4)
    draw.line([(W - 64, H - 134), (W - 64, H - 64), (W - 134, H - 64)], fill=(201, 29, 43), width=4)
    if label.strip():
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 34)
        except Exception:
            font = ImageFont.load_default()
        draw.rectangle([94, 108, 98, 150], fill=(201, 29, 43))
        draw.text((114, 108), label.strip(), fill=(246, 245, 240), font=font)
    png_path = out_mp4.with_suffix(".ann_fb.png")
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(png_path, format="PNG")
    cmd = [
        "ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", str(png_path),
        "-t", f"{max(0.5, duration):.3f}", "-r", str(OUT_FPS),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20", str(out_mp4),
    ]
    subprocess.run(cmd, check=True)
    png_path.unlink(missing_ok=True)
    return out_mp4


def render_annotated_scene_mp4(
    image_path: Path,
    out_mp4: Path,
    duration: float,
    work_dir: Path | None = None,
    tag: str = "ann",
    label: str = "",
    sublabel: str = "",
    variant: str = "corner_brackets",
    motion: str = "push_in",
) -> Path:
    """Render a living HyperFrames 2.5D parallax + crimson SVG annotation MP4 via fast JPEG-pipe Chromium."""
    dur = max(0.8, float(duration))
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    if not image_path.exists():
        raise FileNotFoundError(f"Missing image for annotated scene: {image_path}")
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        return _render_annotated_fallback_mp4(image_path, out_mp4, dur, label)

    html_doc = build_annotated_scene_html(
        image_path=image_path,
        label=label,
        sublabel=sublabel,
        variant=variant,
        motion=motion,
        duration_s=dur,
    )
    tmp_html = (work_dir or out_mp4.parent) / f"{tag}_ann.html"
    tmp_html.write_text(html_doc, encoding="utf-8")
    total_frames = max(2, int(round(dur * OUT_FPS)))
    ff_cmd = [
        "ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-vcodec", "mjpeg",
        "-framerate", str(OUT_FPS), "-i", "-", "-r", str(OUT_FPS),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "19", str(out_mp4),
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
            return out_mp4
    except Exception as exc:
        print(f"[hyperframes] Annotated scene fallback ({exc})", flush=True)
    tmp_html.unlink(missing_ok=True)
    return _render_annotated_fallback_mp4(image_path, out_mp4, dur, label)
