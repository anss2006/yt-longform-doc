from __future__ import annotations

import html
import json
import sys
from collections.abc import Callable
from pathlib import Path

_EP_DIR = Path(__file__).resolve().parent
if str(_EP_DIR) not in sys.path:
    sys.path.insert(0, str(_EP_DIR))

from scene_assets import (
    build_caption_js,
    stage_ep8_media,
    word_time,
    wrap_ep8_html,
)
from src.bespoke import BespokeChapterSpec
from src.media import BeatMedia
from src.schema import BeatTiming, Episode


def _write_hf_json(proj_dir: Path, name: str) -> None:
    proj_dir.mkdir(parents=True, exist_ok=True)
    cfg = {"name": name, "entry": "index.html", "width": 1920, "height": 1080, "fps": 30}
    (proj_dir / "hyperframes.json").write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")


def _by_id(timings: list[BeatTiming]) -> dict[str, BeatTiming]:
    return {bt.beat_id: bt for bt in timings}


def _beat_slice(timings: list[BeatTiming], start_id: str, end_id: str) -> list[BeatTiming]:
    out: list[BeatTiming] = []
    inside = False
    for bt in timings:
        if bt.beat_id == start_id:
            inside = True
        if inside:
            out.append(bt)
        if bt.beat_id == end_id:
            break
    return out


# --- 8 Rapid-Cut Shonen-Growth Editorial Archetypes (2.2s - 3.6s per cut, zero lag!) ---

def _cut_annotated_plate(
    sid: str,
    bg: str,
    tag_text: str,
    chalk_top: str,
    chalk_bot: str,
    chyron_title: str,
    chyron_sub: str,
    t0: float,
    dur: float,
    dark_bg: bool = False,
) -> tuple[str, str]:
    cls = "bg-plate dark" if dark_bg else "bg-plate"
    body = f"""
    <div class="cut" id="{sid}">
      <img class="{cls}" id="{sid}-bg" src="assets/media/{bg}" alt="" />
      <svg id="{sid}-svg" viewBox="0 0 1920 1080" style="position:absolute;inset:0;width:1920px;height:1080px;z-index:20;">
        <circle id="{sid}-c1" cx="960" cy="510" r="245" fill="none" stroke="#D92B21" stroke-width="5" stroke-dasharray="1540" stroke-dashoffset="1540" />
        <line id="{sid}-l1" x1="590" y1="510" x2="1330" y2="510" stroke="#D92B21" stroke-width="4" stroke-dasharray="740" stroke-dashoffset="740" />
        <circle cx="960" cy="510" r="10" fill="#D92B21" />
      </svg>
      <div class="chalk-note" id="{sid}-ct" style="left:1140px;top:170px;opacity:0;">{html.escape(chalk_top)}</div>
      <div class="chalk-note" id="{sid}-cb" style="left:180px;top:690px;opacity:0;">{html.escape(chalk_bot)}</div>
      <div class="red-tag" id="{sid}-tag" style="right:110px;bottom:175px;opacity:0;">{html.escape(tag_text)}</div>
      <div class="chyron" id="{sid}-ch">
        <div class="chyron-title">{html.escape(chyron_title)}</div>
        <div class="chyron-sub">{html.escape(chyron_sub)}</div>
      </div>
    </div>"""
    js = f"""
tl.fromTo('#{sid}-bg', {{ scale: 1.02 }}, {{ scale: 1.11, duration: {dur:.3f}, ease: 'none' }}, {t0:.3f});
tl.to('#{sid}-c1', {{ strokeDashoffset: 0, duration: {min(0.85, dur * 0.4):.3f}, ease: 'power2.out' }}, {t0 + 0.15:.3f});
tl.to('#{sid}-l1', {{ strokeDashoffset: 0, duration: {min(0.65, dur * 0.35):.3f}, ease: 'power2.out' }}, {t0 + 0.45:.3f});
tl.fromTo('#{sid}-ct', {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.45, ease: 'power2.out' }}, {t0 + 0.35:.3f});
tl.fromTo('#{sid}-cb', {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.45, ease: 'power2.out' }}, {t0 + 0.70:.3f});
tl.fromTo('#{sid}-tag', {{ opacity: 0, scale: 1.35, rotation: -3 }}, {{ opacity: 1, scale: 1, rotation: -1.5, duration: 0.35, ease: 'back.out(2)' }}, {t0 + min(1.0, dur * 0.48):.3f});
"""
    return body, js


