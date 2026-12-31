from __future__ import annotations

import sys
from pathlib import Path

_EP_DIR = Path(__file__).resolve().parent
if str(_EP_DIR) not in sys.path:
    sys.path.insert(0, str(_EP_DIR))

from scene_assets import (  # noqa: E402
    build_caption_html_and_js,
    stage_ep6_assets,
    word_time,
    wrap_ep6_html,
    write_3d_segment_html,
)

from src.bespoke import BespokeChapterSpec  # noqa: E402
from src.media import BeatMedia  # noqa: E402
from src.schema import BeatTiming, Episode  # noqa: E402


def _write_hf_json(proj_dir: Path, name: str) -> None:
    import json

    proj_dir.mkdir(parents=True, exist_ok=True)
    (proj_dir / "hyperframes.json").write_text(
        json.dumps(
            {"name": name, "entry": "index.html", "width": 1920, "height": 1080, "fps": 30},
            indent=2,
        ),
        encoding="utf-8",
    )


def _by_id(timings: list[BeatTiming]) -> dict[str, BeatTiming]:
    return {bt.beat_id: bt for bt in timings}


def _beat_slice(timings: list[BeatTiming], start_id: str, end_id: str) -> list[BeatTiming]:
    ids = [bt.beat_id for bt in timings]
    return timings[ids.index(start_id) : ids.index(end_id) + 1]


def collect_foley_events(episode: Episode, beat_timings: list[BeatTiming]) -> list[tuple[float, str]]:
    """Minimal tactile low-sub hits & soft clicks synced to major alert moments."""
    del episode
    bt_map = _by_id(beat_timings)
    events: list[tuple[float, str]] = []
    if "p_b1" in bt_map:
        events.append((word_time(bt_map["p_b1"], "LAUNCH", 0.0, 0.50), "stat"))
    if "p_b5" in bt_map:
        for cue in ("second", "third", "fourth", "fifth"):
            events.append((word_time(bt_map["p_b5"], cue, 0.0, 0.35), "tick"))
    if "p_b8" in bt_map:
        events.append((word_time(bt_map["p_b8"], "false", 0.0, 0.72), "stat"))
    if "p_b11" in bt_map:
        events.append((word_time(bt_map["p_b11"], "reprimanded", 0.0, 0.42), "stat"))
    return sorted(events, key=lambda x: x[0])


def _kb_scene(
    sid: str,
    img_src: str,
    kicker: str = "",
    title: str = "",
    accent: str = "",
    tr_html: str = "",
    extra_html: str = "",
    credit: str = "",
    obj_pos: str = "50% 45%",
) -> str:
    hud = ""
    if kicker or title:
        cls = f"hud-tl {accent}".strip()
        hud = (
            f'<div class="{cls}" id="{sid}-hud">'
            f'<div class="hud-kicker">{kicker}</div>'
            f'<div class="hud-title">{title}</div></div>'
        )
    tr = f'<div class="hud-tr" id="{sid}-tr">{tr_html}</div>' if tr_html else ""
    cred = f'<div class="credit-pill">{credit}</div>' if credit else ""
    return f"""
  <div class="scene" id="{sid}">
    <div class="cam" id="{sid}-cam">
      <img class="bg-img" src="{img_src}" style="object-position:{obj_pos};" alt="" />
    </div>
    <div class="scrim-cinema"></div>
    {extra_html}
    {hud}
    {tr}
    {cred}
  </div>"""


def _arch_scene(
    sid: str,
    img_src: str,
    tag: str,
    heading: str,
    body: str,
    credit: str,
    accent: str = "",
) -> str:
    tcls = f"arch-tag {accent}".strip()
    return f"""
  <div class="scene" id="{sid}">
    <div class="grid-overlay"></div>
    <div class="arch-frame">
      <div class="arch-print" id="{sid}-print">
        <img src="{img_src}" alt="" />
      </div>
      <div class="arch-meta" id="{sid}-meta">
        <div class="{tcls}">{tag}</div>
        <div class="arch-h">{heading}</div>
        <p class="arch-p">{body}</p>
        <div class="arch-cred">{credit}</div>
      </div>
    </div>
  </div>"""


def _video_scene(sid: str, src: str, start: float, dur: float, kicker: str, title: str, credit: str) -> str:
    return f"""
  <div class="scene" id="{sid}">
    <video class="bg-video" src="{src}" muted playsinline
      data-start="{start:.3f}" data-duration="{dur:.3f}"></video>
    <div class="scrim-cinema"></div>
    <div class="hud-tl red" id="{sid}-hud">
      <div class="hud-kicker">{kicker}</div>
      <div class="hud-title">{title}</div>
    </div>
    <div class="credit-pill">{credit}</div>
  </div>"""


def _wire_cuts(cuts: list[tuple[str, float, str, str]]) -> str:
    """Wire tight sequential cuts [(sid, t_start, kind, extra_js), ...] with zero gaps."""
    out: list[str] = []
    for i, (sid, t0, kind, extra_js) in enumerate(cuts):
        if i == 0:
            out.append(f'showScene("{sid}", 0.0);')
        else:
            prev_id = cuts[i - 1][0]
            if kind.startswith("flash"):
                out.append(f'softCut({t0:.3f});')
            out.append(f'hideScene("{prev_id}", {t0:.3f}); showScene("{sid}", {t0:.3f});')
        if "hud" in kind:
            out.append(f'hudIn("{sid}-hud", {t0 + 0.10:.3f});')
        if "tr" in kind:
            out.append(f'hudTrIn("{sid}-tr", {t0 + 0.18:.3f});')
        if "arch" in kind:
            out.append(f'archIn("{sid}", {t0:.3f});')
        if extra_js:
            out.append(extra_js)
    return "\n      ".join(out)


