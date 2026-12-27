from __future__ import annotations

import subprocess
from pathlib import Path

from PIL import Image

from src.artifacts import (
    render_editorial_stat_png,
    render_era_stamp_overlay_png,
    render_terminal_snippet_png,
    render_text_document_png,
)
from src.media import BeatMedia, sample_edge_bg_hex
from src.renderer import OV_H, OV_W, H, W, prepare_diagram_canvas, prepare_photo_canvas, render_documentary_video
from src.schema import (
    Beat,
    BeatTiming,
    EditorialStatSpec,
    Shot,
    TerminalSnippetSpec,
    TextDocumentSpec,
    ThumbnailSpec,
    WordTiming,
)
from src.thumbnail import THUMB_H, THUMB_W, build_thumbnail


def test_editorial_artifacts_render_cleanly(tmp_path: Path) -> None:
    doc_paper, is_light_p = render_text_document_png(
        TextDocumentSpec(
            theme="paper",
            header_lines=["From: torvalds@klaava.Helsinki.FI", "Subject: minix"],
            body_lines=["just a hobby, won't be big and professional like gnu"],
            highlight_substr="just a hobby",
        ),
        tmp_path / "doc_paper.png",
    )
    assert is_light_p is True
    assert Image.open(doc_paper).size == (OV_W, OV_H)

    doc_dark, is_light_d = render_text_document_png(
        TextDocumentSpec(theme="dark_terminal", body_lines=["global information tracker"]),
        tmp_path / "doc_dark.png",
    )
    assert is_light_d is False
    assert Image.open(doc_dark).size == (OV_W, OV_H)

    term = render_terminal_snippet_png(
        TerminalSnippetSpec(lines=["$ wc -l linux-0.01/*", "  10239 total"], accent_tokens=["10239"]),
        tmp_path / "term.png",
    )
    assert Image.open(term).size == (OV_W, OV_H)

    stat = render_editorial_stat_png(
        EditorialStatSpec(figure="30s → 3s", label="Hard limit", detail="April 2005"),
        tmp_path / "stat.png",
    )
    assert Image.open(stat).size == (OV_W, OV_H)

    era = render_era_stamp_overlay_png("APRIL 2005 · HELSINKI", tmp_path / "era.png")
    assert Image.open(era).size == (W, H)


