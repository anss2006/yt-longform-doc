from __future__ import annotations

import json
import sys
from pathlib import Path

from src.bespoke import REPO_ROOT, BespokeChapterSpec
from src.media import BeatMedia
from src.schema import BeatTiming, Episode

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from scene_assets import (  # noqa: E402
    build_caption_html_and_js,
    particles_html,
    plate_layer_html,
    polar_map_svg_content,
    word_time,
    wrap_html_shell,
    write_project_assets,
)


def _chapter_beats(beat_timings: list[BeatTiming], ch_idx: int) -> list[BeatTiming]:
    return [bt for bt in beat_timings if bt.chapter_index == ch_idx]


def _by_id(bts: list[BeatTiming]) -> dict[str, BeatTiming]:
    return {bt.beat_id: bt for bt in bts}


def _collect_chapter_plates(
    episode: Episode,
    shot_media_by_beat: list[list[BeatMedia | None]],
    ch_idx: int,
) -> dict[str, Path]:
    plates: dict[str, Path] = {}
    tuples = episode.all_beats()
    for b_idx, (c_idx, _ch, beat) in enumerate(tuples):
        if c_idx != ch_idx or b_idx >= len(shot_media_by_beat):
            continue
        shots = beat.resolved_shots()
        sm_list = shot_media_by_beat[b_idx]
        for shot, sm in zip(shots, sm_list, strict=True):
            if sm is not None and sm.kind == "image" and sm.path.exists():
                plates[shot.id] = sm.path
    return plates


def collect_foley_events(episode: Episode, beat_timings: list[BeatTiming]) -> list[tuple[float, str]]:
    """Subtle word-synced documentary foley for stamps, paper rips, radar pings, and switches."""
    bt_map = _by_id(beat_timings)
    events: list[tuple[float, str]] = []

    def add(bid: str, phrase: str, kind: str, fallback: float = 0.5) -> None:
        bt = bt_map.get(bid)
        if bt is None:
            return
        t_abs = word_time(bt, phrase, 0.0, fallback)
        events.append((max(0.05, t_abs), kind))

    # Gentle damped thumps ('stat'), soft brushed cotton ('paper'), quiet mechanical ('tick').
    add("p_b1", "flashes one word", "stat", 0.35)
    add("p_b2", "Three weeks earlier", "paper", 0.05)
    add("p_b4", "twenty-nine separate", "tick", 0.32)
    add("p_b4", "Reliability level", "stat", 0.65)
    add("p_b5", "second missile", "tick", 0.20)
    add("p_b5", "third", "tick", 0.28)
    add("p_b5", "fourth", "tick", 0.35)
    add("p_b5", "fifth", "tick", 0.42)
    add("p_b5", "MISSILE STRIKE", "stat", 0.50)
    add("p_b7", "completely blank", "stat", 0.50)
    add("p_b8", "false alarm", "paper", 0.80)
    add("p_b8", "false alarm", "stat", 0.88)
    add("p_b10", "bizarre cosmic", "paper", 0.25)
    add("p_b11", "reprimanded", "paper", 0.35)
    add("p_b11", "reprimanded", "stat", 0.42)
    add("p_b11", "fifteen years", "paper", 0.72)
    add("p_b13", "right person", "paper", 0.42)
    return events


