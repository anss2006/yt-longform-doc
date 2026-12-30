from __future__ import annotations

import html
import re
import shutil
from pathlib import Path

from src.schema import BeatTiming

W, H = 1920, 1080

# Emphasis words rendered in warm gold Playfair Display Italic inside lower-third captions.
EMPHASIS_WORDS = {
    "1983", "siren", "launch", "strike", "nuclear", "five", "twenty-five", "seconds",
    "second", "third", "fourth", "fifth", "blank", "zero", "false", "alarm",
    "eighteen", "silence", "sunlight", "clouds", "reprimanded", "secret", "fifteen",
    "wrong", "human", "right", "time", "petrov", "moscow", "montana", "highest",
    "missile", "missiles", "war", "three", "dead", "rubber", "fifty-fifty", "medals",
    "medal", "flaw", "screen", "coreplane", "creamy", "vaporized", "impossible",
}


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
    """Resolve exact Whisper word timestamp relative to chapter start (pre-lapped 60ms)."""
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
                return max(0.0, words[i].start - 0.06 - ch_start)
    rel_s = bt.speech_start - ch_start
    rel_e = bt.speech_end - ch_start
    return max(0.0, rel_s + max(0.2, rel_e - rel_s) * fallback_frac)


def font_face_css() -> str:
    """Offline @font-face declarations pointing at bundled assets/fonts/*.woff2 (zero CDN)."""
    specs = [
        ("Playfair Display", "700", "normal", "PlayfairDisplay-700-normal.woff2"),
        ("Playfair Display", "900", "normal", "PlayfairDisplay-900-normal.woff2"),
        ("Playfair Display", "700", "italic", "PlayfairDisplay-700-italic.woff2"),
        ("Playfair Display", "900", "italic", "PlayfairDisplay-900-italic.woff2"),
        ("EB Garamond", "400", "normal", "EBGaramond-400.woff2"),
        ("EB Garamond", "700", "normal", "EBGaramond-700.woff2"),
        ("EB Garamond", "400", "italic", "EBGaramond-400-italic.woff2"),
        ("EB Garamond", "600", "italic", "EBGaramond-600-italic.woff2"),
        ("EB Garamond", "700", "italic", "EBGaramond-700-italic.woff2"),
        ("IBM Plex Sans", "400", "normal", "IBMPlexSans-400-normal.woff2"),
        ("IBM Plex Sans", "500", "normal", "IBMPlexSans-500-normal.woff2"),
        ("IBM Plex Sans", "600", "normal", "IBMPlexSans-600-normal.woff2"),
        ("IBM Plex Sans", "700", "normal", "IBMPlexSans-700-normal.woff2"),
        ("Special Elite", "400", "normal", "SpecialElite-400-normal.woff2"),
    ]
    out = []
    for fam, wt, st, fname in specs:
        out.append(
            f'@font-face {{ font-family: "{fam}"; font-weight: {wt}; font-style: {st}; '
            f'font-display: swap; src: url("assets/fonts/{fname}") format("woff2"); }}'
        )
    return "\n  ".join(out)


