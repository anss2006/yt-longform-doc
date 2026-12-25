from __future__ import annotations

import subprocess
from pathlib import Path

from PIL import Image

from src.media import BeatMedia, sample_edge_bg_hex
from src.renderer import H, W, prepare_diagram_canvas, prepare_photo_canvas, render_documentary_video
from src.schema import Beat, BeatTiming, ThumbnailSpec, WordTiming
from src.thumbnail import THUMB_H, THUMB_W, build_thumbnail


def test_diagram_fit_and_thumbnail_and_render_smoke(tmp_path: Path) -> None:
    # Synthetic portrait photo & light paper diagram
    photo_path = tmp_path / "portrait.jpg"
    Image.new("RGB", (1200, 900), (70, 95, 115)).save(photo_path, format="JPEG")

    diag_path = tmp_path / "diagram.png"
    diag_im = Image.new("RGB", (1000, 600), (247, 246, 242))
    Image.Image.paste(diag_im, Image.new("RGB", (600, 300), (30, 120, 115)), (200, 150))
    diag_im.save(diag_path, format="PNG")
    assert sample_edge_bg_hex(diag_path) == "#F7F6F2"

    prep_photo = prepare_photo_canvas(photo_path, tmp_path / "prep_photo.png", crop_y_pct=0.28)
    assert Image.open(prep_photo).size == (2304, 1296)

    prep_diag = prepare_diagram_canvas(diag_path, tmp_path / "prep_diag.png", bg_hex="#F7F6F2")
    with Image.open(prep_diag) as pd:
        assert pd.size == (W, H)
        assert pd.getpixel((10, 10)) == (247, 246, 242)

    thumb = build_thumbnail(
        ThumbnailSpec(headline="NO ONE LIKE HIM", subline="LINUX · GIT"),
        hero_image_path=photo_path,
        out_jpg=tmp_path / "thumb.jpg",
    )
    assert thumb.exists() and thumb.stat().st_size < 2 * 1024 * 1024
    assert Image.open(thumb).size == (THUMB_W, THUMB_H)

    # Render a tiny 2-beat 1080p MP4 end-to-end with FFmpeg + libass
    wav = tmp_path / "audio.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "2.6", str(wav)],
        check=True,
    )
    beats = [
        Beat(id="b1", kind="portrait", narration="Testing portrait beat.", motion="push_in"),
        Beat(id="b2", kind="diagram", narration="Testing diagram beat.", attribution="Sample Diagram"),
    ]
    timings = [
        BeatTiming(
            beat_id="b1",
            chapter_index=0,
            chapter_title="Test",
            start=0.0,
            end=1.2,
            speech_start=0.0,
            speech_end=1.1,
            audio_path=str(wav),
            audio_source="tts",
            words=[WordTiming(text="Testing", start=0.1, end=0.5), WordTiming(text="portrait.", start=0.5, end=1.0)],
        ),
        BeatTiming(
            beat_id="b2",
            chapter_index=0,
            chapter_title="Test",
            start=1.2,
            end=2.4,
            speech_start=1.3,
            speech_end=2.2,
            audio_path=str(wav),
            audio_source="tts",
            attribution="Sample Diagram · Open Docs",
            words=[WordTiming(text="Testing", start=1.3, end=1.7), WordTiming(text="diagram.", start=1.7, end=2.2)],
        ),
    ]
    media = [
        BeatMedia(kind="image", path=photo_path, source="Test", crop_y_pct=0.28),
        BeatMedia(kind="image", path=diag_path, source="Test", is_diagram=True, bg_hex="#F7F6F2"),
    ]
    out_mp4 = render_documentary_video(
        beats=beats,
        beat_timings=timings,
        beat_media=media,
        master_audio_wav=wav,
        out_mp4=tmp_path / "doc.mp4",
        work_dir=tmp_path / "work",
    )
    assert out_mp4.exists() and out_mp4.stat().st_size > 15_000