def _split_times(t_start: float, t_end: float, n: int) -> list[float]:
    step = (t_end - t_start) / float(max(1, n))
    return [t_start + i * step for i in range(n)]


def _seg1_midnight_alarm(bts: list[BeatTiming], s0: float, s1: float, out_dir: Path) -> BespokeChapterSpec:
    dur = s1 - s0
    bm = _by_id(bts)
    b2, b3 = bm["p_b2"], bm["p_b3"]
    t_b2 = b2.start - s0
    t_b3 = b3.start - s0

    # 16 rapid cuts across ~67s (~4.1s max, alternating wide/tight/archival!)
    p1 = _split_times(0.0, t_b2, 6)
    p2 = _split_times(t_b2, t_b3, 5)
    p3 = _split_times(t_b3, dur, 5)

    scenes = [
        _kb_scene(
            "s1a", "assets/plates/bunker_night.jpg",
            "55.14°N · 36.80°E · SERPUKHOV-15", "00:14 MSK · SEP 26, 1983",
            accent="red",
            tr_html="<div>FACILITY &nbsp;<b>OKO COMMAND</b></div>"
            "<div>STATUS &nbsp;<b style='color:#ff5c62'>ALERT</b></div>",
            extra_html='<div class="red-pulse" id="s1a-pulse"></div>',
        ),
        _kb_scene("s1b", "assets/plates/bunker_night.jpg", obj_pos="52% 28%",
                  extra_html='<div class="red-pulse" id="s1b-p"></div>'),
        _kb_scene(
            "s1c", "assets/plates/command_hall.jpg",
            "SOVIET EARLY-WARNING CENTER", "СТАРТ · LAUNCH", accent="red",
            extra_html=(
                '<div class="red-pulse" id="s1c-p"></div>'
                '<div id="launch-slab" style="position:absolute;left:50%;top:18%;'
                'transform:translateX(-50%);z-index:22;padding:14px 54px;'
                'background:rgba(145,16,22,0.90);border:2px solid #ff6b70;'
                'box-shadow:0 0 64px rgba(229,57,63,0.72);'
                'font-family:Barlow Condensed,sans-serif;font-weight:800;'
                'font-size:82px;letter-spacing:0.18em;color:#fff;opacity:0;">LAUNCH</div>'
            ),
        ),
        _kb_scene("s1d", "assets/plates/command_hall.jpg", obj_pos="62% 38%"),
        _kb_scene(
            "s1e", "assets/plates/red_phone.jpg",
            "ESTIMATED ICBM FLIGHT WINDOW", "25 MINUTES TO IMPACT", accent="red",
            tr_html="<div>FLIGHT &nbsp;<b>25:00</b></div>"
            "<div>DECISION &nbsp;<b style='color:#ff5c62'>10:00</b></div>",
        ),
        _kb_scene("s1f", "assets/plates/console_hands.jpg", obj_pos="56% 52%"),
        _arch_scene(
            "s1g", "assets/archival/kal007_plane.jpg",
            "THREE WEEKS EARLIER · SEP 1, 1983", "Korean Air 007",
            "Soviet jets shot down a civilian Boeing 747 carrying 269 people.",
            "ARCHIVE PHOTO · CC0 · WIKIMEDIA COMMONS", accent="blue",
        ),
        _arch_scene(
            "s1h", "assets/archival/kal007_protests.jpg",
            "SEPTEMBER 1983 · WASHINGTON D.C.", "1983 War Scare",
            "Moscow feared a surprise NATO nuclear first strike was imminent.",
            "ARCHIVE PHOTO · PUBLIC DOMAIN", accent="red",
        ),
        _arch_scene(
            "s1i", "assets/archival/norad_entrance.jpg",
            "COLD WAR HARDENED BUNKERS", "Hair-Trigger Posture",
            "Command centers sat deep beneath rock, wired for instant retaliation.",
            "USAF / NORAD ARCHIVE · PUBLIC DOMAIN", accent="blue",
        ),
        _arch_scene(
            "s1j", "assets/archival/norad_coc.jpg",
            "STRICT STANDING PROTOCOL", "Zero Discretion",
            "Satellite says missiles are coming: report immediately up the chain.",
            "USAF / NORAD ARCHIVE · PUBLIC DOMAIN",
        ),
        _arch_scene(
            "s1k", "assets/archival/pershing_ii.jpg",
            "1983 MISSILE STANDOFF", "No Second-Guessing",
            "Flight times from Europe to Moscow left leaders less than ten minutes.",
            "U.S. ARMY ARCHIVE · PUBLIC DOMAIN", accent="red",
        ),
        _kb_scene("s1l", "assets/plates/empty_chair.jpg", "ON-DUTY COMMAND DESK", "Unscheduled Shift", accent="blue"),
        _arch_scene(
            "s1m", "assets/archival/petrov_2016.jpg",
            "FILLING IN FOR A SICK COLLEAGUE", "Stanislav Petrov",
            "44-year-old Lt. Col. — a software engineer who helped build the system.",
            "PHOTO · QUEERY-54 · CC BY-SA 4.0",
        ),
        _kb_scene("s1n", "assets/plates/bunker_officer.jpg",
                  "SERPUKHOV-15 DUTY OFFICER", "The Engineer in the Room", accent="red"),
        _kb_scene("s1o", "assets/plates/console_hands.jpg", obj_pos="48% 58%"),
        _kb_scene("s1p", "assets/plates/bunker_officer.jpg", obj_pos="62% 28%"),
    ]
    cuts = [
        ("s1a", p1[0], "hud tr", f'kb("s1a", 0.0, {p1[1]:.3f}, 1.02, 1.08);'
         ' tl.fromTo("#s1a-pulse", { opacity: 0.1 }, { opacity: 0.55, duration: 0.65, yoyo: true, repeat: 4 }, 0);'),
        ("s1b", p1[1], "", f'kb("s1b", {p1[1]:.3f}, {p1[2] - p1[1]:.3f}, 1.24, 1.34);'
         f' tl.to("#s1b-p", {{ opacity: 0.5, duration: 0.5 }}, {p1[1]:.3f});'),
        ("s1c", p1[2], "flash hud", f'kb("s1c", {p1[2]:.3f}, {p1[3] - p1[2]:.3f}, 1.02, 1.09);'
         f' tl.fromTo("#launch-slab", {{ opacity: 0, scale: 0.88 }},'
         f' {{ opacity: 1, scale: 1.0, duration: 0.22, ease: "back.out(1.6)" }}, {p1[2] + 0.18:.3f});'),
        ("s1d", p1[3], "", f'kb("s1d", {p1[3]:.3f}, {p1[4] - p1[3]:.3f}, 1.28, 1.36, -12, 8);'),
        ("s1e", p1[4], "hud tr", f'kb("s1e", {p1[4]:.3f}, {p1[5] - p1[4]:.3f}, 1.02, 1.10);'),
        ("s1f", p1[5], "", f'kb("s1f", {p1[5]:.3f}, {t_b2 - p1[5]:.3f}, 1.12, 1.22, 8, -8);'),
        ("s1g", p2[0], "flash arch", ""),
        ("s1h", p2[1], "arch", ""),
        ("s1i", p2[2], "arch", ""),
        ("s1j", p2[3], "arch", ""),
        ("s1k", p2[4], "arch", ""),
        ("s1l", p3[0], "flash hud", f'kb("s1l", {p3[0]:.3f}, {p3[1] - p3[0]:.3f}, 1.02, 1.10);'),
        ("s1m", p3[1], "arch", ""),
        ("s1n", p3[2], "hud", f'kb("s1n", {p3[2]:.3f}, {p3[3] - p3[2]:.3f}, 1.02, 1.09);'),
        ("s1o", p3[3], "", f'kb("s1o", {p3[3]:.3f}, {p3[4] - p3[3]:.3f}, 1.06, 1.16);'),
        ("s1p", p3[4], "", f'kb("s1p", {p3[4]:.3f}, {dur - p3[4]:.3f}, 1.22, 1.30);'),
    ]
    cap_html, cap_js = build_caption_html_and_js(bts, s0, dur)
    stage_ep6_assets(out_dir)
    _write_hf_json(out_dir, "ch01_alarm")
    (out_dir / "index.html").write_text(
        wrap_ep6_html("Midnight Alarm", dur, "\n".join(scenes), cap_html, "", _wire_cuts(cuts) + "\n" + cap_js),
        encoding="utf-8",
    )
    return BespokeChapterSpec(0, "ch01_alarm", "Midnight Alarm", out_dir, dur)