def shared_bunker_css() -> str:
    """Cold War Bunker tactile palette + editorial surfaces + grain + tape + captions."""
    grain_uri = (
        "data:image/svg+xml,%3Csvg viewBox='0 0 220 220' xmlns='http://www.w3.org/2000/svg'%3E"
        "%3Cfilter id='g'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.82' numOctaves='3' "
        "stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' "
        "filter='url(%23g)'/%3E%3C/svg%3E"
    )
    return f"""
  {font_face_css()}
  :root {{
    --slate: #101318;
    --concrete: #191d23;
    --walnut: #231d18;
    --paper: #ede6d6;
    --paper-deep: #dfd5bf;
    --ink: #171512;
    --crimson: #c91d2b;
    --crimson-hot: #ef3340;
    --amber: #e8a838;
    --phosphor: #78e08f;
    --cream: #f6f0e3;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {W}px; height: {H}px; overflow: hidden;
    background: var(--slate); color: var(--cream);
    font-family: "IBM Plex Sans", sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  #root {{
    position: relative; width: {W}px; height: {H}px; overflow: hidden;
    background: var(--slate);
  }}
  .scene {{
    position: absolute; inset: 0; overflow: hidden;
    opacity: 0; visibility: hidden;
    background: var(--slate);
  }}
  .cam {{ position: absolute; inset: -48px; transform-origin: 50% 46%; will-change: transform; }}
  .plate-img {{
    position: absolute; inset: 0; width: 100%; height: 100%;
    object-fit: cover; object-position: 50% 42%;
    filter: contrast(1.08) saturate(0.92);
  }}
  .plate-fallback {{
    position: absolute; inset: 0;
    background:
      radial-gradient(ellipse 75% 65% at 50% 40%, #242933 0%, #0e1116 100%);
  }}
  .plate-scrim {{
    position: absolute; inset: 0; pointer-events: none;
    background:
      linear-gradient(180deg, rgba(10,12,16,0.34) 0%, rgba(10,12,16,0.06) 34%,
        rgba(10,12,16,0.12) 66%, rgba(8,10,14,0.72) 100%);
  }}
  .spot-wash {{
    position: absolute; inset: -10%; pointer-events: none; z-index: 4;
    background: radial-gradient(ellipse 46% 52% at 50% 38%,
      rgba(255,244,218,0.16) 0%, rgba(255,244,218,0.0) 70%);
    mix-blend-mode: screen;
  }}
  .red-wash {{
    position: absolute; inset: 0; pointer-events: none; z-index: 5; opacity: 0;
    background: radial-gradient(ellipse 68% 68% at 50% 42%,
      rgba(201,29,43,0.42) 0%, rgba(140,12,22,0.18) 58%, rgba(20,4,6,0.45) 100%);
    mix-blend-mode: screen;
  }}
  .bunker-grid {{
    position: absolute; inset: 0;
    background-color: #12161c;
    background-image:
      linear-gradient(to right, rgba(232,168,56,0.045) 1px, transparent 1px),
      linear-gradient(to bottom, rgba(232,168,56,0.045) 1px, transparent 1px);
    background-size: 48px 48px;
  }}
  .paper-bg {{
    position: absolute; inset: 0;
    background: var(--paper) url("assets/textures/paper_sheet.jpg") center/cover;
  }}
  .desk-bg {{
    position: absolute; inset: 0;
    background: var(--walnut) url("assets/textures/desk_walnut.jpg") center/cover;
    filter: brightness(1.22) contrast(1.06);
  }}
  .scanlines {{
    position: absolute; inset: 0; pointer-events: none; z-index: 34; opacity: 0.14;
    background: repeating-linear-gradient(
      0deg, rgba(0,0,0,0.0) 0px, rgba(0,0,0,0.0) 3px, rgba(0,0,0,0.42) 4px
    );
  }}
  .film-grain {{
    position: absolute; inset: 0; z-index: 36; pointer-events: none; opacity: 0.042;
    mix-blend-mode: overlay;
    background-image: url("{grain_uri}");
  }}
  #flash-ov {{
    position: absolute; inset: 0; z-index: 42; pointer-events: none; opacity: 0;
    background: radial-gradient(circle at 50% 44%, #fff8e8 0%, #f1e3c4 62%, #e5d2ad 100%);
  }}
  .rip-shadow {{
    position: absolute; inset: 0; z-index: 16; pointer-events: none;
    filter: drop-shadow(18px 8px 24px rgba(8, 6, 4, 0.62));
  }}
  .rip-rim {{ position: absolute; inset: 0; background: #f5efe2; }}
  .rip-inner {{ position: absolute; inset: 0; overflow: hidden; }}
  .paper-tag {{
    position: absolute; z-index: 24; padding: 9px 20px 10px 18px;
    background: rgba(242, 234, 217, 0.95); color: var(--ink);
    font-family: "Special Elite", serif; font-size: 26px; letter-spacing: 0.06em;
    box-shadow: 0 10px 28px rgba(0,0,0,0.42); border-left: 6px solid var(--crimson);
    text-transform: uppercase; opacity: 0;
  }}
  .tape {{
    position: absolute; width: 128px; height: 34px; pointer-events: none; z-index: 20;
    background: rgba(235, 224, 194, 0.78); box-shadow: 0 3px 8px rgba(0,0,0,0.28);
    border-left: 1px dashed rgba(130,112,82,0.45); border-right: 1px dashed rgba(130,112,82,0.45);
  }}
  .lightbox {{
    background: linear-gradient(180deg, #3c070c 0%, #240407 100%);
    border: 4px solid #090b0f; border-radius: 10px;
    box-shadow: inset 0 0 60px rgba(255,40,56,0.28), 0 30px 70px rgba(0,0,0,0.68);
  }}
  .rubber-stamp {{
    display: inline-block; border: 8px solid #a81c26; border-radius: 10px;
    padding: 12px 34px; color: #a81c26; font-family: "Special Elite", serif;
    font-weight: 400; letter-spacing: 0.14em; text-transform: uppercase;
    mix-blend-mode: multiply; opacity: 0;
    box-shadow: inset 0 0 0 3px rgba(168,28,38,0.28);
  }}
  .hl-sweep {{
    position: absolute; inset: 4px -6px 2px -6px;
    background: rgba(232, 168, 56, 0.56); mix-blend-mode: multiply;
    transform-origin: left center; transform: scaleX(0); pointer-events: none;
    border-radius: 4px;
  }}
  .particles {{ position: absolute; inset: 0; pointer-events: none; z-index: 6; }}
  .dust {{
    position: absolute; border-radius: 50%; background: rgba(246, 236, 210, 0.32);
    will-change: transform, opacity;
  }}
  .taped-print {{
    position: relative; background: #f8f3e8; padding: 18px 18px 54px 18px;
    box-shadow: 0 30px 64px rgba(0,0,0,0.56), 0 6px 16px rgba(0,0,0,0.34);
    border: 1px solid rgba(20,18,14,0.16);
  }}
  .taped-print img {{
    display: block; width: 100%; height: 100%; object-fit: cover;
    filter: contrast(1.06) saturate(0.86);
  }}
  .taped-cap {{
    position: absolute; left: 22px; right: 22px; bottom: 14px;
    font-family: "Special Elite", serif; font-size: 20px; color: #3a342b;
    letter-spacing: 0.05em; display: flex; justify-content: space-between;
  }}
  /* Subtitles: movie-grade IBM Plex Sans + warm gold Playfair Display Italic emphasis */
  #captions {{
    position: absolute; left: 0; right: 0; bottom: 48px; z-index: 50;
    display: flex; justify-content: center; align-items: flex-end; pointer-events: none;
  }}
  .cap-grp {{
    position: absolute; bottom: 0; max-width: 1420px;
    padding: 12px 28px 14px 28px; border-radius: 10px;
    background: rgba(11, 13, 18, 0.66);
    backdrop-filter: blur(6px);
    box-shadow: 0 10px 30px rgba(0,0,0,0.34);
    font-family: "IBM Plex Sans", sans-serif; font-weight: 500;
    font-size: 40px; line-height: 1.24; letter-spacing: 0.005em;
    color: var(--cream); text-align: center; opacity: 0;
  }}
  .cap-grp em {{
    font-family: "Playfair Display", serif; font-style: italic; font-weight: 700;
    color: #f0c975; font-size: 43px; letter-spacing: 0.01em;
  }}
  .ch-kicker {{
    font-family: "IBM Plex Sans", sans-serif; font-size: 16px; font-weight: 700;
    letter-spacing: 0.24em; text-transform: uppercase; color: var(--amber);
  }}
  .ch-title {{
    font-family: "Playfair Display", serif; font-size: 74px; font-weight: 900;
    line-height: 0.98; letter-spacing: -0.02em; color: var(--cream);
  }}
  .ch-title em {{ font-style: italic; color: #f0c975; }}
  .paper-title {{
    font-family: "Playfair Display", serif; font-size: 56px; font-weight: 900;
    line-height: 1.04; color: var(--ink); letter-spacing: -0.015em;
  }}
  .paper-kicker {{
    font-family: "IBM Plex Sans", sans-serif; font-size: 15px; font-weight: 700;
    letter-spacing: 0.22em; text-transform: uppercase; color: var(--crimson);
  }}
"""