def _cut_source_highlight(
    sid: str,
    before: str,
    highlight: str,
    after: str,
    source_title: str,
    source_sub: str,
    t0: float,
    dur: float,
) -> tuple[str, str]:
    body = f"""
    <div class="cut" id="{sid}">
      <div class="page-sheet" id="{sid}-pg" style="left:350px;top:170px;transform:rotate(-1.8deg);">
        <span>{html.escape(before)} </span>
        <span class="hi-line" id="{sid}-hi">{html.escape(highlight)}</span>
        <span> {html.escape(after)}</span>
      </div>
      <div class="spotlight-mask"></div>
      <div class="chyron" id="{sid}-ch">
        <div class="chyron-title">{html.escape(source_title)}</div>
        <div class="chyron-sub">{html.escape(source_sub)}</div>
      </div>
    </div>"""
    js = f"""
tl.fromTo('#{sid}-pg', {{ scale: 0.98, y: 24, rotation: -2.2 }}, {{ scale: 1.05, y: -14, rotation: -1.1, duration: {dur:.3f}, ease: 'none' }}, {t0:.3f});
tl.to('#{sid}-hi', {{ backgroundSize: '100% 100%', duration: {min(1.3, dur * 0.55):.3f}, ease: 'power2.inOut' }}, {t0 + 0.28:.3f});
"""
    return body, js


def _cut_title_split_portrait(
    sid: str,
    kicker: str,
    big1: str,
    big2: str,
    tail_white: str,
    tail_red: str,
    t0: float,
    dur: float,
) -> tuple[str, str]:
    body = f"""
    <div class="cut" id="{sid}">
      <div class="red-circle" id="{sid}-rc" style="width:650px;height:650px;right:155px;top:195px;"></div>
      <img class="cutout" id="{sid}-t" src="assets/media/cut_newton_top.png" style="right:208px;top:98px;width:540px;" alt="" />
      <img class="cutout" id="{sid}-e" src="assets/media/cut_newton_eyes.png" style="right:208px;top:276px;width:540px;" alt="" />
      <img class="cutout" id="{sid}-b" src="assets/media/cut_newton_bottom.png" style="right:208px;top:376px;width:540px;" alt="" />
      <div style="position:absolute;left:110px;top:195px;z-index:30;">
        <div id="{sid}-k" style="font-size:66px;font-weight:800;letter-spacing:2px;color:#EAE5D9;">{html.escape(kicker)}</div>
        <div style="width:210px;height:8px;background:#D92B21;margin:14px 0 22px 0;"></div>
        <div class="display-h1" id="{sid}-h1">{html.escape(big1)}<br/>{html.escape(big2)}</div>
        <div id="{sid}-tail" style="font-size:96px;font-weight:900;margin-top:24px;letter-spacing:1px;">
          <span>{html.escape(tail_white)} </span><span class="red-txt">{html.escape(tail_red)}</span>
        </div>
      </div>
    </div>"""
    js = f"""
tl.fromTo('#{sid}-rc', {{ scale: 0.2, opacity: 0 }}, {{ scale: 1, opacity: 1, duration: 0.55, ease: 'back.out(1.6)' }}, {t0:.3f});
tl.fromTo('#{sid}-t', {{ x: -16, opacity: 0 }}, {{ x: -14, opacity: 1, duration: 0.45 }}, {t0 + 0.12:.3f});
tl.fromTo('#{sid}-e', {{ x: 0, opacity: 0 }}, {{ x: 42, opacity: 1, duration: 0.55, ease: 'power3.out' }}, {t0 + 0.30:.3f});
tl.fromTo('#{sid}-b', {{ x: 0, opacity: 0 }}, {{ x: -6, opacity: 1, duration: 0.45 }}, {t0 + 0.18:.3f});
tl.fromTo('#{sid}-h1', {{ x: -60, opacity: 0 }}, {{ x: 0, opacity: 1, duration: 0.5, ease: 'power3.out' }}, {t0 + 0.15:.3f});
tl.fromTo('#{sid}-tail', {{ y: 40, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 0.45, ease: 'back.out(1.8)' }}, {t0 + 0.55:.3f});
"""
    return body, js


