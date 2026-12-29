from __future__ import annotations

from pathlib import Path

import numpy as np

from src.audio_mix import SAMPLE_RATE, generate_documentary_underscore
from src.schema import BeatTiming, WordTiming
from src.subtitles import build_subtitle_cues, hex_luminance, write_ass_subtitles


def test_underscore_gentle_and_finite() -> None:
    timings = [
        BeatTiming(
            beat_id="t1",
            chapter_index=0,
            chapter_title="Crisis",
            chapter_mood="tension",
            start=0.0,
            end=2.0,
            speech_start=0.1,
            speech_end=1.8,
            audio_path="a.wav",
            audio_source="tts",
        ),
        BeatTiming(
            beat_id="t2",
            chapter_index=1,
            chapter_title="Reveal",
            chapter_mood="resolve",
            start=2.0,
            end=4.5,
            speech_start=2.7,
            speech_end=4.2,
            silence_before_s=0.6,
            audio_path="b.wav",
            audio_source="tts",
        ),
    ]
    bed = generate_documentary_underscore(duration=4.5, seed=11, beat_timings=timings)
    assert bed.shape == (int(SAMPLE_RATE * 4.5), 2)
    assert np.isfinite(bed).all()
    assert float(np.max(np.abs(bed))) <= 0.20
    assert float(np.std(bed)) > 0.0005
    # Verify dramatic silence drop attenuates right before speech_start of t2.
    pre_drop = bed[int(2.45 * SAMPLE_RATE) : int(2.60 * SAMPLE_RATE)]
    active = bed[int(0.4 * SAMPLE_RATE) : int(1.4 * SAMPLE_RATE)]
    assert float(np.mean(np.abs(pre_drop))) < float(np.mean(np.abs(active))) * 0.25


def test_hex_luminance_distinguishes_light_diagram_bg() -> None:
    assert hex_luminance("#F7F6F2") > 200.0
    assert hex_luminance("#0E1014") < 30.0


def test_ass_subtitles_and_light_diagram_style(tmp_path: Path) -> None:
    words = [
        WordTiming(text="I'm", start=0.2, end=0.4),
        WordTiming(text="not", start=0.4, end=0.6),
        WordTiming(text="a", start=0.6, end=0.7),
        WordTiming(text="visionary.", start=0.7, end=1.2),
    ]
    timings = [
        BeatTiming(
            beat_id="q1",
            chapter_index=0,
            chapter_title="Hook",
            start=0.0,
            end=2.0,
            speech_start=0.2,
            speech_end=1.4,
            audio_path="x.wav",
            audio_source="clip",
            is_quote=True,
            quote_text="I'm not a visionary.",
            attribution="Linus Torvalds · TED (Feb 2016)",
            words=words,
        ),
        BeatTiming(
            beat_id="d1",
            chapter_index=0,
            chapter_title="Hook",
            start=2.0,
            end=4.0,
            speech_start=2.1,
            speech_end=3.5,
            audio_path="y.wav",
            audio_source="tts",
            attribution="Git graph · Wikimedia Commons",
            words=[WordTiming(text="Immutable", start=2.1, end=2.7), WordTiming(text="graph.", start=2.7, end=3.3)],
        ),
    ]
    cues = build_subtitle_cues(timings, light_bg_flags=[False, True])
    assert cues[0].text.startswith("“") and cues[0].text.endswith("”")
    assert cues[1].is_light_bg is True

    ass = write_ass_subtitles(timings, tmp_path / "subs.ass", light_bg_flags=[False, True])
    content = ass.read_text(encoding="utf-8")
    assert "EB Garamond 12" in content
    assert ",Subtitle," in content
    assert ",SubtitleDark," in content
    assert ",Credit," in content
    assert ",CreditDark," in content
    assert "Linus Torvalds" in content

def test_real_music_stem_loader_and_motion_html(tmp_path: Path) -> None:
    import soundfile as sf

    from src.motion import build_motion_html
    from src.schema import MotionGraphicItem, MotionGraphicSpec

    music_dir = tmp_path / "music"
    music_dir.mkdir()
    t = np.linspace(0.0, 1.0, SAMPLE_RATE, endpoint=False, dtype=np.float32)
    tone = np.stack([0.3 * np.sin(2.0 * np.pi * 220.0 * t), 0.3 * np.sin(2.0 * np.pi * 220.0 * t)], axis=1)
    sf.write(str(music_dir / "tension.wav"), tone, SAMPLE_RATE, subtype="PCM_16")

    timings = [
        BeatTiming(
            beat_id="m1",
            chapter_index=0,
            chapter_title="Act 1",
            chapter_mood="tension",
            start=0.0,
            end=1.5,
            speech_start=0.1,
            speech_end=1.3,
            audio_path="a.wav",
            audio_source="tts",
        )
    ]
    bed = generate_documentary_underscore(duration=1.5, beat_timings=timings, music_dir=music_dir)
    assert bed.shape == (int(SAMPLE_RATE * 1.5), 2)
    assert float(np.max(np.abs(bed))) > 0.01

    spec = MotionGraphicSpec(
        template="timeline",
        title="Ten Days of Git",
        subtitle="APRIL 2005",
        items=[MotionGraphicItem(label="APR 3", value="Day 1", detail="Coding begins")],
    )
    html_out = build_motion_html(spec)
    assert "window.__setFrame" in html_out
    assert "Ten Days of Git" in html_out


def test_v11_hyperframes_motion_and_annotated_scene(tmp_path: Path) -> None:
    from PIL import Image

    from src.hyperframes_motion import build_annotated_scene_html, render_annotated_scene_mp4
    from src.motion import build_motion_html
    from src.schema import MotionGraphicItem, MotionGraphicSpec

    for tpl in ("intel_desk", "doc_highlight", "data_cascade"):
        spec = MotionGraphicSpec(
            template=tpl,
            title="Milgram Lab Protocol",
            subtitle="YALE 1961",
            items=[
                MotionGraphicItem(
                    label="STEP 1",
                    value="65%",
                    detail="Please continue.",
                    numeric_value=65.0,
                    accent=True,
                    highlight_phrase="continue",
                ),
                MotionGraphicItem(label="STEP 2", value="450V", detail="Switch panel limit.", numeric_value=100.0),
            ],
        )
        doc = build_motion_html(spec)
        assert "window.__timelines" in doc
        assert "backOut" in doc
        assert "Math.sin(f * Math.PI)" not in doc
        assert "timeline-bar" not in doc
        assert "id=\"vignette\"" not in doc

    img = tmp_path / "scene.jpg"
    Image.new("RGB", (640, 360), (235, 229, 214)).save(img, format="JPEG", quality=92)
    ann_spec = MotionGraphicSpec(
        template="annotated_scene",
        title="NEW HAVEN, JULY 1961",
        subtitle="CHAPTER 01",
        items=[MotionGraphicItem(label="LOC", value="Yale", image_url=str(img))],
    )
    ann_html = build_motion_html(ann_spec)
    assert "data:image/jpeg;base64," in ann_html
    assert "#C91D2B" in ann_html
    assert "window.__timelines" in ann_html
    assert "https://" not in ann_html and "http://" not in ann_html

    doc2 = build_annotated_scene_html(img, label="NEW HAVEN, JULY 1961", variant="ink_ring", motion="reframe_tight")
    assert "ring-main" in doc2
    out_mp4 = tmp_path / "ann.mp4"
    render_annotated_scene_mp4(img, out_mp4, duration=1.0, work_dir=tmp_path, tag="t_ann", label="JULY 1961")
    assert out_mp4.exists() and out_mp4.stat().st_size > 2_000