def particles_html(prefix: str, count: int = 16) -> str:
    """Deterministic floating dust motes (zero Math.random())."""
    parts = []
    for i in range(count):
        left = (i * 127 + 61) % 1840 + 40
        top = (i * 211 + 83) % 920 + 60
        size = 3 + (i % 4) * 2
        op = 0.16 + (i % 5) * 0.06
        parts.append(
            f'<div class="dust" id="{prefix}-d{i}" '
            f'style="left:{left}px;top:{top}px;width:{size}px;height:{size}px;opacity:{op:.2f};"></div>'
        )
    return f'<div class="particles">{"".join(parts)}</div>'


def plate_layer_html(
    shot_id: str,
    available_plates: set[str],
    extra_cls: str = "",
    img_style: str = "",
) -> str:
    """Render a real FLUX/portrait plate image layer, or an atmospheric concrete fallback."""
    if shot_id in available_plates:
        return (
            f'<img class="plate-img {extra_cls}" id="img-{shot_id}" '
            f'src="assets/plates/{shot_id}.jpg" style="{img_style}" alt="" />'
        )
    return f'<div class="plate-fallback {extra_cls}" id="img-{shot_id}"></div>'


def build_caption_html_and_js(
    beats_in_ch: list[BeatTiming],
    ch_start: float,
    ch_dur: float,
) -> tuple[str, str]:
    """Build Whisper word-synced mixed-font lower-third captions inside a HyperFrames chapter."""
    groups: list[tuple[float, float, list[str]]] = []
    for bt in beats_in_ch:
        if not bt.words:
            continue
        cur_words: list[str] = []
        g_start = 0.0
        g_end = 0.0
        for idx, w in enumerate(bt.words):
            txt = w.text.strip()
            if not txt:
                continue
            ws = max(0.0, w.start - ch_start)
            we = min(ch_dur, max(ws + 0.08, w.end - ch_start))
            if not cur_words:
                g_start = ws
            cur_words.append(txt)
            g_end = we
            is_punct = txt[-1] in ".?!—"
            is_comma = txt[-1] in ",;:"
            is_last = idx == len(bt.words) - 1
            if (
                is_last
                or len(cur_words) >= 8
                or (is_punct and len(cur_words) >= 3)
                or (is_comma and len(cur_words) >= 6)
            ):
                groups.append((g_start, g_end, cur_words))
                cur_words = []
        if cur_words:
            groups.append((g_start, g_end, cur_words))

    html_parts: list[str] = []
    js_parts: list[str] = []
    for i, (st, en, words) in enumerate(groups):
        if st >= ch_dur - 0.15:
            continue
        gid = f"cap-{i}"
        rendered_words: list[str] = []
        used_em = False
        for raw_w in words:
            nw = _norm(raw_w)
            if not used_em and nw in EMPHASIS_WORDS:
                rendered_words.append(f"<em>{esc(raw_w)}</em>")
                used_em = True
            else:
                rendered_words.append(esc(raw_w))
        html_parts.append(f'<div class="cap-grp" id="{gid}">{" ".join(rendered_words)}</div>')
        next_st = groups[i + 1][0] if i + 1 < len(groups) else ch_dur
        hold_end = min(next_st - 0.04, en + 0.34, ch_dur - 0.08)
        js_parts.append(
            f'tl.fromTo("#{gid}", {{ opacity: 0, y: 12 }}, '
            f'{{ opacity: 1, y: 0, duration: 0.12, ease: "power2.out" }}, {max(0.0, st - 0.04):.3f});'
        )
        if hold_end > st + 0.14:
            js_parts.append(
                f'tl.to("#{gid}", {{ opacity: 0, duration: 0.10, ease: "power2.in" }}, {hold_end:.3f});'
            )
    return "\n  ".join(html_parts), "\n      ".join(js_parts)