def _cut_chapter_card(
    sid: str,
    part_label: str,
    title_l1: str,
    title_l2: str,
    circle_big: str,
    t0: float,
    dur: float,
) -> tuple[str, str]:
    body = f"""
    <div class="cut" id="{sid}">
      <div class="red-circle" id="{sid}-rc" style="width:660px;height:660px;right:160px;top:195px;display:flex;align-items:center;justify-content:center;">
        <div id="{sid}-num" style="font-size:210px;font-weight:900;color:#EAE5D9;letter-spacing:-4px;text-shadow:0 14px 36px rgba(0,0,0,0.45);">{html.escape(circle_big)}</div>
      </div>
      <div style="position:absolute;left:120px;top:290px;z-index:25;max-width:880px;">
        <div class="part-badge" id="{sid}-pb">{html.escape(part_label)}</div>
        <div class="display-h1" id="{sid}-tt">{html.escape(title_l1)}<br/>{html.escape(title_l2)}</div>
      </div>
    </div>"""
    js = f"""
tl.fromTo('#{sid}-pb', {{ x: -50, opacity: 0 }}, {{ x: 0, opacity: 1, duration: 0.35, ease: 'power3.out' }}, {t0:.3f});
tl.fromTo('#{sid}-tt', {{ y: 36, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 0.45, ease: 'power3.out' }}, {t0 + 0.10:.3f});
tl.fromTo('#{sid}-rc', {{ scale: 0.35, opacity: 0 }}, {{ scale: 1.04, opacity: 1, duration: 0.55, ease: 'back.out(1.7)' }}, {t0 + 0.12:.3f});
tl.to('#{sid}-rc', {{ scale: 1.12, duration: {max(0.4, dur - 0.65):.3f}, ease: 'none' }}, {t0 + 0.65:.3f});
"""
    return body, js


def _cut_cutout_hero(
    sid: str,
    cutout_file: str,
    headline: str,
    accent_word: str,
    sub_bullets: list[str],
    stamp: str,
    t0: float,
    dur: float,
    flip_side: bool = False,
) -> tuple[str, str]:
    c_pos = "left:150px;top:170px;" if flip_side else "right:150px;top:170px;"
    img_pos = "left:195px;top:145px;height:730px;" if flip_side else "right:195px;top:145px;height:730px;"
    txt_pos = "right:110px;top:210px;width:820px;" if flip_side else "left:110px;top:210px;width:820px;"
    bullets_html = "".join(
        f'<div class="b-item" style="font-family:var(--font-serif);font-size:36px;color:#DCD5C5;margin-top:20px;border-left:5px solid #D92B21;padding-left:20px;opacity:0;">{html.escape(b)}</div>'
        for b in sub_bullets
    )
    stamp_html = (
        f'<div class="stamp-box" id="{sid}-st" style="left:50%;bottom:160px;transform:translateX(-50%) rotate(-4deg);opacity:0;z-index:40;">{html.escape(stamp)}</div>'
        if stamp
        else ""
    )
    body = f"""
    <div class="cut" id="{sid}">
      <div class="red-circle" id="{sid}-rc" style="width:620px;height:620px;{c_pos}"></div>
      <img class="cutout" id="{sid}-img" src="assets/media/{cutout_file}" style="{img_pos}" alt="" />
      <div style="position:absolute;{txt_pos}z-index:25;">
        <div class="display-h2" id="{sid}-h">{html.escape(headline)} <span class="red-txt">{html.escape(accent_word)}</span></div>
        <div id="{sid}-bl">{bullets_html}</div>
      </div>
      {stamp_html}
    </div>"""
    js = f"""
tl.fromTo('#{sid}-rc', {{ scale: 0.5, opacity: 0 }}, {{ scale: 1, opacity: 1, duration: 0.45, ease: 'back.out(1.6)' }}, {t0:.3f});
tl.fromTo('#{sid}-img', {{ y: 60, scale: 0.94, opacity: 0 }}, {{ y: 0, scale: 1.03, opacity: 1, duration: 0.55, ease: 'power3.out' }}, {t0 + 0.08:.3f});
tl.fromTo('#{sid}-h', {{ x: -40, opacity: 0 }}, {{ x: 0, opacity: 1, duration: 0.4 }}, {t0 + 0.12:.3f});
tl.to('#{sid}-bl .b-item', {{ opacity: 1, x: 0, stagger: 0.35, duration: 0.35, ease: 'power2.out' }}, {t0 + 0.35:.3f});
"""
    if stamp:
        js += f"tl.fromTo('#{sid}-st', {{ opacity: 0, scale: 1.8 }}, {{ opacity: 1, scale: 1, duration: 0.3, ease: 'back.out(2)' }}, {t0 + min(1.2, dur * 0.55):.3f});\n"
    return body, js