def _build_ch1(
    bts: list[BeatTiming], ch_start: float, ch_dur: float, avail: set[str]
) -> str:
    bm = _by_id(bts)
    b1, b2, b3 = bm["p_b1"], bm["p_b2"], bm["p_b3"]
    t_launch = word_time(b1, "flashes one word", ch_start, 0.38)
    t_phone = word_time(b1, "holding the red phone", ch_start, 0.68)
    t_25 = word_time(b1, "twenty-five minutes", ch_start, 0.84)
    b2_s = max(t_25 + 1.2, b2.start - ch_start)
    t_radar = word_time(b2, "convinced Washington", ch_start, 0.32)
    t_job = word_time(b2, "had one job", ch_start, 0.56)
    t_nohes = word_time(b2, "No hesitation", ch_start, 0.82)
    b3_s = max(t_nohes + 1.0, b3.start - ch_start)
    t_petrov = word_time(b3, "Stanislav Petrov", ch_start, 0.26)
    t_eng = word_time(b3, "software engineer", ch_start, 0.56)
    t_own = word_time(b3, "own machine", ch_start, 0.80)

    extra_css = """
    .launch-panel {
      position: absolute; left: 50%; top: 44%; transform: translate(-50%, -50%);
      width: 1120px; height: 390px; display: flex; flex-direction: column;
      align-items: center; justify-content: center; gap: 12px;
    }
    .cyr-sub { font-family: "IBM Plex Sans", sans-serif; font-size: 28px; font-weight: 700;
      letter-spacing: 0.42em; color: rgba(255,190,196,0.78); }
    .launch-word { font-family: "Playfair Display", serif; font-size: 162px; font-weight: 900;
      letter-spacing: 0.08em; color: #ffdde0;
      text-shadow: 0 0 38px rgba(239,51,64,0.92), 0 0 92px rgba(201,29,43,0.75); }
    .ring-pulse { position: absolute; left: 50%; top: 50%; width: 220px; height: 220px;
      margin: -110px 0 0 -110px; border-radius: 50%; border: 4px solid var(--crimson-hot);
      opacity: 0; pointer-events: none; z-index: 8; }
    .dial-grid { position: absolute; inset: 120px 150px 210px 150px; display: flex;
      gap: 80px; align-items: center; justify-content: center; }
    .b-dial { width: 470px; height: 470px; position: relative; display: flex;
      align-items: center; justify-content: center; }
    .b-dial-face { position: absolute; inset: 22px; border-radius: 50%;
      background: radial-gradient(circle at 35% 30%, #232831 0%, #0d1015 100%);
      box-shadow: 0 34px 76px rgba(0,0,0,0.62), inset 0 0 0 2px rgba(232,168,56,0.18); }
    .b-dial-center { position: absolute; inset: 0; z-index: 4; display: flex;
      flex-direction: column; align-items: center; justify-content: center; text-align: center; }
    .b-dial-num { font-family: "IBM Plex Sans", sans-serif; font-size: 92px; font-weight: 700;
      font-variant-numeric: tabular-nums; line-height: 1; }
    .b-dial-lbl { font-family: "Special Elite", serif; font-size: 20px; letter-spacing: 0.14em;
      color: #c5cbd6; margin-top: 10px; }
    .ws-layout { position: absolute; inset: 150px 140px 210px 140px; display: flex;
      align-items: center; justify-content: space-between; gap: 80px; }
    .ws-card { position: relative; width: 620px; background: var(--paper); color: var(--ink);
      padding: 44px 48px; box-shadow: 0 32px 68px rgba(0,0,0,0.58);
      border: 1px solid rgba(20,18,14,0.18); opacity: 0; }
    .ws-date { font-family: "Special Elite", serif; font-size: 24px; color: var(--crimson);
      letter-spacing: 0.14em; margin-bottom: 10px; }
    .ws-big { font-family: "Playfair Display", serif; font-size: 68px; font-weight: 900;
      line-height: 1; margin-bottom: 14px; }
    .ws-det { font-family: "EB Garamond", serif; font-size: 30px; line-height: 1.32; color: #363029; }
    .relay-row { position: absolute; left: 120px; right: 120px; top: 310px; display: flex;
      align-items: center; justify-content: space-between; gap: 40px; }
    .relay-box { flex: 1; background: #171b22; border: 2px solid #303744; border-radius: 14px;
      padding: 36px 32px; box-shadow: 0 28px 60px rgba(0,0,0,0.52); opacity: 0; position: relative; }
    .relay-box.is-hot { border-color: var(--crimson-hot);
      box-shadow: 0 0 34px rgba(201,29,43,0.34), 0 28px 60px rgba(0,0,0,0.58); }
    .relay-step { font-family: "Special Elite", serif; font-size: 19px; color: var(--amber);
      letter-spacing: 0.18em; margin-bottom: 12px; }
    .relay-name { font-family: "Playfair Display", serif; font-size: 40px; font-weight: 900;
      margin-bottom: 12px; }
    .relay-desc { font-family: "EB Garamond", serif; font-size: 27px; color: #ced3dd; line-height: 1.32; }
    .radar-ov { position: absolute; left: 50%; top: 44%; width: 760px; height: 760px;
      margin: -380px 0 0 -380px; pointer-events: none; z-index: 8; opacity: 0.72; }
    """

    scenes_html = f"""
  <section class="scene" id="sc-bunker">
    <div class="cam" id="cam-bunker">{plate_layer_html("p1_bunker_night", avail)}</div>
    <div class="plate-scrim"></div>
    <div class="spot-wash" id="spot-1"></div>
    <div class="red-wash" id="rw-bunker"></div>
    {particles_html("b1p", 16)}
    <div class="paper-tag" id="tag-serp" style="left:88px;top:76px;">SERPUKHOV-15 &middot; SEP 26, 1983</div>
    <div id="hero-title" style="position:absolute;left:92px;top:290px;z-index:12;max-width:980px;">
      <div class="ch-kicker" style="margin-bottom:14px;">00:14 MSK &middot; SOUTH OF MOSCOW</div>
      <div class="ch-title">The Night the Sirens<br/>Said <em>Launch.</em></div>
    </div>
  </section>

  <section class="scene" id="sc-launch">
    <div class="bunker-grid"></div>
    <div class="red-wash" id="rw-launch" style="opacity:0.75;"></div>
    <div class="launch-panel lightbox" id="launch-box">
      <div class="cyr-sub">&#1057;&#1058;&#1040;&#1056;&#1058; &middot; PRIORITY ALERT</div>
      <div class="launch-word">LAUNCH</div>
    </div>
    {particles_html("lnp", 12)}
  </section>

  <section class="scene" id="sc-phone">
    <div class="cam" id="cam-phone">{plate_layer_html("p1_red_phone", avail)}</div>
    <div class="plate-scrim"></div>
    <div class="ring-pulse" id="rp-1"></div>
    <div class="ring-pulse" id="rp-2"></div>
    <div class="red-wash" id="rw-phone" style="opacity:0.35;"></div>
  </section>

  <section class="scene" id="sc-count">
    <div class="bunker-grid"></div>
    <div style="position:absolute;left:96px;top:64px;">
      <div class="ch-kicker">MINUTEMAN ICBM &middot; EST. TRAJECTORY</div>
      <div style="font-family:'Playfair Display',serif;font-size:48px;font-weight:900;">
        Time Before Impact</div>
    </div>
    <div class="dial-grid">
      <div class="b-dial" id="dial-25">
        <div class="b-dial-face"></div>
        <svg viewBox="-235 -235 470 470" style="position:relative;z-index:3;width:470px;height:470px;">
          <circle r="190" fill="none" stroke="rgba(255,255,255,0.12)" stroke-width="14" />
          <circle id="arc-25" r="190" fill="none" stroke="#ef3340" stroke-width="14"
            stroke-linecap="round" transform="rotate(-90)" />
        </svg>
        <div class="b-dial-center">
          <div class="b-dial-num" id="num-25" style="color:#ffccd0;">25m</div>
          <div class="b-dial-lbl">FLIGHT WINDOW</div>
        </div>
      </div>
      <div class="b-dial" id="dial-10">
        <div class="b-dial-face"></div>
        <svg viewBox="-235 -235 470 470" style="position:relative;z-index:3;width:470px;height:470px;">
          <circle r="190" fill="none" stroke="rgba(255,255,255,0.12)" stroke-width="14" />
          <circle id="arc-10" r="190" fill="none" stroke="#e8a838" stroke-width="14"
            stroke-linecap="round" transform="rotate(-90)" />
        </svg>
        <div class="b-dial-center">
          <div class="b-dial-num" id="num-10" style="color:#f6d992;">10m</div>
          <div class="b-dial-lbl">KREMLIN DECISION</div>
        </div>
      </div>
    </div>
  </section>

  <section class="scene" id="sc-warscare">
    <div class="desk-bg"></div>
    <div style="position:absolute;left:96px;top:64px;z-index:10;">
      <div class="ch-kicker">COLD WAR FLASHPOINT</div>
      <div style="font-family:'Playfair Display',serif;font-size:50px;font-weight:900;">
        Three Weeks Earlier</div>
    </div>
    <svg viewBox="0 0 1920 1080" style="position:absolute;inset:0;z-index:12;pointer-events:none;">
      <path id="ws-link" d="M 760 510 Q 960 400, 1160 510" fill="none"
        stroke="#c91d2b" stroke-width="6" stroke-dasharray="14 10" />
    </svg>
    <div class="ws-layout">
      <div class="ws-card" id="ws-c1" style="transform:rotate(-2deg);">
        <div class="tape" style="top:-18px;left:50%;margin-left:-64px;transform:rotate(-3deg);"></div>
        <div class="ws-date">SEP 1, 1983</div>
        <div class="ws-big">269 Killed</div>
        <div class="ws-det">Soviet fighters shot down Korean Air Lines Flight 007.
          Tensions hit a thirty-year peak.</div>
      </div>
      <div class="ws-card" id="ws-c2" style="transform:rotate(1.8deg);">
        <div class="tape" style="top:-18px;left:50%;margin-left:-64px;transform:rotate(4deg);"></div>
        <div class="ws-date">SEP 26, 1983 &middot; 00:14 MSK</div>
        <div class="ws-big">Hair-Trigger</div>
        <div class="ws-det">Moscow feared a surprise U.S. first strike.
          Satellite bunker goes to live nuclear alert.</div>
      </div>
    </div>
  </section>

  <section class="scene" id="sc-radar-dish">
    <div class="cam" id="cam-dish">{plate_layer_html("p2_cold_war_sky", avail)}</div>
    <div class="plate-scrim"></div>
    <svg class="radar-ov" viewBox="-380 -380 760 760">
      <circle r="330" fill="none" stroke="rgba(232,168,56,0.28)" stroke-width="2" />
      <circle r="220" fill="none" stroke="rgba(232,168,56,0.18)" stroke-width="1.5" />
      <g id="dish-sweep">
        <path d="M 0 0 L 0 -330 A 330 330 0 0 1 165 -285 Z" fill="rgba(239,51,64,0.22)" />
        <line x1="0" y1="0" x2="0" y2="-330" stroke="#ef3340" stroke-width="3" />
      </g>
    </svg>
  </section>

  <section class="scene" id="sc-protocol">
    <div class="bunker-grid"></div>
    <div style="position:absolute;left:120px;top:92px;">
      <div class="ch-kicker">WRITTEN BUNKER PROTOCOL</div>
      <div style="font-family:'Playfair Display',serif;font-size:54px;font-weight:900;">
        Zero Room for Doubt</div>
    </div>
    <svg viewBox="0 0 1920 1080" style="position:absolute;inset:0;pointer-events:none;z-index:2;">
      <path id="rel-line" d="M 590 480 L 1320 480" fill="none" stroke="#c91d2b" stroke-width="6" />
      <circle id="rel-pulse" cx="590" cy="480" r="11" fill="#fff2d0" stroke="#ef3340" stroke-width="4" opacity="0" />
    </svg>
    <div class="relay-row" style="z-index:6;">
      <div class="relay-box" id="rl-1">
        <div class="relay-step">STEP 01</div>
        <div class="relay-name">Satellite Lock</div>
        <div class="relay-desc">Oko infrared optics detect a launch plume from U.S. silos.</div>
      </div>
      <div class="relay-box is-hot" id="rl-2">
        <div class="relay-step">STEP 02</div>
        <div class="relay-name">Duty Officer</div>
        <div class="relay-desc">Report straight up the chain. No hesitation. No second-guessing.</div>
      </div>
      <div class="relay-box" id="rl-3">
        <div class="relay-step">STEP 03</div>
        <div class="relay-name">Kremlin Strike</div>
        <div class="relay-desc">Immediate launch-on-warning full nuclear retaliation.</div>
      </div>
    </div>
  </section>

  <section class="scene" id="sc-chain">
    <div class="cam" id="cam-chain">{plate_layer_html("p2_chain_order", avail)}</div>
    <div class="plate-scrim"></div>
    {particles_html("chp", 12)}
  </section>

  <section class="scene" id="sc-chair">
    <div class="cam" id="cam-chair">{plate_layer_html("p3_empty_chair", avail)}</div>
    <div class="plate-scrim"></div>
  </section>

  <section class="scene" id="sc-petrov">
    <div class="desk-bg"></div>
    <div style="position:absolute;inset:0;display:flex;align-items:center;
      justify-content:center;gap:90px;padding-bottom:90px;">
      <div class="taped-print" id="pet-print" style="width:520px;height:600px;transform:rotate(-2.4deg);opacity:0;">
        <div class="tape" style="top:-18px;left:50%;margin-left:-64px;transform:rotate(2deg);"></div>
        {plate_layer_html("p3_petrov_portrait", avail)}
        <div class="taped-cap"><span>S. Y. PETROV</span><span>1983</span></div>
      </div>
      <div id="pet-meta" style="max-width:680px;opacity:0;">
        <div class="ch-kicker" style="margin-bottom:14px;">FILLING IN FOR A SICK COLLEAGUE</div>
        <div style="font-family:'Playfair Display',serif;font-size:70px;font-weight:900;
          line-height:1.02;margin-bottom:22px;">
          Stanislav Petrov</div>
        <div style="font-family:'EB Garamond',serif;font-size:34px;line-height:1.38;color:#e5dfd1;">
          44-year-old Lieutenant Colonel &mdash; and a civilian-trained software engineer
          who helped build the early-warning system himself.</div>
      </div>
    </div>
  </section>

  <section class="scene" id="sc-eng">
    <div class="cam" id="cam-eng">{plate_layer_html("p3_engineer_desk", avail)}</div>
    <div class="plate-scrim"></div>
  </section>

  <section class="scene" id="sc-console">
    <div class="cam" id="cam-con">{plate_layer_html("p3_console_glow", avail)}</div>
    <div class="plate-scrim"></div>
    <div class="red-wash" id="rw-con" style="opacity:0.42;"></div>
  </section>
    """

    caps_html, caps_js = build_caption_html_and_js(bts, ch_start, ch_dur)
    tl_js = f"""
      showScene("sc-bunker", 0);
      tl.fromTo("#cam-bunker", {{ scale: 1.0, x: 0, y: 0 }},
        {{ scale: 1.14, x: -16, y: -12, duration: {max(1.0, t_launch):.3f}, ease: "power1.inOut" }}, 0);
      tl.fromTo("#tag-serp", {{ opacity: 0, x: -16 }},
        {{ opacity: 1, x: 0, duration: 0.34, ease: "power3.out" }}, 0.12);
      tl.fromTo("#hero-title", {{ opacity: 0, y: 26 }},
        {{ opacity: 1, y: 0, duration: 0.56, ease: "power3.out" }}, 0.08);
      tl.to("#rw-bunker", {{ opacity: 0.55, duration: 0.5, ease: "power2.inOut" }}, 1.1);
      tl.to("#rw-bunker", {{ opacity: 0.18, duration: 0.6, ease: "power2.inOut" }}, 1.7);
      animateDust("b1p", 0, {max(1.0, t_launch):.3f}, 16);

      hideScene("sc-bunker", {t_launch:.3f}); showScene("sc-launch", {t_launch:.3f});
      tl.fromTo("#launch-box", {{ scale: 0.90, opacity: 0.2 }},
        {{ scale: 1.0, opacity: 1, duration: 0.22, ease: "back.out(1.4)" }}, {t_launch:.3f});
      tl.to("#launch-box", {{ opacity: 0.68, duration: 0.07 }}, {t_launch + 0.35:.3f});
      tl.to("#launch-box", {{ opacity: 1.0, duration: 0.08 }}, {t_launch + 0.42:.3f});
      tl.to("#rw-launch", {{ opacity: 0.92, duration: 0.45, ease: "power2.inOut" }}, {t_launch + 0.6:.3f});
      animateDust("lnp", {t_launch:.3f}, {max(0.8, t_phone - t_launch):.3f}, 12);

      hideScene("sc-launch", {t_phone:.3f}); showScene("sc-phone", {t_phone:.3f});
      tl.fromTo("#cam-phone", {{ scale: 1.02 }},
        {{ scale: 1.18, y: -14, duration: {max(0.8, t_25 - t_phone):.3f}, ease: "power2.inOut" }}, {t_phone:.3f});
      tl.fromTo("#rp-1", {{ scale: 0.3, opacity: 0.85 }},
        {{ scale: 3.1, opacity: 0, duration: 1.15, ease: "power2.out" }}, {t_phone + 0.12:.3f});
      tl.fromTo("#rp-2", {{ scale: 0.3, opacity: 0.78 }},
        {{ scale: 3.1, opacity: 0, duration: 1.15, ease: "power2.out" }}, {t_phone + 0.75:.3f});

      const C190 = 2 * Math.PI * 190;
      const a25 = document.getElementById("arc-25");
      const a10 = document.getElementById("arc-10");
      if (a25) {{ a25.style.strokeDasharray = C190; a25.style.strokeDashoffset = C190; }}
      if (a10) {{ a10.style.strokeDasharray = C190; a10.style.strokeDashoffset = C190; }}
      hideScene("sc-phone", {t_25:.3f}); showScene("sc-count", {t_25:.3f});
      tl.fromTo("#dial-25", {{ scale: 0.86, opacity: 0 }},
        {{ scale: 1, opacity: 1, duration: 0.38, ease: "back.out(1.4)" }}, {t_25:.3f});
      tl.fromTo("#dial-10", {{ scale: 0.86, opacity: 0 }},
        {{ scale: 1, opacity: 1, duration: 0.38, ease: "back.out(1.4)" }}, {t_25 + 0.16:.3f});
      tl.to("#arc-25", {{ strokeDashoffset: C190 * 0.28, duration: 1.1, ease: "power3.out" }}, {t_25 + 0.08:.3f});
      tl.to("#arc-10", {{ strokeDashoffset: C190 * 0.58, duration: 1.1, ease: "power3.out" }}, {t_25 + 0.22:.3f});

      warmFlash({b2_s:.3f});
      hideScene("sc-count", {b2_s:.3f}); showScene("sc-warscare", {b2_s:.3f});
      const wsL = setupStroke("ws-link");
      tl.fromTo("#ws-c1", {{ opacity: 0, y: 40, rotation: -5 }},
        {{ opacity: 1, y: 0, rotation: -2, duration: 0.42, ease: "power3.out" }}, {b2_s + 0.08:.3f});
      tl.to("#ws-link", {{ strokeDashoffset: 0, duration: 0.72, ease: "power2.inOut" }}, {b2_s + 0.55:.3f});
      tl.fromTo("#ws-c2", {{ opacity: 0, y: 40, rotation: 5 }},
        {{ opacity: 1, y: 0, rotation: 1.8, duration: 0.42, ease: "power3.out" }}, {b2_s + 0.88:.3f});

      hideScene("sc-warscare", {t_radar:.3f}); showScene("sc-radar-dish", {t_radar:.3f});
      tl.fromTo("#cam-dish", {{ scale: 1.04, x: -24 }},
        {{ scale: 1.10, x: 24, duration: {max(0.8, t_job - t_radar):.3f}, ease: "power1.inOut" }}, {t_radar:.3f});
      tl.fromTo("#dish-sweep", {{ rotation: -35, svgOrigin: "0 0" }},
        {{ rotation: 215, svgOrigin: "0 0", duration: {max(0.8, t_job - t_radar):.3f}, ease: "none" }}, {t_radar:.3f});

      hideScene("sc-radar-dish", {t_job:.3f}); showScene("sc-protocol", {t_job:.3f});
      setupStroke("rel-line");
      tl.fromTo("#rl-1", {{ opacity: 0, y: 28 }},
        {{ opacity: 1, y: 0, duration: 0.34, ease: "power3.out" }}, {t_job + 0.04:.3f});
      tl.fromTo("#rl-2", {{ opacity: 0, y: 28 }},
        {{ opacity: 1, y: 0, duration: 0.34, ease: "power3.out" }}, {t_job + 0.24:.3f});
      tl.fromTo("#rl-3", {{ opacity: 0, y: 28 }},
        {{ opacity: 1, y: 0, duration: 0.34, ease: "power3.out" }}, {t_job + 0.44:.3f});
      tl.to("#rel-line", {{ strokeDashoffset: 0, duration: 0.85, ease: "power2.inOut" }}, {t_job + 0.35:.3f});
      tl.set("#rel-pulse", {{ opacity: 1 }}, {t_job + 0.35:.3f});
      tl.fromTo("#rel-pulse", {{ attr: {{ cx: 590 }} }},
        {{ attr: {{ cx: 1320 }}, duration: 1.25, ease: "power2.inOut" }}, {t_job + 0.35:.3f});

      hideScene("sc-protocol", {t_nohes:.3f}); showScene("sc-chain", {t_nohes:.3f});
      tl.fromTo("#cam-chain", {{ scale: 1.14 }},
        {{ scale: 1.03, duration: {max(0.8, b3_s - t_nohes):.3f}, ease: "power2.out" }}, {t_nohes:.3f});
      animateDust("chp", {t_nohes:.3f}, {max(0.8, b3_s - t_nohes):.3f}, 12);

      hideScene("sc-chain", {b3_s:.3f}); showScene("sc-chair", {b3_s:.3f});
      tl.fromTo("#cam-chair", {{ scale: 1.02 }},
        {{ scale: 1.12, duration: {max(0.8, t_petrov - b3_s):.3f}, ease: "power1.inOut" }}, {b3_s:.3f});

      warmFlash({t_petrov:.3f});
      hideScene("sc-chair", {t_petrov:.3f}); showScene("sc-petrov", {t_petrov:.3f});
      tl.fromTo("#pet-print", {{ opacity: 0, y: 42, rotation: -5 }},
        {{ opacity: 1, y: 0, rotation: -2.4, duration: 0.46, ease: "power3.out" }}, {t_petrov + 0.04:.3f});
      tl.fromTo("#pet-meta", {{ opacity: 0, x: 26 }},
        {{ opacity: 1, x: 0, duration: 0.44, ease: "power3.out" }}, {t_petrov + 0.22:.3f});

      hideScene("sc-petrov", {t_eng:.3f}); showScene("sc-eng", {t_eng:.3f});
      tl.fromTo("#cam-eng", {{ scale: 1.08, x: 24 }},
        {{ scale: 1.04, x: -24, duration: {max(0.8, t_own - t_eng):.3f}, ease: "power1.inOut" }}, {t_eng:.3f});

      hideScene("sc-eng", {t_own:.3f}); showScene("sc-console", {t_own:.3f});
      tl.fromTo("#cam-con", {{ scale: 1.02 }},
        {{ scale: 1.18, duration: {max(0.8, ch_dur - t_own):.3f}, ease: "power2.inOut" }}, {t_own:.3f});
      tl.to("#rw-con", {{ opacity: 0.72, duration: 0.9, ease: "power2.inOut" }}, {t_own + 0.2:.3f});

      {caps_js}
    """
    return wrap_html_shell("Ch1 - Midnight Alarm", ch_dur, scenes_html, caps_html, extra_css, tl_js)