def polar_map_svg_content() -> str:
    """Clean stylized Cold War northern-hemisphere bunker wall map (North America -> Arctic -> USSR)."""
    # Coordinates inside 1920x1080 viewBox placing Malmstrom AFB, Montana left-of-center & Moscow right.
    return """
      <defs>
        <radialGradient id="map-glow" cx="50%" cy="46%" r="58%">
          <stop offset="0%" stop-color="#1d242e" />
          <stop offset="100%" stop-color="#0b0e12" />
        </radialGradient>
        <filter id="glow-red" x="-40%" y="-40%" width="180%" height="180%">
          <feGaussianBlur stdDeviation="5" result="b" />
          <feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
        </filter>
      </defs>
      <rect width="1920" height="1080" fill="url(#map-glow)" />
      <!-- Subtle polar tactical grid -->
      <g stroke="rgba(232,168,56,0.09)" stroke-width="1.2" fill="none">
        <circle cx="960" cy="430" r="180" stroke-dasharray="6 8" />
        <circle cx="960" cy="430" r="360" />
        <circle cx="960" cy="430" r="540" />
        <circle cx="960" cy="430" r="720" />
        <line x1="960" y1="0" x2="960" y2="1080" />
        <line x1="0" y1="430" x2="1920" y2="430" />
        <line x1="220" y1="80" x2="1700" y2="780" />
        <line x1="1700" y1="80" x2="220" y2="780" />
      </g>
      <!-- Stylized accurate northern landmasses (North America, Greenland, Europe, USSR) -->
      <g fill="#222830" stroke="rgba(237,230,214,0.28)" stroke-width="2" stroke-linejoin="round">
        <!-- North America + Alaska -->
        <path d="M 110 380 L 185 320 L 290 300 L 395 270 L 495 280 L 580 340
          L 640 420 L 625 510 L 595 570 L 555 645 L 485 735 L 415 775
          L 340 735 L 280 680 L 220 620 L 160 550 L 120 465 Z" />
        <!-- Greenland -->
        <path d="M 730 190 L 825 145 L 915 168 L 930 255 L 875 335 L 795 340 L 745 270 Z" />
        <!-- Iceland / UK / Scandinavia -->
        <path d="M 970 305 L 1030 285 L 1055 320 L 1005 340 Z" />
        <path d="M 1055 420 L 1110 385 L 1135 445 L 1085 480 Z" />
        <path d="M 1100 250 L 1200 205 L 1265 255 L 1225 360 L 1140 355 L 1115 300 Z" />
        <!-- Continental Europe & USSR -->
        <path d="M 1060 535 L 1165 490 L 1265 415 L 1365 305 L 1510 240 L 1690 220
          L 1845 265 L 1890 420 L 1820 570 L 1695 660 L 1530 700 L 1390 665
          L 1280 685 L 1170 670 L 1080 645 Z" />
      </g>
      <!-- Montana highlight contour -->
      <rect x="332" y="518" width="92" height="58" rx="4" fill="rgba(232,168,56,0.12)"
        stroke="#e8a838" stroke-width="2" stroke-dasharray="5 4" />
      <!-- Origin: Malmstrom AFB, Montana -->
      <g id="origin-mt" transform="translate(378,546)">
        <circle r="18" fill="none" stroke="#e8a838" stroke-width="2.5" opacity="0.7" />
        <circle r="7" fill="#e8a838" />
        <text x="-12" y="56" text-anchor="middle" font-family="Special Elite, serif"
          font-size="18" fill="#e8a838" letter-spacing="2">MALMSTROM, MT</text>
      </g>
      <!-- Target: Moscow / Serpukhov-15 -->
      <g id="target-msk" transform="translate(1392,482)">
        <circle id="msk-ring-1" r="22" fill="none" stroke="#ef3340" stroke-width="2.5" opacity="0.8" />
        <circle id="msk-ring-2" r="46" fill="none" stroke="#ef3340" stroke-width="1.5" opacity="0.35" />
        <line x1="-18" y1="0" x2="18" y2="0" stroke="#ef3340" stroke-width="2" />
        <line x1="0" y1="-18" x2="0" y2="18" stroke="#ef3340" stroke-width="2" />
        <circle r="6" fill="#ef3340" />
        <text x="0" y="68" text-anchor="middle" font-family="Special Elite, serif"
          font-size="19" fill="#f6f0e3" letter-spacing="2">MOSCOW · SERPUKHOV-15</text>
      </g>
      <!-- 5 Ballistic arcs from Malmstrom (378,546) -> Moscow (1392,482) -->
      <g fill="none" stroke-linecap="round" filter="url(#glow-red)">
        <path id="m-arc-1" class="m-arc" d="M 378 546 Q 860 110, 1392 482" stroke="#ef3340" stroke-width="4.5" />
        <path id="m-arc-2" class="m-arc" d="M 378 546 Q 885 150, 1392 482" stroke="#ef3340" stroke-width="4" />
        <path id="m-arc-3" class="m-arc" d="M 378 546 Q 835 80, 1392 482" stroke="#ef3340" stroke-width="4" />
        <path id="m-arc-4" class="m-arc" d="M 378 546 Q 910 190, 1392 482" stroke="#ef3340" stroke-width="3.6" />
        <path id="m-arc-5" class="m-arc" d="M 378 546 Q 800 52, 1392 482" stroke="#ef3340" stroke-width="3.6" />
      </g>
      <g id="m-heads">
        <circle id="m-head-1" r="8" fill="#fff2d0" stroke="#ef3340" stroke-width="3.5" opacity="0" />
        <circle id="m-head-2" r="7.5" fill="#fff2d0" stroke="#ef3340" stroke-width="3.5" opacity="0" />
        <circle id="m-head-3" r="7.5" fill="#fff2d0" stroke="#ef3340" stroke-width="3.5" opacity="0" />
        <circle id="m-head-4" r="7" fill="#fff2d0" stroke="#ef3340" stroke-width="3.5" opacity="0" />
        <circle id="m-head-5" r="7" fill="#fff2d0" stroke="#ef3340" stroke-width="3.5" opacity="0" />
      </g>
    """


