from __future__ import annotations

from pathlib import Path

import numpy as np

from src.audio_mix import SAMPLE_RATE, generate_documentary_underscore
from src.schema import BeatTiming, WordTiming
from src.subtitles import build_subtitle_cues, hex_luminance, write_ass_subtitles


def test_underscore_gentle_and_finite() -> None:
    bed = generate_documentary_underscore(duration=2.0, seed=11)
    assert bed.shape == (SAMPLE_RATE * 2, 2)
    assert np.isfinite(bed).all()
    assert float(np.max(np.abs(bed))) <= 0.08
    assert float(np.std(bed)) > 0.0005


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