def _build_ch2(
    bts: list[BeatTiming], ch_start: float, ch_dur: float, avail: set[str]
) -> str:
    bm = _by_id(bts)
    b4, b5, b6 = bm["p_b4"], bm["p_b5"], bm["p_b6"]
    t_29 = word_time(b4, "twenty-nine separate", ch_start, 0.34)
    t_rel = word_time(b4, "Reliability level", ch_start, 0.64)
    t_cert = word_time(b4, "total certainty", ch_start, 0.85)
    b5_s = max(t_cert + 0.9, b5.start - ch_start)
    t_m2 = word_time(b5, "second missile", ch_start, 0.16)
    t_m3 = word_time(b5, "third", ch_start, 0.24)
    t_m4 = word_time(b5, "fourth", ch_start, 0.31)
    t_m5 = word_time(b5, "fifth", ch_start, 0.37)
    t_strike = word_time(b5, "MISSILE STRIKE", ch_start, 0.48)
    t_crew = word_time(b5, "hundred soldiers", ch_start, 0.66)
    t_silo = word_time(b5, "retaliatory barrage", ch_start, 0.84)
    b6_s = max(t_silo + 0.9, b6.start - ch_start)
    t_gmap = word_time(b6, "glowing map", ch_start, 0.30)
    t_q = word_time(b6, "one simple question", ch_start, 0.56)
    t_five = word_time(b6, "only fire five", ch_start, 0.80)

    bulbs_html = []
    for i in range(29):
        bulbs_html.append(
            f'<div class="diag-bulb" id="db-{i}">'
            f'<div class="db-led" id="dbl-{i}"></div>'
            f'<div class="db-num">{i + 1:02d}</div></div>'
        )

    extra_css = """
    .matrix-card { position: absolute; left: 170px; right: 170px; top: 210px; bottom: 200px;
      background: #14181f; border: 2px solid #2b323e; border-radius: 20px; padding: 42px 54px;
      display: flex; flex-direction: column; justify-content: space-between;
      box-shadow: 0 34px 74px rgba(0,0,0,0.58); }
    .matrix-grid { display: grid; grid-template-columns: repeat(10, 1fr); gap: 18px; }
    .diag-bulb { background: #1e232c; border-radius: 10px; padding: 18px 8px; display: flex;
      flex-direction: column; align-items: center; gap: 10px; border: 1px solid rgba(255,255,255,0.08); }
    .db-led { width: 28px; height: 28px; border-radius: 50%; background: #333946;
      border: 2px solid #0e1116; }
    .db-num { font-family: "Special Elite", serif; font-size: 16px; color: #9ea6b5; }
    .sign-flip { position: absolute; left: 50%; top: 54px; transform: translateX(-50%); z-index: 16;
      width: 780px; height: 102px; display: flex; align-items: center; justify-content: center; }
    .sign-txt { position: absolute; font-family: "Playfair Display", serif; font-size: 52px;
      font-weight: 900; letter-spacing: 0.12em; color: #ffe1e4;
      text-shadow: 0 0 28px rgba(239,51,64,0.9); }
    .map-count { position: absolute; right: 86px; top: 68px; z-index: 18;
      background: rgba(14,17,22,0.86); border: 2px solid var(--crimson-hot); border-radius: 12px;
      padding: 12px 26px; text-align: right; }
    .mc-lbl { font-family: "Special Elite", serif; font-size: 15px; letter-spacing: 0.18em; color: #e8a838; }
    .mc-num { font-family: "IBM Plex Sans", sans-serif; font-size: 46px; font-weight: 700;
      color: #ffccd0; font-variant-numeric: tabular-nums; }
    .gap-card { position: absolute; left: 160px; right: 160px; top: 196px; bottom: 205px;
      background: var(--paper); color: var(--ink); border-radius: 10px; padding: 56px 68px;
      box-shadow: 0 34px 76px rgba(0,0,0,0.58); display: flex; flex-direction: column;
      justify-content: space-between; }
    .gap-row { display: grid; grid-template-columns: 360px 1fr 220px; gap: 36px; align-items: center; }
    .gap-track { height: 64px; background: rgba(23,21,18,0.12); border-radius: 8px; overflow: hidden; }
    .gap-fill { height: 100%; width: 0%; border-radius: 8px; }
    """

    scenes_html = f"""
  <section class="scene" id="sc-orbit">
    <div class="bunker-grid"></div>
    <div style="position:absolute;left:96px;top:64px;z-index:12;">
      <div class="ch-kicker">MOLNIYA HIGH-ELLIPTICAL ORBIT &middot; 40,000 KM</div>
      <div style="font-family:'Playfair Display',serif;font-size:52px;font-weight:900;">
        Soviet <em>Oko</em> Satellite</div>
    </div>
    <svg viewBox="0 0 1920 1080" style="position:absolute;inset:0;width:1920px;height:1080px;">
      <defs>
        <radialGradient id="earth-g" cx="50%" cy="18%" r="72%">
          <stop offset="0%" stop-color="#293848" />
          <stop offset="62%" stop-color="#141c24" />
          <stop offset="100%" stop-color="#090c10" />
        </radialGradient>
      </defs>
      <!-- Curved Earth limb -->
      <circle cx="960" cy="1480" r="820" fill="url(#earth-g)" stroke="rgba(160,205,235,0.35)" stroke-width="4" />
      <!-- Montana target zone -->
      <circle cx="960" cy="668" r="14" fill="#e8a838" />
      <circle cx="960" cy="668" r="34" fill="none" stroke="#e8a838" stroke-width="2" stroke-dasharray="6 6" />
      <text x="960" y="726" text-anchor="middle" font-family="Special Elite, serif"
        font-size="22" fill="#e8a838" letter-spacing="2">MALMSTROM SILOS &middot; MONTANA</text>
      <!-- Molniya orbit ellipse -->
      <path id="orbit-arc" d="M 160 590 Q 960 40, 1760 590" fill="none"
        stroke="rgba(232,168,56,0.42)" stroke-width="3" stroke-dasharray="10 10" />
      <!-- Satellite cone & craft -->
      <g id="oko-craft" transform="translate(520,310)">
        <polygon id="oko-cone" points="0,12 360,360 480,360" fill="rgba(239,51,64,0.22)"
          stroke="rgba(239,51,64,0.55)" stroke-width="1.5" />
        <rect x="-52" y="-8" width="38" height="16" rx="2" fill="#3a5169" stroke="#9db8d4" stroke-width="1.5" />
        <rect x="14" y="-8" width="38" height="16" rx="2" fill="#3a5169" stroke="#9db8d4" stroke-width="1.5" />
        <rect x="-14" y="-22" width="28" height="44" rx="6" fill="#d9d5c8" stroke="#171512" stroke-width="2.5" />
        <circle cx="0" cy="18" r="6" fill="#ef3340" />
      </g>
    </svg>
  </section>

  <section class="scene" id="sc-matrix">
    <div class="bunker-grid"></div>
    <div style="position:absolute;left:170px;top:64px;">
      <div class="ch-kicker">AUTOMATED DIAGNOSTICS</div>
      <div style="font-family:'Playfair Display',serif;font-size:52px;font-weight:900;">
        29 Verification Layers</div>
    </div>
    <div style="position:absolute;right:170px;top:72px;font-family:'IBM Plex Sans',sans-serif;
      font-size:54px;font-weight:700;color:#ef3340;font-variant-numeric:tabular-nums;" id="db-count">0 / 29</div>
    <div class="matrix-card">
      <div class="matrix-grid">{"".join(bulbs_html)}</div>
      <div style="display:flex;justify-content:space-between;align-items:center;
        border-top:1px solid rgba(255,255,255,0.12);padding-top:22px;">
        <span style="font-family:'Special Elite',serif;font-size:22px;color:#c9d0dd;letter-spacing:0.12em;">
          ORIGIN: MALMSTROM, MONTANA</span>
        <span id="db-status" style="font-family:'Special Elite',serif;font-size:24px;color:#e8a838;
          letter-spacing:0.16em;">CHECKING...</span>
      </div>
    </div>
  </section>

  <section class="scene" id="sc-certainty">
    <div class="desk-bg"></div>
    <div style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center;padding-bottom:90px;">
      <div style="position:relative;width:1180px;background:var(--paper);color:var(--ink);
        padding:64px 76px;box-shadow:0 36px 80px rgba(0,0,0,0.62);transform:rotate(-0.8deg);" id="cert-sheet">
        <div class="tape" style="top:-18px;left:50%;margin-left:-64px;"></div>
        <div class="paper-kicker" style="margin-bottom:14px;">TERMINAL READOUT &middot; OKO SYSTEM</div>
        <div style="font-family:'Playfair Display',serif;font-size:74px;font-weight:900;line-height:1.06;">
          Reliability Level:<br/>
          <span style="position:relative;display:inline-block;padding:0 10px;">
            <span class="hl-sweep" id="cert-hl"></span>
            <span style="position:relative;z-index:2;">HIGHEST.</span>
          </span>
        </div>
        <div style="font-family:'EB Garamond',serif;font-size:34px;margin-top:26px;color:#3d352d;">
          Zero margin for sensor error. The computer reported total certainty.</div>
      </div>
    </div>
  </section>

  <section class="scene" id="sc-eyes">
    <div class="cam" id="cam-eyes">{plate_layer_html("p4_terminal_stare", avail)}</div>
    <div class="plate-scrim"></div>
    <div class="red-wash" style="opacity:0.42;"></div>
  </section>

  <section class="scene" id="sc-polarmap">
    <svg viewBox="0 0 1920 1080" style="position:absolute;inset:0;width:1920px;height:1080px;">
      {polar_map_svg_content()}
    </svg>
    <div class="red-wash" id="rw-map"></div>
    <div class="sign-flip lightbox" id="map-sign">
      <div class="sign-txt" id="sig-launch">LAUNCH</div>
      <div class="sign-txt" id="sig-strike" style="opacity:0;color:#ffe5e7;">MISSILE STRIKE</div>
    </div>
    <div class="map-count">
      <div class="mc-lbl">DETECTED ICBMS</div>
      <div class="mc-num" id="mc-num">1 / 5</div>
    </div>
  </section>

  <section class="scene" id="sc-frozen">
    <div class="cam" id="cam-frozen">{plate_layer_html("p5_frozen_crew", avail)}</div>
    <div class="plate-scrim"></div>
    <div class="red-wash" style="opacity:0.30;"></div>
  </section>

  <section class="scene" id="sc-silo">
    <div class="cam" id="cam-silo">{plate_layer_html("p5_silo_doors", avail)}</div>
    <div class="plate-scrim"></div>
    <div class="red-wash" style="opacity:0.48;"></div>
  </section>

  <section class="scene" id="sc-phones">
    <div class="cam" id="cam-phones">{plate_layer_html("p6_two_phones", avail)}</div>
    <div class="plate-scrim"></div>
  </section>

  <section class="scene" id="sc-wmap">
    <div class="cam" id="cam-wmap">{plate_layer_html("p6_world_map", avail)}</div>
    <div class="plate-scrim"></div>
  </section>

  <section class="scene" id="sc-question">
    <div class="paper-bg"></div>
    <div style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center;padding-bottom:90px;">
      <div style="max-width:1300px;text-align:center;">
        <div class="paper-kicker" style="margin-bottom:24px;">THE HUMAN QUESTION</div>
        <div style="font-family:'Playfair Display',serif;font-size:84px;font-weight:900;
          line-height:1.08;color:var(--ink);">
          Why would anyone fire<br/>
          <span style="position:relative;display:inline-block;padding:0 12px;">
            <span class="hl-sweep" id="q-hl"></span>
            <span style="position:relative;z-index:2;font-style:italic;">only five missiles?</span>
          </span>
        </div>
      </div>
    </div>
  </section>

  <section class="scene" id="sc-gap">
    <div class="desk-bg"></div>
    <div class="gap-card">
      <div>
        <div class="paper-kicker">COLD WAR DOCTRINE VS. OKO REPORT</div>
        <div class="paper-title">The Logic Gap</div>
      </div>
      <div style="display:flex;flex-direction:column;gap:46px;">
        <div class="gap-row">
          <div>
            <div style="font-weight:700;font-size:24px;letter-spacing:0.08em;color:var(--crimson);">
              SATELLITE REPORT</div>
            <div style="font-family:'EB Garamond',serif;font-size:24px;color:#4a4238;">
              One U.S. base &middot; leaves retaliation intact</div>
          </div>
          <div class="gap-track"><div class="gap-fill" id="gf-5" style="background:var(--crimson);"></div></div>
          <div style="font-size:52px;font-weight:700;color:var(--crimson);">5</div>
        </div>
        <div class="gap-row">
          <div>
            <div style="font-weight:700;font-size:24px;letter-spacing:0.08em;color:var(--ink);">
              REAL FIRST STRIKE</div>
            <div style="font-family:'EB Garamond',serif;font-size:24px;color:#4a4238;">
              Land, sea &amp; air simultaneously</div>
          </div>
          <div class="gap-track"><div class="gap-fill" id="gf-500" style="background:#232831;"></div></div>
          <div style="font-size:52px;font-weight:700;color:var(--ink);">500+</div>
        </div>
      </div>
      <div style="font-family:'Special Elite',serif;font-size:20px;color:#5c5246;letter-spacing:0.08em;">
        SOURCE: SOVIET AIR DEFENCE DOCTRINE &middot; 1983</div>
    </div>
  </section>
    """

    caps_html, caps_js = build_caption_html_and_js(bts, ch_start, ch_dur)
    bulb_js = "\n      ".join(
        f'tl.to("#dbl-{i}", {{ backgroundColor: "{("#ef3340" if i >= 22 else "#e8a838")}", '
        f'boxShadow: "0 0 18px {("#ef3340" if i >= 22 else "#e8a838")}", duration: 0.06 }}, '
        f'{t_29 + 0.08 + i * 0.058:.3f});'
        for i in range(29)
    )
    tl_js = f"""
      showScene("sc-orbit", 0);
      tl.fromTo("#oko-craft", {{ attr: {{ transform: "translate(500,330)" }} }},
        {{ attr: {{ transform: "translate(1060,210)" }}, duration: {max(1.0, t_29):.3f}, ease: "power1.inOut" }}, 0);

      hideScene("sc-orbit", {t_29:.3f}); showScene("sc-matrix", {t_29:.3f});
      {bulb_js}
      const dbP = {{ n: 0 }};
      tl.to(dbP, {{ n: 29, duration: 1.75, ease: "power2.out", onUpdate: () => {{
        const el = document.getElementById("db-count");
        if (el) el.textContent = Math.round(dbP.n) + " / 29";
      }} }}, {t_29 + 0.08:.3f});
      tl.set("#db-status", {{ textContent: "ALL 29 PASSED — CONFIRMED", color: "#ef3340" }}, {t_29 + 1.85:.3f});

      warmFlash({t_rel:.3f});
      hideScene("sc-matrix", {t_rel:.3f}); showScene("sc-certainty", {t_rel:.3f});
      tl.fromTo("#cert-sheet", {{ opacity: 0, y: 36, rotation: -3 }},
        {{ opacity: 1, y: 0, rotation: -0.8, duration: 0.36, ease: "power3.out" }}, {t_rel + 0.04:.3f});
      tl.to("#cert-hl", {{ scaleX: 1, duration: 0.44, ease: "power2.inOut" }}, {t_rel + 0.24:.3f});

      hideScene("sc-certainty", {t_cert:.3f}); showScene("sc-eyes", {t_cert:.3f});
      tl.fromTo("#cam-eyes", {{ scale: 1.02 }},
        {{ scale: 1.18, duration: {max(0.8, b5_s - t_cert):.3f}, ease: "power2.inOut" }}, {t_cert:.3f});

      hideScene("sc-eyes", {b5_s:.3f}); showScene("sc-polarmap", {b5_s:.3f});
      const arcEls = [1, 2, 3, 4, 5].map((n) => {{
        const el = document.getElementById("m-arc-" + n);
        const len = setupStroke("m-arc-" + n);
        return {{ n, el, len, head: document.getElementById("m-head-" + n) }};
      }});
      function fireArc(idx, at, dur) {{
        const obj = arcEls[idx];
        const proxy = {{ p: 0 }};
        tl.to(proxy, {{ p: 1, duration: dur, ease: "power2.inOut", onUpdate: () => {{
          if (obj.el) obj.el.style.strokeDashoffset = (obj.len * (1 - proxy.p)).toFixed(1);
          if (obj.el && obj.head && obj.el.getPointAtLength) {{
            const pt = obj.el.getPointAtLength(obj.len * proxy.p);
            obj.head.setAttribute("cx", pt.x.toFixed(1));
            obj.head.setAttribute("cy", pt.y.toFixed(1));
            obj.head.setAttribute("opacity", proxy.p > 0.02 ? "1" : "0");
          }}
        }} }}, at);
        tl.set("#mc-num", {{ textContent: (idx + 1) + " / 5" }}, at);
      }}
      fireArc(0, {b5_s + 0.12:.3f}, 2.4);
      fireArc(1, {t_m2:.3f}, 2.2);
      fireArc(2, {t_m3:.3f}, 2.0);
      fireArc(3, {t_m4:.3f}, 1.9);
      fireArc(4, {t_m5:.3f}, 1.8);
      tl.to("#msk-ring-1", {{ attr: {{ r: 58 }}, opacity: 0.15, duration: 1.4, ease: "power2.out" }}, {t_m2:.3f});
      tl.to("#sig-launch", {{ opacity: 0, duration: 0.12 }}, {t_strike:.3f});
      tl.to("#sig-strike", {{ opacity: 1, duration: 0.18, ease: "power2.out" }}, {t_strike + 0.06:.3f});
      tl.to("#rw-map", {{ opacity: 0.52, duration: 0.25 }}, {t_strike:.3f});
      tl.to("#rw-map", {{ opacity: 0.14, duration: 0.6 }}, {t_strike + 0.35:.3f});

      hideScene("sc-polarmap", {t_crew:.3f}); showScene("sc-frozen", {t_crew:.3f});
      tl.fromTo("#cam-frozen", {{ scale: 1.15 }},
        {{ scale: 1.02, duration: {max(0.8, t_silo - t_crew):.3f}, ease: "power2.out" }}, {t_crew:.3f});

      hideScene("sc-frozen", {t_silo:.3f}); showScene("sc-silo", {t_silo:.3f});
      tl.fromTo("#cam-silo", {{ scale: 1.02 }},
        {{ scale: 1.16, duration: {max(0.8, b6_s - t_silo):.3f}, ease: "power2.inOut" }}, {t_silo:.3f});

      hideScene("sc-silo", {b6_s:.3f}); showScene("sc-phones", {b6_s:.3f});
      tl.fromTo("#cam-phones", {{ scale: 1.02 }},
        {{ scale: 1.12, duration: {max(0.8, t_gmap - b6_s):.3f}, ease: "power1.inOut" }}, {b6_s:.3f});

      hideScene("sc-phones", {t_gmap:.3f}); showScene("sc-wmap", {t_gmap:.3f});
      tl.fromTo("#cam-wmap", {{ scale: 1.08, x: 24 }},
        {{ scale: 1.03, x: -24, duration: {max(0.8, t_q - t_gmap):.3f}, ease: "power1.inOut" }}, {t_gmap:.3f});

      warmFlash({t_q:.3f});
      hideScene("sc-wmap", {t_q:.3f}); showScene("sc-question", {t_q:.3f});
      tl.to("#q-hl", {{ scaleX: 1, duration: 0.45, ease: "power2.inOut" }}, {t_q + 0.35:.3f});

      hideScene("sc-question", {t_five:.3f}); showScene("sc-gap", {t_five:.3f});
      tl.to("#gf-5", {{ width: "4%", duration: 0.55, ease: "power3.out" }}, {t_five + 0.16:.3f});
      tl.to("#gf-500", {{ width: "95%", duration: 0.85, ease: "power3.out" }}, {t_five + 0.40:.3f});

      {caps_js}
    """
    return wrap_html_shell("Ch2 - Five Missiles", ch_dur, scenes_html, caps_html, extra_css, tl_js)