def _cut_cranium_orbit(
    sid: str,
    l1: str,
    l2: str,
    l3_red: str,
    t0: float,
    dur: float,
) -> tuple[str, str]:
    """Signature Shonen-Growth split-cranium reveal with spinning wireframe orbit inside Newton's head."""
    body = f"""
    <div class="cut" id="{sid}">
      <svg id="{sid}-orb" viewBox="0 0 600 420" style="position:absolute;left:760px;top:220px;width:600px;height:420px;z-index:15;">
        <ellipse cx="300" cy="210" rx="230" ry="86" fill="none" stroke="#EAE5D9" stroke-width="3" opacity="0.85" />
        <ellipse cx="300" cy="210" rx="230" ry="86" fill="none" stroke="#D92B21" stroke-width="3.5" transform="rotate(32 300 210)" />
        <ellipse cx="300" cy="210" rx="230" ry="86" fill="none" stroke="#EAE5D9" stroke-width="2.5" transform="rotate(-32 300 210)" opacity="0.7" />
        <polygon points="300,130 375,260 225,260" fill="none" stroke="#D92B21" stroke-width="5" />
        <circle cx="300" cy="210" r="14" fill="#D92B21" />
      </svg>
      <img class="cutout" id="{sid}-top" src="assets/media/cut_newton_top.png" style="left:820px;top:170px;width:480px;z-index:25;" alt="" />
      <img class="cutout" id="{sid}-bot" src="assets/media/cut_newton_bottom.png" style="left:820px;top:430px;width:480px;z-index:25;" alt="" />
      <div style="position:absolute;left:120px;top:250px;z-index:30;">
        <div class="display-h1" style="font-size:112px;" id="{sid}-t1">{html.escape(l1)}</div>
        <div class="display-h1" style="font-size:112px;" id="{sid}-t2">{html.escape(l2)}</div>
        <div class="display-h1 red-txt" style="font-size:112px;" id="{sid}-t3">{html.escape(l3_red)}</div>
      </div>
    </div>"""
    js = f"""
tl.fromTo('#{sid}-top', {{ y: 120, rotation: 0 }}, {{ y: -90, rotation: -7, duration: 0.75, ease: 'power3.out' }}, {t0 + 0.1:.3f});
tl.fromTo('#{sid}-orb', {{ scale: 0.3, opacity: 0, rotation: -20 }}, {{ scale: 1, opacity: 1, rotation: 55, duration: {dur:.3f}, ease: 'power1.out' }}, {t0 + 0.15:.3f});
tl.fromTo('#{sid}-t1', {{ x: -40, opacity: 0 }}, {{ x: 0, opacity: 1, duration: 0.35 }}, {t0 + 0.12:.3f});
tl.fromTo('#{sid}-t2', {{ x: -40, opacity: 0 }}, {{ x: 0, opacity: 1, duration: 0.35 }}, {t0 + 0.55:.3f});
tl.fromTo('#{sid}-t3', {{ x: -40, opacity: 0 }}, {{ x: 0, opacity: 1, duration: 0.35 }}, {t0 + 0.95:.3f});
"""
    return body, js


def _cut_window_grid(
    sid: str,
    label_big: str,
    label_sub: str,
    lit_idx: int,
    t0: float,
    dur: float,
) -> tuple[str, str]:
    """Minimalist dark building window grid with one glowing amber study window (Shonen-Growth Hotel New Yorker motif)."""
    cells = []
    for i in range(40):
        bg = "#E8B059" if i == lit_idx else ("#23252A" if i % 3 == 0 else "#18191D")
        glow = "box-shadow:0 0 38px rgba(232,176,89,0.85);" if i == lit_idx else ""
        cells.append(f'<div style="background:{bg};{glow}border-radius:2px;"></div>')
    body = f"""
    <div class="cut" id="{sid}">
      <div id="{sid}-grid" style="position:absolute;left:510px;top:90px;width:900px;height:900px;background:#0e0f12;border:6px solid #2a2c32;padding:42px;display:grid;grid-template-columns:repeat(8,1fr);gap:22px;">
        {''.join(cells)}
      </div>
      <div style="position:absolute;right:96px;top:370px;text-align:right;z-index:30;">
        <div class="display-h1" id="{sid}-lb" style="font-size:148px;">{html.escape(label_big)}</div>
        <div style="font-size:40px;letter-spacing:4px;color:#C7C0B0;margin-top:8px;">{html.escape(label_sub)}</div>
      </div>
    </div>"""
    js = f"""
tl.fromTo('#{sid}-grid', {{ scale: 0.95 }}, {{ scale: 1.38, x: -90, y: 40, duration: {dur:.3f}, ease: 'power1.inOut' }}, {t0:.3f});
tl.fromTo('#{sid}-lb', {{ opacity: 0, x: 40 }}, {{ opacity: 1, x: 0, duration: 0.45 }}, {t0 + 0.25:.3f});
"""
    return body, js