def _seg2a_oko(bts: list[BeatTiming], s0: float, s1: float, out_dir: Path) -> BespokeChapterSpec:
    dur = s1 - s0
    ts = _split_times(0.0, dur, 5)
    cells = "".join(
        f'<div class="l-cell" id="lc-{i}"><span class="l-dot" id="ld-{i}"></span>LAYER {i + 1:02d}</div>'
        for i in range(29)
    )
    extra_css = """
  .mx-wrap { position:absolute; inset:0; display:flex; flex-direction:column; align-items:center;
    justify-content:center; padding-bottom:84px; background:#050910; }
  .mx-grid { display:grid; grid-template-columns:repeat(6, 1fr); gap:12px; width:1380px; }
  .l-cell { display:flex; align-items:center; gap:10px; padding:14px 16px;
    background:#0c131d; border:1px solid rgba(142,154,166,0.22);
    font-family:"JetBrains Mono",monospace; font-size:15px; color:rgba(210,224,238,0.62); }
  .l-dot { width:10px; height:10px; border-radius:50%; background:#26303d; }
  .mx-verdict { margin-top:34px; font-family:"Barlow Condensed",sans-serif; font-weight:800;
    font-size:64px; letter-spacing:0.12em; color:var(--ice); opacity:0;
    border-top:2px solid rgba(229,57,63,0.7); padding-top:16px; }
  .mx-verdict span { color:#ff4a50; }
"""
    scenes = [
        _kb_scene(
            "s2o1", "assets/plates/oko_imax.jpg",
            "MOLNIYA ORBIT · 1983", "Soviet Oko US-K",
            tr_html="<div>APOGEE &nbsp;<b>40,000 KM</b></div><div>OPTICS &nbsp;<b>IR TELESCOPE</b></div>",
        ),
        _kb_scene("s2o2", "assets/plates/oko_imax.jpg", obj_pos="32% 62%"),
        f'<div class="scene" id="s2m"><div class="grid-overlay"></div><div class="mx-wrap">'
        f'<div class="hud-kicker" style="color:#58a6ff;">AUTOMATED CONFIDENCE CHECK</div>'
        f'<div class="hud-title" style="font-size:66px;margin-bottom:24px;">29 Verification Layers</div>'
        f'<div class="mx-grid">{cells}</div>'
        f'<div class="mx-verdict" id="mx-v">RELIABILITY · <span>HIGHEST</span></div></div></div>',
        _arch_scene(
            "s2s", "assets/archival/minuteman_silo.jpg",
            "REPORTED LAUNCH ORIGIN · MONTANA", "Minuteman III Silos",
            "Oko locked onto infrared glare above Malmstrom AFB fields.",
            "U.S. AIR FORCE ARCHIVE · 1989 · PUBLIC DOMAIN", accent="red",
        ),
        _kb_scene("s2h", "assets/plates/command_hall.jpg",
                  "SYSTEM OUTPUT", "HIGHEST RELIABILITY", accent="red"),
    ]
    light_js = "\n      ".join(
        f'tl.to("#ld-{i}", {{ backgroundColor: "#3ee68a", duration: 0.04 }}, {ts[2] + 0.1 + i * 0.05:.3f});'
        f' tl.to("#lc-{i}", {{ borderColor: "rgba(62,230,138,0.62)", color: "#eef3f8", duration: 0.04 }}, '
        f'{ts[2] + 0.1 + i * 0.05:.3f});'
        for i in range(29)
    )
    cuts = [
        ("s2o1", ts[0], "hud tr", f'kb("s2o1", 0.0, {ts[1]:.3f}, 1.02, 1.09, -8, 6);'),
        ("s2o2", ts[1], "", f'kb("s2o2", {ts[1]:.3f}, {ts[2] - ts[1]:.3f}, 1.28, 1.38);'),
        ("s2m", ts[2], "flash", light_js
         + f'\n      tl.fromTo("#mx-v", {{ opacity: 0, y: 12 }},'
         f' {{ opacity: 1, y: 0, duration: 0.25, ease: "power3.out" }}, {ts[2] + 1.45:.3f});'),
        ("s2s", ts[3], "arch", ""),
        ("s2h", ts[4], "hud", f'kb("s2h", {ts[4]:.3f}, {dur - ts[4]:.3f}, 1.06, 1.16);'),
    ]
    cap_html, cap_js = build_caption_html_and_js(bts, s0, dur)
    stage_ep6_assets(out_dir)
    _write_hf_json(out_dir, "ch02a_oko")
    (out_dir / "index.html").write_text(
        wrap_ep6_html("Soviet Oko", dur, "\n".join(scenes), cap_html, extra_css, _wire_cuts(cuts) + "\n" + cap_js),
        encoding="utf-8",
    )
    return BespokeChapterSpec(1, "ch02a_oko", "Soviet Oko", out_dir, dur)


