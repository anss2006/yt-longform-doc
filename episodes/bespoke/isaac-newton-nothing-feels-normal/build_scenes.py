from __future__ import annotations

import html
import json
import sys
from dataclasses import dataclass
from pathlib import Path

_EP_DIR = Path(__file__).resolve().parent
if str(_EP_DIR) not in sys.path:
    sys.path.insert(0, str(_EP_DIR))

from src.bespoke import BespokeChapterSpec
from src.media import BeatMedia
from src.schema import BeatTiming, Episode

from scene_assets import (
    build_caption_js,
    stage_ep8_media,
    word_time,
    wrap_ep8_html,
)


@dataclass(frozen=True)
class CutSpec:
    cut_id: str
    plate: str
    beat_idx: int
    anchor_phrase: str | None
    fallback_frac: float
    motion: str  # push_in | pull_out | pan_left | pan_right | drift_up
    chyron: tuple[str, str] | None = None
    hero: tuple[str, str, str] | None = None  # (kicker, headline_html, subtitle)
    stat: tuple[str, str] | None = None  # (big_num, red_label)
    quote: tuple[str, str, str] | None = None  # (meta, pre_text, hi_text)


# 48 unique Kaggle GPU plates mapped 1-to-1 across all 18 beats (0 filler slides)
CHAPTER_CUTS: list[list[CutSpec]] = [
    # Chapter 1: The Bodkin (beats 0, 1, 2)
    [
        CutSpec(
            "c1_1", "p01_bodkin_eye", 0, None, 0.0, "push_in",
            chyron=("CAMBRIDGE · 1665", "Trinity College Notebook, MS Add. 3996"),
        ),
        CutSpec("c1_2", "p02_quill_notebook", 0, "quill", 0.68, "pan_right"),
        CutSpec(
            "c1_3", "p03_cambridge_manuscript", 1, None, 0.0, "drift_up",
            quote=(
                "ISAAC NEWTON · CAMBRIDGE NOTEBOOK, 1665",
                "I took a bodkin and put it betwixt my eye & the bone ",
                "as neare to the backside of my eye as I could.",
            ),
        ),
        CutSpec("c1_4", "p04_sun_mirror", 1, "stared straight", 0.50, "push_in"),
        CutSpec(
            "c1_5", "p05_dark_room", 1, "dark room", 0.72, "pull_out",
            stat=("3 DAYS", "LOCKED IN TOTAL DARKNESS"),
        ),
        CutSpec("c1_6", "p06_orbital_spacecraft", 2, None, 0.0, "pan_left"),
        CutSpec("c1_7", "p07_archive_papers", 2, "deeper you dig", 0.42, "push_in"),
        CutSpec(
            "c1_8", "p08_newton_portrait", 2, "Nothing about", 0.68, "push_in",
            hero=(
                "COREPLANE DOCUMENTARY",
                "NOTHING ABOUT<br>ISAAC NEWTON<br><span class='red-txt'>FEELS NORMAL</span>",
                "Inside the notebooks of science's strangest mind.",
            ),
        ),
    ],
    # Chapter 2: Part 1 — The Rules (beats 3, 4, 5)
    [
        CutSpec(
            "c2_1", "p09_trinity_courtyard", 3, None, 0.0, "push_in",
            hero=("PART 1", "THE RULES", "Trinity College, Cambridge"),
        ),
        CutSpec("c2_2", "p10_midnight_study", 3, "barely slept", 0.25, "pan_right"),
        CutSpec(
            "c2_3", "p11_euclid_geometry", 3, "laugh only once", 0.58, "push_in",
            chyron=("HUMPHREY NEWTON · ASSISTANT", "One recorded laugh in five years"),
        ),
        CutSpec("c2_4", "p12_untouched_supper", 4, None, 0.0, "pull_out"),
        CutSpec("c2_5", "p13_empty_dining_hall", 4, "dining hall", 0.34, "pan_left"),
        CutSpec("c2_6", "p14_solitary_figure", 4, "never married", 0.64, "push_in"),
        CutSpec(
            "c2_7", "p15_diary_ink", 5, None, 0.0, "drift_up",
            chyron=("PRIMARY RECORD", "Personal diaries & Cambridge letters"),
        ),
        CutSpec("c2_8", "p16_clockwork_gears", 5, "could not switch off", 0.52, "push_in"),
    ],
    # Chapter 3: Part 2 — The Plague Year (beats 6, 7, 8)
    [
        CutSpec(
            "c3_1", "p17_plague_london", 6, None, 0.0, "push_in",
            hero=("PART 2 · 1665", "THE PLAGUE YEAR", "Eighteen months of total silence"),
        ),
        CutSpec(
            "c3_2", "p18_woolsthorpe_manor", 6, "Woolsthorpe", 0.28, "pan_right",
            chyron=("WOOLSTHORPE MANOR", "Lincolnshire · Age 22"),
        ),
        CutSpec("c3_3", "p19_calculus_parchment", 6, "rebuilt mathematics", 0.68, "push_in"),
        CutSpec("c3_4", "p20_prism_shutter", 7, None, 0.0, "pan_left"),
        CutSpec(
            "c3_5", "p21_prism_spectrum", 7, "hidden bundle", 0.35, "push_in",
            chyron=("EXPERIMENTUM CRUCIS", "White sunlight refracted into pure spectrum"),
        ),
        CutSpec("c3_6", "p22_moon_orbit", 7, "moon in orbit", 0.68, "pull_out"),
        CutSpec(
            "c3_7", "p23_locked_drawer", 8, None, 0.0, "push_in",
            stat=("20 YEARS", "LOCKED IN A DRAWER"),
        ),
        CutSpec(
            "c3_8", "p24_principia_book", 8, "Principia", 0.56, "drift_up",
            chyron=("PRINCIPIA MATHEMATICA · 1687", "Three laws unifying heaven and earth"),
        ),
    ],
    # Chapter 4: Part 3 — The Secret Million Words (beats 9, 10, 11)
    [
        CutSpec(
            "c4_1", "p25_locked_chest", 9, None, 0.0, "push_in",
            hero=(
                "PART 3 · 1727",
                "THE SECRET<br><span class='red-txt'>MILLION WORDS</span>",
                "Hidden for two centuries",
            ),
        ),
        CutSpec(
            "c4_2", "p26_hidden_manuscripts", 9, "one million words", 0.56, "pan_right",
            stat=("1,000,000+", "WORDS ON ALCHEMY"),
        ),
        CutSpec("c4_3", "p27_alchemy_lab", 10, None, 0.0, "pan_left"),
        CutSpec("c4_4", "p28_brick_furnace", 10, "brick furnace", 0.24, "push_in"),
        CutSpec(
            "c4_5", "p29_mercury_flask", 10, "Jeova Sanctus", 0.48, "pull_out",
            chyron=("SECRET ANAGRAM", "Jeova Sanctus Unus — Isaacus Neuutonus"),
        ),
        CutSpec(
            "c4_6", "p30_prophecy_scroll", 10, "Book of Daniel", 0.72, "push_in",
            stat=("2060", "EARLIEST CALCULATED RESET"),
        ),
        CutSpec(
            "c4_7", "p31_keynes_auction", 11, None, 0.0, "drift_up",
            quote=(
                "JOHN MAYNARD KEYNES · 1936 SOTHEBY'S AUCTION",
                "Newton was not the first of the age of reason — ",
                "he was the last of the magicians.",
            ),
        ),
        CutSpec("c4_8", "p32_armillary_sphere", 11, "hidden code", 0.56, "push_in"),
    ],
    # Chapter 5: Part 4 — The Warden & The Feuds (beats 12, 13, 14)
    [
        CutSpec(
            "c5_1", "p33_tower_london", 12, None, 0.0, "push_in",
            hero=("PART 4 · 1696", "THE WARDEN<br>& THE FEUDS", "Royal Mint · Tower of London"),
        ),
        CutSpec(
            "c5_2", "p34_clipped_coins", 12, "clipped", 0.42, "pan_right",
            chyron=("GREAT RECOINAGE", "Silver currency clipped into collapse"),
        ),
        CutSpec("c5_3", "p35_mint_furnace", 12, "detective", 0.74, "push_in"),
        CutSpec("c5_4", "p36_london_tavern", 13, None, 0.0, "pan_left"),
        CutSpec(
            "c5_5", "p37_interrogation_table", 13, "William Chaloner", 0.36, "push_in",
            chyron=("100+ INTERROGATIONS", "Personally cross-examined by Newton"),
        ),
        CutSpec(
            "c5_6", "p38_newgate_alley", 13, "Newgate", 0.68, "pull_out",
            chyron=("TYBURN · MARCH 1699", "William Chaloner executed for high treason"),
        ),
        CutSpec(
            "c5_7", "p39_leibniz_portrait", 14, None, 0.0, "push_in",
            chyron=("GOTTFRIED LEIBNIZ", "The Royal Society calculus war"),
        ),
        CutSpec(
            "c5_8", "p40_wax_seal_dossier", 14, "committee", 0.52, "drift_up",
            quote=(
                "ROYAL SOCIETY · COMMERCIUM EPISTOLICUM, 1712",
                "Appointed an impartial committee to judge the dispute — ",
                "then secretly wrote the final verdict himself.",
            ),
        ),
    ],
    # Chapter 6: Part 5 — The Myths & The Verdict (beats 15, 16, 17)
    [
        CutSpec(
            "c6_1", "p41_orchard_apple", 15, None, 0.0, "push_in",
            hero=("PART 5", "THE MYTHS<br>& THE VERDICT", "Woolsthorpe Orchard · 1726"),
        ),
        CutSpec("c6_2", "p42_falling_apple", 15, "zero evidence", 0.34, "pull_out"),
        CutSpec(
            "c6_3", "p43_tea_garden", 15, "William Stukeley", 0.58, "pan_right",
            chyron=("WILLIAM STUKELEY · 1726", "Memoirs of Sir Isaac Newton's Life"),
        ),
        CutSpec("c6_4", "p44_newton_elder", 16, None, 0.0, "push_in"),
        CutSpec("c6_5", "p45_prism_starlight", 16, "relentless wiring", 0.55, "pan_left"),
        CutSpec("c6_6", "p46_bridge_engineering", 17, None, 0.0, "push_in"),
        CutSpec("c6_7", "p47_rocket_launch", 17, "rocket leaving orbit", 0.44, "drift_up"),
        CutSpec(
            "c6_8", "p48_cosmos_finale", 17, "strange mind", 0.72, "pull_out",
            chyron=("SIR ISAAC NEWTON · 1643–1727", "Coreplane Documentary"),
        ),
    ],
]