def _build_ch3(
    bts: list[BeatTiming], ch_start: float, ch_dur: float, avail: set[str]
) -> str:
    bm = _by_id(bts)
    b7, b8, b9 = bm["p_b7"], bm["p_b8"], bm["p_b9"]
    t_blank = word_time(b7, "completely blank", ch_start, 0.44)
    t_min = word_time(b7, "minutes longer", ch_start, 0.72)
    t_run = word_time(b7, "running out of time", ch_start, 0.88)
    b8_s = max(t_run + 0.8, b8.start - ch_start)
    t_lift = word_time(b8, "lifted the phone", ch_start, 0.54)
    t_viol = word_time(b8, "violated every", ch_start, 0.70)
    t_false = word_time(b8, "false alarm", ch_start, 0.86)
    b9_s = max(t_false + 1.0, b9.start - ch_start)
    t_18 = word_time(b9, "eighteen minutes", ch_start, 0.28)
    t_fluor = word_time(b9, "fluorescent lights", ch_start, 0.56)
    t_city = word_time(b9, "world he knew", ch_start, 0.82)

    extra_css = """
    .scope-wrap { position: absolute; left: 50%; top: 44%; transform: translate(-50%, -50%);
      width: 720px; height: 720px; display: flex; align-items: center; justify-content: center; }
    .scope-ring { position: absolute; inset: 0; border-radius: 50%;
      background: radial-gradient(circle, #0e1e15 0%, #07100b 70%, #050a07 100%);
      border: 14px solid #1f242c; box-shadow: 0 36px 80px rgba(0,0,0,0.72),
        inset 0 0 60px rgba(120,224,143,0.16); }
    .memo-sheet { position: relative; width: 1080px; background: var(--paper); color: var(--ink);
      padding: 62px 76px; box-shadow: 0 36px 80px rgba(0,0,0,0.62); transform: rotate(-1.2deg); }
    .clock-big { position: absolute; left: 50%; top: 44%; transform: translate(-50%, -50%);
      width: 640px; height: 640px; }
    """

    scenes_html = f"""
  <section class="scene" id="sc-triad">
    <div class="cam" id="cam-triad">{plate_layer_html("p7_triad_ink", avail)}</div>
    <div class="plate-scrim"></div>
  </section>

  <section class="scene" id="sc-oth-radar">
    <div class="bunker-grid"></div>
    <div style="position:absolute;left:96px;top:64px;z-index:12;">
      <div class="ch-kicker">OVER-THE-HORIZON GROUND STATIONS</div>
      <div style="font-family:'Playfair Display',serif;font-size:50px;font-weight:900;">
        Checking the Horizon</div>
    </div>
    <div class="scope-wrap">
      <div class="scope-ring"></div>
      <svg viewBox="-360 -360 720 720" style="position:relative;z-index:4;width:720px;height:720px;">
        <circle r="290" fill="none" stroke="rgba(120,224,143,0.28)" stroke-width="2" />
        <circle r="200" fill="none" stroke="rgba(120,224,143,0.22)" stroke-width="1.5" />
        <circle r="110" fill="none" stroke="rgba(120,224,143,0.20)" stroke-width="1.5" />
        <line x1="-300" y1="0" x2="300" y2="0" stroke="rgba(120,224,143,0.18)" stroke-width="1.5" />
        <line x1="0" y1="-300" x2="0" y2="300" stroke="rgba(120,224,143,0.18)" stroke-width="1.5" />
        <g id="oth-arm">
          <path d="M 0 0 L 0 -290 A 290 290 0 0 1 180 -227 Z" fill="rgba(120,224,143,0.22)" />
          <line x1="0" y1="0" x2="0" y2="-290" stroke="#78e08f" stroke-width="4" />
        </g>
        <circle r="8" fill="#78e08f" />
      </svg>
      <div id="stamp-zero" class="rubber-stamp" style="position:absolute;z-index:10;
        font-size:66px;background:rgba(237,230,214,0.92);mix-blend-mode:normal;
        transform:rotate(-8deg) scale(1.7);">0 CONTACTS</div>
    </div>
  </section>

  <section class="scene" id="sc-clk-plate">
    <div class="cam" id="cam-clkp">{plate_layer_html("p7_clock_hands", avail)}</div>
    <div class="plate-scrim"></div>
  </section>

  <section class="scene" id="sc-sweat">
    <div class="cam" id="cam-sweat">{plate_layer_html("p7_sweat_brow", avail)}</div>
    <div class="plate-scrim"></div>
  </section>

  <section class="scene" id="sc-fifty">
    <div class="bunker-grid"></div>
    <div style="position:absolute;left:96px;top:64px;">
      <div class="ch-kicker">00:19 MSK &middot; +5 MINUTES ELAPSED</div>
      <div style="font-family:'Playfair Display',serif;font-size:52px;font-weight:900;">
        Zero Proof. Pure Judgment.</div>
    </div>
    <div style="position:absolute;inset:140px 120px 190px 120px;display:flex;
      align-items:center;justify-content:center;gap:100px;">
      <div style="position:relative;width:480px;height:480px;display:flex;align-items:center;justify-content:center;">
        <div style="position:absolute;inset:18px;border-radius:50%;
          background:radial-gradient(circle at 35% 30%,#232831 0%,#0d1015 100%);
          box-shadow:0 32px 72px rgba(0,0,0,0.62);"></div>
        <svg viewBox="-240 -240 480 480" style="position:relative;z-index:3;width:480px;height:480px;">
          <circle r="196" fill="none" stroke="rgba(255,255,255,0.12)" stroke-width="14" />
          <circle id="arc-50" r="196" fill="none" stroke="#e8a838" stroke-width="14"
            stroke-linecap="round" transform="rotate(-90)" />
        </svg>
        <div style="position:absolute;inset:0;z-index:4;display:flex;flex-direction:column;
          align-items:center;justify-content:center;text-align:center;">
          <div style="font-size:108px;font-weight:700;color:#f6d992;line-height:1;">50%</div>
          <div style="font-family:'Special Elite',serif;font-size:20px;color:#c5cbd6;margin-top:8px;">
            GUT ODDS</div>
        </div>
      </div>
      <div style="max-width:560px;">
        <div style="font-family:'EB Garamond',serif;font-size:40px;font-style:italic;line-height:1.34;color:#ede6d6;">
          &ldquo;My legs felt like they had turned to rubber.&rdquo;</div>
        <div style="font-family:'Special Elite',serif;font-size:22px;color:var(--amber);margin-top:20px;
          letter-spacing:0.12em;">&mdash; STANISLAV PETROV</div>
      </div>
    </div>
  </section>

  <section class="scene" id="sc-lift">
    <div class="cam" id="cam-lift">{plate_layer_html("p8_lifting_phone", avail)}</div>
    <div class="plate-scrim"></div>
  </section>

  <section class="scene" id="sc-back">
    <div class="cam" id="cam-back">{plate_layer_html("p8_commander_back", avail)}</div>
    <div class="plate-scrim"></div>
  </section>

  <section class="scene" id="sc-memo">
    <div class="desk-bg"></div>
    <div class="rip-shadow">
      <div class="rip-rim" id="rip3-rim"></div>
      <div class="rip-inner" id="rip3-in" style="background:#101318;"></div>
    </div>
    <div style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center;padding-bottom:90px;">
      <div class="memo-sheet" id="memo-card">
        <div class="tape" style="top:-18px;left:50%;margin-left:-64px;"></div>
        <div class="paper-kicker" style="margin-bottom:10px;">00:19 MSK &middot; DIRECT LINE TO HIGH COMMAND</div>
        <div class="paper-title" style="margin-bottom:26px;">Duty Officer Incident Report</div>
        <div style="font-family:'EB Garamond',serif;font-size:34px;line-height:1.42;color:#302922;max-width:860px;">
          Against every standing protocol in Serpukhov-15, Lt. Col. Petrov picked up the phone
          and classified five highest-reliability launches as a system error.</div>
        <div class="rubber-stamp" id="stamp-false" style="font-size:74px;margin-top:34px;
          transform:rotate(-13deg) scale(1.8);">FALSE ALARM</div>
      </div>
    </div>
  </section>

  <section class="scene" id="sc-hang">
    <div class="cam" id="cam-hang">{plate_layer_html("p9_hanging_up", avail)}</div>
    <div class="plate-scrim"></div>
  </section>

  <section class="scene" id="sc-clock18">
    <div class="bunker-grid"></div>
    <div style="position:absolute;left:96px;top:64px;">
      <div class="ch-kicker">IRREVERSIBLE WAIT &middot; 00:19 TO 00:37 MSK</div>
      <div style="font-family:'Playfair Display',serif;font-size:52px;font-weight:900;">
        The Longest 18 Minutes</div>
    </div>
    <div class="clock-big">
      <svg viewBox="-320 -320 640 640" style="width:640px;height:640px;">
        <circle r="275" fill="#171b22" stroke="#39404f" stroke-width="14" />
        <g stroke="rgba(246,240,227,0.45)" stroke-width="5" stroke-linecap="round">
          <line x1="0" y1="-256" x2="0" y2="-230" />
          <line x1="0" y1="230" x2="0" y2="256" />
          <line x1="-256" y1="0" x2="-230" y2="0" />
          <line x1="230" y1="0" x2="256" y2="0" />
          <line x1="0" y1="-256" x2="0" y2="-238" transform="rotate(30)" />
          <line x1="0" y1="-256" x2="0" y2="-238" transform="rotate(60)" />
          <line x1="0" y1="-256" x2="0" y2="-238" transform="rotate(120)" />
          <line x1="0" y1="-256" x2="0" y2="-238" transform="rotate(150)" />
          <line x1="0" y1="-256" x2="0" y2="-238" transform="rotate(210)" />
          <line x1="0" y1="-256" x2="0" y2="-238" transform="rotate(240)" />
          <line x1="0" y1="-256" x2="0" y2="-238" transform="rotate(300)" />
          <line x1="0" y1="-256" x2="0" y2="-238" transform="rotate(330)" />
        </g>
        <path d="M 196 -140 A 240 240 0 0 1 -196 140" fill="none" stroke="rgba(239,51,64,0.32)" stroke-width="26" />
        <line id="c18-min" x1="0" y1="0" x2="0" y2="-204" stroke="#f6f0e3" stroke-width="12"
          stroke-linecap="round" transform="rotate(114)" />
        <line id="c18-sec" x1="0" y1="26" x2="0" y2="-234" stroke="#ef3340" stroke-width="5"
          stroke-linecap="round" transform="rotate(0)" />
        <circle r="16" fill="#e8a838" />
        <rect x="-126" y="106" width="252" height="58" rx="10" fill="rgba(16,19,24,0.92)"
          stroke="rgba(232,168,56,0.45)" stroke-width="2" />
        <text id="c18-read" x="0" y="148" text-anchor="middle" font-family="IBM Plex Sans, sans-serif"
          font-size="40" font-weight="700" fill="#f6f0e3">00:19 MSK</text>
      </svg>
    </div>
  </section>

  <section class="scene" id="sc-fluor">
    <div class="cam" id="cam-fluor">{plate_layer_html("p9_fluorescent_wait", avail)}</div>
    <div class="plate-scrim"></div>
  </section>

  <section class="scene" id="sc-city">
    <div class="cam" id="cam-city">{plate_layer_html("p9_quiet_city", avail)}</div>
    <div class="plate-scrim"></div>
  </section>
    """

    caps_html, caps_js = build_caption_html_and_js(bts, ch_start, ch_dur)
    tl_js = f"""
      showScene("sc-triad", 0);
      tl.fromTo("#cam-triad", {{ scale: 1.04, x: -24 }},
        {{ scale: 1.09, x: 24, duration: {max(1.0, t_blank):.3f}, ease: "power1.inOut" }}, 0);

      hideScene("sc-triad", {t_blank:.3f}); showScene("sc-oth-radar", {t_blank:.3f});
      tl.fromTo("#oth-arm", {{ rotation: 0, svgOrigin: "0 0" }},
        {{ rotation: 390, svgOrigin: "0 0", duration: {max(0.8, t_min - t_blank):.3f}, ease: "none" }}, {t_blank:.3f});
      tl.fromTo("#stamp-zero", {{ opacity: 0, scale: 1.85, rotation: -12 }},
        {{ opacity: 0.96, scale: 1, rotation: -7, duration: 0.16, ease: "expo.in" }}, {t_blank + 0.35:.3f});

      hideScene("sc-oth-radar", {t_min:.3f}); showScene("sc-clk-plate", {t_min:.3f});
      tl.fromTo("#cam-clkp", {{ scale: 1.02 }},
        {{ scale: 1.16, duration: {max(0.8, t_run - t_min):.3f}, ease: "power1.inOut" }}, {t_min:.3f});

      hideScene("sc-clk-plate", {t_run:.3f}); showScene("sc-sweat", {t_run:.3f});
      tl.fromTo("#cam-sweat", {{ scale: 1.02 }},
        {{ scale: 1.16, duration: {max(0.8, b8_s - t_run):.3f}, ease: "power2.inOut" }}, {t_run:.3f});

      const C196 = 2 * Math.PI * 196;
      const a50 = document.getElementById("arc-50");
      if (a50) {{ a50.style.strokeDasharray = C196; a50.style.strokeDashoffset = C196; }}
      hideScene("sc-sweat", {b8_s:.3f}); showScene("sc-fifty", {b8_s:.3f});
      tl.to("#arc-50", {{ strokeDashoffset: C196 * 0.5, duration: 1.1, ease: "power3.out" }}, {b8_s + 0.2:.3f});

      hideScene("sc-fifty", {t_lift:.3f}); showScene("sc-lift", {t_lift:.3f});
      tl.fromTo("#cam-lift", {{ scale: 1.02 }},
        {{ scale: 1.16, duration: {max(0.8, t_viol - t_lift):.3f}, ease: "power2.inOut" }}, {t_lift:.3f});

      hideScene("sc-lift", {t_viol:.3f}); showScene("sc-back", {t_viol:.3f});
      tl.fromTo("#cam-back", {{ scale: 1.12 }},
        {{ scale: 1.02, duration: {max(0.8, t_false - t_viol):.3f}, ease: "power2.out" }}, {t_viol:.3f});

      // Torn-paper rip + FALSE ALARM rubber stamp slam with physical desk recoil!
      hideScene("sc-back", {t_false:.3f}); showScene("sc-memo", {t_false:.3f});
      const r3 = {{ p: 0 }};
      setRip("rip3-rim", "rip3-in", 0);
      tl.to(r3, {{ p: 1, duration: 0.65, ease: "power2.inOut",
        onUpdate: () => setRip("rip3-rim", "rip3-in", r3.p) }}, {t_false:.3f});
      tl.fromTo("#stamp-false", {{ opacity: 0, scale: 1.85, rotation: -15 }},
        {{ opacity: 0.94, scale: 1, rotation: -9, duration: 0.16, ease: "expo.in" }}, {t_false + 0.42:.3f});
      tl.to("#memo-card", {{ y: 10, duration: 0.06, ease: "power2.in" }}, {t_false + 0.56:.3f});
      tl.to("#memo-card", {{ y: 0, duration: 0.15, ease: "power2.out" }}, {t_false + 0.62:.3f});

      hideScene("sc-memo", {b9_s:.3f}); showScene("sc-hang", {b9_s:.3f});
      tl.fromTo("#cam-hang", {{ scale: 1.02 }},
        {{ scale: 1.08, duration: {max(0.8, t_18 - b9_s):.3f}, ease: "power1.inOut" }}, {b9_s:.3f});

      hideScene("sc-hang", {t_18:.3f}); showScene("sc-clock18", {t_18:.3f});
      tl.fromTo("#c18-min", {{ rotation: 114, svgOrigin: "0 0" }},
        {{ rotation: 222, svgOrigin: "0 0",
          duration: {max(1.0, t_fluor - t_18):.3f}, ease: "power1.inOut" }}, {t_18:.3f});
      tl.fromTo("#c18-sec", {{ rotation: 0, svgOrigin: "0 0" }},
        {{ rotation: 540, svgOrigin: "0 0", duration: {max(1.0, t_fluor - t_18):.3f}, ease: "none" }}, {t_18:.3f});
      const ckP = {{ m: 19 }};
      tl.to(ckP, {{ m: 37, duration: {max(1.0, t_fluor - t_18):.3f}, ease: "none", onUpdate: () => {{
        const el = document.getElementById("c18-read");
        if (el) el.textContent = "00:" + String(Math.round(ckP.m)).padStart(2, "0") + " MSK";
      }} }}, {t_18:.3f});

      hideScene("sc-clock18", {t_fluor:.3f}); showScene("sc-fluor", {t_fluor:.3f});
      tl.fromTo("#cam-fluor", {{ scale: 1.02 }},
        {{ scale: 1.12, duration: {max(0.8, t_city - t_fluor):.3f}, ease: "power1.inOut" }}, {t_fluor:.3f});

      hideScene("sc-fluor", {t_city:.3f}); showScene("sc-city", {t_city:.3f});
      tl.fromTo("#cam-city", {{ scale: 1.14 }},
        {{ scale: 1.02, duration: {max(0.8, ch_dur - t_city):.3f}, ease: "power2.out" }}, {t_city:.3f});

      {caps_js}
    """
    return wrap_html_shell("Ch3 - The Impossible Call", ch_dur, scenes_html, caps_html, extra_css, tl_js)