def wrap_html_shell(
    title: str,
    ch_dur: float,
    scenes_html: str,
    captions_html: str,
    extra_css: str,
    timeline_js: str,
) -> str:
    """Wrap chapter scenes into a valid offline HyperFrames 1920x1080@30 GSAP composition."""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>{esc(title)}</title>
<style>
  {shared_bunker_css()}
  {extra_css}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-duration="{ch_dur:.3f}"
  data-fps="30" data-width="{W}" data-height="{H}">
  {scenes_html}
  <div id="flash-ov"></div>
  <div class="scanlines"></div>
  <div class="film-grain"></div>
  <div id="captions">
  {captions_html}
  </div>
</div>
<script src="assets/vendor/gsap.min.js"></script>
<script>
  gsap.defaults({{ overwrite: "auto" }});
  const tl = gsap.timeline({{ paused: true }});

  function setupStroke(id) {{
    const el = document.getElementById(id);
    if (!el || !el.getTotalLength) return 0;
    const len = el.getTotalLength();
    el.style.strokeDasharray = String(len);
    el.style.strokeDashoffset = String(len);
    return len;
  }}

  function setRip(rimId, innerId, p) {{
    const rimEl = document.getElementById(rimId);
    const inEl = document.getElementById(innerId);
    if (!rimEl || !inEl) return;
    const xBase = 108 - p * 124;
    const steps = 28;
    const ptsIn = [];
    const ptsRim = [];
    for (let i = 0; i <= steps; i++) {{
      const y = (i / steps) * 100;
      const j = (((i * 37 + 13) % 11 - 5) * 0.42 + ((i * 19 + 7) % 7 - 3) * 0.35);
      ptsIn.push((xBase + j).toFixed(2) + "% " + y.toFixed(2) + "%");
      ptsRim.push((xBase + j - 1.8).toFixed(2) + "% " + y.toFixed(2) + "%");
    }}
    inEl.style.clipPath = "polygon(0% 0%, " + ptsIn.join(", ") + ", 0% 100%)";
    rimEl.style.clipPath = "polygon(0% 0%, " + ptsRim.join(", ") + ", 0% 100%)";
  }}

  function showScene(id, t) {{
    tl.set("#" + id, {{ autoAlpha: 1 }}, t);
  }}
  function hideScene(id, t) {{
    tl.set("#" + id, {{ autoAlpha: 0 }}, t);
  }}
  function warmFlash(at) {{
    const st = Math.max(0, at - 0.05);
    tl.to("#flash-ov", {{ opacity: 0.62, duration: 0.05, ease: "none" }}, st);
    tl.to("#flash-ov", {{ opacity: 0, duration: 0.22, ease: "power2.out" }}, at);
  }}
  function animateDust(prefix, tStart, dur, count) {{
    for (let i = 0; i < count; i++) {{
      const dx = ((i % 2 === 0 ? 1 : -1) * (18 + (i % 4) * 10));
      const dy = -(24 + (i % 5) * 14);
      tl.fromTo(
        "#" + prefix + "-d" + i,
        {{ x: 0, y: 0 }},
        {{ x: dx, y: dy, duration: Math.max(0.5, dur), ease: "none" }},
        tStart
      );
    }}
  }}

  {timeline_js}

  // Anchor timeline length to exact chapter audio span.
  tl.to({{}}, {{ duration: 0.001 }}, {ch_dur:.3f});
  window.__timelines = window.__timelines || {{}};
  window.__timelines["main"] = tl;