def _motion_tweens(img_id: str, motion: str, t0: float, dur: float) -> list[str]:
    """Return smooth continuous Ken Burns GSAP tweens so no frame is ever static."""
    d = max(1.2, dur)
    if motion == "push_in":
        return [
            (f"tl.fromTo('#{img_id}', {{ scale: 1.0, x: 0, y: 0 }}, "
            f"{{ scale: 1.11, x: -12, y: -6, duration: {d:.3f}, ease: 'none' }}, {t0:.3f});")
        ]
    if motion == "pull_out":
        return [
            (f"tl.fromTo('#{img_id}', {{ scale: 1.12, x: 10, y: -6 }}, "
            f"{{ scale: 1.0, x: 0, y: 0, duration: {d:.3f}, ease: 'none' }}, {t0:.3f});")
        ]
    if motion == "pan_right":
        return [
            (f"tl.fromTo('#{img_id}', {{ scale: 1.08, x: -34, y: 0 }}, "
            f"{{ scale: 1.08, x: 34, y: -4, duration: {d:.3f}, ease: 'none' }}, {t0:.3f});")
        ]
    if motion == "pan_left":
        return [
            (f"tl.fromTo('#{img_id}', {{ scale: 1.08, x: 34, y: 0 }}, "
            f"{{ scale: 1.08, x: -34, y: -4, duration: {d:.3f}, ease: 'none' }}, {t0:.3f});")
        ]
    return [
        (f"tl.fromTo('#{img_id}', {{ scale: 1.07, x: 0, y: 24 }}, "
        f"{{ scale: 1.10, x: 0, y: -24, duration: {d:.3f}, ease: 'none' }}, {t0:.3f});")
    ]