def _seg2b_polar_3d(bts: list[BeatTiming], s0: float, s1: float, out_dir: Path) -> BespokeChapterSpec:
    # Tight crisp ~8.5s 3D missile trajectory shot (no longer dragging for 24s!).
    dur = s1 - s0
    stage_ep6_assets(out_dir, include_3d=True)
    _write_hf_json(out_dir, "ch02b_polar_3d")
    write_3d_segment_html("polar_missiles", out_dir, dur, bts, s0)
    return BespokeChapterSpec(2, "ch02b_polar_3d", "Five Missiles (3D)", out_dir, dur)


def _seg2c_strike_cuts(bts: list[BeatTiming], s0: float, s1: float, out_dir: Path) -> BespokeChapterSpec:
    dur = s1 - s0
    ts = _split_times(0.0, dur, 5)
    vid_dur = min(5.5, max(2.2, ts[2] - ts[1]))
    scenes = [
        _kb_scene("s2c1", "assets/plates/command_hall.jpg", "STATUS UPGRADE", "MISSILE STRIKE", accent="red",
                  extra_html='<div class="red-pulse" id="s2c1-p"></div>'),
        _video_scene("s2c2", "assets/clips/minuteman_launch.mp4", ts[1], vid_dur,
                     "ILLUSTRATIVE TEST LAUNCH · GT-245", "Minuteman III ICBM", "U.S. SPACE FORCE · PUBLIC DOMAIN"),
        _kb_scene("s2c3", "assets/plates/bunker_officer.jpg", obj_pos="62% 30%"),
        _arch_scene("s2c4", "assets/archival/minuteman_launch_still.jpg",
                    "BALLISTIC TEST ARCHIVE", "Five Incoming",
                    "Backlit wall upgraded from Launch to Missile Strike.",
                    "U.S. AIR FORCE ARCHIVE · PUBLIC DOMAIN", accent="red"),
        _kb_scene("s2c5", "assets/plates/red_phone.jpg", "ALERT ESCALATING", "Seconds Running Out", accent="red"),
    ]
    cuts = [
        ("s2c1", ts[0], "flash hud", f'kb("s2c1", 0.0, {ts[1]:.3f}, 1.04, 1.13);'
         ' tl.fromTo("#s2c1-p", { opacity: 0.2 }, { opacity: 0.68, duration: 0.45, yoyo: true, repeat: 4 }, 0);'),
        ("s2c2", ts[1], "hud", ""),
        ("s2c3", ts[2], "", f'kb("s2c3", {ts[2]:.3f}, {ts[3] - ts[2]:.3f}, 1.18, 1.28);'),
        ("s2c4", ts[3], "arch", ""),
        ("s2c5", ts[4], "hud", f'kb("s2c5", {ts[4]:.3f}, {dur - ts[4]:.3f}, 1.04, 1.14);'),
    ]
    cap_html, cap_js = build_caption_html_and_js(bts, s0, dur)
    stage_ep6_assets(out_dir, include_clip=True)
    _write_hf_json(out_dir, "ch02c_strike")
    (out_dir / "index.html").write_text(
        wrap_ep6_html("Missile Strike Cuts", dur, "\n".join(scenes), cap_html, "", _wire_cuts(cuts) + "\n" + cap_js),
        encoding="utf-8",
    )
    return BespokeChapterSpec(3, "ch02c_strike", "Missile Strike Cuts", out_dir, dur)


