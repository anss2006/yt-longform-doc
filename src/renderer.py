from __future__ import annotations

import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance

from src.media import BeatMedia
from src.schema import Beat, BeatTiming
from src.subtitles import hex_luminance, write_ass_subtitles

W, H = 1920, 1080
FPS = 30
# Pre-oversampled working canvas for silky FFmpeg zoompan without excessive memory.
OV_W, OV_H = 2304, 1296


def _hex_to_rgb(hex_color: str, default: tuple[int, int, int] = (247, 246, 242)) -> tuple[int, int, int]:
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return default
    try:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except ValueError:
        return default


def _build_bottom_fade_png(out_png: Path) -> Path:
    """Create a subtle transparent-to-dark bottom gradient PNG solely for subtitle readability."""
    if out_png.exists():
        return out_png
    ys = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    # Completely untouched above 70% height; gentle dark fade at bottom 30% peaking at 0.52 alpha.
    alpha = np.clip((ys - 0.68) / 0.32, 0.0, 1.0) ** 1.45 * 0.52
    arr = np.zeros((H, W, 4), dtype=np.uint8)
    arr[:, :, 0] = 6
    arr[:, :, 1] = 8
    arr[:, :, 2] = 10
    arr[:, :, 3] = (alpha * 255.0).astype(np.uint8)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr, mode="RGBA").save(out_png, format="PNG")
    return out_png