def _cut_my_take(
    sid: str,
    pill: str,
    quote_l1: str,
    quote_red: str,
    t0: float,
    dur: float,
) -> tuple[str, str]:
    body = f"""
    <div class="cut" id="{sid}">
      <div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:0 190px;text-align:center;">
        <div class="my-take-pill" id="{sid}-p">{html.escape(pill)}</div>
        <div class="display-h2" id="{sid}-q1" style="font-size:74px;line-height:1.18;">{html.escape(quote_l1)}</div>
        <div class="display-h2 red-txt" id="{sid}-q2" style="font-size:78px;margin-top:18px;">{html.escape(quote_red)}</div>
      </div>
    </div>"""
    js = f"""
tl.fromTo('#{sid}-p', {{ opacity: 0, y: -16 }}, {{ opacity: 1, y: 0, duration: 0.3 }}, {t0:.3f});
tl.fromTo('#{sid}-q1', {{ opacity: 0, y: 24 }}, {{ opacity: 1, y: 0, duration: 0.45, ease: 'power2.out' }}, {t0 + 0.18:.3f});
tl.fromTo('#{sid}-q2', {{ opacity: 0, scale: 0.92 }}, {{ opacity: 1, scale: 1, duration: 0.45, ease: 'back.out(1.6)' }}, {t0 + min(0.85, dur * 0.45):.3f});
"""
    return body, js


def _cut_red_punch(
    sid: str,
    big_text: str,
    sub_text: str,
    t0: float,
    dur: float,
) -> tuple[str, str]:
    """Full-bleed vermilion red impact card (like Shonen-Growth's punch into the giant 3 at 0:37)."""
    body = f"""
    <div class="cut" id="{sid}" style="background:radial-gradient(circle at 50% 48%, #E5352A 0%, #A91B13 100%);">
      <div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;">
        <div id="{sid}-big" style="font-size:260px;font-weight:900;color:#EAE5D9;line-height:0.95;text-shadow:0 24px 60px rgba(0,0,0,0.45);">{html.escape(big_text)}</div>
        <div id="{sid}-sub" style="font-size:48px;font-weight:800;letter-spacing:6px;color:#141416;background:#EAE5D9;padding:10px 30px;margin-top:26px;text-transform:uppercase;">{html.escape(sub_text)}</div>
      </div>
    </div>"""
    js = f"""
tl.fromTo('#{sid}-big', {{ scale: 0.55, opacity: 0 }}, {{ scale: 1.04, opacity: 1, duration: 0.42, ease: 'back.out(1.8)' }}, {t0:.3f});
tl.to('#{sid}-big', {{ scale: 1.12, duration: {max(0.3, dur - 0.42):.3f}, ease: 'none' }}, {t0 + 0.42:.3f});
tl.fromTo('#{sid}-sub', {{ y: 24, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 0.35 }}, {t0 + 0.25:.3f});
"""
    return body, js


def _assemble_chapter(
    chapter_index: int,
    chapter_id: str,
    title: str,
    timings: list[BeatTiming],
    out_root: Path,
    cut_builders: list[tuple[str, Callable[[str, float, float], tuple[str, str]]]],
) -> BespokeChapterSpec:
    proj_dir = out_root / chapter_id
    _write_hf_json(proj_dir, chapter_id)
    stage_ep8_media(proj_dir)

    seg_start = timings[0].start if timings else 0.0
    seg_end = timings[-1].end if timings else 30.0
    duration_s = max(4.0, seg_end - seg_start)

    n = max(1, len(cut_builders))
    step = duration_s / n
    html_parts: list[str] = []
    js_parts: list[str] = []

    for idx, (sid, fn) in enumerate(cut_builders):
        t0 = idx * step
        dur = step if idx < n - 1 else max(0.5, duration_s - t0)
        body, cut_js = fn(sid, t0, dur)
        html_parts.append(body)
        js_parts.append(f"tl.set('#{sid}', {{ autoAlpha: 1 }}, {t0:.3f});")
        js_parts.append(cut_js)
        if idx < n - 1:
            js_parts.append(f"tl.set('#{sid}', {{ autoAlpha: 0 }}, {t0 + dur:.3f});")

    js_parts.append(build_caption_js(timings, seg_start))

    doc = wrap_ep8_html(
        title=title,
        duration_s=duration_s,
        scenes_html="\n".join(html_parts),
        timeline_js="\n".join(js_parts),
    )
    (proj_dir / "index.html").write_text(doc, encoding="utf-8")
    return BespokeChapterSpec(
        chapter_index=chapter_index,
        chapter_id=chapter_id,
        title=title,
        project_dir=proj_dir,
        duration_s=duration_s,
    )


