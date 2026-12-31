from __future__ import annotations

import json
import sys
from pathlib import Path

_EP_DIR = Path(__file__).resolve().parent
if str(_EP_DIR) not in sys.path:
    sys.path.insert(0, str(_EP_DIR))

from scene_assets import (
    build_caption_js,
    ensure_ep7_plates,
    stage_ep7_assets,
    word_time,
    wrap_ep7_html,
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


def _plate_scene(
    scene_id: str,
    rel_src: str | None,
    overlay_html: str = "",
) -> str:
    if rel_src:
        bg = f'<img class="scene-bg" id="{scene_id}-bg" src="{rel_src}" alt="" />'
    else:
        bg = f'<div class="fallback-plate" id="{scene_id}-bg"></div>'
    return f'<div class="scene" id="{scene_id}">{bg}{overlay_html}</div>'


def _series_2026_svg_overlay() -> str:
    return """
    <div style="position:absolute;inset:0;background:radial-gradient(circle at 50% 48%, rgba(24,28,32,0.55) 0%, rgba(12,15,18,0.82) 100%);display:flex;align-items:center;justify-content:center;">
      <div id="loupe-card" style="width:680px;height:680px;border-radius:50%;background:#DCE4D2;border:16px solid #FAF5E8;box-shadow:0 0 0 5px #22201E,0 32px 70px rgba(0,0,0,0.6);overflow:hidden;position:relative;transform:scale(0.2);opacity:0;">
        <svg viewBox="0 0 320 320" width="100%" height="100%">
          <rect width="320" height="320" fill="#DCE4D2" />
          <g stroke="#5F7258" stroke-opacity="0.38" fill="none">
            <rect x="14" y="34" width="292" height="252" rx="6" stroke-width="3" />
            <rect x="24" y="44" width="272" height="232" rx="4" stroke-width="1.5" stroke-dasharray="4 3" />
            <circle cx="88" cy="148" r="52" stroke-width="1.8" />
          </g>
          <text x="38" y="84" font-family="Georgia,serif" font-weight="900" font-size="34" fill="#2B3D28">$10</text>
          <text x="152" y="76" font-family="Georgia,serif" font-weight="700" font-size="13" letter-spacing="1.5" fill="#2B3D28">FEDERAL RESERVE NOTE</text>
          <text x="152" y="96" font-family="Georgia,serif" font-weight="700" font-size="11" fill="#465A42">UNITED STATES OF AMERICA</text>
          <rect x="142" y="134" width="142" height="48" rx="6" fill="#FAF5E8" fill-opacity="0.88" stroke="#5F7258" stroke-width="1.4" />
          <text x="213" y="154" text-anchor="middle" font-family="Georgia,serif" font-weight="800" font-size="12" letter-spacing="1.5" fill="#2B3D28">SERIES</text>
          <text x="213" y="176" text-anchor="middle" font-family="Courier New,monospace" font-weight="900" font-size="23" fill="#B91C1C">2026</text>
          <ellipse id="red-circle" cx="213" cy="159" rx="76" ry="32" fill="none" stroke="#C92A2A" stroke-width="5" stroke-linecap="round" stroke-dasharray="360" stroke-dashoffset="360" transform="rotate(-4 213 159)" />
        </svg>
      </div>
      <div class="stamp" id="stamp-not-printed">NOT PRINTED YET</div>
    </div>
    """


def _id_void_overlay() -> str:
    return """
    <div style="position:absolute;inset:0;background:rgba(24,28,34,0.82);display:flex;align-items:center;justify-content:center;gap:46px;">
      <div style="width:410px;height:250px;background:#FAF5E8;border:4px solid #22201E;border-radius:14px;padding:26px;box-shadow:0 20px 44px rgba(0,0,0,0.45);position:relative;">
        <div style="font-size:16px;font-weight:900;letter-spacing:0.14em;color:#2D6CDF;">CALIFORNIA</div>
        <div style="font-size:28px;font-weight:900;color:#22201E;margin-top:8px;">DRIVER LICENSE</div>
        <div style="margin-top:26px;height:14px;width:72%;background:#D8D1C0;border-radius:4px;"></div>
        <div style="margin-top:14px;height:14px;width:54%;background:#D8D1C0;border-radius:4px;"></div>
        <div class="stamp" id="void-1" style="font-size:44px;padding:8px 22px;">VOID</div>
      </div>
      <div style="width:410px;height:250px;background:#FAF5E8;border:4px solid #22201E;border-radius:14px;padding:26px;box-shadow:0 20px 44px rgba(0,0,0,0.45);position:relative;">
        <div style="font-size:16px;font-weight:900;letter-spacing:0.14em;color:#2F9E44;">SOCIAL SECURITY</div>
        <div style="font-size:28px;font-weight:900;color:#22201E;margin-top:8px;">000-00-0000</div>
        <div style="margin-top:26px;height:14px;width:76%;background:#D8D1C0;border-radius:4px;"></div>
        <div style="margin-top:14px;height:14px;width:48%;background:#D8D1C0;border-radius:4px;"></div>
        <div class="stamp" id="void-2" style="font-size:44px;padding:8px 22px;">VOID</div>
      </div>
      <div style="width:410px;height:250px;background:#FAF5E8;border:4px solid #22201E;border-radius:14px;padding:26px;box-shadow:0 20px 44px rgba(0,0,0,0.45);position:relative;">
        <div style="font-size:16px;font-weight:900;letter-spacing:0.14em;color:#E5A23C;">SILICON VALLEY</div>
        <div style="font-size:28px;font-weight:900;color:#22201E;margin-top:8px;">BANK ACCOUNT</div>
        <div style="margin-top:26px;height:14px;width:68%;background:#D8D1C0;border-radius:4px;"></div>
        <div style="margin-top:14px;height:14px;width:58%;background:#D8D1C0;border-radius:4px;"></div>
        <div class="stamp" id="void-3" style="font-size:44px;padding:8px 22px;">VOID</div>
      </div>
    </div>
    """


def _diegetic_card(title: str, big_stat: str, sub: str, accent: str = "#2D6CDF") -> str:
    return f"""
    <div style="position:absolute;right:72px;bottom:168px;background:rgba(250,245,232,0.95);border:4px solid #22201E;border-left:14px solid {accent};border-radius:14px;padding:24px 34px;box-shadow:0 20px 44px rgba(0,0,0,0.45);max-width:640px;">
      <div style="font-size:18px;font-weight:900;letter-spacing:0.14em;color:{accent};text-transform:uppercase;">{title}</div>
      <div style="font-family:'Courier New',monospace;font-size:58px;font-weight:900;color:#1D1B18;margin:6px 0;">{big_stat}</div>
      <div style="font-size:24px;font-weight:700;color:#4B4842;">{sub}</div>
    </div>
    """


def _wire_cuts(
    cuts: list[tuple[str, float, float, str]],
) -> str:
    """Wire fast multi-angle cuts: (scene_id, start_rel, dur_s, motion_kind)."""
    lines: list[str] = []
    for idx, (sid, t0, dur, motion) in enumerate(cuts):
        if idx > 0:
            prev_sid = cuts[idx - 1][0]
            lines.append(f"tl.set('#{prev_sid}', {{ opacity: 0 }}, {t0:.3f});")
        lines.append(f"tl.set('#{sid}', {{ opacity: 1 }}, {t0:.3f});")
        bg = f"#{sid}-bg"
        if motion == "push_in":
            lines.append(
                f"tl.fromTo('{bg}', {{ scale: 1.0 }}, {{ scale: 1.09, duration: {dur:.3f}, ease: 'none' }}, {t0:.3f});"
            )
        elif motion == "pull_out":
            lines.append(
                f"tl.fromTo('{bg}', {{ scale: 1.09 }}, {{ scale: 1.0, duration: {dur:.3f}, ease: 'none' }}, {t0:.3f});"
            )
        elif motion == "pan_right":
            lines.append(
                f"tl.fromTo('{bg}', {{ x: -24, scale: 1.05 }}, {{ x: 24, scale: 1.05, duration: {dur:.3f}, ease: 'none' }}, {t0:.3f});"
            )
        elif motion == "pan_left":
            lines.append(
                f"tl.fromTo('{bg}', {{ x: 24, scale: 1.05 }}, {{ x: -24, scale: 1.05, duration: {dur:.3f}, ease: 'none' }}, {t0:.3f});"
            )
        else:
            lines.append(
                f"tl.fromTo('{bg}', {{ scale: 1.02 }}, {{ scale: 1.05, duration: {dur:.3f}, ease: 'none' }}, {t0:.3f});"
            )
    return "\n".join(lines)


def _build_generic_chapter(
    chapter_index: int,
    chapter_id: str,
    title: str,
    timings: list[BeatTiming],
    out_root: Path,
    plates_all: dict[str, Path | None],
    shot_plan: list[tuple[str, str, str, str]],
    initial_amount: str,
    initial_date: str,
    initial_zero: bool = False,
    hud_updates: list[tuple[float, str, str, bool]] | None = None,
    extra_js: str = "",
) -> BespokeChapterSpec:
    """Build a chapter composition with evenly distributed multi-angle cuts synced to `timings`."""
    proj_dir = out_root / chapter_id
    _write_hf_json(proj_dir, chapter_id)

    used_keys = [k for (_, k, _, _) in shot_plan if k]
    rel_map = stage_ep7_assets(proj_dir, {k: plates_all.get(k) for k in used_keys})

    seg_start = timings[0].start_s
    seg_end = timings[-1].end_s
    duration_s = max(1.0, seg_end - seg_start)

    n = len(shot_plan)
    slice_dur = duration_s / n
    scenes_html_parts: list[str] = []
    cuts: list[tuple[str, float, float, str]] = []

    for i, (sid, plate_key, motion, overlay_html) in enumerate(shot_plan):
        t0 = i * slice_dur
        scenes_html_parts.append(_plate_scene(sid, rel_map.get(plate_key), overlay_html))
        cuts.append((sid, t0, slice_dur, motion))

    js_parts = [_wire_cuts(cuts)]
    for rel_frac, amt, dt_str, is_z in (hud_updates or []):
        at_t = max(0.05, min(duration_s - 0.1, duration_s * rel_frac))
        z_js = "true" if is_z else "false"
        js_parts.append(
            f"tl.call(() => setHud('{amt}', '{dt_str}', {z_js}), null, {at_t:.3f});"
        )
    if extra_js:
        js_parts.append(extra_js)
    js_parts.append(build_caption_js(timings, seg_start))

    html_doc = wrap_ep7_html(
        title=title,
        duration_s=duration_s,
        scenes_html="\n".join(scenes_html_parts),
        timeline_js="\n".join(js_parts),
        initial_amount=initial_amount,
        initial_date=initial_date,
        initial_zero=initial_zero,
    )
    (proj_dir / "index.html").write_text(html_doc, encoding="utf-8")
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
    cache_dir = out_root / "_cf_plates_cache"

    all_keys = [
        "ch1_palo_alto_street", "ch1_hero_street", "ch1_hand_bill", "ch1_cafe_ext",
        "ch1_cafe_int", "ch1_barista_squint", "ch1_lamp_inspect", "ch1_monopoly_gag",
        "ch1_hero_shock", "ch1_empty_pockets", "ch1_bank_closed", "ch1_sunset_curb",
        "ch2_yard_work", "ch2_flea_market", "ch2_ram_box", "ch2_frys_board", "ch2_cash_hand",
        "ch3_garage_books", "ch3_library_pc", "ch3_local_shops", "ch3_handshake",
        "ch4_server_room", "ch4_po_box", "ch4_sand_hill", "ch4_voicemail_phone",
        "ch5_trading_floor", "ch5_stanford_cafe", "ch5_blazer_upgrade",
        "ch6_crt_chart", "ch6_magazine_rack", "ch6_crash_storm", "ch6_final_phone",
    ]
    plates_all = ensure_ep7_plates(cache_dir, all_keys)

    # Chapter 1: Trap #1 — The Worthless $10 Bill
    ch1_beats = _beat_slice(beat_timings, "sv_b1", "sv_b4")
    ch1_dur = max(1.0, ch1_beats[-1].end_s - ch1_beats[0].start_s)
    loupe_t = ch1_dur * (7 / 13)
    stamp_t = loupe_t + (ch1_dur / 13) * 0.55
    void_t = ch1_dur * (11 / 13)
    ch1_extra = f"""
tl.to('#loupe-card', {{ scale: 1.0, opacity: 1, duration: 0.30, ease: 'back.out(1.7)' }}, {loupe_t:.3f});
tl.to('#red-circle', {{ strokeDashoffset: 0, duration: 0.55, ease: 'power2.out' }}, {(loupe_t + 0.45):.3f});
tl.to('#stamp-not-printed', {{ scale: 1.0, opacity: 1, duration: 0.22, ease: 'back.out(1.4)' }}, {stamp_t:.3f});
flashImpact({stamp_t:.3f});
tl.to('#void-1', {{ scale: 1.0, opacity: 1, duration: 0.20, ease: 'back.out(1.5)' }}, {(void_t + 0.35):.3f});
tl.to('#void-2', {{ scale: 1.0, opacity: 1, duration: 0.20, ease: 'back.out(1.5)' }}, {(void_t + 0.90):.3f});
tl.to('#void-3', {{ scale: 1.0, opacity: 1, duration: 0.20, ease: 'back.out(1.5)' }}, {(void_t + 1.45):.3f});
"""
    spec1 = _build_generic_chapter(
        1, "ch01_worthless_ten", "Trap #1: The Worthless $10 Bill", ch1_beats, out_root, plates_all,
        shot_plan=[
            ("c1_s1", "ch1_palo_alto_street", "pan_right", ""),
            ("c1_s2", "ch1_hero_street", "push_in", ""),
            ("c1_s3", "ch1_hand_bill", "push_in", _diegetic_card("STARTING CASH", "$10.00", "June 1995 · Palo Alto", "#2F9E44")),
            ("c1_s4", "ch1_cafe_ext", "push_in", ""),
            ("c1_s5", "ch1_cafe_int", "pan_right", _diegetic_card("PALO ALTO ROAST", "75¢", "Drip Coffee · Cash Only", "#E5A23C")),
            ("c1_s6", "ch1_barista_squint", "push_in", ""),
            ("c1_s7", "ch1_lamp_inspect", "pull_out", ""),
            ("c1_s8", "ch1_cafe_int", "static", _series_2026_svg_overlay()),
            ("c1_s9", "ch1_monopoly_gag", "push_in", ""),
            ("c1_s10", "ch1_hero_shock", "pull_out", ""),
            ("c1_s11", "ch1_empty_pockets", "push_in", ""),
            ("c1_s12", "ch1_bank_closed", "static", _id_void_overlay()),
            ("c1_s13", "ch1_sunset_curb", "pull_out", ""),
        ],
        initial_amount="$10.00",
        initial_date="PALO ALTO · JUN 1995",
        initial_zero=False,
        hud_updates=[(0.72, "$0.00", "PALO ALTO · JUN 1995", True)],
        extra_js=ch1_extra,
    )

    # Chapter 2: Survival Cash — The Sunnyvale Hardware Flip
    ch2_beats = _beat_slice(beat_timings, "sv_b5", "sv_b7")
    spec2 = _build_generic_chapter(
        2, "ch02_hardware_flip", "Survival Cash: The Sunnyvale Hardware Flip", ch2_beats, out_root, plates_all,
        shot_plan=[
            ("c2_s1", "ch2_yard_work", "pan_right", _diegetic_card("CASH ODD JOBS", "+$40", "Alma Street · No ID Required", "#2F9E44")),
            ("c2_s2", "ch2_flea_market", "pan_left", ""),
            ("c2_s3", "ch2_ram_box", "push_in", _diegetic_card("FOOTHILL SWAP MEET", "$5 / STICK", "4MB 72-Pin EDO SIMM RAM", "#E5A23C")),
            ("c2_s4", "ch2_frys_board", "push_in", _diegetic_card("FRY'S RETAIL PRICE", "$140", "Windows 95 Upgrade Rush", "#2D6CDF")),
            ("c2_s5", "ch2_cash_hand", "pull_out", _diegetic_card("WEEKEND FLIP", "$420", "Authentic 1995 Cash", "#2F9E44")),
        ],
        initial_amount="$0.00",
        initial_date="PALO ALTO · JUN 1995",
        initial_zero=True,
        hud_updates=[
            (0.22, "$40", "PALO ALTO · JUN 1995", False),
            (0.84, "$420", "SUNNYVALE · JUN 1995", False),
        ],
    )

    # Chapter 3: Trap #2 — Why You Can't Just Buy Amazon
    ch3_beats = _beat_slice(beat_timings, "sv_b8", "sv_b10")
    spec3 = _build_generic_chapter(
        3, "ch03_buy_amazon_trap", "Trap #2: Why You Can't Just Buy Amazon", ch3_beats, out_root, plates_all,
        shot_plan=[
            ("c3_s1", "ch3_garage_books", "push_in", _diegetic_card("AMAZON · JULY 1995", "PRIVATE", "No IPO until May 1997", "#C92A2A")),
            ("c3_s2", "ch3_library_pc", "pan_right", _diegetic_card("HTML 2.0", "40 LINES", "Palo Alto Main Library T1", "#2D6CDF")),
            ("c3_s3", "ch3_local_shops", "pan_left", _diegetic_card("AGENCY QUOTE vs YOU", "$300 CASH", "vs $5,000 Web Agencies", "#E5A23C")),
            ("c3_s4", "ch3_handshake", "pull_out", _diegetic_card("9 LOCAL CLIENTS", "$3,100", "El Camino Real · 3 Weeks", "#2F9E44")),
        ],
        initial_amount="$420",
        initial_date="PALO ALTO · JUL 1995",
        hud_updates=[(0.82, "$3,100", "PALO ALTO · JUL 1995", False)],
    )

    # Chapter 4: The 90-Day Free .com Window
    ch4_beats = _beat_slice(beat_timings, "sv_b11", "sv_b13")
    spec4 = _build_generic_chapter(
        4, "ch04_free_domains", "The 90-Day Free .com Window", ch4_beats, out_root, plates_all,
        shot_plan=[
            ("c4_s1", "ch4_server_room", "push_in", _diegetic_card("NETWORK SOLUTIONS", "$0.00 / .COM", "Free until Sept 14, 1995", "#2F9E44")),
            ("c4_s2", "ch4_po_box", "pan_right", _diegetic_card("40 GENERIC DOMAINS", "LOCKED", "loans · hotels · auto · jobs", "#2D6CDF")),
            ("c4_s3", "ch4_sand_hill", "pan_left", _diegetic_card("SAND HILL ROAD VC", "1996 BOOM", "Funded startups need names", "#E5A23C")),
            ("c4_s4", "ch4_voicemail_phone", "push_in", _diegetic_card("4 DOMAINS BROKERED", "$48,000", "Liquid Seed Capital", "#2F9E44")),
        ],
        initial_amount="$3,100",
        initial_date="MTN VIEW · AUG 1995",
        hud_updates=[(0.82, "$48,000", "PALO ALTO · SPR 1996", False)],
    )

    # Chapter 5: The Netscape Shockwave & The Identity Key
    ch5_beats = _beat_slice(beat_timings, "sv_b14", "sv_b16")
    spec5 = _build_generic_chapter(
        5, "ch05_netscape_key", "The Netscape Shockwave & The Identity Key", ch5_beats, out_root, plates_all,
        shot_plan=[
            ("c5_s1", "ch5_trading_floor", "push_in", _diegetic_card("NETSCAPE IPO · AUG 9, 1995", "$28 → $75", "Day-One Dot-Com Ignition", "#2F9E44")),
            ("c5_s2", "ch5_stanford_cafe", "pan_right", _diegetic_card("CALIFORNIA LLC", "80 / 20 SPLIT", "Corporate EIN + Schwab Desk", "#2D6CDF")),
            ("c5_s3", "ch5_blazer_upgrade", "pull_out", _diegetic_card("DELL + YAHOO RUN", "$240,000", "Wardrobe Upgrade Unlocked", "#2F9E44")),
        ],
        initial_amount="$48,000",
        initial_date="STANFORD · APR 1996",
        hud_updates=[(0.78, "$240,000", "PALO ALTO · MAY 1997", False)],
    )

    # Chapter 6: The Dot-Com Multiplier & The March 2000 Exit Trap
    ch6_beats = _beat_slice(beat_timings, "sv_b17", "sv_b19")
    spec6 = _build_generic_chapter(
        6, "ch06_million_exit", "The Dot-Com Multiplier & The March 2000 Exit Trap", ch6_beats, out_root, plates_all,
        shot_plan=[
            ("c6_s1", "ch6_crt_chart", "push_in", _diegetic_card("AMAZON IPO · MAY 15, 1997", "$18 / SHARE", "AMZN + CSCO + DELL", "#2F9E44")),
            ("c6_s2", "ch6_magazine_rack", "pan_right", _diegetic_card("DEC 1999 · YOUR 80% SHARE", "$1,040,000", "Partnership Hits $1.3M", "#2F9E44")),
            ("c6_s3", "ch6_crash_storm", "push_in", _diegetic_card("MARCH 10, 2000 TRAP", "-78% CRASH", "Nasdaq Dot-Com Collapse", "#C92A2A")),
            ("c6_s4", "ch6_final_phone", "pull_out", _diegetic_card("DEC 28, 1999 · CASHED OUT", "$1,040,000", "Locked in US Treasuries", "#E5A23C")),
        ],
        initial_amount="$240,000",
        initial_date="PALO ALTO · MAY 1997",
        hud_updates=[
            (0.45, "$1,040,000", "PALO ALTO · DEC 1999", False),
            (0.88, "$1,040,000", "EXITED · DEC 28, 1999", False),
        ],
    )

    return [spec1, spec2, spec3, spec4, spec5, spec6]


def collect_foley_events(
    episode: Episode,
    beat_timings: list[BeatTiming],
) -> list[tuple[float, str]]:
    """Schedule tactile CC0 micro-foley events recognized by `src/audio_mix.py`."""
    del episode
    by_id = _by_id(beat_timings)
    events: list[tuple[float, str]] = []

    def add(beat_id: str, cue: str, kind: str, fallback: float = 0.5) -> None:
        bt = by_id.get(beat_id)
        if bt is not None:
            events.append((word_time(bt, cue, fallback), kind))

    # Act 1
    add("sv_b1", "ten-dollar", "paper", 0.35)
    add("sv_b2", "slide", "paper", 0.45)
    add("sv_b3", "2026", "pen_circle", 0.55)
    add("sv_b3", "zero", "stamp_hit", 0.85)
    add("sv_b4", "license", "stamp_hit", 0.30)
    add("sv_b4", "ghost", "sub_boom", 0.78)
    # Act 2
    add("sv_b5", "forty", "tick", 0.85)
    add("sv_b7", "twenty", "paper", 0.45)
    add("sv_b7", "four", "stat", 0.85)
    # Act 3
    add("sv_b8", "July", "shutter", 0.45)
    add("sv_b10", "three", "stat", 0.82)
    # Act 4
    add("sv_b11", "free", "tick", 0.78)
    add("sv_b13", "forty-eight", "stat", 0.85)
    # Act 5
    add("sv_b14", "seventy-five", "whoosh", 0.65)
    add("sv_b16", "two", "stat", 0.78)
    # Act 6
    add("sv_b17", "eighteen", "tick", 0.38)
    add("sv_b18", "million", "stat", 0.55)
    add("sv_b19", "seventy-eight", "sub_boom", 0.35)
    add("sv_b19", "real", "stamp_hit", 0.90)

    events.sort(key=lambda item: item[0])
    return events
