from __future__ import annotations

import json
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
    proj_dir.mkdir(parents=True, exist_ok=True)
    (proj_dir / "hyperframes.json").write_text(
        json.dumps({"name": name, "entry": "index.html", "width": 1920, "height": 1080, "fps": 30}, indent=2),
        encoding="utf-8",
    )


def _by_id(timings: list[BeatTiming]) -> dict[str, BeatTiming]:
    return {bt.beat_id: bt for bt in timings}


def _beat_slice(timings: list[BeatTiming], start_id: str, end_id: str) -> list[BeatTiming]:
    ids = [bt.beat_id for bt in timings]
    i0 = ids.index(start_id)
    i1 = ids.index(end_id)
    return timings[i0 : i1 + 1]


def collect_foley_events(episode: Episode, beat_timings: list[BeatTiming]) -> list[tuple[float, str]]:
    """Minimal tactile low-sub hits & soft clicks synced to major alert moments."""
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
    kicker: str,
    title: str,
    accent: str = "",
    tr_html: str = "",
    extra_html: str = "",
    credit: str = "",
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
      <img class="bg-img" src="{img_src}" alt="" />
    </div>
    <div class="scrim-cinema"></div>
    {extra_html}
    {hud}
    {tr}
    {cred}
  </div>"""


def _archival_split_scene(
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


def _seg1_midnight_alarm(bts: list[BeatTiming], s0: float, s1: float, out_dir: Path) -> BespokeChapterSpec:
    dur = s1 - s0
    bm = _by_id(bts)
    b1, b2, b3 = bm["p_b1"], bm["p_b2"], bm["p_b3"]
    t_launch = word_time(b1, "flashes", s0, 0.36)
    t_phone = word_time(b1, "holding the red phone", s0, 0.68)
    t_b2 = b2.start - s0
    t_kal_p = word_time(b2, "convinced", s0, 0.30)
    t_norad = word_time(b2, "Every radar", s0, 0.56)
    t_b3 = b3.start - s0
    t_petrov = word_time(b3, "Stanislav Petrov", s0, 0.28)
    t_face = word_time(b3, "Unlike", s0, 0.64)

    scenes = [
        _kb_scene(
            "s1a",
            "assets/plates/bunker_night.jpg",
            "55.14°N · 36.80°E · SERPUKHOV-15",
            "00:14 MSK · SEP 26, 1983",
            accent="red",
            tr_html="<div>FACILITY &nbsp;<b>OKO COMMAND</b></div>"
            "<div>STATUS &nbsp;<b style='color:#ff5c62'>ALERT</b></div>",
            extra_html='<div class="red-pulse" id="s1a-pulse"></div>',
        ),
        _kb_scene(
            "s1b",
            "assets/plates/command_hall.jpg",
            "SOVIET EARLY-WARNING CENTER",
            "СТАРТ · LAUNCH",
            accent="red",
            extra_html=(
                '<div class="red-pulse" id="s1b-pulse"></div>'
                '<div id="launch-slab" style="position:absolute;left:50%;top:18%;'
                'transform:translateX(-50%);z-index:22;padding:16px 56px;'
                'background:rgba(145,16,22,0.88);border:2px solid #ff6b70;'
                'box-shadow:0 0 64px rgba(229,57,63,0.72);font-family:Barlow Condensed,sans-serif;'
                'font-weight:800;font-size:84px;letter-spacing:0.18em;color:#fff;opacity:0;">LAUNCH</div>'
            ),
        ),
        _kb_scene(
            "s1c",
            "assets/plates/red_phone.jpg",
            "ESTIMATED ICBM FLIGHT WINDOW",
            "25 MINUTES TO IMPACT",
            accent="red",
            tr_html=(
                "<div>FLIGHT &nbsp;<b>25:00</b></div>"
                "<div>DECISION &nbsp;<b style='color:#ff5c62'>10:00</b></div>"
            ),
        ),
        _archival_split_scene(
            "s1d",
            "assets/archival/kal007_plane.jpg",
            "THREE WEEKS EARLIER · SEP 1, 1983",
            "Korean Air 007",
            "Soviet fighter jets shot down a civilian Boeing 747 carrying 269 people. "
            "Cold War tensions hit a thirty-year peak.",
            "ARCHIVE PHOTO · CC0 · WIKIMEDIA COMMONS",
            accent="blue",
        ),
        _archival_split_scene(
            "s1e",
            "assets/archival/kal007_protests.jpg",
            "SEPTEMBER 1983 · WASHINGTON D.C.",
            "1983 War Scare",
            "Moscow became convinced a surprise NATO nuclear first strike could happen any night.",
            "ARCHIVE PHOTO · PUBLIC DOMAIN",
            accent="red",
        ),
        _archival_split_scene(
            "s1f",
            "assets/archival/norad_coc.jpg",
            "STRICT STANDING PROTOCOL",
            "Zero Discretion",
            "Duty officers had one order: if the satellite warns of incoming missiles, "
            "escalate immediately up the chain of command.",
            "USAF / NORAD ARCHIVE · PUBLIC DOMAIN",
            accent="",
        ),
        _kb_scene(
            "s1g",
            "assets/plates/empty_chair.jpg",
            "ON-DUTY COMMAND DESK",
            "Unscheduled Shift",
            accent="blue",
        ),
        _archival_split_scene(
            "s1h",
            "assets/archival/petrov_2016.jpg",
            "FILLING IN FOR A SICK COLLEAGUE",
            "Stanislav Petrov",
            "44-year-old Lieutenant Colonel — and a civilian-trained software engineer "
            "who helped build the early-warning system himself.",
            "PHOTO · QUEERY-54 · CC BY-SA 4.0",
            accent="",
        ),
        _kb_scene(
            "s1i",
            "assets/plates/bunker_officer.jpg",
            "SERPUKHOV-15 DUTY OFFICER",
            "The Engineer in the Room",
            accent="red",
        ),
    ]

    js = f"""
      showScene("s1a", 0.0);
      hudIn("s1a-hud", 0.25); hudTrIn("s1a-tr", 0.45);
      kb("s1a", 0.0, {t_launch:.3f}, 1.02, 1.11);
      tl.fromTo("#s1a-pulse", {{ opacity: 0.1 }}, {{ opacity: 0.55, duration: 0.7, yoyo: true, repeat: 4 }}, 0.3);

      softCut({t_launch:.3f}); hideScene("s1a", {t_launch:.3f}); showScene("s1b", {t_launch:.3f});
      hudIn("s1b-hud", {t_launch + 0.15:.3f});
      kb("s1b", {t_launch:.3f}, {t_phone - t_launch:.3f}, 1.08, 1.01);
      tl.fromTo("#launch-slab", {{ opacity: 0, scale: 0.88 }},
        {{ opacity: 1, scale: 1.0, duration: 0.24, ease: "back.out(1.6)" }}, {t_launch + 0.28:.3f});
      tl.fromTo("#s1b-pulse", {{ opacity: 0.2 }},
        {{ opacity: 0.65, duration: 0.55, yoyo: true, repeat: 6 }}, {t_launch:.3f});

      softCut({t_phone:.3f}); hideScene("s1b", {t_phone:.3f}); showScene("s1c", {t_phone:.3f});
      hudIn("s1c-hud", {t_phone + 0.15:.3f}); hudTrIn("s1c-tr", {t_phone + 0.3:.3f});
      kb("s1c", {t_phone:.3f}, {t_b2 - t_phone:.3f}, 1.02, 1.12, 10, -12);

      softCut({t_b2:.3f}); hideScene("s1c", {t_b2:.3f}); showScene("s1d", {t_b2:.3f});
      archIn("s1d", {t_b2 + 0.08:.3f} - 0.08);

      softCut({t_kal_p:.3f}); hideScene("s1d", {t_kal_p:.3f}); showScene("s1e", {t_kal_p:.3f});
      archIn("s1e", {t_kal_p + 0.08:.3f} - 0.08);

      softCut({t_norad:.3f}); hideScene("s1e", {t_norad:.3f}); showScene("s1f", {t_norad:.3f});
      archIn("s1f", {t_norad + 0.08:.3f} - 0.08);

      softCut({t_b3:.3f}); hideScene("s1f", {t_b3:.3f}); showScene("s1g", {t_b3:.3f});
      hudIn("s1g-hud", {t_b3 + 0.12:.3f});
      kb("s1g", {t_b3:.3f}, {t_petrov - t_b3:.3f}, 1.03, 1.11);

      softCut({t_petrov:.3f}); hideScene("s1g", {t_petrov:.3f}); showScene("s1h", {t_petrov:.3f});
      archIn("s1h", {t_petrov + 0.08:.3f} - 0.08);

      softCut({t_face:.3f}); hideScene("s1h", {t_face:.3f}); showScene("s1i", {t_face:.3f});
      hudIn("s1i-hud", {t_face + 0.15:.3f});
      kb("s1i", {t_face:.3f}, {max(0.5, dur - t_face):.3f}, 1.02, 1.10);
    """
    cap_html, cap_js = build_caption_html_and_js(bts, s0, dur)
    stage_ep6_assets(out_dir)
    _write_hf_json(out_dir, "ch01_midnight_alarm")
    (out_dir / "index.html").write_text(
        wrap_ep6_html("Midnight Alarm", dur, "\n".join(scenes), cap_html, "", js + "\n" + cap_js),
        encoding="utf-8",
    )
    return BespokeChapterSpec(0, "ch01_alarm", "Midnight Alarm", out_dir, dur)


def _seg2a_oko(bts: list[BeatTiming], s0: float, s1: float, out_dir: Path) -> BespokeChapterSpec:
    dur = s1 - s0
    b4 = bts[0]
    t_matrix = word_time(b4, "twenty-nine", s0, 0.34)
    t_silo = word_time(b4, "highest", s0, 0.72)

    cells = []
    for i in range(29):
        cells.append(
            f'<div class="l-cell" id="lc-{i}"><span class="l-dot" id="ld-{i}"></span>'
            f'LAYER {i + 1:02d}</div>'
        )
    matrix_html = f"""
  <div class="scene" id="s2m">
    <div class="grid-overlay"></div>
    <div class="mx-wrap">
      <div class="hud-kicker" style="color:#58a6ff;">AUTOMATED CONFIDENCE CHECK</div>
      <div class="hud-title" style="font-size:66px;margin-bottom:28px;">29 Verification Layers</div>
      <div class="mx-grid">{"".join(cells)}</div>
      <div class="mx-verdict" id="mx-v">RELIABILITY · <span>HIGHEST</span></div>
    </div>
  </div>"""
    extra_css = """
  .mx-wrap { position:absolute; inset:0; display:flex; flex-direction:column; align-items:center;
    justify-content:center; padding-bottom:84px; background:#050910; }
  .mx-grid { display:grid; grid-template-columns:repeat(6, 1fr); gap:12px; width:1380px; }
  .l-cell { display:flex; align-items:center; gap:10px; padding:14px 16px;
    background:#0c131d; border:1px solid rgba(142,154,166,0.22);
    font-family:"JetBrains Mono",monospace; font-size:15px; color:rgba(210,224,238,0.62); }
  .l-dot { width:10px; height:10px; border-radius:50%; background:#26303d; }
  .mx-verdict { margin-top:34px; font-family:"Barlow Condensed",sans-serif; font-weight:800;
    font-size:58px; letter-spacing:0.12em; color:var(--ice); opacity:0;
    border-top:2px solid rgba(229,57,63,0.7); padding-top:16px; }
  .mx-verdict span { color:#ff4a50; }
"""
    scenes = [
        _kb_scene(
            "s2o",
            "assets/plates/oko_imax.jpg",
            "MOLNIYA HIGH-ELLIPTICAL ORBIT · 1983",
            "Soviet Oko US-K",
            accent="",
            tr_html="<div>APOGEE &nbsp;<b>40,000 KM</b></div><div>OPTICS &nbsp;<b>IR TELESCOPE</b></div>",
            extra_html='<div class="phosphor-wash"></div>',
        ),
        matrix_html,
        _archival_split_scene(
            "s2s",
            "assets/archival/minuteman_silo.jpg",
            "REPORTED LAUNCH ORIGIN · MONTANA",
            "Minuteman III Silos",
            "The Oko sensor locked onto infrared brightness above American ICBM fields "
            "at Malmstrom Air Force Base.",
            "U.S. AIR FORCE ARCHIVE · 1989 · PUBLIC DOMAIN",
            accent="red",
        ),
    ]
    light_js = "\n      ".join(
        f'tl.to("#ld-{i}", {{ backgroundColor: "#3ee68a", duration: 0.06 }}, {t_matrix + 0.25 + i * 0.09:.3f});\n'
        f'      tl.to("#lc-{i}", {{ borderColor: "rgba(62,230,138,0.62)", color: "#eef3f8", duration: 0.06 }}, '
        f'{t_matrix + 0.25 + i * 0.09:.3f});'
        for i in range(29)
    )
    js = f"""
      showScene("s2o", 0.0);
      hudIn("s2o-hud", 0.20); hudTrIn("s2o-tr", 0.38);
      kb("s2o", 0.0, {t_matrix:.3f}, 1.02, 1.12, -12, 14);

      softCut({t_matrix:.3f}); hideScene("s2o", {t_matrix:.3f}); showScene("s2m", {t_matrix:.3f});
      {light_js}
      tl.fromTo("#mx-v", {{ opacity: 0, y: 12 }},
        {{ opacity: 1, y: 0, duration: 0.32, ease: "power3.out" }}, {min(t_silo - 0.5, t_matrix + 3.0):.3f});

      softCut({t_silo:.3f}); hideScene("s2m", {t_silo:.3f}); showScene("s2s", {t_silo:.3f});
      archIn("s2s", {t_silo + 0.08:.3f} - 0.08);
    """
    cap_html, cap_js = build_caption_html_and_js(bts, s0, dur)
    stage_ep6_assets(out_dir)
    _write_hf_json(out_dir, "ch02a_oko")
    (out_dir / "index.html").write_text(
        wrap_ep6_html("Soviet Oko Satellite", dur, "\n".join(scenes), cap_html, extra_css, js + "\n" + cap_js),
        encoding="utf-8",
    )
    return BespokeChapterSpec(1, "ch02a_oko", "Soviet Oko", out_dir, dur)


def _seg2b_polar_3d(bts: list[BeatTiming], s0: float, s1: float, out_dir: Path) -> BespokeChapterSpec:
    dur = s1 - s0
    stage_ep6_assets(out_dir, include_3d=True)
    _write_hf_json(out_dir, "ch02b_polar_3d")
    write_3d_segment_html("polar_missiles", out_dir, dur, bts, s0)
    return BespokeChapterSpec(2, "ch02b_polar_3d", "Five Missiles (3D)", out_dir, dur)


def _seg2c_launch_and_phones(bts: list[BeatTiming], s0: float, s1: float, out_dir: Path) -> BespokeChapterSpec:
    dur = s1 - s0
    b6 = bts[0]
    t_hands = min(6.2, dur * 0.28)
    t_phone = word_time(b6, "hot phone", s0, 0.50)
    t_rvs = word_time(b6, "stared", s0, 0.74)

    video_scene = f"""
  <div class="scene" id="s2v">
    <video class="bg-video" src="assets/clips/minuteman_launch.mp4" muted playsinline
      data-start="0.0" data-duration="{min(6.4, t_hands):.3f}"></video>
    <div class="scrim-cinema"></div>
    <div class="hud-tl red" id="s2v-hud">
      <div class="hud-kicker">ILLUSTRATIVE TEST LAUNCH · GT-245</div>
      <div class="hud-title">Minuteman III ICBM</div>
    </div>
    <div class="credit-pill">U.S. SPACE FORCE · PUBLIC DOMAIN</div>
  </div>"""
    scenes = [
        video_scene,
        _kb_scene(
            "s2h",
            "assets/plates/console_hands.jpg",
            "COMMAND DECISION · 00:17 MSK",
            "Intercom vs. Hotline",
            accent="red",
        ),
        _kb_scene(
            "s2p",
            "assets/plates/red_phone.jpg",
            "DIRECT LINE TO HEADQUARTERS",
            "One Call Away",
            accent="red",
        ),
        _archival_split_scene(
            "s2r",
            "assets/archival/minuteman_rvs.jpg",
            "MUTUALLY ASSURED DESTRUCTION",
            "Reentry Vehicles",
            "A real U.S. nuclear first strike would launch hundreds of missiles at once — not five.",
            "U.S. AIR FORCE ARCHIVE · PUBLIC DOMAIN",
            accent="blue",
        ),
    ]
    js = f"""
      showScene("s2v", 0.0); hudIn("s2v-hud", 0.20);
      softCut({t_hands:.3f}); hideScene("s2v", {t_hands:.3f}); showScene("s2h", {t_hands:.3f});
      hudIn("s2h-hud", {t_hands + 0.14:.3f});
      kb("s2h", {t_hands:.3f}, {max(0.5, t_phone - t_hands):.3f}, 1.02, 1.11);

      softCut({t_phone:.3f}); hideScene("s2h", {t_phone:.3f}); showScene("s2p", {t_phone:.3f});
      hudIn("s2p-hud", {t_phone + 0.14:.3f});
      kb("s2p", {t_phone:.3f}, {max(0.5, t_rvs - t_phone):.3f}, 1.04, 1.12);

      softCut({t_rvs:.3f}); hideScene("s2p", {t_rvs:.3f}); showScene("s2r", {t_rvs:.3f});
      archIn("s2r", {t_rvs + 0.08:.3f} - 0.08);
    """
    cap_html, cap_js = build_caption_html_and_js(bts, s0, dur)
    stage_ep6_assets(out_dir, include_clip=True)
    _write_hf_json(out_dir, "ch02c_launch")
    (out_dir / "index.html").write_text(
        wrap_ep6_html("Launch & Hotline", dur, "\n".join(scenes), cap_html, "", js + "\n" + cap_js),
        encoding="utf-8",
    )
    return BespokeChapterSpec(3, "ch02c_launch", "Launch & Hotline", out_dir, dur)


def _seg3a_radar_3d(bts: list[BeatTiming], s0: float, s1: float, out_dir: Path) -> BespokeChapterSpec:
    dur = s1 - s0
    stage_ep6_assets(out_dir, include_3d=True)
    _write_hf_json(out_dir, "ch03a_radar_3d")
    write_3d_segment_html("radar_horizon", out_dir, dur, bts, s0)
    return BespokeChapterSpec(4, "ch03a_radar_3d", "Ground Radar (3D)", out_dir, dur)


def _seg3b_call(bts: list[BeatTiming], s0: float, s1: float, out_dir: Path) -> BespokeChapterSpec:
    dur = s1 - s0
    bm = _by_id(bts)
    b8, b9 = bm["p_b8"], bm["p_b9"]
    t_split = word_time(b8, "fifty-fifty", s0, 0.24)
    t_call = word_time(b8, "false alarm", s0, 0.56)
    t_b9 = b9.start - s0
    t_clock = word_time(b9, "eighteen", s0, 0.28)
    t_quiet = word_time(b9, "quiet", s0, 0.72)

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
        _kb_scene(
            "s3r",
            "assets/plates/radar_crt.jpg",
            "SOVIET GROUND STATIONS",
            "Screen Blank · 0 Contacts",
            accent="",
            extra_html='<div class="phosphor-wash"></div>',
        ),
        """
  <div class="scene" id="s3sp">
    <div class="split-wrap">
      <div class="split-half" id="sp-l">
        <div class="split-big" style="color:#ff4a50;">50%</div>
        <div class="split-lbl" style="color:#ff8084;">REAL FIRST STRIKE</div>
      </div>
      <div class="split-half" id="sp-r" style="border-right:none;">
        <div class="split-big" style="color:#3ee68a;">50%</div>
        <div class="split-lbl" style="color:#9bffc6;">SYSTEM MALFUNCTION</div>
      </div>
    </div>
  </div>""",
        _kb_scene(
            "s3c",
            "assets/plates/console_hands.jpg",
            "00:19 MSK · LOGGED ASSESSMENT",
            "FALSE ALARM",
            accent="",
            tr_html="<div>REPORTED &nbsp;<b style='color:#3ee68a'>FALSE ALARM</b></div>",
        ),
        """
  <div class="scene" id="s3k">
    <div class="grid-overlay"></div>
    <div class="clk-wrap">
      <div class="clk-sub" style="color:#8e9aa6;margin-bottom:14px;">SILENCE AFTER THE CALL</div>
      <div class="clk-num" id="clk-val">18:00</div>
      <div class="clk-sub">MINUTES OF WAITING</div>
    </div>
  </div>""",
        _kb_scene(
            "s3d",
            "assets/plates/moscow_dawn.jpg",
            "00:37 MSK · NO IMPACTS",
            "Silence Holds",
            accent="blue",
        ),
    ]
    js = f"""
      showScene("s3r", 0.0); hudIn("s3r-hud", 0.16);
      kb("s3r", 0.0, {max(0.5, t_split):.3f}, 1.02, 1.10);

      softCut({t_split:.3f}); hideScene("s3r", {t_split:.3f}); showScene("s3sp", {t_split:.3f});
      tl.fromTo("#sp-l", {{ opacity: 0, x: -24 }},
        {{ opacity: 1, x: 0, duration: 0.35, ease: "power3.out" }}, {t_split + 0.08:.3f});
      tl.fromTo("#sp-r", {{ opacity: 0, x: 24 }},
        {{ opacity: 1, x: 0, duration: 0.35, ease: "power3.out" }}, {t_split + 0.22:.3f});

      softCut({t_call:.3f}); hideScene("s3sp", {t_call:.3f}); showScene("s3c", {t_call:.3f});
      hudIn("s3c-hud", {t_call + 0.12:.3f}); hudTrIn("s3c-tr", {t_call + 0.25:.3f});
      kb("s3c", {t_call:.3f}, {max(0.5, t_b9 - t_call):.3f}, 1.04, 1.11);

      softCut({t_b9:.3f}); hideScene("s3c", {t_b9:.3f}); showScene("s3k", {t_b9:.3f});
      const clkObj = {{ sec: 1080 }};
      tl.to(clkObj, {{
        sec: 0,
        duration: {max(1.0, t_quiet - t_b9):.3f},
        ease: "none",
        onUpdate: () => {{
          const s = Math.max(0, Math.round(clkObj.sec));
          const m = Math.floor(s / 60);
          const r = s % 60;
          const el = document.getElementById("clk-val");
          if (el) el.textContent = String(m).padStart(2, "0") + ":" + String(r).padStart(2, "0");
        }},
      }}, {t_clock:.3f});

      softCut({t_quiet:.3f}); hideScene("s3k", {t_quiet:.3f}); showScene("s3d", {t_quiet:.3f});
      hudIn("s3d-hud", {t_quiet + 0.14:.3f});
      kb("s3d", {t_quiet:.3f}, {max(0.5, dur - t_quiet):.3f}, 1.02, 1.09);
    """
    cap_html, cap_js = build_caption_html_and_js(bts, s0, dur)
    stage_ep6_assets(out_dir)
    _write_hf_json(out_dir, "ch03b_call")
    (out_dir / "index.html").write_text(
        wrap_ep6_html("The Impossible Call", dur, "\n".join(scenes), cap_html, extra_css, js + "\n" + cap_js),
        encoding="utf-8",
    )
    return BespokeChapterSpec(5, "ch03b_call", "The Impossible Call", out_dir, dur)


def _seg4_clouds_archive(bts: list[BeatTiming], s0: float, s1: float, out_dir: Path) -> BespokeChapterSpec:
    dur = s1 - s0
    bm = _by_id(bts)
    b10 = bm["p_b10"]
    b11 = bm["p_b11"]
    t_oko = word_time(b10, "reflection", s0, 0.56)
    t_b11 = b11.start - s0
    t_aar = word_time(b11, "secret", s0, 0.56)

    scenes = [
        _kb_scene(
            "s4c",
            "assets/plates/cloud_glint.jpg",
            "AUTUMN EQUINOX · SEP 26, 1983",
            "Sunlight on High-Altitude Clouds",
            accent="blue",
            tr_html=(
                "<div>CAUSE &nbsp;<b>SOLAR GLINT</b></div>"
                "<div>MISREAD &nbsp;<b style='color:#ff5c62'>5 PLUMES</b></div>"
            ),
        ),
        _kb_scene(
            "s4o",
            "assets/plates/oko_imax.jpg",
            "SENSOR GEOMETRY · MOLNIYA ORBIT",
            "Aligned With the Sun",
            accent="red",
            tr_html="<div>REFLECTION &nbsp;<b style='color:#ff5c62'>FALSE HIT</b></div>",
        ),
        _archival_split_scene(
            "s4m",
            "assets/archival/cia_memo_1984.jpg",
            "NO MEDAL · REPRIMANDED",
            "Official Blame",
            "Superiors reprimanded Petrov for not filling out the logbook properly "
            "during the crisis. He left the military shortly after.",
            "DECLASSIFIED 1984 CIA MEMO · PUBLIC DOMAIN",
            accent="red",
        ),
        _archival_split_scene(
            "s4a",
            "assets/archival/able_archer_aar.jpg",
            "CLASSIFIED FOR 15 YEARS",
            "Buried Until 1998",
            "The Soviet Union kept the near-miss completely secret until the Cold War ended.",
            "ABLE ARCHER 83 REPORT · PUBLIC DOMAIN",
            accent="blue",
        ),
    ]
    js = f"""
      showScene("s4c", 0.0); hudIn("s4c-hud", 0.16); hudTrIn("s4c-tr", 0.34);
      kb("s4c", 0.0, {max(0.5, t_oko):.3f}, 1.02, 1.11, -10, 8);

      softCut({t_oko:.3f}); hideScene("s4c", {t_oko:.3f}); showScene("s4o", {t_oko:.3f});
      hudIn("s4o-hud", {t_oko + 0.14:.3f}); hudTrIn("s4o-tr", {t_oko + 0.28:.3f});
      kb("s4o", {t_oko:.3f}, {max(0.5, t_b11 - t_oko):.3f}, 1.03, 1.12, 8, -10);

      softCut({t_b11:.3f}); hideScene("s4o", {t_b11:.3f}); showScene("s4m", {t_b11:.3f});
      archIn("s4m", {t_b11 + 0.08:.3f} - 0.08);

      softCut({t_aar:.3f}); hideScene("s4m", {t_aar:.3f}); showScene("s4a", {t_aar:.3f});
      archIn("s4a", {t_aar + 0.08:.3f} - 0.08);
    """
    cap_html, cap_js = build_caption_html_and_js(bts, s0, dur)
    stage_ep6_assets(out_dir)
    _write_hf_json(out_dir, "ch04_clouds")
    (out_dir / "index.html").write_text(
        wrap_ep6_html("Sunlight on the Clouds", dur, "\n".join(scenes), cap_html, "", js + "\n" + cap_js),
        encoding="utf-8",
    )
    return BespokeChapterSpec(6, "ch04_clouds", "Sunlight on Clouds", out_dir, dur)


def _seg5_dawn_end(bts: list[BeatTiming], s0: float, s1: float, out_dir: Path) -> BespokeChapterSpec:
    dur = s1 - s0
    bm = _by_id(bts)
    b12, b13 = bm["p_b12"], bm["p_b13"]
    t_hall = word_time(b12, "twenty-nine", s0, 0.48)
    t_b13 = b13.start - s0
    t_dawn = word_time(b13, "right", s0, 0.48)
    t_end = max(t_dawn + 3.0, dur - 3.6)

    extra_css = """
  .outro-wrap { position:absolute; inset:0; display:flex; flex-direction:column; align-items:center;
    justify-content:center; background:#03060b; }
  .outro-brand { font-family:"Barlow Condensed",sans-serif; font-weight:800; font-size:96px;
    letter-spacing:0.20em; color:#f4f7fb; text-transform:uppercase; }
  .outro-sub { font-family:"JetBrains Mono",monospace; font-size:18px; letter-spacing:0.26em;
    color:#3ee68a; margin-top:16px; text-transform:uppercase; }
"""
    scenes = [
        _archival_split_scene(
            "s5g",
            "assets/archival/reagan_gordievsky.jpg",
            "HUMAN JUDGMENT · 1983",
            "The Human in the Loop",
            "Protocols were built to remove hesitation from nuclear launch. "
            "In 1983, human doubt saved the world.",
            "WHITE HOUSE ARCHIVE · PUBLIC DOMAIN",
            accent="blue",
        ),
        _kb_scene(
            "s5h",
            "assets/plates/command_hall.jpg",
            "29 AUTOMATED CHECKS",
            "Every Machine Said Strike",
            accent="red",
        ),
        _archival_split_scene(
            "s5m",
            "assets/archival/petrov_memorial.jpg",
            "STANISLAV PETROV · 1939–2017",
            "The Right Person",
            "“I was just the right person at the right time.”",
            "MEMORIAL PHOTO · PUBLIC DOMAIN",
            accent="",
        ),
        _kb_scene(
            "s5d",
            "assets/plates/moscow_dawn.jpg",
            "SEPTEMBER 26, 1983 · DAWN",
            "A World Still Here",
            accent="blue",
        ),
        """
  <div class="scene" id="s5end">
    <div class="outro-wrap">
      <div class="outro-brand" id="out-b">COREPLANE</div>
      <div class="outro-sub" id="out-s">The layer beneath history</div>
    </div>
  </div>""",
    ]
    js = f"""
      showScene("s5g", 0.0);
      archIn("s5g", 0.1 - 0.08);

      softCut({t_hall:.3f}); hideScene("s5g", {t_hall:.3f}); showScene("s5h", {t_hall:.3f});
      hudIn("s5h-hud", {t_hall + 0.14:.3f});
      kb("s5h", {t_hall:.3f}, {max(0.5, t_b13 - t_hall):.3f}, 1.03, 1.11);

      softCut({t_b13:.3f}); hideScene("s5h", {t_b13:.3f}); showScene("s5m", {t_b13:.3f});
      archIn("s5m", {t_b13 + 0.08:.3f} - 0.08);

      softCut({t_dawn:.3f}); hideScene("s5m", {t_dawn:.3f}); showScene("s5d", {t_dawn:.3f});
      hudIn("s5d-hud", {t_dawn + 0.14:.3f});
      kb("s5d", {t_dawn:.3f}, {max(0.5, t_end - t_dawn):.3f}, 1.02, 1.09);

      softCut({t_end:.3f}); hideScene("s5d", {t_end:.3f}); showScene("s5end", {t_end:.3f});
      tl.fromTo("#out-b", {{ opacity: 0, letterSpacing: "0.34em" }},
        {{ opacity: 1, letterSpacing: "0.20em", duration: 0.65, ease: "power3.out" }}, {t_end + 0.18:.3f});
      tl.fromTo("#out-s", {{ opacity: 0, y: 12 }},
        {{ opacity: 1, y: 0, duration: 0.55, ease: "power3.out" }}, {t_end + 0.45:.3f});
    """
    cap_html, cap_js = build_caption_html_and_js(bts, s0, min(dur, t_end))
    stage_ep6_assets(out_dir)
    _write_hf_json(out_dir, "ch05_end")
    (out_dir / "index.html").write_text(
        wrap_ep6_html("Human in the Loop", dur, "\n".join(scenes), cap_html, extra_css, js + "\n" + cap_js),
        encoding="utf-8",
    )
    return BespokeChapterSpec(7, "ch05_end", "Human in the Loop", out_dir, dur)


def build_chapters(
    episode: Episode,
    beat_timings: list[BeatTiming],
    shot_media_by_beat: list[list[BeatMedia | None]],
    out_root: Path,
    total_duration: float,
) -> list[BespokeChapterSpec]:
    """Assemble 8 modular 1080p30 segments mixing 3D WebGL, real footage, PD archives & 35mm plates."""
    del episode, shot_media_by_beat
    bm = _by_id(beat_timings)
    t_b4 = bm["p_b4"].start
    t_b5 = bm["p_b5"].start
    t_b6 = bm["p_b6"].start
    t_b7 = bm["p_b7"].start
    t_b8 = bm["p_b8"].start
    t_b10 = bm["p_b10"].start
    t_b12 = bm["p_b12"].start

    return [
        _seg1_midnight_alarm(_beat_slice(beat_timings, "p_b1", "p_b3"), 0.0, t_b4, out_root / "ch01_alarm"),
        _seg2a_oko([bm["p_b4"]], t_b4, t_b5, out_root / "ch02a_oko"),
        _seg2b_polar_3d([bm["p_b5"]], t_b5, t_b6, out_root / "ch02b_polar_3d"),
        _seg2c_launch_and_phones([bm["p_b6"]], t_b6, t_b7, out_root / "ch02c_launch"),
        _seg3a_radar_3d([bm["p_b7"]], t_b7, t_b8, out_root / "ch03a_radar_3d"),
        _seg3b_call(_beat_slice(beat_timings, "p_b8", "p_b9"), t_b8, t_b10, out_root / "ch03b_call"),
        _seg4_clouds_archive(_beat_slice(beat_timings, "p_b10", "p_b11"), t_b10, t_b12, out_root / "ch04_clouds"),
        _seg5_dawn_end(_beat_slice(beat_timings, "p_b12", "p_b13"), t_b12, total_duration, out_root / "ch05_end"),
    ]