def _seg2d_phones(bts: list[BeatTiming], s0: float, s1: float, out_dir: Path) -> BespokeChapterSpec:
    dur = s1 - s0
    ts = _split_times(0.0, dur, 6)
    scenes = [
        _kb_scene("s2d1", "assets/plates/console_hands.jpg", "TWO PHONES", "Intercom vs. Hotline", accent="red"),
        _kb_scene("s2d2", "assets/plates/red_phone.jpg", obj_pos="58% 52%"),
        _kb_scene("s2d3", "assets/plates/bunker_officer.jpg", "00:17 MSK", "Call or Wait?", accent="red"),
        _kb_scene("s2d4", "assets/plates/empty_chair.jpg", obj_pos="46% 48%"),
        _arch_scene("s2d5", "assets/archival/minuteman_rvs.jpg",
                    "MUTUALLY ASSURED DESTRUCTION", "Warhead Payload",
                    "A real U.S. first strike meant hundreds of missiles — not five.",
                    "U.S. AIR FORCE ARCHIVE · PUBLIC DOMAIN", accent="blue"),
        _kb_scene("s2d6", "assets/plates/radar_crt.jpg", "VERIFICATION", "Checking Ground Radar"),
    ]
    cuts = [
        ("s2d1", ts[0], "hud", f'kb("s2d1", 0.0, {ts[1]:.3f}, 1.02, 1.10);'),
        ("s2d2", ts[1], "", f'kb("s2d2", {ts[1]:.3f}, {ts[2] - ts[1]:.3f}, 1.14, 1.24);'),
        ("s2d3", ts[2], "hud", f'kb("s2d3", {ts[2]:.3f}, {ts[3] - ts[2]:.3f}, 1.04, 1.12);'),
        ("s2d4", ts[3], "", f'kb("s2d4", {ts[3]:.3f}, {ts[4] - ts[3]:.3f}, 1.06, 1.14);'),
        ("s2d5", ts[4], "arch", ""),
        ("s2d6", ts[5], "hud", f'kb("s2d6", {ts[5]:.3f}, {dur - ts[5]:.3f}, 1.03, 1.12);'),
    ]
    cap_html, cap_js = build_caption_html_and_js(bts, s0, dur)
    stage_ep6_assets(out_dir)
    _write_hf_json(out_dir, "ch02d_phones")
    (out_dir / "index.html").write_text(
        wrap_ep6_html("Two Phones", dur, "\n".join(scenes), cap_html, "", _wire_cuts(cuts) + "\n" + cap_js),
        encoding="utf-8",
    )
    return BespokeChapterSpec(4, "ch02d_phones", "Two Phones", out_dir, dur)


def _seg3a_radar_3d(bts: list[BeatTiming], s0: float, s1: float, out_dir: Path) -> BespokeChapterSpec:
    # Tight crisp ~8.0s 3D phosphor radar sweep (no longer dragging for 21.7s!).
    dur = s1 - s0
    stage_ep6_assets(out_dir, include_3d=True)
    _write_hf_json(out_dir, "ch03a_radar_3d")
    write_3d_segment_html("radar_horizon", out_dir, dur, bts, s0)
    return BespokeChapterSpec(5, "ch03a_radar_3d", "Ground Radar (3D)", out_dir, dur)


def _seg3b_radar_cuts(bts: list[BeatTiming], s0: float, s1: float, out_dir: Path) -> BespokeChapterSpec:
    dur = s1 - s0
    ts = _split_times(0.0, dur, 4)
    scenes = [
        _kb_scene("s3b1", "assets/plates/radar_crt.jpg", "GROUND STATIONS", "Screen Completely Blank",
                  extra_html='<div class="phosphor-wash"></div>'),
        _kb_scene("s3b2", "assets/plates/radar_crt.jpg", obj_pos="50% 48%"),
        _arch_scene("s3b3", "assets/archival/norad_coc.jpg",
                    "SECOND CONFIRMATION", "Zero Horizon Contacts",
                    "Ground-based Soviet radar reported nothing crossing the horizon.",
                    "USAF / NORAD ARCHIVE · PUBLIC DOMAIN"),
        _kb_scene("s3b4", "assets/plates/bunker_officer.jpg", "CONTRADICTION", "Satellite vs. Radar", accent="red"),
    ]
    cuts = [
        ("s3b1", ts[0], "hud", f'kb("s3b1", 0.0, {ts[1]:.3f}, 1.02, 1.09);'),
        ("s3b2", ts[1], "", f'kb("s3b2", {ts[1]:.3f}, {ts[2] - ts[1]:.3f}, 1.28, 1.38);'),
        ("s3b3", ts[2], "arch", ""),
        ("s3b4", ts[3], "hud", f'kb("s3b4", {ts[3]:.3f}, {dur - ts[3]:.3f}, 1.06, 1.15);'),
    ]
    cap_html, cap_js = build_caption_html_and_js(bts, s0, dur)
    stage_ep6_assets(out_dir)
    _write_hf_json(out_dir, "ch03b_radar")
    (out_dir / "index.html").write_text(
        wrap_ep6_html("Radar Blank", dur, "\n".join(scenes), cap_html, "", _wire_cuts(cuts) + "\n" + cap_js),
        encoding="utf-8",
    )
    return BespokeChapterSpec(6, "ch03b_radar", "Radar Blank", out_dir, dur)


