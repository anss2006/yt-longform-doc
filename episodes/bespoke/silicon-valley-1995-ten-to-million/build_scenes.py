from __future__ import annotations

import html
import json
import sys
from pathlib import Path

_EP_DIR = Path(__file__).resolve().parent
if str(_EP_DIR) not in sys.path:
    sys.path.insert(0, str(_EP_DIR))

from scene_assets import (
    build_caption_js,
    stage_ep7_media,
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


# --- High-Craft Paper-Cutout Cut Generators (return (html_str, js_fn(sid, t0, dur))) ---

def _cut_wide_walk(sid: str, bg: str, hero: str, t0: float, dur: float, pan_dir: int = 1) -> tuple[str, str]:
    body = f"""
    <div class="cut" id="{sid}">
      <img class="bg-img" id="{sid}-bg" src="assets/media/{bg}" alt="" />
      <img class="sprite" id="{sid}-h" src="assets/media/{hero}" style="left:280px;bottom:-40px;height:760px;" alt="" />
    </div>"""
    x0, x1 = (28 * pan_dir, -28 * pan_dir)
    js = f"""
tl.fromTo('#{sid}-bg', {{ x: {x0}, scale: 1.04 }}, {{ x: {x1}, scale: 1.07, duration: {dur:.3f}, ease: 'none' }}, {t0:.3f});
tl.fromTo('#{sid}-h', {{ x: -420, y: 20, rotation: -3 }}, {{ x: 0, y: 0, rotation: 0, duration: {min(1.4, dur * 0.45):.3f}, ease: 'back.out(1.4)' }}, {t0:.3f});
"""
    return body, js


def _cut_hero_cards(
    sid: str,
    bg: str,
    hero: str,
    cards: list[tuple[str, str, str]],
    t0: float,
    dur: float,
) -> tuple[str, str]:
    card_html = []
    js_lines = [
        f"tl.fromTo('#{sid}-h', {{ scale: 0.94, x: -30 }}, {{ scale: 1.03, x: 0, duration: {dur:.3f}, ease: 'power1.out' }}, {t0:.3f});"
    ]
    step = min(1.05, dur / max(len(cards) + 0.5, 1.5))
    for i, (k, v, cls) in enumerate(cards):
        cid = f"{sid}-c{i}"
        card_html.append(
            f'<div class="e-card {cls}" id="{cid}"><div class="e-k">{html.escape(k)}</div>'
            f'<div class="e-v">{html.escape(v)}</div></div>'
        )
        at = t0 + 0.18 + i * step
        js_lines.append(
            f"tl.fromTo('#{cid}', {{ x: 70, opacity: 0, scale: 0.92 }}, {{ x: 0, opacity: 1, scale: 1, duration: 0.28, ease: 'back.out(1.6)' }}, {at:.3f});"
        )
    body = f"""
    <div class="cut" id="{sid}">
      <img class="bg-blur" src="assets/media/{bg}" alt="" />
      <img class="sprite" id="{sid}-h" src="assets/media/{hero}" style="left:70px;bottom:-150px;height:1040px;" alt="" />
      <div class="card-stack">{''.join(card_html)}</div>
    </div>"""
    return body, "\n".join(js_lines)


def _cut_char_cu(sid: str, bg: str, char: str, t0: float, dur: float, tilt: float = -3.0) -> tuple[str, str]:
    body = f"""
    <div class="cut" id="{sid}">
      <img class="bg-blur" src="assets/media/{bg}" alt="" />
      <img class="sprite" id="{sid}-c" src="assets/media/{char}" style="left:50%;bottom:-140px;height:1120px;transform:translateX(-50%);" alt="" />
    </div>"""
    js = f"""
tl.fromTo('#{sid}-c', {{ scale: 0.94, rotation: {-tilt:.1f} }}, {{ scale: 1.05, rotation: {tilt:.1f}, duration: {dur:.3f}, ease: 'power2.out' }}, {t0:.3f});
"""
    return body, js


def _cut_slash(sid: str, big_txt: str, sub_txt: str, t0: float, dur: float) -> tuple[str, str]:
    body = f"""
    <div class="cut" id="{sid}">
      <div class="parchment-bg">
        <div style="text-align:center;position:relative;padding:42px 76px;border:6px solid #22201E;border-radius:20px;background:#FAF5E8;box-shadow:0 24px 54px rgba(0,0,0,0.22);">
          <div style="font-family:'Courier New',monospace;font-size:92px;font-weight:900;color:#1F5E3B;">{html.escape(big_txt)}</div>
          <div style="font-size:28px;font-weight:900;letter-spacing:0.16em;color:#57534E;margin-top:10px;">{html.escape(sub_txt)}</div>
          <svg viewBox="0 0 420 150" style="position:absolute;inset:-24px;width:calc(100% + 48px);height:calc(100% + 48px);pointer-events:none;">
            <path id="{sid}-s1" d="M 28 24 L 392 126" stroke="#C92A2A" stroke-width="15" stroke-linecap="round" stroke-dasharray="420" stroke-dashoffset="420" />
            <path id="{sid}-s2" d="M 392 22 L 28 128" stroke="#C92A2A" stroke-width="15" stroke-linecap="round" stroke-dasharray="420" stroke-dashoffset="420" />
          </svg>
        </div>
      </div>
    </div>"""
    t_s1 = t0 + min(0.45, dur * 0.2)
    t_s2 = t_s1 + 0.32
    js = f"""
tl.to('#{sid}-s1', {{ strokeDashoffset: 0, duration: 0.30, ease: 'power2.out' }}, {t_s1:.3f});
tl.to('#{sid}-s2', {{ strokeDashoffset: 0, duration: 0.30, ease: 'power2.out' }}, {t_s2:.3f});
flashImpact({t_s1:.3f});
"""
    return body, js


def _cut_cafe_duo(sid: str, t0: float, dur: float) -> tuple[str, str]:
    body = f"""
    <div class="cut" id="{sid}">
      <img class="bg-img" id="{sid}-bg" src="assets/media/bg_cafe.png" alt="" />
      <div class="chalk">
        <div class="chalk-h">PALO ALTO ROAST</div>
        <div class="chalk-r"><span>DRIP COFFEE</span><span>75¢</span></div>
        <div class="chalk-r"><span>ESPRESSO</span><span>$1.10</span></div>
        <div class="chalk-r"><span>MUFFIN</span><span>50¢</span></div>
        <div class="chalk-f">CASH ONLY · JUN 1995</div>
      </div>
      <div class="barista-clip">
        <img class="sprite" id="{sid}-b" src="assets/media/char_barista.png" style="left:40px;bottom:-48px;width:510px;" alt="" />
      </div>
      <img class="sprite" id="{sid}-h" src="assets/media/char_hero_offer.png" style="left:210px;bottom:-54px;height:800px;" alt="" />
    </div>"""
    js = f"""
tl.fromTo('#{sid}-bg', {{ scale: 1.0 }}, {{ scale: 1.06, duration: {dur:.3f}, ease: 'none' }}, {t0:.3f});
tl.fromTo('#{sid}-h', {{ x: -280 }}, {{ x: 0, duration: 0.85, ease: 'back.out(1.3)' }}, {t0:.3f});
tl.fromTo('#{sid}-b', {{ y: 180 }}, {{ y: 0, duration: 0.45, ease: 'back.out(1.4)' }}, {(t0 + 0.15):.3f});
"""
    return body, js


def _cut_bill_slide(sid: str, t0: float, dur: float) -> tuple[str, str]:
    body = f"""
    <div class="cut" id="{sid}">
      <img class="bg-img" id="{sid}-bg" src="assets/media/bg_counter.png" alt="" />
      <div id="{sid}-bill" style="position:absolute;left:480px;top:690px;width:460px;height:220px;transform:rotate(-22deg);filter:drop-shadow(0 18px 26px rgba(0,0,0,0.45));">
        <svg viewBox="0 0 260 124" width="100%" height="100%">
          <rect width="260" height="124" rx="5" fill="#DCE5CE" stroke="#364A32" stroke-width="4" />
          <rect x="8" y="8" width="244" height="108" rx="3" fill="none" stroke="#526B4C" stroke-width="1.5" stroke-dasharray="4 3" />
          <ellipse cx="90" cy="62" rx="28" ry="36" fill="#BCC8AE" stroke="#3F543A" stroke-width="2" />
          <text x="18" y="38" font-family="Georgia,serif" font-weight="900" font-size="24" fill="#233320">$10</text>
          <text x="196" y="38" font-family="Georgia,serif" font-weight="900" font-size="24" fill="#233320">$10</text>
          <text x="132" y="72" font-family="Courier New,monospace" font-weight="900" font-size="14" fill="#B91C1C">SERIES 2026</text>
        </svg>
      </div>
    </div>"""
    js = f"""
tl.fromTo('#{sid}-bg', {{ scale: 1.02 }}, {{ scale: 1.08, duration: {dur:.3f}, ease: 'none' }}, {t0:.3f});
tl.to('#{sid}-bill', {{ x: 460, y: -220, rotation: -6, duration: {min(1.2, dur * 0.5):.3f}, ease: 'power3.out' }}, {(t0 + 0.15):.3f});
"""
    return body, js


def _cut_loupe_2026(sid: str, t0: float, dur: float) -> tuple[str, str]:
    body = f"""
    <div class="cut" id="{sid}">
      <img class="bg-blur" src="assets/media/bg_counter.png" alt="" />
      <div id="{sid}-lp" style="position:absolute;left:50%;top:48%;width:720px;height:720px;border-radius:50%;background:#DCE4D2;border:16px solid #FAF5E8;box-shadow:0 0 0 5px #22201E,0 32px 72px rgba(0,0,0,0.62);overflow:hidden;transform:translate(-50%,-50%) scale(0.2);opacity:0;">
        <svg viewBox="0 0 320 320" width="100%" height="100%">
          <rect width="320" height="320" fill="#DCE4D2" />
          <g stroke="#5F7258" stroke-opacity="0.38" fill="none">
            <rect x="14" y="34" width="292" height="252" rx="6" stroke-width="3" />
            <rect x="24" y="44" width="272" height="232" rx="4" stroke-width="1.5" stroke-dasharray="4 3" />
            <circle cx="88" cy="148" r="52" stroke-width="1.8" />
          </g>
          <text x="38" y="84" font-family="Georgia,serif" font-weight="900" font-size="34" fill="#2B3D28">$10</text>
          <text x="152" y="76" font-family="Georgia,serif" font-weight="700" font-size="13" letter-spacing="1.5" fill="#2B3D28">FEDERAL RESERVE NOTE</text>
          <rect x="142" y="134" width="142" height="48" rx="6" fill="#FAF5E8" stroke="#5F7258" stroke-width="1.4" />
          <text x="213" y="154" text-anchor="middle" font-family="Georgia,serif" font-weight="800" font-size="12" letter-spacing="1.5" fill="#2B3D28">SERIES</text>
          <text x="213" y="176" text-anchor="middle" font-family="Courier New,monospace" font-weight="900" font-size="23" fill="#B91C1C">2026</text>
          <ellipse id="{sid}-rc" cx="213" cy="159" rx="76" ry="32" fill="none" stroke="#C92A2A" stroke-width="5" stroke-linecap="round" stroke-dasharray="360" stroke-dashoffset="360" transform="rotate(-4 213 159)" />
        </svg>
      </div>
    </div>"""
    js = f"""
tl.to('#{sid}-lp', {{ scale: 1.0, opacity: 1, duration: 0.30, ease: 'back.out(1.7)' }}, {(t0 + 0.08):.3f});
tl.to('#{sid}-rc', {{ strokeDashoffset: 0, duration: 0.55, ease: 'power2.out' }}, {(t0 + 0.55):.3f});
"""
    return body, js


def _cut_stamp_reaction(sid: str, bg: str, hero: str, stamp_text: str, t0: float, dur: float) -> tuple[str, str]:
    body = f"""
    <div class="cut" id="{sid}">
      <img class="bg-img" src="assets/media/{bg}" style="filter:sepia(0.18) brightness(0.84);" alt="" />
      <img class="sprite" id="{sid}-h" src="assets/media/{hero}" style="left:50%;bottom:-70px;height:890px;transform:translateX(-50%);" alt="" />
      <div class="stamp" id="{sid}-st">{html.escape(stamp_text)}</div>
    </div>"""
    js = f"""
tl.fromTo('#{sid}-h', {{ y: 40, scale: 0.92 }}, {{ y: 0, scale: 1.02, duration: 0.32, ease: 'back.out(1.7)' }}, {t0:.3f});
tl.to('#{sid}-st', {{ scale: 1.0, opacity: 1, duration: 0.22, ease: 'back.out(1.4)' }}, {(t0 + 0.12):.3f});
flashImpact({(t0 + 0.12):.3f});
"""
    return body, js


def _cut_id_void(sid: str, t0: float, dur: float) -> tuple[str, str]:
    body = f"""
    <div class="cut" id="{sid}">
      <div class="parchment-bg" style="background:rgba(20,24,30,0.94);gap:44px;">
        <div style="width:430px;height:260px;background:#FAF5E8;border:5px solid #22201E;border-radius:16px;padding:28px;position:relative;">
          <div style="font-size:18px;font-weight:900;letter-spacing:0.14em;color:#2D6CDF;">CALIFORNIA</div>
          <div style="font-size:30px;font-weight:900;color:#22201E;margin-top:8px;">DRIVER LICENSE</div>
          <div class="stamp" id="{sid}-v1" style="font-size:48px;padding:8px 24px;">VOID</div>
        </div>
        <div style="width:430px;height:260px;background:#FAF5E8;border:5px solid #22201E;border-radius:16px;padding:28px;position:relative;">
          <div style="font-size:18px;font-weight:900;letter-spacing:0.14em;color:#2F9E44;">SOCIAL SECURITY</div>
          <div style="font-size:30px;font-weight:900;color:#22201E;margin-top:8px;">000-00-0000</div>
          <div class="stamp" id="{sid}-v2" style="font-size:48px;padding:8px 24px;">VOID</div>
        </div>
        <div style="width:430px;height:260px;background:#FAF5E8;border:5px solid #22201E;border-radius:16px;padding:28px;position:relative;">
          <div style="font-size:18px;font-weight:900;letter-spacing:0.14em;color:#E5A23C;">SILICON VALLEY</div>
          <div style="font-size:30px;font-weight:900;color:#22201E;margin-top:8px;">BANK ACCOUNT</div>
          <div class="stamp" id="{sid}-v3" style="font-size:48px;padding:8px 24px;">VOID</div>
        </div>
      </div>
    </div>"""
    js = f"""
tl.to('#{sid}-v1', {{ scale: 1.0, opacity: 1, duration: 0.20, ease: 'back.out(1.5)' }}, {(t0 + 0.25):.3f});
tl.to('#{sid}-v2', {{ scale: 1.0, opacity: 1, duration: 0.20, ease: 'back.out(1.5)' }}, {(t0 + 0.80):.3f});
tl.to('#{sid}-v3', {{ scale: 1.0, opacity: 1, duration: 0.20, ease: 'back.out(1.5)' }}, {(t0 + 1.35):.3f});
"""
    return body, js


def _cut_terminal(sid: str, bar_title: str, lines_txt: list[str], t0: float, dur: float) -> tuple[str, str]:
    rows = []
    js_lines = []
    step = min(0.55, (dur * 0.7) / max(len(lines_txt), 1))
    for i, ln in enumerate(lines_txt):
        lid = f"{sid}-l{i}"
        rows.append(f'<div id="{lid}" style="opacity:0;">{html.escape(ln)}</div>')
        js_lines.append(
            f"tl.fromTo('#{lid}', {{ x: -24, opacity: 0 }}, {{ x: 0, opacity: 1, duration: 0.22, ease: 'power2.out' }}, {(t0 + 0.15 + i * step):.3f});"
        )
    body = f"""
    <div class="cut" id="{sid}">
      <div class="parchment-bg">
        <div class="term-box">
          <div class="term-bar">{html.escape(bar_title)}</div>
          <div class="term-body">{''.join(rows)}</div>
        </div>
      </div>
    </div>"""
    return body, "\n".join(js_lines)


def _cut_wide_plate(sid: str, bg: str, t0: float, dur: float, zoom_in: bool = True) -> tuple[str, str]:
    body = f"""
    <div class="cut" id="{sid}">
      <img class="bg-img" id="{sid}-bg" src="assets/media/{bg}" alt="" />
    </div>"""
    s0, s1 = (1.0, 1.08) if zoom_in else (1.08, 1.0)
    js = f"tl.fromTo('#{sid}-bg', {{ scale: {s0} }}, {{ scale: {s1}, duration: {dur:.3f}, ease: 'none' }}, {t0:.3f});"
    return body, js


def _assemble_chapter(
    chapter_index: int,
    chapter_id: str,
    title: str,
    timings: list[BeatTiming],
    out_root: Path,
    cut_builders: list[tuple[str, object]],
    initial_amount: str,
    initial_date: str,
    initial_zero: bool = False,
    hud_updates: list[tuple[float, str, str, bool]] | None = None,
) -> BespokeChapterSpec:
    proj_dir = out_root / chapter_id
    _write_hf_json(proj_dir, chapter_id)
    stage_ep7_media(proj_dir)

    seg_start = timings[0].start
    seg_end = timings[-1].end
    duration_s = max(1.0, seg_end - seg_start)
    n = len(cut_builders)
    slice_dur = duration_s / n

    html_parts: list[str] = []
    js_parts: list[str] = []

    for i, (sid, builder_fn) in enumerate(cut_builders):
        t0 = i * slice_dur
        if i > 0:
            prev_sid = cut_builders[i - 1][0]
            js_parts.append(f"tl.set('#{prev_sid}', {{ opacity: 0 }}, {t0:.3f});")
        js_parts.append(f"tl.set('#{sid}', {{ opacity: 1 }}, {t0:.3f});")
        c_html, c_js = builder_fn(sid, t0, slice_dur)  # type: ignore[operator]
        html_parts.append(c_html)
        js_parts.append(c_js)

    for rel_frac, amt, dt_str, is_z in (hud_updates or []):
        at_t = max(0.05, min(duration_s - 0.1, duration_s * rel_frac))
        z_js = "true" if is_z else "false"
        js_parts.append(f"tl.call(() => setHud('{amt}', '{dt_str}', {z_js}), null, {at_t:.3f});")

    js_parts.append(build_caption_js(timings, seg_start))

    doc = wrap_ep7_html(
        title=title,
        duration_s=duration_s,
        scenes_html="\n".join(html_parts),
        timeline_js="\n".join(js_parts),
        initial_amount=initial_amount,
        initial_date=initial_date,
        initial_zero=initial_zero,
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

    # --- CHAPTER 1: Trap #1 — The Worthless $10 Bill (18 rapid paper-cutout cuts) ---
    ch1_beats = _beat_slice(beat_timings, "sv_b1", "sv_b4")
    spec1 = _assemble_chapter(
        1, "ch01_worthless_ten", "Trap #1: The Worthless $10 Bill", ch1_beats, out_root,
        cut_builders=[
            ("c1_01", lambda s, t, d: _cut_wide_plate(s, "bg_street.png", t, d, True)),
            ("c1_02", lambda s, t, d: _cut_wide_walk(s, "bg_street.png", "char_hero_offer.png", t, d, 1)),
            ("c1_03", lambda s, t, d: _cut_hero_cards(s, "bg_street.png", "char_hero_offer.png", [
                ("STARTING CASH", "$10.00 BILL", "green"),
                ("FUTURE KNOWLEDGE", "30 YEARS AHEAD", ""),
                ("TARGET", "$1,000,000", "amber"),
            ], t, d)),
            ("c1_04", lambda s, t, d: _cut_slash(s, "$10 → $1,000,000", "FIVE MINUTES LATER...", t, d)),
            ("c1_05", lambda s, t, d: _cut_cafe_duo(s, t, d)),
            ("c1_06", lambda s, t, d: _cut_bill_slide(s, t, d)),
            ("c1_07", lambda s, t, d: _cut_char_cu(s, "bg_cafe.png", "char_barista.png", t, d, -4.0)),
            ("c1_08", lambda s, t, d: _cut_loupe_2026(s, t, d)),
            ("c1_09", lambda s, t, d: _cut_char_cu(s, "bg_cafe.png", "char_hero_shock.png", t, d, 3.0)),
            ("c1_10", lambda s, t, d: _cut_stamp_reaction(s, "bg_cafe.png", "char_hero_shock.png", "NOT PRINTED YET", t, d)),
            ("c1_11", lambda s, t, d: _cut_char_cu(s, "bg_cafe.png", "char_barista.png", t, d, 2.5)),
            ("c1_12", lambda s, t, d: _cut_hero_cards(s, "bg_street.png", "char_hero_shock.png", [
                ("REAL STARTING CASH", "$0.00", "red"),
                ("LEGAL STATUS", "NO ID · NO SSN", "red"),
            ], t, d)),
            ("c1_13", lambda s, t, d: _cut_id_void(s, t, d)),
            ("c1_14", lambda s, t, d: _cut_terminal(s, "EMPLOYMENT & BROKERAGE CHECK", [
                "> NETSCAPE HR: NO SSN ON FILE [DENIED]",
                "> CHARLES SCHWAB: NO ID / NO BANK [DENIED]",
                "> STATUS: LEGALLY A GHOST IN SILICON VALLEY",
            ], t, d)),
            ("c1_15", lambda s, t, d: _cut_wide_walk(s, "bg_street.png", "char_hero_shock.png", t, d, -1)),
        ],
        initial_amount="$10.00",
        initial_date="PALO ALTO · JUN 1995",
        initial_zero=False,
        hud_updates=[(0.66, "$0.00", "PALO ALTO · JUN 1995", True)],
    )

    # --- CHAPTER 2: Survival Cash — The Sunnyvale Hardware Flip (14 rapid cuts) ---
    ch2_beats = _beat_slice(beat_timings, "sv_b5", "sv_b7")
    spec2 = _assemble_chapter(
        2, "ch02_hardware_flip", "Survival Cash: The Sunnyvale Hardware Flip", ch2_beats, out_root,
        cut_builders=[
            ("c2_01", lambda s, t, d: _cut_wide_walk(s, "bg_street.png", "char_hero_offer.png", t, d, 1)),
            ("c2_02", lambda s, t, d: _cut_hero_cards(s, "bg_street.png", "char_hero_offer.png", [
                ("ALMA STREET ODD JOBS", "$20 / DRIVEWAY", "amber"),
                ("SEED CAPITAL", "$40 CASH", "green"),
            ], t, d)),
            ("c2_03", lambda s, t, d: _cut_wide_plate(s, "bg_flea_market.png", t, d, True)),
            ("c2_04", lambda s, t, d: _cut_wide_walk(s, "bg_flea_market.png", "char_hero_offer.png", t, d, -1)),
            ("c2_05", lambda s, t, d: _cut_hero_cards(s, "bg_flea_market.png", "char_hero_offer.png", [
                ("TARGET HARDWARE", "72-PIN EDO SIMM RAM", ""),
                ("BONUS FIND", "SOUND BLASTER 16", "amber"),
            ], t, d)),
            ("c2_06", lambda s, t, d: _cut_terminal(s, "JUNE 1995 BAY AREA RAM ARBITRAGE", [
                "> FRY'S RETAIL (4MB SIMM):   $140.00",
                "> WINDOWS 95 LAUNCH:         IN 60 DAYS",
                "> FLEA MARKET JUNK BOX:      $5.00 EACH",
            ], t, d)),
            ("c2_07", lambda s, t, d: _cut_wide_plate(s, "bg_flea_market.png", t, d, False)),
            ("c2_08", lambda s, t, d: _cut_stamp_reaction(s, "bg_flea_market.png", "char_hero_offer.png", "BOUGHT FOR $20", t, d)),
            ("c2_09", lambda s, t, d: _cut_terminal(s, "SUNNYVALE BULLETIN BOARD INDEX CARD", [
                "  4MB 72-PIN RAM — $90 CASH (TESTED)",
                "  SOUND BLASTER 16 — $110 CASH",
                "  NO CHECKS · MEET AT PARKING LOT",
            ], t, d)),
            ("c2_10", lambda s, t, d: _cut_hero_cards(s, "bg_street.png", "char_hero_offer.png", [
                ("SUNDAY NIGHT CASH", "$420.00", "green"),
                ("STATUS", "OFFICIALLY IN THE GAME", "amber"),
            ], t, d)),
        ],
        initial_amount="$0.00",
        initial_date="PALO ALTO · JUN 1995",
        initial_zero=True,
        hud_updates=[
            (0.18, "$40", "PALO ALTO · JUN 1995", False),
            (0.88, "$420", "SUNNYVALE · JUN 1995", False),
        ],
    )

    # --- CHAPTER 3: Trap #2 — Why You Can't Just Buy Amazon (12 rapid cuts) ---
    ch3_beats = _beat_slice(beat_timings, "sv_b8", "sv_b10")
    spec3 = _assemble_chapter(
        3, "ch03_buy_amazon_trap", "Trap #2: Why You Can't Just Buy Amazon", ch3_beats, out_root,
        cut_builders=[
            ("c3_01", lambda s, t, d: _cut_slash(s, "BUY AMAZON & GOOGLE", "CHECK THE CALENDAR: JULY 1995", t, d)),
            ("c3_02", lambda s, t, d: _cut_hero_cards(s, "bg_library.png", "char_hero_shock.png", [
                ("AMAZON.COM (JUL 1995)", "PRIVATE · IPO IN 1997", "red"),
                ("GOOGLE", "DOESN'T EXIST YET", "red"),
                ("APPLE STOCK", "BLEEDING CASH UNTIL 1997", "amber"),
            ], t, d)),
            ("c3_03", lambda s, t, d: _cut_id_void(s, t, d)),
            ("c3_04", lambda s, t, d: _cut_wide_plate(s, "bg_library.png", t, d, True)),
            ("c3_05", lambda s, t, d: _cut_wide_walk(s, "bg_library.png", "char_hero_offer.png", t, d, 1)),
            ("c3_06", lambda s, t, d: _cut_terminal(s, "PALO ALTO LIBRARY — NOTEPAD (HTML 2.0)", [
                "<html><body>",
                "  <h1>EL CAMINO AUTO & DENTISTRY</h1>",
                "  <p>OPEN MON-SAT · CALL (415) 555-0195</p>",
                "</body></html>",
            ], t, d)),
            ("c3_07", lambda s, t, d: _cut_wide_plate(s, "bg_street.png", t, d, False)),
            ("c3_08", lambda s, t, d: _cut_hero_cards(s, "bg_street.png", "char_hero_offer.png", [
                ("1995 WEB AGENCIES", "$5,000 / PAGE", "red"),
                ("YOUR CASH PITCH", "$300 · LIVE BY FRIDAY", "green"),
            ], t, d)),
            ("c3_09", lambda s, t, d: _cut_stamp_reaction(s, "bg_library.png", "char_hero_offer.png", "9 CLIENTS CLOSED", t, d)),
            ("c3_10", lambda s, t, d: _cut_hero_cards(s, "bg_library.png", "char_hero_offer.png", [
                ("3 WEEKS OF CASH", "$3,100", "green"),
                ("NEXT MOVE", "THE 90-DAY LOOPHOLE", "amber"),
            ], t, d)),
        ],
        initial_amount="$420",
        initial_date="PALO ALTO · JUL 1995",
        hud_updates=[(0.88, "$3,100", "PALO ALTO · JUL 1995", False)],
    )

    # --- CHAPTER 4: The 90-Day Free .com Window (10 rapid cuts) ---
    ch4_beats = _beat_slice(beat_timings, "sv_b11", "sv_b13")
    spec4 = _assemble_chapter(
        4, "ch04_free_domains", "The 90-Day Free .com Window", ch4_beats, out_root,
        cut_builders=[
            ("c4_01", lambda s, t, d: _cut_wide_plate(s, "bg_server_desk.png", t, d, True)),
            ("c4_02", lambda s, t, d: _cut_hero_cards(s, "bg_server_desk.png", "char_hero_offer.png", [
                ("NETWORK SOLUTIONS", "$0.00 / .COM", "green"),
                ("DEADLINE", "SEPTEMBER 14, 1995", "red"),
            ], t, d)),
            ("c4_03", lambda s, t, d: _cut_slash(s, "MICROSOFT.COM", "SKIP TRADEMARKS — AVOID LAWSUITS", t, d)),
            ("c4_04", lambda s, t, d: _cut_terminal(s, "INTERNIC DOMAIN REGISTRATION (FREE)", [
                "> REGISTERING loans.com .......... [OK · $0]",
                "> REGISTERING hotels.com ......... [OK · $0]",
                "> REGISTERING insurance.com ...... [OK · $0]",
                "> REGISTERING auto.com + jobs.com  [40 LOCKED]",
            ], t, d)),
            ("c4_05", lambda s, t, d: _cut_wide_walk(s, "bg_server_desk.png", "char_hero_offer.png", t, d, -1)),
            ("c4_06", lambda s, t, d: _cut_wide_plate(s, "bg_street.png", t, d, True)),
            ("c4_07", lambda s, t, d: _cut_hero_cards(s, "bg_server_desk.png", "char_hero_offer.png", [
                ("SPRING 1996", "SAND HILL ROAD VC BOOM", "amber"),
                ("VOICEMAIL INBOX", "14 NEW BUYER OFFERS", "green"),
            ], t, d)),
            ("c4_08", lambda s, t, d: _cut_stamp_reaction(s, "bg_server_desk.png", "char_hero_offer.png", "4 DOMAINS SOLD", t, d)),
            ("c4_09", lambda s, t, d: _cut_hero_cards(s, "bg_server_desk.png", "char_hero_offer.png", [
                ("LIQUID SEED CAPITAL", "$48,000", "green"),
                ("REMAINING VAULT", "36 PRIME .COMS", ""),
            ], t, d)),
        ],
        initial_amount="$3,100",
        initial_date="MTN VIEW · AUG 1995",
        hud_updates=[(0.86, "$48,000", "PALO ALTO · SPR 1996", False)],
    )

    # --- CHAPTER 5: The Netscape Shockwave & The Identity Key (10 rapid cuts + Wardrobe Upgrade!) ---
    ch5_beats = _beat_slice(beat_timings, "sv_b14", "sv_b16")
    spec5 = _assemble_chapter(
        5, "ch05_netscape_key", "The Netscape Shockwave & The Identity Key", ch5_beats, out_root,
        cut_builders=[
            ("c5_01", lambda s, t, d: _cut_terminal(s, "AUGUST 9, 1995 — NASDAQ: NSCP", [
                "> NETSCAPE IPO PRICE:     $28.00",
                "> OPENING BELL:           $71.00",
                "> INTRADAY HIGH:          $75.00 (+168%)",
            ], t, d)),
            ("c5_02", lambda s, t, d: _cut_wide_plate(s, "bg_cafe.png", t, d, True)),
            ("c5_03", lambda s, t, d: _cut_wide_walk(s, "bg_cafe.png", "char_hero_offer.png", t, d, 1)),
            ("c5_04", lambda s, t, d: _cut_hero_cards(s, "bg_cafe.png", "char_hero_offer.png", [
                ("CALIFORNIA LLC DEAL", "80% YOU / 20% PARTNER", ""),
                ("YOUR CONTRIBUTION", "$48,000 + THE ROADMAP", "green"),
                ("PARTNER CONTRIBUTION", "SSN · EIN · SCHWAB DESK", "amber"),
            ], t, d)),
            ("c5_05", lambda s, t, d: _cut_stamp_reaction(s, "bg_office_1999.png", "char_hero_blazer.png", "LLC APPROVED", t, d)),
            ("c5_06", lambda s, t, d: _cut_terminal(s, "CHARLES SCHWAB INSTITUTIONAL DESK — APR 1996", [
                "> BUY YAHOO! (YHOO) IPO ALLOCATION",
                "> BUY DELL COMPUTER (DELL) — 4X RUN",
                "> PORTFOLIO VALUE (MAY 1997): $240,000",
            ], t, d)),
            ("c5_07", lambda s, t, d: _cut_char_cu(s, "bg_office_1999.png", "char_hero_blazer.png", t, d, -2.5)),
            ("c5_08", lambda s, t, d: _cut_hero_cards(s, "bg_office_1999.png", "char_hero_blazer.png", [
                ("WARDROBE UPGRADE", "CHARCOAL BLAZER UNLOCKED", "amber"),
                ("MAY 1997 NET WORTH", "$240,000", "green"),
            ], t, d)),
        ],
        initial_amount="$48,000",
        initial_date="STANFORD · APR 1996",
        hud_updates=[(0.82, "$240,000", "PALO ALTO · MAY 1997", False)],
    )

    # --- CHAPTER 6: The Dot-Com Multiplier & March 2000 Exit Trap (10 rapid cuts) ---
    ch6_beats = _beat_slice(beat_timings, "sv_b17", "sv_b19")
    spec6 = _assemble_chapter(
        6, "ch06_million_exit", "The Dot-Com Multiplier & The March 2000 Exit Trap", ch6_beats, out_root,
        cut_builders=[
            ("c6_01", lambda s, t, d: _cut_wide_plate(s, "bg_office_1999.png", t, d, True)),
            ("c6_02", lambda s, t, d: _cut_hero_cards(s, "bg_office_1999.png", "char_hero_blazer.png", [
                ("MAY 15, 1997", "AMAZON IPO · $18 / SHARE", "green"),
                ("3-TITAN PORTFOLIO", "AMZN · CSCO · DELL", ""),
            ], t, d)),
            ("c6_03", lambda s, t, d: _cut_terminal(s, "1997 → 1999 DOT-COM MULTIPLIER", [
                "> AMZN SPLITS: 2:1 -> 3:1 -> 2:1 (50X+)",
                "> PARTNERSHIP ACCOUNT:    $1,300,000",
                "> YOUR 80% NET SHARE:     $1,040,000",
            ], t, d)),
            ("c6_04", lambda s, t, d: _cut_char_cu(s, "bg_office_1999.png", "char_hero_blazer.png", t, d, 2.0)),
            ("c6_05", lambda s, t, d: _cut_slash(s, "HOLD INTO 2000?", "THE FINAL PSYCHOLOGICAL TRAP", t, d)),
            ("c6_06", lambda s, t, d: _cut_hero_cards(s, "bg_office_1999.png", "char_hero_shock.png", [
                ("MARCH 10, 2000 PEAK", "NASDAQ 5,048", "amber"),
                ("DOT-COM COLLAPSE", "-78% WIPEOUT", "red"),
            ], t, d)),
            ("c6_07", lambda s, t, d: _cut_stamp_reaction(s, "bg_office_1999.png", "char_hero_blazer.png", "SOLD TO CASH", t, d)),
            ("c6_08", lambda s, t, d: _cut_hero_cards(s, "bg_office_1999.png", "char_hero_blazer.png", [
                ("DEC 28, 1999 EXIT", "US TREASURY BILLS", "amber"),
                ("FINAL NET WORTH", "$1,040,000 (REAL)", "green"),
            ], t, d)),
            ("c6_09", lambda s, t, d: _cut_wide_walk(s, "bg_office_1999.png", "char_hero_blazer.png", t, d, -1)),
        ],
        initial_amount="$240,000",
        initial_date="PALO ALTO · MAY 1997",
        hud_updates=[
            (0.42, "$1,040,000", "PALO ALTO · DEC 1999", False),
            (0.84, "$1,040,000", "EXITED · DEC 28, 1999", False),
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
            events.append((word_time(bt, cue, 0.0, fallback), kind))

    add("sv_b1", "ten-dollar", "paper", 0.35)
    add("sv_b2", "dead", "stamp_hit", 0.16)
    add("sv_b2", "slide", "paper", 0.45)
    add("sv_b3", "2026", "pen_circle", 0.45)
    add("sv_b3", "zero", "stamp_hit", 0.85)
    add("sv_b4", "license", "stamp_hit", 0.30)
    add("sv_b4", "ghost", "sub_boom", 0.78)
    add("sv_b5", "forty", "tick", 0.85)
    add("sv_b7", "twenty", "paper", 0.45)
    add("sv_b7", "four", "stat", 0.85)
    add("sv_b8", "July", "shutter", 0.45)
    add("sv_b10", "three", "stat", 0.82)
    add("sv_b11", "free", "tick", 0.78)
    add("sv_b13", "forty-eight", "stat", 0.85)
    add("sv_b14", "seventy-five", "whoosh", 0.65)
    add("sv_b16", "two", "stat", 0.78)
    add("sv_b17", "eighteen", "tick", 0.38)
    add("sv_b18", "million", "stat", 0.55)
    add("sv_b19", "seventy-eight", "sub_boom", 0.35)
    add("sv_b19", "real", "stamp_hit", 0.90)

    events.sort(key=lambda item: item[0])
    return events