</script>
</body>
</html>"""


def write_project_assets(proj_dir: Path, shot_map: dict[str, Path], repo_root: Path) -> set[str]:
    """Copy vendored GSAP, OFL fonts, desk/paper textures, and chapter FLUX plates into proj_dir."""
    vendor_dst = proj_dir / "assets" / "vendor"
    fonts_dst = proj_dir / "assets" / "fonts"
    tex_dst = proj_dir / "assets" / "textures"
    plates_dst = proj_dir / "assets" / "plates"
    for d in (vendor_dst, fonts_dst, tex_dst, plates_dst):
        d.mkdir(parents=True, exist_ok=True)

    shutil.copy2(repo_root / "assets" / "vendor" / "gsap.min.js", vendor_dst / "gsap.min.js")
    for f in (repo_root / "assets" / "fonts").glob("*.woff2"):
        shutil.copy2(f, fonts_dst / f.name)
    for t in (repo_root / "assets" / "textures").glob("*.jpg"):
        shutil.copy2(t, tex_dst / t.name)

    available: set[str] = set()
    from PIL import Image

    for sid, src in shot_map.items():
        if src.exists():
            dst = plates_dst / f"{sid}.jpg"
            try:
                with Image.open(src) as im:
                    im.convert("RGB").save(dst, format="JPEG", quality=92)
                available.add(sid)
            except Exception:
                pass
    return available