def _seg3c_call(bts: list[BeatTiming], s0: float, s1: float, out_dir: Path) -> BespokeChapterSpec:
    dur = s1 - s0
    ts = _split_times(0.0, dur, 10)
    extra_css = """
  .split-wrap { position:absolute; inset:0; display:flex; background:#050910; }
  .split-half { flex:1; display:flex; flex-direction:column; align-items:center; justify-content:center;
    border-right:1px solid rgba(142,154,166,0.28); padding-bottom:90px; }
  .split-big { font-family:"Barlow Condensed",sans-serif; font-weight:800; font-size:190px; line-height:0.9; }
  .split-lbl { font-family:"JetBrains Mono",monospace; font-size:18px; letter-spacing:0.22em; margin-top:16px; }
  .clk-wrap { position:absolute; inset:0; display:flex; flex-direction:column; align-items:center;
    justify-content:center; background:#050910; padding-bottom:84px; }
  .clk-num { font-family:"Barlow Condensed",sans-serif; font-weight:800; font-size:216px;
    letter-spacing:0.06em; color:var(--ice); line-height:0.92; }
  .clk-sub { font-family:"JetBrains Mono",monospace; font-size:18px; letter-spacing:0.26em;
    color:var(--phosphor); margin-top:16px; }
"""
    scenes = [
        _kb_scene("s3c1", "assets/plates/bunker_officer.jpg", obj_pos="60% 28%"),
        '<div class="scene" id="s3c2"><div class="split-wrap">'
        '<div class="split-half" id="sp-l"><div class="split-big" style="color:#ff4a50;">50%</div>'
        '<div class="split-lbl" style="color:#ff8084;">REAL FIRST STRIKE</div></div>'
        '<div class="split-half" id="sp-r" style="border-right:none;">'
        '<div class="split-big" style="color:#3ee68a;">50%</div>'
        '<div class="split-lbl" style="color:#9bffc6;">SYSTEM MALFUNCTION</div></div></div></div>',
        _kb_scene("s3c3", "assets/plates/console_hands.jpg", "NO PROOF", "Pure Judgment", accent="red"),
        _kb_scene("s3c4", "assets/plates/red_phone.jpg", "00:19 MSK", "Lifting the Hotline", accent="red"),
        _kb_scene("s3c5", "assets/plates/command_hall.jpg", "LOGGED ASSESSMENT", "FALSE ALARM",
                  tr_html="<div>REPORTED &nbsp;<b style='color:#3ee68a'>FALSE ALARM</b></div>"),
        '<div class="scene" id="s3c6"><div class="grid-overlay"></div><div class="clk-wrap">'
        '<div class="clk-sub" style="color:#8e9aa6;margin-bottom:14px;">SILENCE AFTER THE CALL</div>'
        '<div class="clk-num" id="clk-val">18:00</div>'
        '<div class="clk-sub">MINUTES OF WAITING</div></div></div>',
        _kb_scene("s3c7", "assets/plates/empty_chair.jpg", "IRREVERSIBLE", "Could Not Undo It", accent="blue"),
        _kb_scene("s3c8", "assets/plates/console_hands.jpg", obj_pos="46% 52%"),
        _kb_scene("s3c9", "assets/plates/bunker_night.jpg", "00:37 MSK", "Waiting for Impact", accent="blue"),
        _kb_scene("s3c10", "assets/plates/moscow_dawn.jpg", "SILENCE HOLDS", "No Missiles Arrived", accent="blue"),
    ]
    clk_js = (
        'const clkObj = { sec: 1080 };\n      '
        f'tl.to(clkObj, {{ sec: 0, duration: {max(1.0, ts[6] - ts[5] - 0.1):.3f}, ease: "none", '
        'onUpdate: () => { const s = Math.max(0, Math.round(clkObj.sec)); '
        'const el = document.getElementById("clk-val"); '
        'if (el) el.textContent = String(Math.floor(s/60)).padStart(2,"0") + ":" + String(s%60).padStart(2,"0"); } '
        f'}}, {ts[5]:.3f});'
    )
    cuts = [
        ("s3c1", ts[0], "flash", f'kb("s3c1", 0.0, {ts[1]:.3f}, 1.04, 1.13);'),
        ("s3c2", ts[1], "",
         f'tl.fromTo("#sp-l", {{ opacity: 0, x: -20 }}, {{ opacity: 1, x: 0, duration: 0.25 }}, {ts[1] + 0.05:.3f});'
         f' tl.fromTo("#sp-r", {{ opacity: 0, x: 20 }}, {{ opacity: 1, x: 0, duration: 0.25 }}, {ts[1] + 0.18:.3f});'),
        ("s3c3", ts[2], "hud", f'kb("s3c3", {ts[2]:.3f}, {ts[3] - ts[2]:.3f}, 1.02, 1.11);'),
        ("s3c4", ts[3], "hud", f'kb("s3c4", {ts[3]:.3f}, {ts[4] - ts[3]:.3f}, 1.04, 1.14);'),
        ("s3c5", ts[4], "flash hud tr", f'kb("s3c5", {ts[4]:.3f}, {ts[5] - ts[4]:.3f}, 1.03, 1.11);'),
        ("s3c6", ts[5], "", clk_js),
        ("s3c7", ts[6], "hud", f'kb("s3c7", {ts[6]:.3f}, {ts[7] - ts[6]:.3f}, 1.03, 1.11);'),
        ("s3c8", ts[7], "", f'kb("s3c8", {ts[7]:.3f}, {ts[8] - ts[7]:.3f}, 1.12, 1.22);'),
        ("s3c9", ts[8], "hud", f'kb("s3c9", {ts[8]:.3f}, {ts[9] - ts[8]:.3f}, 1.02, 1.10);'),
        ("s3c10", ts[9], "hud", f'kb("s3c10", {ts[9]:.3f}, {dur - ts[9]:.3f}, 1.02, 1.09);'),
    ]
    cap_html, cap_js = build_caption_html_and_js(bts, s0, dur)
    stage_ep6_assets(out_dir)
    _write_hf_json(out_dir, "ch03c_call")
    (out_dir / "index.html").write_text(
        wrap_ep6_html("The Call", dur, "\n".join(scenes), cap_html, extra_css, _wire_cuts(cuts) + "\n" + cap_js),
        encoding="utf-8",
    )
    return BespokeChapterSpec(7, "ch03c_call", "The Impossible Call", out_dir, dur)