def test_sub_beat_multishot_and_artifact_render_smoke(tmp_path: Path) -> None:
    photo_path = tmp_path / "portrait.jpg"
    Image.new("RGB", (1200, 900), (70, 95, 115)).save(photo_path, format="JPEG")

    diag_path = tmp_path / "diagram.png"
    diag_im = Image.new("RGB", (1000, 600), (247, 246, 242))
    Image.Image.paste(diag_im, Image.new("RGB", (600, 300), (30, 120, 115)), (200, 150))
    diag_im.save(diag_path, format="PNG")
    assert sample_edge_bg_hex(diag_path) == "#F7F6F2"

    prep_photo = prepare_photo_canvas(photo_path, tmp_path / "prep_photo.png", crop_y_pct=0.28, treatment="bw_archival")
    assert Image.open(prep_photo).size == (OV_W, OV_H)

    prep_diag = prepare_diagram_canvas(diag_path, tmp_path / "prep_diag.png", bg_hex="#F7F6F2")
    with Image.open(prep_diag) as pd:
        assert pd.size == (OV_W, OV_H)
        assert pd.getpixel((10, 10)) == (247, 246, 242)

    thumb = build_thumbnail(
        ThumbnailSpec(headline="BUILT IN 10 DAYS", subline="LINUX · GIT"),
        hero_image_path=photo_path,
        out_jpg=tmp_path / "thumb.jpg",
    )
    assert thumb.exists() and thumb.stat().st_size < 2 * 1024 * 1024
    assert Image.open(thumb).size == (THUMB_W, THUMB_H)

    wav = tmp_path / "audio.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "3.4", str(wav)],
        check=True,
    )
    beats = [
        Beat(
            id="b1",
            kind="editorial_stat",
            narration="April 2005 crisis note.",
            shots=[
                Shot(
                    id="s1",
                    kind="editorial_stat",
                    fraction=0.5,
                    stat=EditorialStatSpec(figure="APRIL 2005", label="Crisis"),
                ),
                Shot(
                    id="s2",
                    kind="portrait",
                    fraction=0.5,
                    treatment="bw_archival",
                    motion="reframe_tight",
                    era_stamp="APRIL 2005 · PORTLAND",
                ),
            ],
        ),
        Beat(
            id="b2",
            kind="text_document",
            narration="Testing paper doc and diagram.",
            shots=[
                Shot(
                    id="s3",
                    kind="text_document",
                    fraction=0.5,
                    attribution="comp.os.minix (1991)",
                    document=TextDocumentSpec(theme="paper", body_lines=["just a hobby"]),
                ),
                Shot(id="s4", kind="diagram", fraction=0.5, attribution="Sample Diagram"),
            ],
        ),
    ]
    timings = [
        BeatTiming(
            beat_id="b1",
            chapter_index=0,
            chapter_title="Hook",
            chapter_mood="tension",
            start=0.0,
            end=1.6,
            speech_start=0.0,
            speech_end=1.5,
            audio_path=str(wav),
            audio_source="tts",
            words=[WordTiming(text="April", start=0.1, end=0.6), WordTiming(text="2005.", start=0.6, end=1.4)],
        ),
        BeatTiming(
            beat_id="b2",
            chapter_index=1,
            chapter_title="Origins",
            chapter_mood="curious",
            start=1.6,
            end=3.2,
            speech_start=1.7,
            speech_end=3.0,
            audio_path=str(wav),
            audio_source="tts",
            words=[WordTiming(text="Just", start=1.7, end=2.2), WordTiming(text="hobby.", start=2.2, end=2.9)],
        ),
    ]
    shot_media = [
        [
            BeatMedia(kind="artifact", path=tmp_path / "a1", source="Editorial Artifact"),
            BeatMedia(kind="image", path=photo_path, source="Test", crop_y_pct=0.28),
        ],
        [
            BeatMedia(kind="artifact", path=tmp_path / "a2", source="Editorial Artifact"),
            BeatMedia(kind="image", path=diag_path, source="Test", is_diagram=True, bg_hex="#F7F6F2"),
        ],
    ]
    out_mp4 = render_documentary_video(
        beats=beats,
        beat_timings=timings,
        shot_media_by_beat=shot_media,
        master_audio_wav=wav,
        out_mp4=tmp_path / "doc.mp4",
        work_dir=tmp_path / "work",
    )
    assert out_mp4.exists() and out_mp4.stat().st_size > 15_000
    sub_content = (tmp_path / "work" / "subtitles.ass").read_text(encoding="utf-8")
    assert "SubtitleDark" in sub_content
    assert "CreditDark" in sub_content


def test_word_anchored_cuts_and_foley_events() -> None:
    from src.renderer import allocate_shot_spans, collect_foley_events

    beat = Beat(
        id="b_anchor",
        kind="editorial_stat",
        narration="By November 2017 five hundred supercomputers ran Linux.",
        shots=[
            Shot(
                id="sa",
                kind="editorial_stat",
                fraction=0.5,
                stat=EditorialStatSpec(figure="500 / 500"),
            ),
            Shot(
                id="sb",
                kind="terminal_snippet",
                fraction=0.5,
                anchor_phrase="five hundred",
                terminal=TerminalSnippetSpec(lines=["$ uname -a", "Linux TOP500"]),
            ),
        ],
    )
    bt = BeatTiming(
        beat_id="b_anchor",
        chapter_index=0,
        chapter_title="Scale",
        start=0.0,
        end=5.0,
        speech_start=0.0,
        speech_end=4.8,
        audio_path="a.wav",
        audio_source="tts",
        words=[
            WordTiming(text="By", start=0.1, end=0.3),
            WordTiming(text="November", start=0.3, end=0.8),
            WordTiming(text="2017", start=0.8, end=1.4),
            WordTiming(text="five", start=3.2, end=3.5),
            WordTiming(text="hundred", start=3.5, end=3.9),
            WordTiming(text="supercomputers", start=3.9, end=4.5),
        ],
    )
    spans = allocate_shot_spans(bt, beat.resolved_shots())
    # Must pre-lap cut cleanly ~70ms before "five" (3.20 -> 3.13), NOT naive 2.50!
    assert abs(spans[1][0] - 3.13) < 0.05
    foley = collect_foley_events([beat], [bt])
    kinds = [k for _, k in foley]
    assert "stat" in kinds
    assert kinds.count("tick") == 2


def test_cohesive_grade_lifts_black_floor() -> None:
    import numpy as np

    from src.renderer import _apply_treatment

    pure_black = Image.new("RGB", (64, 64), (0, 0, 0))
    graded = _apply_treatment(pure_black, "natural")
    center_px = np.asarray(graded)[32, 32]
    assert int(center_px.min()) >= 7  # lifted deep charcoal instead of dead digital zero