def _build_ch4(
    bts: list[BeatTiming], ch_start: float, ch_dur: float, avail: set[str]
) -> str:
    bm = _by_id(bts)
    b10, b11 = bm["p_b10"], bm["p_b11"]
    t_cos = word_time(b10, "bizarre cosmic", ch_start, 0.28)
    t_clouds = word_time(b10, "tops of clouds", ch_start, 0.62)
    t_plume = word_time(b10, "five rocket plumes", ch_start, 0.84)
    b11_s = max(t_plume + 1.0, b11.start - ch_start)
    t_rep = word_time(b11, "reprimanded", ch_start, 0.30)
    t_15y = word_time(b11, "fifteen years", ch_start, 0.66)
    t_apt = word_time(b11, "tiny apartment", ch_start, 0.84)

    extra_css = """
    .ev-grid { position: absolute; inset: 180px 140px 210px 140px; display: flex;
      gap: 64px; align-items: center; justify-content: center; }
    .ev-card { flex: 1; background: var(--paper); color: var(--ink); padding: 48px 50px;
      box-shadow: 0 32px 68px rgba(0,0,0,0.58); position: relative; opacity: 0; }
    .ev-x { position: absolute; inset: 0; pointer-events: none; z-index: 6; }
    """

    scenes_html = f"""
  <section class="scene" id="sc-dawn">
    <div class="cam" id="cam-dawn">{plate_layer_html("p10_dawn_break", avail)}</div>
    <div class="plate-scrim"></div>
  </section>

  <section class="scene" id="sc-physics">
    <div style="position:absolute;inset:0;
      background:linear-gradient(180deg,#0e1622 0%,#1d2b3b 58%,#33414e 100%);"></div>
    <div style="position:absolute;left:96px;top:64px;z-index:12;">
      <div class="ch-kicker">OCTOBER 1983 INVESTIGATION</div>
      <div style="font-family:'Playfair Display',serif;font-size:52px;font-weight:900;">
        Sunlight on the <em>Clouds</em></div>
    </div>
    <svg viewBox="0 0 1920 1080" style="position:absolute;inset:0;width:1920px;height:1080px;">
      <!-- High-altitude golden sun (autumn equinox low angle, clear of title) -->
      <circle cx="240" cy="276" r="84" fill="#f7ca6b" opacity="0.22" />
      <circle cx="240" cy="276" r="50" fill="#ffe196" />
      <!-- Curved Earth limb -->
      <circle cx="960" cy="1760" r="1020" fill="#18222c" stroke="rgba(220,235,248,0.28)" stroke-width="4" />
      <!-- Drifting billowing high-altitude cloud deck -->
      <g id="cloud-deck-1" fill="#ebe7dc" opacity="0.90">
        <ellipse cx="760" cy="690" rx="170" ry="44" />
        <ellipse cx="890" cy="672" rx="130" ry="52" />
        <ellipse cx="1040" cy="690" rx="165" ry="42" />
        <ellipse cx="620" cy="705" rx="120" ry="30" />
        <ellipse cx="1190" cy="705" rx="125" ry="30" />
      </g>
      <!-- Incoming golden sunbeams -->
      <path id="beam-in" d="M 288 298 L 905 654" fill="none" stroke="#ffd878" stroke-width="10"
        stroke-linecap="round" opacity="0.88" />
      <!-- Specular flash on cloud top -->
      <circle id="cloud-flash" cx="905" cy="654" r="14" fill="#fff8dc" opacity="0" />
      <!-- Reflected beam straight into Oko infrared optics -->
      <path id="beam-out" d="M 905 654 L 1470 284" fill="none" stroke="#ff9654" stroke-width="10"
        stroke-linecap="round" opacity="0.92" />
      <!-- Oko satellite upper right -->
      <g transform="translate(1480,268) rotate(-26)">
        <rect x="-56" y="-8" width="40" height="16" rx="2" fill="#3a5169" stroke="#9db8d4" stroke-width="1.5" />
        <rect x="16" y="-8" width="40" height="16" rx="2" fill="#3a5169" stroke="#9db8d4" stroke-width="1.5" />
        <rect x="-15" y="-24" width="30" height="48" rx="6" fill="#d9d5c8" stroke="#171512" stroke-width="2.5" />
        <circle id="oko-lens" cx="0" cy="20" r="8" fill="#e8a838" />
      </g>
      <g id="false-plume-grp" opacity="0">
        <rect x="1370" y="396" width="318" height="44" rx="6" fill="rgba(16,19,24,0.86)"
          stroke="rgba(239,51,64,0.5)" stroke-width="1.5" />
        <text x="1529" y="426" text-anchor="middle" font-family="Special Elite, serif"
          font-size="22" fill="#ffd6d9" letter-spacing="2">MISREAD AS 5 PLUMES</text>
      </g>
      <text x="905" y="796" text-anchor="middle" font-family="Special Elite, serif"
        font-size="22" fill="#f0d9a0" letter-spacing="2">HIGH-ALTITUDE CLOUDS &middot; MONTANA</text>
    </svg>
  </section>

  <section class="scene" id="sc-clouds">
    <div class="cam" id="cam-clouds">{plate_layer_html("p10_clouds_sunbeam", avail)}</div>
    <div class="plate-scrim"></div>
  </section>

  <section class="scene" id="sc-compare">
    <div class="desk-bg"></div>
    <div class="ev-grid">
      <div class="ev-card" id="ev-real" style="transform:rotate(-1.8deg);">
        <div class="tape" style="top:-18px;left:50%;margin-left:-64px;"></div>
        <div class="paper-kicker" style="color:#2d6a8c;margin-bottom:10px;">PHYSICAL REALITY</div>
        <div class="paper-title" style="margin-bottom:16px;">Sunlit Clouds</div>
        <div style="font-family:'EB Garamond',serif;font-size:32px;line-height:1.38;color:#363029;">
          Harmless equinox sunlight bouncing off cloud tops over Montana. Zero rockets ever left the ground.</div>
      </div>
      <div class="ev-card" id="ev-soft" style="transform:rotate(1.6deg);">
        <div class="tape" style="top:-18px;left:50%;margin-left:-64px;"></div>
        <svg class="ev-x" viewBox="0 0 600 400">
          <path id="ev-x1" d="M 80 60 L 520 340" fill="none" stroke="rgba(201,29,43,0.78)" stroke-width="14"
            stroke-linecap="round" />
          <path id="ev-x2" d="M 520 60 L 80 340" fill="none" stroke="rgba(201,29,43,0.78)" stroke-width="14"
            stroke-linecap="round" />
        </svg>
        <div class="paper-kicker" style="margin-bottom:10px;">SOFTWARE OUTPUT</div>
        <div class="paper-title" style="margin-bottom:16px;">5 Nuclear ICBMs</div>
        <div style="font-family:'EB Garamond',serif;font-size:32px;line-height:1.38;color:#363029;">
          Triggered all 29 verification checks at highest reliability.</div>
      </div>
    </div>
  </section>

  <section class="scene" id="sc-logbook">
    <div class="cam" id="cam-log">{plate_layer_html("p11_logbook_ink", avail)}</div>
    <div class="plate-scrim"></div>
  </section>

  <section class="scene" id="sc-rep">
    <div class="desk-bg"></div>
    <div class="rip-shadow">
      <div class="rip-rim" id="rip4-rim"></div>
      <div class="rip-inner" id="rip4-in" style="background:#191d23;"></div>
    </div>
    <div style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center;padding-bottom:90px;">
      <div id="rep-card" style="position:relative;width:1120px;background:var(--paper);color:var(--ink);
        padding:58px 72px;box-shadow:0 36px 80px rgba(0,0,0,0.62);transform:rotate(-1deg);">
        <div class="tape" style="top:-18px;left:50%;margin-left:-64px;"></div>
        <div class="paper-kicker" style="margin-bottom:12px;">INTERNAL MILITARY REVIEW &middot; 1983</div>
        <div class="paper-title" style="margin-bottom:24px;">No Medal Awarded</div>
        <div style="font-family:'EB Garamond',serif;font-size:36px;line-height:1.42;color:#2f2821;">
          Petrov was formally disciplined for
          <span style="position:relative;display:inline-block;padding:0 8px;">
            <span class="hl-sweep" id="rep-hl"></span>
            <span style="position:relative;z-index:2;">failing to fill out his paper logbook</span>
          </span>
          while holding both crisis telephones.</div>
        <div class="rubber-stamp" id="stamp-rep" style="font-size:66px;margin-top:34px;
          transform:rotate(-14deg) scale(1.85);">REPRIMANDED</div>
      </div>
    </div>
  </section>

  <section class="scene" id="sc-15y">
    <div class="paper-bg"></div>
    <div style="position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;
      padding:0 160px 90px 160px;">
      <div class="paper-kicker" style="margin-bottom:18px;">STATE SECRET &middot; 1983 TO 1998</div>
      <div class="paper-title" style="font-size:68px;margin-bottom:68px;">Buried for Fifteen Years</div>
      <div style="position:relative;height:14px;background:rgba(23,21,18,0.16);border-radius:999px;margin-bottom:44px;">
        <div id="sec-bar" style="width:0%;height:100%;background:var(--crimson);border-radius:999px;"></div>
      </div>
      <div style="display:flex;justify-content:space-between;color:var(--ink);">
        <div>
          <div style="font-family:'Playfair Display',serif;font-size:64px;font-weight:900;">1983</div>
          <div style="font-family:'Special Elite',serif;font-size:22px;color:var(--crimson);">CLASSIFIED</div>
        </div>
        <div style="text-align:right;">
          <div style="font-family:'Playfair Display',serif;font-size:64px;font-weight:900;">1998</div>
          <div style="font-family:'Special Elite',serif;font-size:22px;color:#2e5b44;">REVEALED IN MEMOIRS</div>
        </div>
      </div>
    </div>
  </section>

  <section class="scene" id="sc-apt">
    <div class="cam" id="cam-apt">{plate_layer_html("p11_modest_apartment", avail)}</div>
    <div class="plate-scrim"></div>
  </section>
    """

    caps_html, caps_js = build_caption_html_and_js(bts, ch_start, ch_dur)
    tl_js = f"""
      warmFlash(0.05);
      showScene("sc-dawn", 0);
      tl.fromTo("#cam-dawn", {{ scale: 1.12 }},
        {{ scale: 1.02, duration: {max(1.0, t_cos):.3f}, ease: "power2.out" }}, 0);

      hideScene("sc-dawn", {t_cos:.3f}); showScene("sc-physics", {t_cos:.3f});
      setupStroke("beam-in"); setupStroke("beam-out");
      tl.fromTo("#cloud-deck-1", {{ x: -42 }},
        {{ x: 46, duration: {max(1.0, t_clouds - t_cos):.3f}, ease: "none" }}, {t_cos:.3f});
      tl.to("#beam-in", {{ strokeDashoffset: 0, duration: 0.72, ease: "power2.out" }}, {t_cos + 0.35:.3f});
      tl.fromTo("#cloud-flash", {{ opacity: 0, attr: {{ r: 8 }} }},
        {{ opacity: 0.95, attr: {{ r: 44 }}, duration: 0.32, ease: "power2.out" }}, {t_cos + 1.0:.3f});
      tl.to("#beam-out", {{ strokeDashoffset: 0, duration: 0.72, ease: "power2.out" }}, {t_cos + 1.12:.3f});
      tl.to("#oko-lens", {{ fill: "#ef3340", attr: {{ r: 13 }}, duration: 0.22 }}, {t_cos + 1.82:.3f});
      tl.to("#false-plume-grp", {{ opacity: 1, duration: 0.35 }}, {t_cos + 1.88:.3f});

      hideScene("sc-physics", {t_clouds:.3f}); showScene("sc-clouds", {t_clouds:.3f});
      tl.fromTo("#cam-clouds", {{ scale: 1.04, x: -24 }},
        {{ scale: 1.10, x: 24, duration: {max(0.8, t_plume - t_clouds):.3f}, ease: "power1.inOut" }}, {t_clouds:.3f});

      hideScene("sc-clouds", {t_plume:.3f}); showScene("sc-compare", {t_plume:.3f});
      setupStroke("ev-x1"); setupStroke("ev-x2");
      tl.fromTo("#ev-real", {{ opacity: 0, y: 34 }},
        {{ opacity: 1, y: 0, duration: 0.38, ease: "power3.out" }}, {t_plume + 0.06:.3f});
      tl.fromTo("#ev-soft", {{ opacity: 0, y: 34 }},
        {{ opacity: 1, y: 0, duration: 0.38, ease: "power3.out" }}, {t_plume + 0.24:.3f});
      tl.to("#ev-x1", {{ strokeDashoffset: 0, duration: 0.26, ease: "power3.out" }}, {t_plume + 0.78:.3f});
      tl.to("#ev-x2", {{ strokeDashoffset: 0, duration: 0.26, ease: "power3.out" }}, {t_plume + 0.96:.3f});

      hideScene("sc-compare", {b11_s:.3f}); showScene("sc-logbook", {b11_s:.3f});
      tl.fromTo("#cam-log", {{ scale: 1.02 }},
        {{ scale: 1.12, duration: {max(0.8, t_rep - b11_s):.3f}, ease: "power1.inOut" }}, {b11_s:.3f});

      hideScene("sc-logbook", {t_rep:.3f}); showScene("sc-rep", {t_rep:.3f});
      const r4 = {{ p: 0 }};
      setRip("rip4-rim", "rip4-in", 0);
      tl.to(r4, {{ p: 1, duration: 0.62, ease: "power2.inOut",
        onUpdate: () => setRip("rip4-rim", "rip4-in", r4.p) }}, {t_rep:.3f});
      tl.to("#rep-hl", {{ scaleX: 1, duration: 0.44, ease: "power2.inOut" }}, {t_rep + 0.48:.3f});
      tl.fromTo("#stamp-rep", {{ opacity: 0, scale: 1.85, rotation: -15 }},
        {{ opacity: 0.94, scale: 1, rotation: -9, duration: 0.16, ease: "expo.in" }}, {t_rep + 0.85:.3f});
      tl.to("#rep-card", {{ y: 9, duration: 0.06, ease: "power2.in" }}, {t_rep + 0.99:.3f});
      tl.to("#rep-card", {{ y: 0, duration: 0.15, ease: "power2.out" }}, {t_rep + 1.05:.3f});

      hideScene("sc-rep", {t_15y:.3f}); showScene("sc-15y", {t_15y:.3f});
      tl.to("#sec-bar", {{ width: "100%", duration: 1.1, ease: "power2.inOut" }}, {t_15y + 0.16:.3f});

      hideScene("sc-15y", {t_apt:.3f}); showScene("sc-apt", {t_apt:.3f});
      tl.fromTo("#cam-apt", {{ scale: 1.12 }},
        {{ scale: 1.02, duration: {max(0.8, ch_dur - t_apt):.3f}, ease: "power2.out" }}, {t_apt:.3f});

      {caps_js}
    """
    return wrap_html_shell("Ch4 - Sunlight on the Clouds", ch_dur, scenes_html, caps_html, extra_css, tl_js)