def _render_cut_html_and_js(
    spec: CutSpec,
    t0: float,
    t1: float,
) -> tuple[str, list[str]]:
    dur = max(0.8, t1 - t0)
    cid = spec.cut_id
    img_id = f"{cid}_img"
    plate_cls = "plate moody" if (spec.hero or spec.stat or spec.quote) else "plate"

    parts: list[str] = [
        f'<div class="cut" id="{cid}">',
        f'  <img class="{plate_cls}" id="{img_id}" src="assets/media/{spec.plate}.jpg" alt="" />',
        '  <div class="grad-bottom"></div>',
    ]
    js: list[str] = [
        f"tl.set('#{cid}', {{ autoAlpha: 1 }}, {t0:.3f});",
        f"tl.fromTo('#{cid}', {{ opacity: 0.0 }}, {{ opacity: 1.0, duration: 0.22, ease: 'power1.out' }}, {t0:.3f});",
        *_motion_tweens(img_id, spec.motion, t0, dur),
    ]

    if spec.hero:
        kicker, h1_html, sub = spec.hero
        parts.append('  <div class="grad-left"></div>')
        parts.append(
            f'  <div class="hero-overlay" id="{cid}_hero">'
            f'<div class="kicker">{html.escape(kicker)}</div>'
            f'<div class="hero-h1">{h1_html}</div>'
            f'<div class="hero-sub">{html.escape(sub)}</div>'
            f"</div>"
        )
        js.append(
            f"tl.fromTo('#{cid}_hero', {{ y: 28, opacity: 0 }}, "
            f"{{ y: 0, opacity: 1, duration: 0.45, ease: 'power3.out' }}, {t0 + 0.08:.3f});"
        )

    if spec.stat:
        big_num, label = spec.stat
        parts.append('  <div class="grad-left"></div>')
        parts.append(
            f'  <div class="stat-callout" id="{cid}_stat">'
            f'<div class="stat-num">{html.escape(big_num)}</div>'
            f'<div class="stat-label">{html.escape(label)}</div>'
            f"</div>"
        )
        js.append(
            f"tl.fromTo('#{cid}_stat', {{ x: -32, opacity: 0 }}, "
            f"{{ x: 0, opacity: 1, duration: 0.42, ease: 'power3.out' }}, {t0 + 0.08:.3f});"
        )

    if spec.quote:
        meta, pre_txt, hi_txt = spec.quote
        parts.append(
            f'  <div class="quote-card" id="{cid}_q">'
            f'<div class="quote-meta">{html.escape(meta)}</div>'
            f'<div class="quote-body">“{html.escape(pre_txt)}'
            f'<span class="hi-line" id="{cid}_hi">{html.escape(hi_txt)}</span>”</div>'
            f"</div>"
        )
        js.append(
            f"tl.fromTo('#{cid}_q', {{ y: 26, opacity: 0, scale: 0.97 }}, "
            f"{{ y: 0, opacity: 1, scale: 1.0, duration: 0.44, ease: 'power3.out' }}, {t0 + 0.08:.3f});"
        )
        js.append(
            f"tl.to('#{cid}_hi', {{ backgroundSize: '100% 100%', duration: {min(1.6, dur * 0.48):.3f}, "
            f"ease: 'power2.inOut' }}, {t0 + min(0.85, dur * 0.28):.3f});"
        )

    if spec.chyron:
        ctitle, csub = spec.chyron
        parts.append(
            f'  <div class="chyron" id="{cid}_ch">'
            f'<div class="chyron-title">{html.escape(ctitle)}</div>'
            f'<div class="chyron-sub">{html.escape(csub)}</div>'
            f"</div>"
        )
        js.append(
            f"tl.fromTo('#{cid}_ch', {{ x: -36, opacity: 0 }}, "
            f"{{ x: 0, opacity: 1, duration: 0.36, ease: 'power2.out' }}, {t0 + 0.14:.3f});"
        )

    parts.append("</div>")
    js.append(f"tl.set('#{cid}', {{ autoAlpha: 0 }}, {t1:.3f});")
    return "\n".join(parts), js