def build_chapters(
    episode: Episode,
    beat_timings: list[BeatTiming],
    shot_media_by_beat: list[list[BeatMedia | None]],
    out_root: Path,
    total_duration: float,
) -> list[BespokeChapterSpec]:
    del episode, shot_media_by_beat, total_duration

    # CHAPTER 1: The Bodkin (12 rapid cuts, ~3.0s avg)
    ch1 = _beat_slice(beat_timings, "nw_b1", "nw_b3")
    s1 = _assemble_chapter(
        1, "ch01_the_bodkin", "The Bodkin", ch1, out_root,
        cut_builders=[
            ("c1_01", lambda s, t, d: _cut_annotated_plate(
                s, "bg_eye_diagram.png", "BODKIN EXPERIMENT", "d = 24 mm", "pressure -> color rings",
                "CAMBRIDGE, 1665", "Optical pressure test", t, d, False,
            )),
            ("c1_02", lambda s, t, d: _cut_red_punch(s, "EYE", "BEHIND THE SOCKET", t, d)),
            ("c1_03", lambda s, t, d: _cut_annotated_plate(
                s, "bg_manuscript.png", "SKETCHED LIVE", "Fig. 1 — Retinal Arc", "Trinity Notebook",
                "MS ADD. 3996", "Cambridge University Library", t, d, False,
            )),
            ("c1_04", lambda s, t, d: _cut_source_highlight(
                s,
                "I took a bodkin and put it betwixt my eye and the bone as near to the backside of my eye as I could:",
                "and pressing my eye with the end of it there appeared several white, dark and coloured circles.",
                "Which circles were plainest when I continued to rub my eye.",
                "ISAAC NEWTON, 1665", "Trinity College Notebook (MS Add. 3996)", t, d,
            )),
            ("c1_05", lambda s, t, d: _cut_red_punch(s, "3 DAYS", "LOCKED IN TOTAL DARKNESS", t, d)),
            ("c1_06", lambda s, t, d: _cut_annotated_plate(
                s, "bg_prism.png", "STARED AT THE SUN", "Mirror reflection test", "Afterimage study",
                "OPTICAL HAZARD", "Three days recovering in the dark", t, d, True,
            )),
            ("c1_07", lambda s, t, d: _cut_cutout_hero(
                s, "cut_newton.png", "THE MAN WHO WROTE", "GRAVITY",
                ["Steers every modern satellite", "Every rocket trajectory", "Every bridge standing"],
                "", t, d, False,
            )),
            ("c1_08", lambda s, t, d: _cut_title_split_portrait(
                s, "NOTHING ABOUT", "ISAAC", "NEWTON", "FEELS", "NORMAL", t, d,
            )),
        ],
    )

    # CHAPTER 2: Part 1 — The Rules (11 rapid cuts)
    ch2 = _beat_slice(beat_timings, "nw_b4", "nw_b6")
    s2 = _assemble_chapter(
        2, "ch02_the_rules", "Part 1: The Rules", ch2, out_root,
        cut_builders=[
            ("c2_01", lambda s, t, d: _cut_chapter_card(s, "PART 1", "THE", "RULES", "1x", t, d)),
            ("c2_02", lambda s, t, d: _cut_red_punch(s, "1x", "LAUGHED ONCE IN 5 YEARS", t, d)),
            ("c2_03", lambda s, t, d: _cut_window_grid(s, "TRINITY", "CAMBRIDGE · 2:00 AM", 13, t, d)),
            ("c2_04", lambda s, t, d: _cut_source_highlight(
                s,
                "In five years of serving him at Cambridge, his assistant Humphrey Newton recalled:",
                "he never knew him to take any recreation, and saw him laugh only once",
                "— when someone asked what use Euclid's geometry could possibly be.",
                "HUMPHREY NEWTON", "Memoirs of Isaac Newton (1728)", t, d,
            )),
            ("c2_05", lambda s, t, d: _cut_cutout_hero(
                s, "cut_newton.png", "UNTOUCHED", "MEALS",
                ["Trays left cold outside his door", "Walked to dinner, forgot why", "Turned straight back to his desk"],
                "SOLITUDE", t, d, True,
            )),
            ("c2_06", lambda s, t, d: _cut_annotated_plate(
                s, "bg_manuscript.png", "NEVER MARRIED", "Zero romantic ties", "Criticism = War",
                "PERSONAL RULES", "Total intellectual isolation", t, d, True,
            )),
            ("c2_07", lambda s, t, d: _cut_my_take(
                s, "MY TAKE", "WE CANNOT DIAGNOSE HIM FROM 300 YEARS AWAY —",
                "BUT HIS MIND COULD NOT SWITCH OFF.", t, d,
            )),
            ("c2_08", lambda s, t, d: _cut_window_grid(s, "18 HRS", "AT THE DESK DAILY", 20, t, d)),
        ],
    )

    # CHAPTER 3: Part 2 — The Plague Year (11 rapid cuts)
    ch3 = _beat_slice(beat_timings, "nw_b7", "nw_b9")
    s3 = _assemble_chapter(
        3, "ch03_plague_year", "Part 2: The Plague Year", ch3, out_root,
        cut_builders=[
            ("c3_01", lambda s, t, d: _cut_chapter_card(s, "PART 2", "THE PLAGUE", "YEAR", "1665", t, d)),
            ("c3_02", lambda s, t, d: _cut_red_punch(s, "18 MO", "TOTAL QUARANTINE AT AGE 22", t, d)),
            ("c3_03", lambda s, t, d: _cut_annotated_plate(
                s, "bg_prism.png", "WHITE LIGHT SPLIT", "Shutter hole = 6 mm", "Refraction spectrum",
                "WOOLSTHORPE, 1666", "Experimentum Crucis", t, d, False,
            )),
            ("c3_04", lambda s, t, d: _cut_cranium_orbit(
                s, "CALCULUS", "OPTICS", "GRAVITY", t, d,
            )),
            ("c3_05", lambda s, t, d: _cut_annotated_plate(
                s, "bg_manuscript.png", "F = G(m1 m2)/r^2", "Fluxions (Calculus)", "Lunar orbit math",
                "ANNUS MIRABILIS", "1665–1666 Breakthroughs", t, d, False,
            )),
            ("c3_06", lambda s, t, d: _cut_red_punch(s, "20 YRS", "LOCKED IN A DRAWER", t, d)),
            ("c3_07", lambda s, t, d: _cut_cutout_hero(
                s, "cut_newton.png", "THE PRINCIPIA", "1687",
                ["Published only after Halley begged", "Three laws of motion", "Unified heaven and earth"],
                "PUBLISHED", t, d, False,
            )),
        ],
    )

    # CHAPTER 4: Part 3 — The Secret Million Words (11 rapid cuts)
    ch4 = _beat_slice(beat_timings, "nw_b10", "nw_b12")
    s4 = _assemble_chapter(
        4, "ch04_secret_alchemy", "Part 3: The Secret Million Words", ch4, out_root,
        cut_builders=[
            ("c4_01", lambda s, t, d: _cut_chapter_card(s, "PART 3", "THE SECRET", "MILLION", "1M+", t, d)),
            ("c4_02", lambda s, t, d: _cut_red_punch(s, "200 YRS", "HIDDEN FROM THE PUBLIC", t, d)),
            ("c4_03", lambda s, t, d: _cut_cutout_hero(
                s, "cut_alchemy.png", "1,000,000 WORDS", "ON ALCHEMY",
                ["More words than on physics", "Mercury, antimony, and lead", "Chasing the Philosopher's Stone"],
                "SECRET", t, d, False,
            )),
            ("c4_04", lambda s, t, d: _cut_annotated_plate(
                s, "bg_manuscript.png", "JEOVA SANCTUS UNUS", "30 years at the furnace", "Latin anagram",
                "ALCHEMICAL ARCHIVE", "Portsmouth Papers (Auctioned 1936)", t, d, True,
            )),
            ("c4_05", lambda s, t, d: _cut_source_highlight(
                s,
                "In a 1704 manuscript decoding the Book of Daniel, Newton wrote that the world",
                "may end later, but I see no reason for its ending sooner than the year 2060.",
                "This I mention not to assert when the time of the end shall be.",
                "ISAAC NEWTON, 1704", "Yahuda MS 7.3g · National Library of Israel", t, d,
            )),
            ("c4_06", lambda s, t, d: _cut_red_punch(s, "2060", "CALCULATED FROM PROPHECY", t, d)),
            ("c4_07", lambda s, t, d: _cut_my_take(
                s, "MY TAKE", "NEWTON WAS NOT THE FIRST OF THE AGE OF REASON —",
                "HE WAS THE LAST OF THE MAGICIANS.", t, d,
            )),
        ],
    )

    # CHAPTER 5: Part 4 — The Warden & The Feuds (11 rapid cuts)
    ch5 = _beat_slice(beat_timings, "nw_b13", "nw_b15")
    s5 = _assemble_chapter(
        5, "ch05_warden_feuds", "Part 4: The Warden & The Feuds", ch5, out_root,
        cut_builders=[
            ("c5_01", lambda s, t, d: _cut_chapter_card(s, "PART 4", "THE", "WARDEN", "1696", t, d)),
            ("c5_02", lambda s, t, d: _cut_cutout_hero(
                s, "cut_coins.png", "ROYAL MINT", "DETECTIVE",
                ["Tower of London, 1696", "Clipped & forged silver coinage", "100+ personal interrogations"],
                "UNDERCOVER", t, d, False,
            )),
            ("c5_03", lambda s, t, d: _cut_window_grid(s, "NEWGATE", "LONDON TAVERNS · 1699", 27, t, d)),
            ("c5_04", lambda s, t, d: _cut_cutout_hero(
                s, "cut_coins.png", "WILLIAM", "CHALONER",
                ["Master counterfeiter", "Mocked Newton in Parliament", "Sent to Tyburn gallows, Mar 1699"],
                "GUILTY · 1699", t, d, True,
            )),
            ("c5_05", lambda s, t, d: _cut_red_punch(s, "WAR", "NEWTON VS. LEIBNIZ", t, d)),
            ("c5_06", lambda s, t, d: _cut_source_highlight(
                s,
                "As President of the Royal Society, Newton appointed an impartial committee to settle who invented calculus —",
                "then secretly drafted the committee's final 1712 report himself, declaring himself the sole inventor.",
                "Commercium Epistolicum, London.",
                "ROYAL SOCIETY, 1712", "Commercium Epistolicum", t, d,
            )),
        ],
    )

    # CHAPTER 6: Part 5 — The Myths & The Verdict (11 rapid cuts)
    ch6 = _beat_slice(beat_timings, "nw_b16", "nw_b18")
    s6 = _assemble_chapter(
        6, "ch06_myths_verdict", "Part 5: The Myths & The Verdict", ch6, out_root,
        cut_builders=[
            ("c6_01", lambda s, t, d: _cut_chapter_card(s, "PART 5", "THE", "MYTHS", "MYTH", t, d)),
            ("c6_02", lambda s, t, d: _cut_cutout_hero(
                s, "cut_apple.png", "THE APPLE", "MYTH",
                ["Zero proof it hit his head", "Simply watched one fall straight down", "Why perpendicular, not sideways?"],
                "NEVER HIT HIM", t, d, False,
            )),
            ("c6_03", lambda s, t, d: _cut_source_highlight(
                s,
                "Over tea in 1726, an 83-year-old Newton told his friend William Stukeley that gravity came to mind",
                "occasioned by the fall of an apple, as he sat in a contemplative mood: why should it always descend perpendicularly?",
                "Memoirs of Sir Isaac Newton's Life.",
                "WILLIAM STUKELEY, 1752", "Royal Society Manuscript", t, d,
            )),
            ("c6_04", lambda s, t, d: _cut_title_split_portrait(
                s, "THE VERDICT", "SAME", "WIRING.", "NO", "LIMITS.", t, d,
            )),
            ("c6_05", lambda s, t, d: _cut_cranium_orbit(
                s, "NEEDLE", "ALCHEMY", "GRAVITY", t, d,
            )),
            ("c6_06", lambda s, t, d: _cut_annotated_plate(
                s, "bg_prism.png", "EVERY ORBIT", "Every bridge standing", "Every lens & rocket",
                "THE LEGACY", "Isaac Newton (1643–1727)", t, d, False,
            )),
        ],
    )

    return [s1, s2, s3, s4, s5, s6]