def _build_ch5(
    bts: list[BeatTiming], ch_start: float, ch_dur: float, avail: set[str]
) -> str:
    bm = _by_id(bts)
    b12, b13 = bm["p_b12"], bm["p_b13"]
    t_29l = word_time(b12, "twenty-nine layers", ch_start, 0.34)
    t_doubt = word_time(b12, "doubt his own", ch_start, 0.78)
    b13_s = max(t_doubt + 0.8, b13.start - ch_start)
    t_right = word_time(b13, "right person", ch_start, 0.34)
    t_thanks = word_time(b13, "Thank you", ch_start, 0.64)
    t_next = word_time(b13, "next one", ch_start, 0.88)

    scenes_html = f"""
  <section class="scene" id="sc-crt">
    <div class="cam" id="cam-crt">{plate_layer_html("p12_glass_screen", avail)}</div>
    <div class="plate-scrim"></div>
  </section>

  <section class="scene" id="sc-verdict">
    <div class="desk-bg"></div>
    <div style="position:absolute;inset:150px 150px 210px 150px;display:flex;gap:70px;
      align-items:center;justify-content:center;">
      <div id="vd-mac" style="flex:1;background:#171b22;border:2px solid #303744;padding:56px 52px;
        box-shadow:0 32px 68px rgba(0,0,0,0.58);opacity:0;">
        <div class="ch-kicker" style="color:#9ea6b5;margin-bottom:14px;">AUTOMATED SAFEGUARDS</div>
        <div style="font-family:'IBM Plex Sans',sans-serif;font-size:88px;font-weight:700;color:#ef3340;">
          29 / 29</div>
        <div style="font-family:'Special Elite',serif;font-size:28px;color:#d6dce6;margin-top:8px;">WRONG</div>
      </div>
      <div id="vd-hum" style="flex:1;background:var(--paper);color:var(--ink);padding:56px 52px;
        box-shadow:0 32px 68px rgba(0,0,0,0.58);transform:rotate(-1deg);opacity:0;position:relative;">
        <div class="tape" style="top:-18px;left:50%;margin-left:-64px;"></div>
        <div class="paper-kicker" style="margin-bottom:14px;">HUMAN JUDGMENT</div>
        <div style="font-family:'Playfair Display',serif;font-size:88px;font-weight:900;color:var(--ink);">
          1 Call</div>
        <div style="font-family:'Special Elite',serif;font-size:28px;color:#2e5b44;margin-top:8px;">
          SAVED THE WORLD</div>
      </div>
    </div>
  </section>

  <section class="scene" id="sc-swoff">
    <div class="cam" id="cam-swoff">{plate_layer_html("p12_hand_switch_off", avail)}</div>
    <div class="plate-scrim"></div>
  </section>

  <section class="scene" id="sc-quote">
    <div class="paper-bg"></div>
    <div style="position:absolute;inset:0;display:flex;flex-direction:column;
      align-items:center;justify-content:center;padding:0 190px 100px 190px;text-align:center;">
      <div class="paper-kicker" style="margin-bottom:28px;">STANISLAV PETROV &middot; 1939&ndash;2017</div>
      <div style="font-family:'Playfair Display',serif;font-size:74px;font-weight:700;font-style:italic;
        line-height:1.18;color:var(--ink);">
        &ldquo;I was just the
        <span style="position:relative;display:inline-block;padding:0 10px;">
          <span class="hl-sweep" id="fin-hl"></span>
          <span style="position:relative;z-index:2;">right person at the right time.</span>
        </span>&rdquo;
      </div>
    </div>
  </section>

  <section class="scene" id="sc-horizon">
    <div class="cam" id="cam-horiz">{plate_layer_html("p13_outro_horizon", avail)}</div>
    <div class="plate-scrim"></div>
  </section>

  <section class="scene" id="sc-lamp">
    <div class="cam" id="cam-lamp">{plate_layer_html("p13_outro_fade", avail)}</div>
    <div class="plate-scrim"></div>
    <div id="brand-mark" style="position:absolute;left:0;right:0;top:40%;text-align:center;
      z-index:16;opacity:0;">
      <div style="font-family:'Playfair Display',serif;font-size:78px;font-weight:900;
        letter-spacing:0.14em;color:#f6f0e3;">COREPLANE</div>
      <div style="font-family:'IBM Plex Sans',sans-serif;font-size:18px;letter-spacing:0.28em;
        color:#e8a838;margin-top:14px;text-transform:uppercase;">The layer beneath history</div>
    </div>
  </section>
    """

    caps_html, caps_js = build_caption_html_and_js(bts, ch_start, ch_dur)
    tl_js = f"""
      showScene("sc-crt", 0);
      tl.fromTo("#cam-crt", {{ scale: 1.02 }},
        {{ scale: 1.12, duration: {max(1.0, t_29l):.3f}, ease: "power1.inOut" }}, 0);

      hideScene("sc-crt", {t_29l:.3f}); showScene("sc-verdict", {t_29l:.3f});
      tl.fromTo("#vd-mac", {{ opacity: 0, x: -32 }},
        {{ opacity: 1, x: 0, duration: 0.38, ease: "power3.out" }}, {t_29l + 0.06:.3f});
      tl.fromTo("#vd-hum", {{ opacity: 0, x: 32, rotation: 2 }},
        {{ opacity: 1, x: 0, rotation: -1, duration: 0.42, ease: "power3.out" }}, {t_29l + 0.36:.3f});

      hideScene("sc-verdict", {t_doubt:.3f}); showScene("sc-swoff", {t_doubt:.3f});
      tl.fromTo("#cam-swoff", {{ scale: 1.12 }},
        {{ scale: 1.02, duration: {max(0.8, b13_s - t_doubt):.3f}, ease: "power2.out" }}, {t_doubt:.3f});

      warmFlash({b13_s:.3f});
      hideScene("sc-swoff", {b13_s:.3f}); showScene("sc-quote", {b13_s:.3f});
      tl.to("#fin-hl", {{ scaleX: 1, duration: 0.62, ease: "power2.inOut" }}, {t_right:.3f});

      hideScene("sc-quote", {t_thanks:.3f}); showScene("sc-horizon", {t_thanks:.3f});
      tl.fromTo("#cam-horiz", {{ scale: 1.12 }},
        {{ scale: 1.02, duration: {max(0.8, t_next - t_thanks):.3f}, ease: "power2.out" }}, {t_thanks:.3f});

      hideScene("sc-horizon", {t_next:.3f}); showScene("sc-lamp", {t_next:.3f});
      tl.fromTo("#cam-lamp", {{ scale: 1.04 }},
        {{ scale: 1.0, duration: {max(0.8, ch_dur - t_next):.3f}, ease: "power2.out" }}, {t_next:.3f});
      tl.fromTo("#brand-mark", {{ opacity: 0, y: 18 }},
        {{ opacity: 1, y: 0, duration: 0.65, ease: "power3.out" }}, {t_next + 0.12:.3f});

      {caps_js}
    """
    return wrap_html_shell("Ch5 - The Human in the Loop", ch_dur, scenes_html, caps_html, "", tl_js)


