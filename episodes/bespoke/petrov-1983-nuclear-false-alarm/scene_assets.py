from __future__ import annotations

import html
import re
import shutil
from pathlib import Path

from src.schema import BeatTiming

W, H = 1920, 1080
REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
EP6_MEDIA = REPO_ROOT / "assets" / "ep6_media"
SCENES_3D = Path(__file__).resolve().parent / "scenes_3d"


def esc(text: str) -> str:
    return html.escape(text or "", quote=True)


def _norm(token: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", token.lower())


def word_time(
    bt: BeatTiming,
    phrase: str,
    ch_start: float,
    fallback_frac: float = 0.5,
) -> float:
    """Resolve exact Whisper word timestamp relative to segment start (pre-lapped 50ms)."""
    words = bt.words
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


def ep6_font_css() -> str:
    """Unique Episode 6 OFL typography (Barlow Condensed, Space Grotesk, JetBrains Mono)."""
    specs = [
        ("Barlow Condensed", "600", "BarlowCondensed-600.woff2"),
        ("Barlow Condensed", "700", "BarlowCondensed-700.woff2"),
        ("Barlow Condensed", "800", "BarlowCondensed-800.woff2"),
        ("Space Grotesk", "400", "SpaceGrotesk-400.woff2"),
        ("Space Grotesk", "500", "SpaceGrotesk-500.woff2"),
        ("Space Grotesk", "700", "SpaceGrotesk-700.woff2"),
        ("JetBrains Mono", "400", "JetBrainsMono-400.woff2"),
        ("JetBrains Mono", "500", "JetBrainsMono-500.woff2"),
        ("JetBrains Mono", "700", "JetBrainsMono-700.woff2"),
    ]
    lines = []
    for fam, wt, fname in specs:
        lines.append(
            f'@font-face {{ font-family: "{fam}"; font-weight: {wt}; font-style: normal; '
            f'font-display: swap; src: url("assets/fonts/ep6/{fname}") format("woff2"); }}'
        )
    return "\n  ".join(lines)


def shared_ep6_css() -> str:
    """1983 Soviet Strategic Defense / Space & Radar Cinema palette (zero Ep 5 overlap)."""
    grain_uri = (
        "data:image/svg+xml,%3Csvg viewBox='0 0 220 220' xmlns='http://www.w3.org/2000/svg'%3E"
        "%3Cfilter id='g'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.88' numOctaves='2' "
        "stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' "
        "filter='url(%23g)'/%3E%3C/svg%3E"
    )
    return f"""
  {ep6_font_css()}
  :root {{
    --space: #03060b;
    --slate: #0b1118;
    --steel: #8e9aa6;
    --ice: #eef3f8;
    --blue: #58a6ff;
    --phosphor: #3ee68a;
    --alert: #e5393f;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body, #root {{
    width: {W}px; height: {H}px; overflow: hidden;
    background: var(--space); color: var(--ice);
    font-family: "Space Grotesk", sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  #root {{ position: relative; }}
  .scene {{
    position: absolute; inset: 0; overflow: hidden;
    opacity: 0; visibility: hidden; background: var(--space);
  }}
  .cam {{
    position: absolute; inset: -32px; transform-origin: 50% 48%;
    will-change: transform;
  }}
  .bg-img {{
    position: absolute; inset: 0; width: 100%; height: 100%;
    object-fit: cover; object-position: 50% 45%;
    filter: contrast(1.06) saturate(0.92);
  }}
  .bg-video {{
    position: absolute; inset: 0; width: 100%; height: 100%;
    object-fit: cover; object-position: 50% 50%;
  }}
  .scrim-cinema {{
    position: absolute; inset: 0; pointer-events: none; z-index: 4;
    background:
      linear-gradient(180deg, rgba(3,6,11,0.42) 0%, rgba(3,6,11,0.0) 24%,
        rgba(3,6,11,0.0) 64%, rgba(3,6,11,0.78) 100%);
  }}
  .red-pulse {{
    position: absolute; inset: 0; pointer-events: none; z-index: 5; opacity: 0;
    background: radial-gradient(ellipse 65% 60% at 50% 36%,
      rgba(229,57,63,0.34) 0%, rgba(160,18,24,0.12) 52%, transparent 80%);
    mix-blend-mode: screen;
  }}
  .phosphor-wash {{
    position: absolute; inset: 0; pointer-events: none; z-index: 5; opacity: 0.16;
    background: radial-gradient(ellipse 55% 55% at 50% 45%,
      rgba(62,230,138,0.28) 0%, transparent 72%);
    mix-blend-mode: screen;
  }}
  .film-grain {{
    position: absolute; inset: 0; z-index: 36; pointer-events: none; opacity: 0.036;
    mix-blend-mode: overlay; background-image: url("{grain_uri}");
  }}
  .hud-tl {{
    position: absolute; left: 72px; top: 60px; z-index: 20;
    border-left: 3px solid var(--phosphor); padding-left: 20px; opacity: 0;
  }}
  .hud-tl.red {{ border-left-color: var(--alert); }}
  .hud-tl.blue {{ border-left-color: var(--blue); }}
  .hud-kicker {{
    font-family: "JetBrains Mono", monospace; font-size: 15px; font-weight: 500;
    letter-spacing: 0.22em; text-transform: uppercase; color: var(--phosphor);
  }}
  .hud-tl.red .hud-kicker {{ color: #ff5c62; }}
  .hud-tl.blue .hud-kicker {{ color: #75b8ff; }}
  .hud-title {{
    font-family: "Barlow Condensed", sans-serif; font-weight: 700; font-size: 58px;
    line-height: 0.96; letter-spacing: 0.02em; text-transform: uppercase;
    color: var(--ice); margin-top: 6px; text-shadow: 0 6px 26px rgba(0,0,0,0.72);
  }}
  .hud-tr {{
    position: absolute; right: 72px; top: 62px; z-index: 20; text-align: right;
    font-family: "JetBrains Mono", monospace; font-size: 14px; line-height: 1.78;
    letter-spacing: 0.14em; color: rgba(226,235,245,0.78); opacity: 0;
    background: rgba(3,6,11,0.52); padding: 12px 18px;
    border-right: 2px solid rgba(255,255,255,0.28);
  }}
  .hud-tr b {{ color: var(--ice); }}
  .arch-frame {{
    position: absolute; inset: 0; background: #060a10;
    display: flex; align-items: center; justify-content: center; gap: 68px;
    padding: 80px 104px 140px 104px;
  }}
  .arch-print {{
    position: relative; background: #0d141d;
    border: 1px solid rgba(142,154,166,0.34);
    box-shadow: 0 36px 90px rgba(0,0,0,0.72);
    padding: 12px; flex-shrink: 0;
  }}
  .arch-print img {{
    display: block; max-height: 670px; max-width: 960px; object-fit: cover;
    filter: contrast(1.06) saturate(0.86);
  }}
  .arch-meta {{ max-width: 600px; }}
  .arch-tag {{
    font-family: "JetBrains Mono", monospace; font-size: 15px; font-weight: 500;
    letter-spacing: 0.22em; color: var(--phosphor); text-transform: uppercase;
  }}
  .arch-tag.red {{ color: #ff5c62; }}
  .arch-tag.blue {{ color: #75b8ff; }}
  .arch-h {{
    font-family: "Barlow Condensed", sans-serif; font-weight: 800; font-size: 74px;
    line-height: 0.94; color: var(--ice); margin-top: 12px; text-transform: uppercase;
    letter-spacing: 0.01em;
  }}
  .arch-p {{
    font-family: "Space Grotesk", sans-serif; font-size: 26px; line-height: 1.44;
    color: rgba(226,235,245,0.82); margin-top: 18px;
  }}
  .arch-cred {{
    font-family: "JetBrains Mono", monospace; font-size: 13px; letter-spacing: 0.14em;
    color: rgba(142,154,166,0.72); margin-top: 22px; text-transform: uppercase;
  }}
  .grid-overlay {{
    position: absolute; inset: 0; pointer-events: none; z-index: 3; opacity: 0.26;
    background-image:
      linear-gradient(to right, rgba(88,166,255,0.08) 1px, transparent 1px),
      linear-gradient(to bottom, rgba(88,166,255,0.08) 1px, transparent 1px);
    background-size: 64px 64px;
  }}
  /* Clean cinema lower-third subtitles (Space Grotesk — zero gold serif, zero bulky pill) */
  #captions {{
    position: absolute; left: 0; right: 0; bottom: 52px; z-index: 50;
    display: flex; justify-content: center; align-items: flex-end; pointer-events: none;
  }}
  .cap-grp {{
    position: absolute; bottom: 0; max-width: 1460px; padding: 0 36px;
    font-family: "Space Grotesk", sans-serif; font-weight: 500;
    font-size: 38px; line-height: 1.24; letter-spacing: 0.005em;
    color: #f4f7fb; text-align: center; opacity: 0;
    text-shadow: 0 2px 6px rgba(0,0,0,0.96), 0 6px 26px rgba(0,0,0,0.88);
  }}
  .cap-grp b {{ color: #3ee68a; font-weight: 700; }}
  .cut-flash {{
    position: absolute; inset: 0; z-index: 42; pointer-events: none; opacity: 0;
    background: #eef4ff;
  }}
  .credit-pill {{
    position: absolute; right: 44px; bottom: 20px; z-index: 30;
    font-family: "JetBrains Mono", monospace; font-size: 12px; letter-spacing: 0.14em;
    color: rgba(210,224,238,0.52); text-transform: uppercase;
  }}
"""


def build_caption_html_and_js(
    beats_in_seg: list[BeatTiming],
    seg_start: float,
    seg_dur: float,
    js_prefix: str = "tl",
) -> tuple[str, str]:
    """Whisper word-synced clean cinema captions (Space Grotesk 500, zero bulky dark box)."""
    groups: list[tuple[float, float, list[str]]] = []
    for bt in beats_in_seg:
        if not bt.words:
            continue
        cur: list[str] = []
        gs = 0.0
        ge = 0.0
        for idx, w in enumerate(bt.words):
            txt = w.text.strip()
            if not txt:
                continue
            ws = w.start - seg_start
            we = w.end - seg_start
            if we <= 0.0 or ws >= seg_dur:
                continue
            ws = max(0.0, ws)
            we = min(seg_dur, max(ws + 0.06, we))
            if not cur:
                gs = ws
            cur.append(txt)
            ge = we
            is_end = txt[-1] in ".?!—"
            is_comma = txt[-1] in ",;:"
            is_last = idx == len(bt.words) - 1
            if is_last or len(cur) >= 9 or (is_end and len(cur) >= 3) or (is_comma and len(cur) >= 6):
                groups.append((gs, ge, cur))
                cur = []
        if cur:
            groups.append((gs, ge, cur))

    html_parts: list[str] = []
    js_parts: list[str] = []
    for i, (st, en, words) in enumerate(groups):
        if st >= seg_dur - 0.12:
            continue
        gid = f"cap-{i}"
        html_parts.append(f'<div class="cap-grp" id="{gid}">{" ".join(esc(w) for w in words)}</div>')
        nxt = groups[i + 1][0] if i + 1 < len(groups) else seg_dur
        hold_end = min(nxt - 0.04, en + 0.30, seg_dur - 0.06)
        js_parts.append(
            f'{js_prefix}.fromTo("#{gid}", {{ opacity: 0, y: 10 }}, '
            f'{{ opacity: 1, y: 0, duration: 0.10, ease: "power2.out" }}, {max(0.0, st - 0.03):.3f});'
        )
        if hold_end > st + 0.12:
            js_parts.append(
                f'{js_prefix}.to("#{gid}", {{ opacity: 0, duration: 0.08, ease: "power2.in" }}, {hold_end:.3f});'
            )
    return "\n  ".join(html_parts), "\n      ".join(js_parts)


def stage_ep6_assets(proj_dir: Path, include_3d: bool = False, include_clip: bool = False) -> None:
    """Copy offline Ep 6 fonts, GSAP, cinema plates, archival photos, and optional 3D/clip media."""
    fonts_dst = proj_dir / "assets" / "fonts" / "ep6"
    plates_dst = proj_dir / "assets" / "plates"
    arch_dst = proj_dir / "assets" / "archival"
    vendor_dst = proj_dir / "assets" / "vendor"
    for d in (fonts_dst, plates_dst, arch_dst, vendor_dst):
        d.mkdir(parents=True, exist_ok=True)

    shutil.copy2(REPO_ROOT / "assets" / "vendor" / "gsap.min.js", vendor_dst / "gsap.min.js")
    for f in (REPO_ROOT / "assets" / "fonts" / "ep6").glob("*.woff2"):
        shutil.copy2(f, fonts_dst / f.name)
    for f in (EP6_MEDIA / "plates").glob("*.jpg"):
        shutil.copy2(f, plates_dst / f.name)
    for f in (EP6_MEDIA / "archival").glob("*.jpg"):
        shutil.copy2(f, arch_dst / f.name)

    if include_clip:
        clips_dst = proj_dir / "assets" / "clips"
        clips_dst.mkdir(parents=True, exist_ok=True)
        src_clip = EP6_MEDIA / "clips" / "minuteman_launch.mp4"
        if src_clip.exists():
            shutil.copy2(src_clip, clips_dst / src_clip.name)

    if include_3d:
        d3_dst = proj_dir / "assets" / "3d"
        d3_dst.mkdir(parents=True, exist_ok=True)
        for f in (REPO_ROOT / "assets" / "3d").iterdir():
            if f.is_file():
                shutil.copy2(f, d3_dst / f.name)
        shutil.copy2(SCENES_3D / "common_3d.js", proj_dir / "common_3d.js")


def wrap_ep6_html(
    title: str,
    seg_dur: float,
    scenes_html: str,
    captions_html: str,
    extra_css: str,
    timeline_js: str,
) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>{esc(title)}</title>
<style>
  {shared_ep6_css()}
  {extra_css}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-duration="{seg_dur:.3f}"
  data-fps="30" data-width="{W}" data-height="{H}">
  {scenes_html}
  <div class="cut-flash" id="cut-flash"></div>
  <div class="film-grain"></div>
  <div id="captions">
  {captions_html}
  </div>
</div>
<script src="assets/vendor/gsap.min.js"></script>
<script>
  gsap.defaults({{ overwrite: "auto" }});
  const tl = gsap.timeline({{ paused: true }});
  function showScene(id, t) {{ tl.set("#" + id, {{ autoAlpha: 1 }}, t); }}
  function hideScene(id, t) {{ tl.set("#" + id, {{ autoAlpha: 0 }}, t); }}
  function hudIn(id, t) {{
    tl.fromTo("#" + id, {{ opacity: 0, x: -16 }}, {{ opacity: 1, x: 0, duration: 0.42, ease: "power3.out" }}, t);
  }}
  function hudTrIn(id, t) {{
    tl.fromTo("#" + id, {{ opacity: 0, x: 14 }}, {{ opacity: 1, x: 0, duration: 0.42, ease: "power3.out" }}, t);
  }}
  function softCut(t) {{
    const s = Math.max(0, t - 0.04);
    tl.to("#cut-flash", {{ opacity: 0.24, duration: 0.04, ease: "none" }}, s);
    tl.to("#cut-flash", {{ opacity: 0, duration: 0.20, ease: "power2.out" }}, t);
  }}
  function kb(id, t, dur, s0, s1, x0, x1) {{
    tl.fromTo("#" + id + "-cam", {{ scale: s0, x: x0 || 0 }},
      {{ scale: s1, x: x1 || 0, duration: Math.max(0.5, dur), ease: "none" }}, t);
  }}
  function archIn(id, t) {{
    tl.fromTo("#" + id + "-print", {{ opacity: 0, y: 20 }},
      {{ opacity: 1, y: 0, duration: 0.42, ease: "power3.out" }}, t + 0.08);
    tl.fromTo("#" + id + "-meta", {{ opacity: 0, x: 18 }},
      {{ opacity: 1, x: 0, duration: 0.42, ease: "power3.out" }}, t + 0.18);
  }}
  {timeline_js}
  tl.to({{}}, {{ duration: 0.001 }}, {seg_dur:.3f});
  window.__timelines = window.__timelines || {{}};
  window.__timelines["main"] = tl;
</script>
</body>
</html>"""


def write_3d_segment_html(
    scene_name: str,
    proj_dir: Path,
    seg_dur: float,
    beats_in_seg: list[BeatTiming],
    seg_start: float,
) -> Path:
    """Adapt a verified Three.js WebGL scene HTML to exact audio duration + live synced captions."""
    src_html = (SCENES_3D / f"{scene_name}.html").read_text(encoding="utf-8")
    # Update duration in markup + JS module.
    src_html = re.sub(r'data-duration="[0-9.]+"', f'data-duration="{seg_dur:.3f}"', src_html)
    src_html = re.sub(r"const DUR = [0-9.]+;", f"const DUR = {seg_dur:.3f};", src_html)

    # Inject clean Space Grotesk subtitle overlay driven deterministically inside renderAt(t).
    cap_rows = []
    for bt in beats_in_seg:
        cur: list[str] = []
        gs = 0.0
        ge = 0.0
        for idx, w in enumerate(bt.words):
            txt = w.text.strip()
            if not txt:
                continue
            ws = w.start - seg_start
            we = w.end - seg_start
            if we <= 0.0 or ws >= seg_dur:
                continue
            ws = max(0.0, ws)
            we = min(seg_dur, max(ws + 0.06, we))
            if not cur:
                gs = ws
            cur.append(txt)
            ge = we
            is_end = txt[-1] in ".?!—"
            is_comma = txt[-1] in ",;:"
            is_last = idx == len(bt.words) - 1
            if is_last or len(cur) >= 9 or (is_end and len(cur) >= 3) or (is_comma and len(cur) >= 6):
                cap_rows.append((round(gs, 3), round(ge + 0.28, 3), " ".join(cur)))
                cur = []
        if cur:
            cap_rows.append((round(gs, 3), round(ge + 0.28, 3), " ".join(cur)))

    import json

    cap_css = (
        '@font-face { font-family: "Space Grotesk"; font-weight: 500; '
        'src: url("./assets/fonts/ep6/SpaceGrotesk-500.woff2") format("woff2"); }\n'
        '  #sc-cap { position:absolute; left:0; right:0; bottom:52px; z-index:40; '
        'padding:0 120px; text-align:center; pointer-events:none; '
        'font-family:"Space Grotesk",sans-serif; font-weight:500; font-size:38px; '
        'line-height:1.24; color:#f4f7fb; '
        'text-shadow:0 2px 6px rgba(0,0,0,0.96),0 6px 26px rgba(0,0,0,0.88); }\n'
        '  #sc-src { position:absolute; right:44px; bottom:20px; z-index:35; '
        'font-family:"JetBrains Mono",monospace; font-size:12px; letter-spacing:0.14em; '
        'color:rgba(210,224,238,0.48); }\n'
    )
    src_html = src_html.replace("</style>", f"  {cap_css}</style>", 1)
    overlay_div = (
        '  <div id="sc-cap"></div>\n'
        '  <div id="sc-src">NASA BLUE MARBLE · NATURAL EARTH</div>\n'
        "</div>"
    )
    src_html = src_html.replace("</div>\n<script", f"{overlay_div}\n<script", 1)
    cap_js = (
        f"const __CAPS = {json.dumps(cap_rows)};\n"
        'const __capEl = document.getElementById("sc-cap");\n'
        "function __updateCap(t) {\n"
        '  let txt = "";\n'
        "  for (let i = 0; i < __CAPS.length; i++) {\n"
        "    if (t >= __CAPS[i][0] - 0.03 && t <= __CAPS[i][1]) { txt = __CAPS[i][2]; break; }\n"
        "  }\n"
        "  if (__capEl && __capEl.textContent !== txt) __capEl.textContent = txt;\n"
        "}\n"
    )
    src_html = src_html.replace("function renderAt(t) {", f"{cap_js}\nfunction renderAt(t) {{\n  __updateCap(t);", 1)
    out = proj_dir / "index.html"
    out.write_text(src_html, encoding="utf-8")
    return out