def _seg4_clouds(bts: list[BeatTiming], s0: float, s1: float, out_dir: Path) -> BespokeChapterSpec:
    dur = s1 - s0
    ts = _split_times(0.0, dur, 10)
    scenes = [
        _kb_scene("s4_1", "assets/plates/cloud_glint.jpg",
                  "AUTUMN EQUINOX · SEP 26, 1983", "Sunlight on Clouds", accent="blue",
                  tr_html="<div>CAUSE &nbsp;<b>SOLAR GLINT</b></div>"
                  "<div>MISREAD &nbsp;<b style='color:#ff5c62'>5 PLUMES</b></div>"),
        _kb_scene("s4_2", "assets/plates/cloud_glint.jpg", obj_pos="34% 38%"),
        _kb_scene("s4_3", "assets/plates/oko_imax.jpg", "ORBITAL ALIGNMENT", "Blinded Sensor", accent="red"),
        _kb_scene("s4_4", "assets/plates/oko_imax.jpg", obj_pos="52% 42%"),
        _kb_scene("s4_5", "assets/plates/orbital_sunrise.jpg", "RARE GEOMETRY", "Cloud Albedo Glare", accent="blue"),
        _arch_scene("s4_6", "assets/archival/cia_memo_1984.jpg",
                    "NO MEDAL · REPRIMANDED", "Official Blame",
                    "Petrov was reprimanded for incomplete crisis paperwork.",
                    "DECLASSIFIED 1984 CIA MEMO · PUBLIC DOMAIN", accent="red"),
        _kb_scene("s4_7", "assets/plates/empty_chair.jpg", "FORCED OUT", "Quiet Early Retirement", accent="red"),
        _arch_scene("s4_8", "assets/archival/able_archer_aar.jpg",
                    "CLASSIFIED 15 YEARS", "Buried Until 1998",
                    "The Soviet Union hid the near-miss until the Cold War ended.",
                    "ABLE ARCHER 83 REPORT · PUBLIC DOMAIN", accent="blue"),
        _arch_scene("s4_9", "assets/archival/petrov_2016.jpg",
                    "DECLASSIFIED IN 1998", "World Finds Out",
                    "Only years later did historians learn how close 1983 came.",
                    "PHOTO · QUEERY-54 · CC BY-SA 4.0"),
        _kb_scene("s4_10", "assets/plates/bunker_night.jpg", obj_pos="50% 44%"),
    ]
    cuts = [
        ("s4_1", ts[0], "flash hud tr", f'kb("s4_1", 0.0, {ts[1]:.3f}, 1.02, 1.09, -8, 6);'),
        ("s4_2", ts[1], "", f'kb("s4_2", {ts[1]:.3f}, {ts[2] - ts[1]:.3f}, 1.30, 1.40);'),
        ("s4_3", ts[2], "hud", f'kb("s4_3", {ts[2]:.3f}, {ts[3] - ts[2]:.3f}, 1.02, 1.09);'),
        ("s4_4", ts[3], "", f'kb("s4_4", {ts[3]:.3f}, {ts[4] - ts[3]:.3f}, 1.28, 1.36);'),
        ("s4_5", ts[4], "hud", f'kb("s4_5", {ts[4]:.3f}, {ts[5] - ts[4]:.3f}, 1.02, 1.10);'),
        ("s4_6", ts[5], "flash arch", ""),
        ("s4_7", ts[6], "hud", f'kb("s4_7", {ts[6]:.3f}, {ts[7] - ts[6]:.3f}, 1.03, 1.11);'),
        ("s4_8", ts[7], "arch", ""),
        ("s4_9", ts[8], "arch", ""),
        ("s4_10", ts[9], "", f'kb("s4_10", {ts[9]:.3f}, {dur - ts[9]:.3f}, 1.04, 1.12);'),
    ]
    cap_html, cap_js = build_caption_html_and_js(bts, s0, dur)
    stage_ep6_assets(out_dir)
    _write_hf_json(out_dir, "ch04_clouds")
    (out_dir / "index.html").write_text(
        wrap_ep6_html("Sunlight on Clouds", dur, "\n".join(scenes), cap_html, "", _wire_cuts(cuts) + "\n" + cap_js),
        encoding="utf-8",
    )
    return BespokeChapterSpec(8, "ch04_clouds", "Sunlight on Clouds", out_dir, dur)