def build_chapters(
    episode: Episode,
    beat_timings: list[BeatTiming],
    shot_media_by_beat: list[list[BeatMedia | None]],
    out_root: Path,
    total_duration: float,
) -> list[BespokeChapterSpec]:
    """Generate 5 self-contained 1920x1080@30 HyperFrames + GSAP chapter projects for Episode 6."""
    builders = [_build_ch1, _build_ch2, _build_ch3, _build_ch4, _build_ch5]
    specs: list[BespokeChapterSpec] = []

    for ch_idx, ch in enumerate(episode.chapters):
        bts = _chapter_beats(beat_timings, ch_idx)
        if not bts:
            continue
        ch_start = 0.0 if ch_idx == 0 else bts[0].start
        ch_end = max(bts[-1].end, total_duration) if ch_idx == len(episode.chapters) - 1 else (
            _chapter_beats(beat_timings, ch_idx + 1)[0].start
            if ch_idx + 1 < len(episode.chapters) and _chapter_beats(beat_timings, ch_idx + 1)
            else bts[-1].end
        )
        ch_dur = max(1.5, ch_end - ch_start)

        proj_dir = out_root / f"ch{ch_idx + 1:02d}_{ch.id}"
        proj_dir.mkdir(parents=True, exist_ok=True)
        shot_map = _collect_chapter_plates(episode, shot_media_by_beat, ch_idx)
        avail = write_project_assets(proj_dir, shot_map, REPO_ROOT)

        html_doc = builders[ch_idx](bts, ch_start, ch_dur, avail)
        (proj_dir / "index.html").write_text(html_doc, encoding="utf-8")
        (proj_dir / "hyperframes.json").write_text(
            json.dumps({"version": 1, "entry": "index.html"}, indent=2) + "\n",
            encoding="utf-8",
        )
        specs.append(
            BespokeChapterSpec(
                chapter_index=ch_idx,
                chapter_id=ch.id,
                title=ch.title,
                project_dir=proj_dir,
                duration_s=ch_dur,
            )
        )
    return specs