def prepare_photo_canvas(
    src_path: Path,
    out_png: Path,
    crop_x_pct: float = 0.5,
    crop_y_pct: float = 0.36,
) -> Path:
    """Frame a real photo onto a 1.2x oversampled 16:9 canvas with clean natural tone.

    Landscape photos fill edge-to-edge; strongly vertical headshots preserve full head/shoulders
    over a dark softly blurred ambient copy instead of aggressively slicing the face.
    """
    with Image.open(src_path) as im:
        rgb = im.convert("RGB")
        rgb = ImageEnhance.Contrast(rgb).enhance(1.06)
        rgb = ImageEnhance.Color(rgb).enhance(1.02)
        iw, ih = rgb.size
        ratio = iw / float(max(1, ih))
        if ratio < 0.95:
            # Soft ambient full-bleed backdrop
            from PIL import ImageFilter

            bg_scale = max(OV_W / iw, OV_H / ih)
            bg_w, bg_h = int(math.ceil(iw * bg_scale)), int(math.ceil(ih * bg_scale))
            bg = rgb.resize((bg_w, bg_h), Image.Resampling.BILINEAR)
            bx, by = (bg_w - OV_W) // 2, (bg_h - OV_H) // 2
            bg = bg.crop((bx, by, bx + OV_W, by + OV_H)).filter(ImageFilter.GaussianBlur(radius=42))
            bg = ImageEnhance.Brightness(bg).enhance(0.32)
            # Crisp centered portrait preserving full head & shoulders
            fg_scale = (OV_H * 0.92) / float(ih)
            fw, fh = max(1, int(round(iw * fg_scale))), max(1, int(round(ih * fg_scale)))
            fg = rgb.resize((fw, fh), Image.Resampling.LANCZOS)
            bg.paste(fg, ((OV_W - fw) // 2, int((OV_H - fh) * 0.34)))
            cropped = bg
        else:
            scale = max(OV_W / iw, OV_H / ih)
            nw, nh = int(math.ceil(iw * scale)), int(math.ceil(ih * scale))
            resized = rgb.resize((nw, nh), Image.Resampling.LANCZOS)
            max_x = max(0, nw - OV_W)
            max_y = max(0, nh - OV_H)
            x0 = int(max_x * max(0.0, min(1.0, crop_x_pct)))
            y0 = int(max_y * max(0.0, min(1.0, crop_y_pct)))
            cropped = resized.crop((x0, y0, x0 + OV_W, y0 + OV_H))
        out_png.parent.mkdir(parents=True, exist_ok=True)
        cropped.save(out_png, format="PNG")
    return out_png


def prepare_diagram_canvas(
    src_path: Path,
    out_png: Path,
    bg_hex: str = "#F7F6F2",
) -> Path:
    """Contain-fit a technical diagram cleanly onto its natural edge/paper background color.

    Leaves generous bottom margin so bottom-center subtitles & bottom-left credit never cover labels.
    """
    bg_rgb = _hex_to_rgb(bg_hex)
    canvas = Image.new("RGB", (W, H), bg_rgb)
    with Image.open(src_path) as im:
        rgba = im.convert("RGBA")
        bg_layer = Image.new("RGBA", rgba.size, (*bg_rgb, 255))
        flat = Image.alpha_composite(bg_layer, rgba).convert("RGB")
        # Safe stage leaves clean paper breathing room around edges and clear subtitle band below.
        box_w, box_h = int(W * 0.90), int(H * 0.80)
        iw, ih = flat.size
        scale = min(box_w / iw, box_h / ih)
        nw, nh = max(1, int(round(iw * scale))), max(1, int(round(ih * scale)))
        resized = flat.resize((nw, nh), Image.Resampling.LANCZOS)
        x0 = (W - nw) // 2
        y0 = int((H * 0.86 - nh) / 2)
        canvas.paste(resized, (x0, max(24, y0)))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG")
    return out_png


def prepare_fallback_canvas(out_png: Path) -> Path:
    """Plain calm charcoal backdrop used only when zero media could be resolved."""
    if out_png.exists():
        return out_png
    img = Image.new("RGB", (W, H), (16, 18, 22))
    d = ImageDraw.Draw(img)
    # Very gentle radial warmth without flashy neon blobs.
    for r in range(600, 0, -40):
        shade = 16 + int((1.0 - r / 600.0) * 10)
        d.ellipse((W // 2 - r * 2, H // 2 - r, W // 2 + r * 2, H // 2 + r), fill=(shade, shade + 1, shade + 3))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png, format="PNG")
    return out_png


def _pick_motion(requested: str, beat_kind: str, idx: int) -> str:
    if requested != "auto":
        return requested
    if beat_kind == "diagram":
        return "static"
    cycle = ("push_in", "pan_right", "pull_out", "pan_left")
    return cycle[idx % len(cycle)]


def _zoompan_expr(motion: str, n_frames: int) -> tuple[str, str, str]:
    denom = max(1, n_frames - 1)
    if motion == "pull_out":
        z = f"1.07-0.07*(on/{denom})"
        x = "iw/2-(iw/zoom/2)"
        y = "ih*0.44-(ih/zoom/2)"
    elif motion == "pan_right":
        z = "1.08"
        x = f"(iw-iw/zoom)*(0.12+0.76*(on/{denom}))"
        y = "ih*0.44-(ih/zoom/2)"
    elif motion == "pan_left":
        z = "1.08"
        x = f"(iw-iw/zoom)*(0.88-0.76*(on/{denom}))"
        y = "ih*0.44-(ih/zoom/2)"
    elif motion == "static":
        z = "1.0"
        x = "0"
        y = "0"
    else:  # push_in (subtle slow documentary drift)
        z = f"1.0+0.07*(on/{denom})"
        x = "iw/2-(iw/zoom/2)"
        y = "ih*0.44-(ih/zoom/2)"
    return z, x, y


def _render_still_segment(
    img_png: Path,
    fade_png: Path,
    out_mp4: Path,
    duration: float,
    motion: str,
    apply_fade: bool,
) -> None:
    n_frames = max(1, int(round(duration * FPS)))
    exact_dur = n_frames / float(FPS)
    z, x, y = _zoompan_expr(motion, n_frames)

    if motion == "static":
        base_filter = f"[0:v]scale={W}:{H},fps={FPS},format=rgba"
    else:
        base_filter = (
            f"[0:v]zoompan=z='{z}':x='{x}':y='{y}':d={n_frames}:s={W}x{H}:fps={FPS},format=rgba"
        )

    cmd = ["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", str(img_png)]
    if apply_fade:
        cmd += [
            "-loop",
            "1",
            "-i",
            str(fade_png),
            "-filter_complex",
            f"{base_filter}[bg];[bg][1:v]overlay=0:0:shortest=1,setsar=1,format=yuv420p[v]",
            "-map",
            "[v]",
        ]
    else:
        cmd += [
            "-filter_complex",
            f"{base_filter},setsar=1,format=yuv420p[v]",
            "-map",
            "[v]",
        ]

    cmd += [
        "-t",
        f"{exact_dur:.4f}",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "19",
        "-r",
        str(FPS),
        "-video_track_timescale",
        "15360",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True)


def _render_video_segment(
    src_video: Path,
    fade_png: Path,
    out_mp4: Path,
    duration: float,
    start_s: float = 0.0,
    loop_if_short: bool = True,
) -> None:
    n_frames = max(1, int(round(duration * FPS)))
    exact_dur = n_frames / float(FPS)
    cmd = ["ffmpeg", "-y", "-v", "error"]
    if loop_if_short:
        cmd += ["-stream_loop", "-1"]
    if start_s > 0:
        cmd += ["-ss", f"{start_s:.3f}"]
    cmd += [
        "-i",
        str(src_video),
        "-loop",
        "1",
        "-i",
        str(fade_png),
        "-filter_complex",
        (
            f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,"
            f"crop={W}:{H},fps={FPS},format=rgba[bg];"
            f"[bg][1:v]overlay=0:0:shortest=1,setsar=1,format=yuv420p[v]"
        ),
        "-map",
        "[v]",
        "-t",
        f"{exact_dur:.4f}",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "19",
        "-r",
        str(FPS),
        "-video_track_timescale",
        "15360",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True)


def _escape_ffmpeg_filter_path(path: Path) -> str:
    return str(path.resolve()).replace("\\", "/").replace(":", r"\:").replace("'", r"\'")


def render_documentary_video(
    beats: list[Beat],
    beat_timings: list[BeatTiming],
    beat_media: list[BeatMedia | None],
    master_audio_wav: Path,
    out_mp4: Path,
    work_dir: Path,
) -> Path:
    """Render full 16:9 1080p30 documentary natively via FFmpeg segments + libass subtitles."""
    seg_dir = work_dir / "segments"
    prep_dir = work_dir / "prepared"
    seg_dir.mkdir(parents=True, exist_ok=True)
    prep_dir.mkdir(parents=True, exist_ok=True)

    fade_png = _build_bottom_fade_png(prep_dir / "bottom_fade.png")
    fallback_png = prepare_fallback_canvas(prep_dir / "fallback_bg.png")

    seg_paths: list[Path] = []
    light_bg_flags: list[bool] = []
    n_beats = len(beats)

    for idx, (beat, bt, sm) in enumerate(zip(beats, beat_timings, beat_media, strict=True)):
        seg_dur = max(0.2, bt.end - bt.start)
        seg_mp4 = seg_dir / f"seg_{idx:03d}.mp4"
        is_light_diagram = False

        if sm is not None and sm.kind == "video" and sm.path.exists():
            is_clip = bt.audio_source == "clip"
            _render_video_segment(
                src_video=sm.path,
                fade_png=fade_png,
                out_mp4=seg_mp4,
                duration=seg_dur,
                start_s=sm.start_s,
                loop_if_short=not is_clip,
            )
        elif sm is not None and sm.kind == "image" and sm.path.exists():
            prep_png = prep_dir / f"beat_{idx:03d}.png"
            if sm.is_diagram:
                bg_hex = sm.bg_hex or "#F7F6F2"
                is_light_diagram = hex_luminance(bg_hex) >= 155.0
                prepare_diagram_canvas(sm.path, prep_png, bg_hex=bg_hex)
                motion = _pick_motion(beat.motion, "diagram", idx)
                _render_still_segment(
                    prep_png, fade_png, seg_mp4, duration=seg_dur, motion=motion, apply_fade=not is_light_diagram
                )
            else:
                prepare_photo_canvas(sm.path, prep_png, crop_x_pct=sm.crop_x_pct, crop_y_pct=sm.crop_y_pct)
                motion = _pick_motion(beat.motion, beat.kind, idx)
                _render_still_segment(prep_png, fade_png, seg_mp4, duration=seg_dur, motion=motion, apply_fade=True)
        else:
            _render_still_segment(fallback_png, fade_png, seg_mp4, duration=seg_dur, motion="static", apply_fade=True)

        seg_paths.append(seg_mp4)
        light_bg_flags.append(is_light_diagram)
        if (idx + 1) % 5 == 0 or idx == 0 or idx == n_beats - 1:
            print(f"[render] Segment {idx + 1}/{n_beats} ({beat.id}, {seg_dur:.2f}s)", flush=True)

    concat_txt = work_dir / "concat.txt"
    concat_lines = [
        f"file '{str(p.resolve()).replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}'"
        for p in seg_paths
    ]
    concat_txt.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")

    stitched_mp4 = work_dir / "stitched_silent.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_txt),
            "-c",
            "copy",
            str(stitched_mp4),
        ],
        check=True,
    )

    ass_path = write_ass_subtitles(beat_timings, work_dir / "subtitles.ass", light_bg_flags=light_bg_flags)
    escaped_ass = _escape_ffmpeg_filter_path(ass_path)

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(stitched_mp4),
            "-i",
            str(master_audio_wav),
            "-vf",
            f"ass='{escaped_ass}'",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-profile:v",
            "high",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-shortest",
            "-movflags",
            "+faststart",
            str(out_mp4),
        ],
        check=True,
    )
    return out_mp4