def collect_foley_events(
    episode: Episode,
    beat_timings: list[BeatTiming],
) -> list[tuple[float, str]]:
    """Schedule 24 tactile CC0 micro-foley events synced to spoken syllables."""
    del episode
    by_id = _by_id(beat_timings)
    events: list[tuple[float, str]] = []

    def add(beat_id: str, cue: str, kind: str, fallback: float = 0.5) -> None:
        bt = by_id.get(beat_id)
        if bt is not None:
            events.append((word_time(bt, cue, 0.0, fallback), kind))

    add("nw_b1", "needle", "tick", 0.25)
    add("nw_b1", "sketch", "pen_circle", 0.80)
    add("nw_b2", "notebook", "paper", 0.25)
    add("nw_b2", "three", "stamp_hit", 0.78)
    add("nw_b3", "normal", "sub_boom", 0.90)
    add("nw_b4", "once", "tick", 0.65)
    add("nw_b5", "war", "stamp_hit", 0.88)
    add("nw_b6", "switch", "shutter", 0.55)
    add("nw_b7", "1665", "sub_boom", 0.12)
    add("nw_b7", "scratch", "pen_circle", 0.88)
    add("nw_b8", "prism", "shutter", 0.18)
    add("nw_b8", "orbit", "stat", 0.88)
    add("nw_b9", "drawer", "paper", 0.28)
    add("nw_b9", "Principia", "stamp_hit", 0.75)
    add("nw_b10", "million", "sub_boom", 0.70)
    add("nw_b10", "alchemy", "stamp_hit", 0.92)
    add("nw_b11", "2060", "stat", 0.90)
    add("nw_b12", "magicians", "paper", 0.45)
    add("nw_b13", "1696", "tick", 0.10)
    add("nw_b14", "gallows", "stamp_hit", 0.90)
    add("nw_b15", "himself", "stamp_hit", 0.85)
    add("nw_b16", "zero", "tick", 0.35)
    add("nw_b16", "perpendicular", "pen_circle", 0.82)
    add("nw_b17", "wiring", "sub_boom", 0.78)

    events.sort(key=lambda item: item[0])
    return events