def _seg5_end(bts: list[BeatTiming], s0: float, s1: float, out_dir: Path) -> BespokeChapterSpec:
    dur = s1 - s0
    end_t = max(dur - 4.0, dur * 0.88)
    ts = _split_times(0.0, end_t, 9)
    extra_css = """
  .outro-wrap { position:absolute; inset:0; display:flex; flex-direction:column; align-items:center;
    justify-content:center; background:#03060b; }
  .outro-brand { font-family:"Barlow Condensed",sans-serif; font-weight:800; font-size:96px;
    letter-spacing:0.20em; color:#f4f7fb; text-transform:uppercase; }
  .outro-sub { font-family:"JetBrains Mono",monospace; font-size:18px; letter-spacing:0.26em;
    color:#3ee68a; margin-top:16px; text-transform:uppercase; }
"""
    scenes = [
        _arch_scene("s5_1", "assets/archival/reagan_gordievsky.jpg",
                    "HUMAN JUDGMENT · 1983", "Human in the Loop",
                    "Automation pushed toward launch. Doubt saved billions.",
                    "WHITE HOUSE ARCHIVE · PUBLIC DOMAIN", accent="blue"),
        _arch_scene("s5_2", "assets/archival/pershing_ii.jpg",
                    "BRINK OF WAR", "Ironclad Protocols",
                    "Systems built to remove hesitation nearly ended everything.",
                    "U.S. ARMY ARCHIVE · PUBLIC DOMAIN", accent="red"),
        _kb_scene("s5_3", "assets/plates/command_hall.jpg", "29 CHECKS", "Every Machine Said Strike", accent="red"),
        _kb_scene("s5_4", "assets/plates/radar_crt.jpg", "ONE QUESTION", "Where Is the Evidence?"),
        _arch_scene("s5_5", "assets/archival/minuteman_rvs.jpg",
                    "COLD WAR ARSENAL", "5 vs. Hundreds",
                    "A single human paused where machines couldn't.",
                    "U.S. AIR FORCE ARCHIVE · PUBLIC DOMAIN", accent="blue"),
        _arch_scene("s5_6", "assets/archival/petrov_memorial.jpg",
                    "STANISLAV PETROV · 1939–2017", "The Right Person",
                    "“I was just the right person at the right time.”",
                    "MEMORIAL PHOTO · PUBLIC DOMAIN"),
        _arch_scene("s5_7", "assets/archival/petrov_2016.jpg",
                    "THE MAN WHO SAVED THE WORLD", "No Medals Asked",
                    "He never called himself a hero — just an engineer doing his shift.",
                    "PHOTO · QUEERY-54 · CC BY-SA 4.0"),
        _kb_scene("s5_8", "assets/plates/moscow_dawn.jpg",
                  "SEP 26, 1983 · DAWN", "A World Still Here", accent="blue"),
        _kb_scene("s5_9", "assets/plates/moscow_dawn.jpg", obj_pos="62% 52%"),
        '<div class="scene" id="s5end"><div class="outro-wrap">'
        '<div class="outro-brand" id="out-b">COREPLANE</div>'
        '<div class="outro-sub" id="out-s">The layer beneath history</div></div></div>',
    ]
    cuts = [
        ("s5_1", ts[0], "flash arch", ""),
        ("s5_2", ts[1], "arch", ""),
        ("s5_3", ts[2], "hud", f'kb("s5_3", {ts[2]:.3f}, {ts[3] - ts[2]:.3f}, 1.03, 1.11);'),
        ("s5_4", ts[3], "hud", f'kb("s5_4", {ts[3]:.3f}, {ts[4] - ts[3]:.3f}, 1.04, 1.14);'),
        ("s5_5", ts[4], "arch", ""),
        ("s5_6", ts[5], "arch", ""),
        ("s5_7", ts[6], "arch", ""),
        ("s5_8", ts[7], "hud", f'kb("s5_8", {ts[7]:.3f}, {ts[8] - ts[7]:.3f}, 1.02, 1.08);'),
        ("s5_9", ts[8], "", f'kb("s5_9", {ts[8]:.3f}, {end_t - ts[8]:.3f}, 1.18, 1.26);'),
        ("s5end", end_t, "flash",
         f'tl.fromTo("#out-b", {{ opacity: 0, letterSpacing: "0.34em" }},'
         f' {{ opacity: 1, letterSpacing: "0.20em", duration: 0.6, ease: "power3.out" }}, {end_t + 0.14:.3f});'
         f' tl.fromTo("#out-s", {{ opacity: 0, y: 12 }},'
         f' {{ opacity: 1, y: 0, duration: 0.5, ease: "power3.out" }}, {end_t + 0.38:.3f});'),
    ]
    cap_html, cap_js = build_caption_html_and_js(bts, s0, min(dur, end_t))
    stage_ep6_assets(out_dir)
    _write_hf_json(out_dir, "ch05_end")
    (out_dir / "index.html").write_text(
        wrap_ep6_html(
            "Human in the Loop", dur, "\n".join(scenes), cap_html, extra_css, _wire_cuts(cuts) + "\n" + cap_js
        ),
        encoding="utf-8",
    )
    return BespokeChapterSpec(9, "ch05_end", "Human in the Loop", out_dir, dur)


def build_chapters(
    episode: Episode,
    beat_timings: list[BeatTiming],
    shot_media_by_beat: list[list[BeatMedia | None]],
    out_root: Path,
    total_duration: float,
) -> list[BespokeChapterSpec]:
    """Assemble 10 fast-paced V15.1 segments (~70 cuts, ~3.7s avg, short punchy 3D bursts)."""
    del episode, shot_media_by_beat
    bm = _by_id(beat_timings)
    t_b4 = bm["p_b4"].start
    t_b5 = bm["p_b5"].start
    t_b6 = bm["p_b6"].start
    t_b7 = bm["p_b7"].start
    t_b8 = bm["p_b8"].start
    t_b10 = bm["p_b10"].start
    t_b12 = bm["p_b12"].start

    # Cap 3D WebGL holds strictly (~8.5s missile globe, ~8.0s radar sweep) and cut fast afterwards!
    t_b5_split = min(t_b6 - 3.5, t_b5 + 8.5)
    t_b7_split = min(t_b8 - 3.5, t_b7 + 8.0)

    return [
        _seg1_midnight_alarm(_beat_slice(beat_timings, "p_b1", "p_b3"), 0.0, t_b4, out_root / "ch01_alarm"),
        _seg2a_oko([bm["p_b4"]], t_b4, t_b5, out_root / "ch02a_oko"),
        _seg2b_polar_3d([bm["p_b5"]], t_b5, t_b5_split, out_root / "ch02b_polar_3d"),
        _seg2c_strike_cuts([bm["p_b5"]], t_b5_split, t_b6, out_root / "ch02c_strike"),
        _seg2d_phones([bm["p_b6"]], t_b6, t_b7, out_root / "ch02d_phones"),
        _seg3a_radar_3d([bm["p_b7"]], t_b7, t_b7_split, out_root / "ch03a_radar_3d"),
        _seg3b_radar_cuts([bm["p_b7"]], t_b7_split, t_b8, out_root / "ch03b_radar"),
        _seg3c_call(_beat_slice(beat_timings, "p_b8", "p_b9"), t_b8, t_b10, out_root / "ch03c_call"),
        _seg4_clouds(_beat_slice(beat_timings, "p_b10", "p_b11"), t_b10, t_b12, out_root / "ch04_clouds"),
        _seg5_end(_beat_slice(beat_timings, "p_b12", "p_b13"), t_b12, total_duration, out_root / "ch05_end"),
    ]