def build_chapters(
    episode: Episode,
    beat_timings: list[BeatTiming],
    shot_media_by_beat: list[list[BeatMedia | None]],
    out_root: Path,
    total_duration: float,
) -> list[BespokeChapterSpec]:
    """Build 6 rapid-cut 48-plate cinematic HyperFrames chapters for Episode 8 V2."""
    del shot_media_by_beat
    specs: list[BespokeChapterSpec] = []
    beat_cursor = 0

    for ch_idx, chapter in enumerate(episode.chapters):
        n_beats = len(chapter.beats)
        ch_timings = beat_timings[beat_cursor : beat_cursor + n_beats]
        ch_start = ch_timings[0].start if ch_timings else 0.0
        next_start = (
            beat_timings[beat_cursor + n_beats].start
            if (beat_cursor + n_beats) < len(beat_timings)
            else total_duration
        )
        ch_dur = max(4.0, next_start - ch_start)

        proj_dir = out_root / f"ch_{ch_idx:02d}_{chapter.id}"
        proj_dir.mkdir(parents=True, exist_ok=True)
        hf_cfg = {"name": chapter.id, "entry": "index.html", "width": 1920, "height": 1080, "fps": 30}
        (proj_dir / "hyperframes.json").write_text(json.dumps(hf_cfg, indent=2) + "\n", encoding="utf-8")
        stage_ep8_media(proj_dir)

        cut_specs = CHAPTER_CUTS[ch_idx] if ch_idx < len(CHAPTER_CUTS) else []
        starts: list[float] = []
        for idx, spec in enumerate(cut_specs):
            bt = beat_timings[spec.beat_idx] if spec.beat_idx < len(beat_timings) else ch_timings[-1]
            if idx == 0:
                t = 0.0
            elif spec.anchor_phrase:
                t = word_time(bt, spec.anchor_phrase, ch_start=ch_start, fallback_frac=spec.fallback_frac)
            else:
                t = max(0.0, bt.start - ch_start)
            if starts and t < starts[-1] + 1.4:
                t = min(ch_dur - 1.0, starts[-1] + 1.4)
            starts.append(max(0.0, min(ch_dur - 0.8, t)))

        html_blocks: list[str] = []
        js_lines: list[str] = []
        for idx, spec in enumerate(cut_specs):
            t0 = starts[idx]
            t1 = starts[idx + 1] if idx + 1 < len(starts) else ch_dur
            h_block, j_lines = _render_cut_html_and_js(spec, t0, t1)
            html_blocks.append(h_block)
            js_lines.extend(j_lines)

        js_lines.append(build_caption_js(ch_timings, seg_start=ch_start))
        full_html = wrap_ep8_html(
            title=f"{episode.title} — {chapter.title}",
            duration_s=ch_dur,
            scenes_html="\n".join(html_blocks),
            timeline_js="\n".join(js_lines),
        )
        (proj_dir / "index.html").write_text(full_html, encoding="utf-8")

        specs.append(
            BespokeChapterSpec(
                chapter_index=ch_idx,
                chapter_id=chapter.id,
                title=chapter.title,
                project_dir=proj_dir,
                duration_s=ch_dur,
            )
        )
        beat_cursor += n_beats

    return specs


def collect_foley_events(
    episode: Episode,
    beat_timings: list[BeatTiming],
) -> list[tuple[float, str]]:
    """Return subtle word-synced documentary foley cues for Episode 8 V2."""
    del episode
    cues: list[tuple[float, str]] = []
    targets: list[tuple[int, str, str]] = [
        (0, "quill", "paper_turn"),
        (1, "notebook", "paper_turn"),
        (1, "dark room", "soft_thud"),
        (3, "barely slept", "soft_thud"),
        (5, "diaries", "paper_turn"),
        (7, "prism", "soft_chime"),
        (8, "drawer", "soft_thud"),
        (8, "Principia", "paper_turn"),
        (9, "chest", "soft_thud"),
        (10, "furnace", "soft_thud"),
        (12, "Tower", "soft_thud"),
        (13, "Newgate", "soft_thud"),
        (14, "report", "paper_turn"),
        (15, "apple", "soft_thud"),
        (17, "rocket", "soft_chime"),
    ]
    for b_idx, phrase, sfx in targets:
        if b_idx < len(beat_timings):
            t = word_time(beat_timings[b_idx], phrase, ch_start=0.0, fallback_frac=0.5)
            cues.append((round(t, 3), sfx))
    return cues
