from __future__ import annotations

import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from src.artifacts import (
    render_editorial_stat_layers,
    render_era_stamp_overlay_png,
    render_terminal_line_layers,
    render_text_document_layers,
)
from src.hyperframes_motion import (
    get_hyperframes_stats,
    render_annotated_scene_mp4,
    reset_hyperframes_stats,
)
from src.media import BeatMedia
from src.motion import render_motion_graphic_mp4
from src.schema import Beat, BeatTiming, EditorialStatSpec, Shot, TreatmentStyle
from src.subtitles import hex_luminance, write_ass_subtitles

W, H = 1920, 1080
FPS = 30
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
    alpha = np.clip((ys - 0.66) / 0.34, 0.0, 1.0) ** 1.4 * 0.56
    arr = np.zeros((H, W, 4), dtype=np.uint8)
    arr[:, :, 0] = 6
    arr[:, :, 1] = 8
    arr[:, :, 2] = 10
    arr[:, :, 3] = (alpha * 255.0).astype(np.uint8)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr, mode="RGBA").save(out_png, format="PNG")
    return out_png


def _apply_optical_vignette(arr: np.ndarray, strength: float = 0.16) -> np.ndarray:
    """Subtle lens edge falloff unifying mixed archival photos into one cohesive filmic frame."""
    h, w, _ = arr.shape
    yy = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    r2 = np.clip(xx * xx * 0.72 + yy * yy * 0.90, 0.0, 1.5)
    mask = 1.0 - np.clip((r2 - 0.25) / 1.25, 0.0, 1.0) ** 1.45 * strength
    return arr * mask[:, :, None]


def _apply_treatment(rgb: Image.Image, treatment: TreatmentStyle) -> Image.Image:
    """Cohesive 'Correct -> Match -> Look' grade: lifted blacks (10..246), muted palette, soft lens vignette."""
    if treatment == "bw_archival":
        gray = ImageOps.grayscale(rgb)
        gray = ImageEnhance.Contrast(gray).enhance(1.16)
        arr = np.asarray(gray, dtype=np.float32)
        # Film silver-gelatin lifted black curve (12..242) with slight warm archival undertone.
        arr = 12.0 + (arr / 255.0) * 230.0
        out = np.stack([arr * 1.01, arr * 1.00, arr * 0.96], axis=2)
    elif treatment == "muted_warm":
        graded = ImageEnhance.Color(rgb).enhance(0.70)
        graded = ImageEnhance.Contrast(graded).enhance(1.08)
        arr = np.asarray(graded, dtype=np.float32)
        arr = 10.0 + (arr / 255.0) * 235.0
        out = np.stack([arr[:, :, 0] * 1.02, arr[:, :, 1] * 1.00, arr[:, :, 2] * 0.95], axis=2)
    else:
        graded = ImageEnhance.Color(rgb).enhance(0.86)
        graded = ImageEnhance.Contrast(graded).enhance(1.07)
        arr = np.asarray(graded, dtype=np.float32)
        # Shared subtle lifted shadow floor unifies cameras from 2004-2025 into one visual world.
        arr = 9.0 + (arr / 255.0) * 238.0
        out = np.stack([arr[:, :, 0] * 1.01, arr[:, :, 1] * 1.00, arr[:, :, 2] * 0.98], axis=2)
    out = _apply_optical_vignette(out, strength=0.17)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), mode="RGB")


def prepare_photo_canvas(
    src_path: Path,
    out_png: Path,
    crop_x_pct: float = 0.5,
    crop_y_pct: float = 0.34,
    treatment: TreatmentStyle = "natural",
) -> Path:
    """Frame a real photo onto a 1.2x oversampled 16:9 canvas with cohesive film grading."""
    with Image.open(src_path) as im:
        rgb = _apply_treatment(im.convert("RGB"), treatment)
        iw, ih = rgb.size
        ratio = iw / float(max(1, ih))
        if ratio < 0.95:
            bg_scale = max(OV_W / iw, OV_H / ih)
            bg_w, bg_h = int(math.ceil(iw * bg_scale)), int(math.ceil(ih * bg_scale))
            bg = rgb.resize((bg_w, bg_h), Image.Resampling.BILINEAR)
            bx, by = (bg_w - OV_W) // 2, (bg_h - OV_H) // 2
            bg = bg.crop((bx, by, bx + OV_W, by + OV_H)).filter(ImageFilter.GaussianBlur(radius=42))
            bg = ImageEnhance.Brightness(bg).enhance(0.28)
            fg_scale = (OV_H * 0.92) / float(ih)
            fw, fh = max(1, int(round(iw * fg_scale))), max(1, int(round(ih * fg_scale)))
            fg = rgb.resize((fw, fh), Image.Resampling.LANCZOS)
            bg.paste(fg, ((OV_W - fw) // 2, int((OV_H - fh) * 0.32)))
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
    """Contain-fit a technical diagram cleanly onto its natural edge/paper background color."""
    bg_rgb = _hex_to_rgb(bg_hex)
    canvas = Image.new("RGB", (OV_W, OV_H), bg_rgb)
    with Image.open(src_path) as im:
        rgba = im.convert("RGBA")
        bg_layer = Image.new("RGBA", rgba.size, (*bg_rgb, 255))
        flat = Image.alpha_composite(bg_layer, rgba).convert("RGB")
        box_w, box_h = int(OV_W * 0.89), int(OV_H * 0.79)
        iw, ih = flat.size
        scale = min(box_w / iw, box_h / ih)
        nw, nh = max(1, int(round(iw * scale))), max(1, int(round(ih * scale)))
        resized = flat.resize((nw, nh), Image.Resampling.LANCZOS)
        x0 = (OV_W - nw) // 2
        y0 = int((OV_H * 0.85 - nh) / 2)
        canvas.paste(resized, (x0, max(28, y0)))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG")
    return out_png


def prepare_fallback_canvas(out_png: Path) -> Path:
    """Plain calm charcoal backdrop used only when zero media could be resolved."""
    if out_png.exists():
        return out_png
    img = Image.new("RGB", (OV_W, OV_H), (14, 16, 20))
    d = ImageDraw.Draw(img)
    for r in range(700, 0, -45):
        shade = 14 + int((1.0 - r / 700.0) * 10)
        d.ellipse(
            (OV_W // 2 - r * 2, OV_H // 2 - r, OV_W // 2 + r * 2, OV_H // 2 + r),
            fill=(shade, shade + 1, shade + 3),
        )
    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png, format="PNG")
    return out_png


def _pick_motion(requested: str, shot_kind: str, idx: int) -> str:
    if requested != "auto":
        return requested
    if shot_kind in {"diagram", "editorial_stat", "terminal_snippet", "text_document"}:
        return "push_in"
    cycle = ("push_in", "pan_right", "reframe_tight", "pull_out", "pan_left")
    return cycle[idx % len(cycle)]


def _zoompan_expr(motion: str, n_frames: int, gentle: bool = False) -> tuple[str, str, str]:
    denom = max(1, n_frames - 1)
    eased = f"(0.5-0.5*cos(PI*on/{denom}))"
    amt = 0.042 if gentle else 0.105
    if motion == "pull_out":
        z = f"{1.0 + amt:.3f}-{amt:.3f}*{eased}"
        x = "iw/2-(iw/zoom/2)"
        y = "ih*0.44-(ih/zoom/2)"
    elif motion == "pan_right":
        z = f"{1.0 + amt:.3f}"
        x = f"(iw-iw/zoom)*(0.12+0.76*{eased})"
        y = "ih*0.44-(ih/zoom/2)"
    elif motion == "pan_left":
        z = f"{1.0 + amt:.3f}"
        x = f"(iw-iw/zoom)*(0.88-0.76*{eased})"
        y = "ih*0.44-(ih/zoom/2)"
    elif motion == "reframe_tight":
        z = f"1.14+0.08*{eased}"
        x = "iw/2-(iw/zoom/2)"
        y = "ih*0.36-(ih/zoom/2)"
    elif motion == "static":
        z = "1.0"
        x = "0"
        y = "0"
    else:
        z = f"1.0+{amt:.3f}*{eased}"
        x = "iw/2-(iw/zoom/2)"
        y = "ih*0.44-(ih/zoom/2)"
    return z, x, y


def _transition_filters(duration: float, dip_in: bool, dip_out: bool) -> str:
    parts: list[str] = []
    if dip_in and duration >= 0.6:
        parts.append("fade=t=in:st=0:d=0.22")
    if dip_out and duration >= 0.6:
        parts.append(f"fade=t=out:st={max(0.05, duration - 0.22):.3f}:d=0.22")
    return ("," + ",".join(parts)) if parts else ""


def _norm_word(token: str) -> str:
    return "".join(ch for ch in token.lower() if ch.isalnum())


def allocate_shot_spans(beat_timing: BeatTiming, shots: list[Shot]) -> list[tuple[float, float]]:
    """Anchor shot cuts to exact spoken Whisper keyword timestamps (pre-lapped 70ms like human editors).

    Falls back smoothly to Shot.fraction weights when no anchor_phrase matches inside beat_timing.words.
    """
    beat_start, beat_end = beat_timing.start, beat_timing.end
    total = max(0.3, beat_end - beat_start)
    if len(shots) == 1:
        return [(beat_start, beat_end)]

    # Start with fractional baseline boundaries.
    weights = [max(0.1, float(s.fraction)) for s in shots]
    w_sum = sum(weights)
    bounds = [beat_start]
    cur = beat_start
    for idx, w in enumerate(weights[:-1]):
        cur = min(beat_end - 0.3 * (len(shots) - 1 - idx), cur + max(0.6, total * (w / w_sum)))
        bounds.append(cur)
    bounds.append(beat_end)

    # Override interior boundaries wherever anchor_phrase matches sequentially in Whisper word timings.
    words = beat_timing.words
    if words:
        norm_words = [_norm_word(w.text) for w in words]
        last_w_idx = 0
        for s_idx in range(1, len(shots)):
            phrase = shots[s_idx].anchor_phrase.strip()
            if not phrase:
                continue
            target = [_norm_word(t) for t in phrase.split() if _norm_word(t)]
            if not target:
                continue
            matched_idx = -1
            for wi in range(last_w_idx, len(norm_words) - len(target) + 1):
                if all(
                    norm_words[wi + k] == target[k]
                    or (len(target[k]) >= 4 and norm_words[wi + k].startswith(target[k][:4]))
                    for k in range(len(target))
                ):
                    matched_idx = wi
                    break
            if matched_idx != -1:
                pre_lap = max(bounds[s_idx - 1] + 0.85, words[matched_idx].start - 0.07)
                max_pos = beat_end - 0.85 * (len(shots) - s_idx)
                if pre_lap < max_pos:
                    bounds[s_idx] = pre_lap
                    last_w_idx = matched_idx + 1

    # Guarantee strictly monotonic spans.
    for i in range(1, len(bounds) - 1):
        bounds[i] = max(bounds[i - 1] + 0.5, min(bounds[i + 1] - 0.5, bounds[i]))
    return [(bounds[i], bounds[i + 1]) for i in range(len(shots))]


def collect_foley_events(beats: list[Beat], beat_timings: list[BeatTiming]) -> list[tuple[float, str]]:
    """Compute cinematic documentary SFX timestamps synced to camera glides, highlights, stamps, and reveals."""
    events: list[tuple[float, str]] = []
    for beat, bt in zip(beats, beat_timings, strict=True):
        if bt.silence_before_s >= 0.25:
            events.append((max(0.05, bt.speech_start - 0.04), "sub_boom"))
        shots = beat.resolved_shots()
        spans = allocate_shot_spans(bt, shots)
        for _s_idx, (shot, (st_s, en_s)) in enumerate(zip(shots, spans, strict=True)):
            dur = max(0.25, en_s - st_s)
            if shot.kind == "motion_graphic" and shot.motion_graphic is not None:
                mg = shot.motion_graphic
                if mg.template == "doc_highlight":
                    events.append((st_s + 0.08, "paper"))
                elif mg.template == "data_cascade":
                    events.append((st_s + min(dur * 0.68, max(0.6, dur - 1.1)), "sub_boom"))
            elif shot.kind == "text_document" and shot.document is not None:
                events.append((st_s + 0.04, "paper"))
            elif shot.kind == "terminal_snippet" and shot.terminal is not None:
                non_empty = [ln for ln in shot.terminal.lines if ln.strip()]
                if non_empty:
                    step_s = min(0.85, max(0.28, (dur - 0.65) / max(1, len(non_empty))))
                    for k in range(min(6, len(non_empty))):
                        events.append((st_s + 0.14 + k * step_s, "tick"))
            elif shot.kind == "editorial_stat" and shot.stat is not None:
                events.append((st_s + 0.02, "stat"))
    return events


def _encode_ffmpeg(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)


def _common_x264_args(exact_dur: float, out_mp4: Path) -> list[str]:
    return [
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


def _crop_alpha_bbox(png_path: Path, out_path: Path) -> tuple[Path, int, int, int, int] | None:
    """Crop an RGBA overlay PNG tightly to its non-transparent bounding box for fast per-frame geq wipes."""
    with Image.open(png_path) as im:
        rgba = im.convert("RGBA")
        bbox = rgba.getbbox()
        if not bbox:
            return None
        x0, y0, x1, y1 = bbox
        rgba.crop(bbox).save(out_path, format="PNG")
        return out_path, x0, y0, x1 - x0, y1 - y0


def _render_animated_document_segment(
    shot: Shot,
    prep_dir: Path,
    tag: str,
    fade_png: Path,
    out_mp4: Path,
    duration: float,
    era_overlay_png: Path | None,
    dip_in: bool,
    dip_out: bool,
) -> bool:
    """Render primary-source document with smooth feathered left-to-right marker sweep over sharp ink."""
    assert shot.document is not None
    n_frames = max(1, int(round(duration * FPS)))
    exact_dur = n_frames / float(FPS)
    base_p, hl_p, txt_p, is_light, _sx0, _sx1 = render_text_document_layers(
        shot.document, prep_dir, tag, width=W, height=H
    )
    hl_box = _crop_alpha_bbox(hl_p, prep_dir / f"{tag}_hl_box.png")
    t_start = min(0.55, exact_dur * 0.18)
    t_sweep = min(1.05, max(0.45, exact_dur * 0.34))

    cmd = ["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", str(base_p)]
    chains = [f"[0:v]fps={FPS},format=rgba[b]"]
    cur = "b"
    in_idx = 1

    if hl_box is not None:
        box_p, bx0, by0, bw, _bh = hl_box
        cmd += ["-loop", "1", "-i", str(box_p)]
        # Fast feathered alpha wipe ONLY over the tiny cropped marker strip (~50x faster than full-frame geq).
        sweep_expr = f"({bw + 18}*(0.5-0.5*cos(PI*clip((T-{t_start:.2f})/{t_sweep:.2f},0,1))))"
        alpha_expr = f"alpha(X,Y)*clip(({sweep_expr}-X)/18,0,1)"
        chains.append(
            f"[{in_idx}:v]fps={FPS},format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='{alpha_expr}'[hl]"
        )
        chains.append(f"[{cur}][hl]overlay={bx0}:{by0}:shortest=1[bh]")
        cur = "bh"
        in_idx += 1

    cmd += ["-loop", "1", "-i", str(txt_p)]
    chains.append(f"[{in_idx}:v]fps={FPS},format=rgba[tx]")
    chains.append(f"[{cur}][tx]overlay=0:0:shortest=1[doc]")
    cur = "doc"
    in_idx += 1

    if not is_light:
        cmd += ["-loop", "1", "-i", str(fade_png)]
        chains.append(f"[{cur}][{in_idx}:v]overlay=0:0:shortest=1[d{in_idx}]")
        cur = f"d{in_idx}"
        in_idx += 1
    if era_overlay_png is not None and era_overlay_png.exists() and exact_dur >= 1.4:
        cmd += ["-loop", "1", "-i", str(era_overlay_png)]
        hold_end = min(exact_dur - 0.45, 2.75)
        chains.append(
            f"[{in_idx}:v]format=rgba,fade=t=in:st=0.18:d=0.32:alpha=1,"
            f"fade=t=out:st={max(0.6, hold_end):.3f}:d=0.40:alpha=1[era{in_idx}]"
        )
        chains.append(f"[{cur}][era{in_idx}]overlay=0:0:shortest=1[d{in_idx}]")
        cur = f"d{in_idx}"
    eased = f"(0.5-0.5*cos(PI*on/{max(1, n_frames - 1)}))"
    t_fx = _transition_filters(exact_dur, dip_in=dip_in, dip_out=dip_out)
    chains.append(
        f"[{cur}]zoompan=z='1.0+0.032*{eased}':x='iw/2-(iw/zoom/2)':y='ih*0.44-(ih/zoom/2)':"
        f"d=1:s={W}x{H}:fps={FPS},setsar=1,format=yuv420p{t_fx}[v]"
    )
    cmd += ["-filter_complex", ";".join(chains), *_common_x264_args(exact_dur, out_mp4)]
    _encode_ffmpeg(cmd)
    return is_light


def _render_animated_terminal_segment(
    shot: Shot,
    prep_dir: Path,
    tag: str,
    fade_png: Path,
    out_mp4: Path,
    duration: float,
    era_overlay_png: Path | None,
    dip_in: bool,
    dip_out: bool,
) -> None:
    """Render chrome-free monospace console with progressive narration-synced line-by-line reveals."""
    assert shot.terminal is not None
    n_frames = max(1, int(round(duration * FPS)))
    exact_dur = n_frames / float(FPS)
    bg_p, line_ps = render_terminal_line_layers(shot.terminal, prep_dir, tag, width=W, height=H)
    cmd = ["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", str(bg_p)]
    chains = [f"[0:v]fps={FPS},format=rgba[s0]"]
    cur = "s0"
    in_idx = 1
    n_lines = max(1, len(line_ps))
    step_s = min(0.85, max(0.28, (exact_dur - 0.65) / n_lines))

    for k, lp in enumerate(line_ps):
        cmd += ["-loop", "1", "-i", str(lp)]
        st = 0.14 + k * step_s
        chains.append(f"[{in_idx}:v]fps={FPS},format=rgba,fade=t=in:st={st:.2f}:d=0.14:alpha=1[ln{in_idx}]")
        chains.append(f"[{cur}][ln{in_idx}]overlay=0:0:shortest=1[s{in_idx}]")
        cur = f"s{in_idx}"
        in_idx += 1

    cmd += ["-loop", "1", "-i", str(fade_png)]
    chains.append(f"[{cur}][{in_idx}:v]overlay=0:0:shortest=1[s{in_idx}]")
    cur = f"s{in_idx}"
    in_idx += 1

    if era_overlay_png is not None and era_overlay_png.exists() and exact_dur >= 1.4:
        cmd += ["-loop", "1", "-i", str(era_overlay_png)]
        hold_end = min(exact_dur - 0.45, 2.75)
        chains.append(
            f"[{in_idx}:v]format=rgba,fade=t=in:st=0.18:d=0.32:alpha=1,"
            f"fade=t=out:st={max(0.6, hold_end):.3f}:d=0.40:alpha=1[era{in_idx}]"
        )
        chains.append(f"[{cur}][era{in_idx}]overlay=0:0:shortest=1[s{in_idx}]")
        cur = f"s{in_idx}"

    t_fx = _transition_filters(exact_dur, dip_in=dip_in, dip_out=dip_out)
    chains.append(f"[{cur}]setsar=1,format=yuv420p{t_fx}[v]")
    cmd += ["-filter_complex", ";".join(chains), *_common_x264_args(exact_dur, out_mp4)]
    _encode_ffmpeg(cmd)


def _render_animated_stat_segment(
    shot: Shot,
    prep_dir: Path,
    tag: str,
    fade_png: Path,
    out_mp4: Path,
    duration: float,
    dip_in: bool,
    dip_out: bool,
) -> None:
    """Render stark obsidian stat frame with subtle fade-in and center-outward gold hairline wipe."""
    assert shot.stat is not None
    n_frames = max(1, int(round(duration * FPS)))
    exact_dur = n_frames / float(FPS)
    bg_p, tx_p, rl_p = render_editorial_stat_layers(shot.stat, prep_dir, tag, width=W, height=H)
    rl_box = _crop_alpha_bbox(rl_p, prep_dir / f"{tag}_rl_box.png")

    cmd = ["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", str(bg_p)]
    chains = [f"[0:v]fps={FPS},format=rgba[b]"]
    cur = "b"
    in_idx = 1

    if rl_box is not None:
        rbox_p, rx0, ry0, rw, _rh = rl_box
        cmd += ["-loop", "1", "-i", str(rbox_p)]
        half = max(1.0, rw * 0.5)
        span_expr = f"({half + 4:.1f}*(0.5-0.5*cos(PI*clip((T-0.12)/0.38,0,1))))"
        alpha_expr = f"alpha(X,Y)*clip(({span_expr}-abs(X-{half:.1f}))/6,0,1)"
        chains.append(
            f"[{in_idx}:v]fps={FPS},format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='{alpha_expr}'[rl]"
        )
        chains.append(f"[{cur}][rl]overlay={rx0}:{ry0}:shortest=1[br]")
        cur = "br"
        in_idx += 1

    cmd += ["-loop", "1", "-i", str(tx_p), "-loop", "1", "-i", str(fade_png)]
    chains.append(f"[{in_idx}:v]fps={FPS},format=rgba,fade=t=in:st=0.04:d=0.26:alpha=1[tx]")
    chains.append(f"[{cur}][tx]overlay=0:0:shortest=1[brt]")
    chains.append(f"[brt][{in_idx + 1}:v]overlay=0:0:shortest=1[sf]")

    eased = f"(0.5-0.5*cos(PI*on/{max(1, n_frames - 1)}))"
    t_fx = _transition_filters(exact_dur, dip_in=dip_in, dip_out=dip_out)
    chains.append(
        f"[sf]zoompan=z='1.0+0.036*{eased}':x='iw/2-(iw/zoom/2)':y='ih*0.43-(ih/zoom/2)':"
        f"d=1:s={W}x{H}:fps={FPS},setsar=1,format=yuv420p{t_fx}[v]"
    )
    cmd += ["-filter_complex", ";".join(chains), *_common_x264_args(exact_dur, out_mp4)]
    _encode_ffmpeg(cmd)


def _render_still_segment(
    img_png: Path,
    fade_png: Path,
    out_mp4: Path,
    duration: float,
    motion: str,
    apply_fade: bool,
    gentle_motion: bool = False,
    era_overlay_png: Path | None = None,
    dip_in: bool = False,
    dip_out: bool = False,
) -> None:
    n_frames = max(1, int(round(duration * FPS)))
    exact_dur = n_frames / float(FPS)
    z, x, y = _zoompan_expr(motion, n_frames, gentle=gentle_motion)

    if motion == "static":
        base_filter = f"[0:v]scale={W}:{H},fps={FPS},format=rgba"
    else:
        base_filter = f"[0:v]zoompan=z='{z}':x='{x}':y='{y}':d={n_frames}:s={W}x{H}:fps={FPS},format=rgba"

    cmd = ["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", str(img_png)]
    chains = [f"{base_filter}[s0]"]
    cur_label = "s0"
    in_idx = 1

    if apply_fade:
        cmd += ["-loop", "1", "-i", str(fade_png)]
        chains.append(f"[{cur_label}][{in_idx}:v]overlay=0:0:shortest=1[s{in_idx}]")
        cur_label = f"s{in_idx}"
        in_idx += 1

    if era_overlay_png is not None and era_overlay_png.exists() and exact_dur >= 1.4:
        cmd += ["-loop", "1", "-i", str(era_overlay_png)]
        hold_end = min(exact_dur - 0.45, 2.75)
        chains.append(
            f"[{in_idx}:v]format=rgba,fade=t=in:st=0.18:d=0.32:alpha=1,"
            f"fade=t=out:st={max(0.6, hold_end):.3f}:d=0.40:alpha=1[era{in_idx}]"
        )
        chains.append(f"[{cur_label}][era{in_idx}]overlay=0:0:shortest=1[s{in_idx}]")
        cur_label = f"s{in_idx}"

    t_fx = _transition_filters(exact_dur, dip_in=dip_in, dip_out=dip_out)
    chains.append(f"[{cur_label}]setsar=1,format=yuv420p{t_fx}[v]")
    cmd += ["-filter_complex", ";".join(chains), *_common_x264_args(exact_dur, out_mp4)]
    _encode_ffmpeg(cmd)


def _render_video_segment(
    src_video: Path,
    fade_png: Path,
    out_mp4: Path,
    duration: float,
    start_s: float = 0.0,
    loop_if_short: bool = True,
    treatment: TreatmentStyle = "natural",
    era_overlay_png: Path | None = None,
    dip_in: bool = False,
    dip_out: bool = False,
    video_crop_box: tuple[float, float, float, float] | None = None,
    apply_fade: bool = True,
    apply_vignette: bool = True,
    preserve_colors: bool = False,
) -> None:
    """Render video segment with optional multi-cam close-up crop, subtle cohesive grade, and vignette."""
    n_frames = max(1, int(round(duration * FPS)))
    exact_dur = n_frames / float(FPS)
    crop_fx = ""
    if video_crop_box is not None:
        cx, cy, cw, ch = video_crop_box
        crop_fx = f"crop=iw*{cw:.4f}:ih*{ch:.4f}:iw*{cx:.4f}:ih*{cy:.4f},"
    if preserve_colors:
        grade = ""
    elif treatment == "bw_archival":
        grade = ",hue=s=0,eq=contrast=1.14:brightness=0.01"
    elif treatment == "muted_warm":
        grade = ",hue=s=0.76,eq=contrast=1.06"
    else:
        grade = ",eq=contrast=1.05:saturation=0.92"
    vignette = ",vignette=angle=PI/5" if apply_vignette else ""

    cmd = ["ffmpeg", "-y", "-v", "error"]
    if loop_if_short:
        cmd += ["-stream_loop", "-1"]
    if start_s > 0:
        cmd += ["-ss", f"{start_s:.3f}"]
    cmd += ["-i", str(src_video)]
    chains = [
        f"[0:v]{crop_fx}scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
        f"fps={FPS}{grade}{vignette},format=rgba[bg]",
    ]
    cur_label = "bg"
    in_idx = 1
    if apply_fade:
        cmd += ["-loop", "1", "-i", str(fade_png)]
        chains.append(f"[{cur_label}][{in_idx}:v]overlay=0:0:shortest=1[s{in_idx}]")
        cur_label = f"s{in_idx}"
        in_idx += 1
    if era_overlay_png is not None and era_overlay_png.exists() and exact_dur >= 1.4:
        cmd += ["-loop", "1", "-i", str(era_overlay_png)]
        hold_end = min(exact_dur - 0.45, 2.75)
        chains.append(
            f"[{in_idx}:v]format=rgba,fade=t=in:st=0.18:d=0.32:alpha=1,"
            f"fade=t=out:st={max(0.6, hold_end):.3f}:d=0.40:alpha=1[era{in_idx}]"
        )
        chains.append(f"[{cur_label}][era{in_idx}]overlay=0:0:shortest=1[s{in_idx}]")
        cur_label = f"s{in_idx}"
    t_fx = _transition_filters(exact_dur, dip_in=dip_in, dip_out=dip_out)
    chains.append(f"[{cur_label}]setsar=1,format=yuv420p{t_fx}[v]")
    cmd += ["-filter_complex", ";".join(chains), *_common_x264_args(exact_dur, out_mp4)]
    _encode_ffmpeg(cmd)


def _escape_ffmpeg_filter_path(path: Path) -> str:
    return str(path.resolve()).replace("\\", "/").replace(":", r"\:").replace("'", r"\'")


def render_documentary_video(
    beats: list[Beat],
    beat_timings: list[BeatTiming],
    beat_media: list[BeatMedia | None] | None = None,
    master_audio_wav: Path = Path("master.wav"),
    out_mp4: Path = Path("out.mp4"),
    work_dir: Path = Path("work"),
    shot_media_by_beat: list[list[BeatMedia | None]] | None = None,
) -> Path:
    """Render 16:9 1080p30 documentary with word-anchored cuts, live animated artifacts, film grade & libass."""
    seg_dir = work_dir / "segments"
    prep_dir = work_dir / "prepared"
    seg_dir.mkdir(parents=True, exist_ok=True)
    prep_dir.mkdir(parents=True, exist_ok=True)

    fade_png = _build_bottom_fade_png(prep_dir / "bottom_fade.png")
    fallback_png = prepare_fallback_canvas(prep_dir / "fallback_bg.png")

    seg_paths: list[Path] = []
    shot_light_spans: list[tuple[float, float, bool]] = []
    credit_spans: list[tuple[float, float, str, bool]] = []
    shot_counter = 0
    mg_count = 0
    annotated_count = 0
    annotated_variants = ("corner_brackets", "accent_rule", "ink_ring", "arrow_arc")
    reset_hyperframes_stats()
    last_good_image: Path | None = None
    for _bm_list in shot_media_by_beat or []:
        for _bm in _bm_list or []:
            if _bm is not None and _bm.kind == "image" and _bm.path.exists():
                last_good_image = _bm.path
                break
        if last_good_image is not None:
            break
    if last_good_image is None:
        for _bm in beat_media or []:
            if _bm is not None and _bm.kind == "image" and _bm.path.exists():
                last_good_image = _bm.path
                break
    total_shots = sum(len(b.resolved_shots()) for b in beats)

    for b_idx, (beat, bt) in enumerate(zip(beats, beat_timings, strict=True)):
        shots = beat.resolved_shots()
        if shot_media_by_beat is not None:
            sm_list = shot_media_by_beat[b_idx]
        elif beat_media is not None:
            sm_list = [beat_media[b_idx]] * len(shots)
        else:
            sm_list = [None] * len(shots)

        spans = allocate_shot_spans(bt, shots)
        is_ch_start = b_idx > 0 and beat_timings[b_idx - 1].chapter_index != bt.chapter_index
        is_ch_end = b_idx < len(beats) - 1 and beat_timings[b_idx + 1].chapter_index != bt.chapter_index

        for s_idx, (shot, (st_s, en_s), sm) in enumerate(zip(shots, spans, sm_list, strict=True)):
            seg_dur = max(0.25, en_s - st_s)
            seg_mp4 = seg_dir / f"seg_{shot_counter:03d}.mp4"
            is_light = False
            era_png: Path | None = None
            dip_in = is_ch_start and s_idx == 0
            dip_out = is_ch_end and s_idx == len(shots) - 1 and bt.audio_source != "clip"
            tag = f"s{shot_counter:03d}"

            if shot.kind == "text_document" and shot.document is not None:
                if shot.era_stamp.strip():
                    era_png = render_era_stamp_overlay_png(
                        shot.era_stamp, prep_dir / f"era_{tag}.png", light_bg=shot.document.theme == "paper"
                    )
                is_light = _render_animated_document_segment(
                    shot, prep_dir, tag, fade_png, seg_mp4, seg_dur, era_png, dip_in, dip_out
                )
            elif shot.kind == "terminal_snippet" and shot.terminal is not None:
                if shot.era_stamp.strip():
                    era_png = render_era_stamp_overlay_png(
                        shot.era_stamp, prep_dir / f"era_{tag}.png", light_bg=False
                    )
                _render_animated_terminal_segment(
                    shot, prep_dir, tag, fade_png, seg_mp4, seg_dur, era_png, dip_in, dip_out
                )
            elif shot.kind == "editorial_stat" and shot.stat is not None:
                _render_animated_stat_segment(
                    shot, prep_dir, tag, fade_png, seg_mp4, seg_dur, dip_in, dip_out
                )
            elif shot.kind == "motion_graphic" and shot.motion_graphic is not None:
                mg_count += 1
                mg_raw, is_light = render_motion_graphic_mp4(
                    shot.motion_graphic, prep_dir / f"{tag}_mg.mp4", seg_dur, prep_dir, tag=tag
                )
                if shot.era_stamp.strip():
                    era_png = render_era_stamp_overlay_png(
                        shot.era_stamp, prep_dir / f"era_{tag}.png", light_bg=is_light
                    )
                _render_video_segment(
                    src_video=mg_raw,
                    fade_png=fade_png,
                    out_mp4=seg_mp4,
                    duration=seg_dur,
                    start_s=0.0,
                    loop_if_short=False,
                    treatment="natural",
                    era_overlay_png=era_png,
                    dip_in=dip_in,
                    dip_out=dip_out,
                    apply_fade=not is_light,
                    apply_vignette=False,
                    preserve_colors=True,
                )
            elif sm is not None and sm.kind == "video" and sm.path.exists():
                is_clip = bt.audio_source == "clip" and s_idx == 0
                start_offset = 0.0 if getattr(sm, "already_trimmed", False) else sm.start_s
                if shot.era_stamp.strip():
                    era_png = render_era_stamp_overlay_png(
                        shot.era_stamp, prep_dir / f"era_{tag}.png", light_bg=False
                    )
                _render_video_segment(
                    src_video=sm.path,
                    fade_png=fade_png,
                    out_mp4=seg_mp4,
                    duration=seg_dur,
                    start_s=start_offset,
                    loop_if_short=not is_clip,
                    treatment=shot.treatment,
                    era_overlay_png=era_png,
                    dip_in=dip_in,
                    dip_out=dip_out,
                    video_crop_box=shot.video_crop_box,
                )
            elif sm is not None and sm.kind == "image" and sm.path.exists():
                prep_png = prep_dir / f"{tag}.png"
                gentle = False
                if sm.is_diagram:
                    bg_hex = sm.bg_hex or "#F7F6F2"
                    is_light = hex_luminance(bg_hex) >= 155.0
                    prepare_diagram_canvas(sm.path, prep_png, bg_hex=bg_hex)
                    motion = _pick_motion(shot.motion, "diagram", shot_counter)
                    gentle = True
                    use_hyperframes = False
                else:
                    last_good_image = sm.path
                    prepare_photo_canvas(
                        sm.path,
                        prep_png,
                        crop_x_pct=shot.crop_x_pct if shot.crop_x_pct != 0.5 else sm.crop_x_pct,
                        crop_y_pct=shot.crop_y_pct if shot.crop_y_pct != 0.34 else sm.crop_y_pct,
                        treatment=shot.treatment,
                    )
                    motion = _pick_motion(shot.motion, shot.kind, shot_counter)
                    use_hyperframes = seg_dur >= 2.2

                if use_hyperframes:
                    if shot.era_stamp.strip():
                        ann_lbl = shot.era_stamp.strip()
                        ann_sub = "VOLTAGE ESCALATION" if "VOLT" in ann_lbl.upper() else (
                            f"CHAPTER {bt.chapter_index + 1:02d}" if (is_ch_start and s_idx == 0) else ""
                        )
                    elif is_ch_start and s_idx == 0:
                        ann_sub, ann_lbl = f"CHAPTER {bt.chapter_index + 1:02d}", bt.chapter_title
                    else:
                        ann_sub, ann_lbl = "", ""
                    variant = annotated_variants[annotated_count % len(annotated_variants)]
                    annotated_count += 1
                    ann_raw = render_annotated_scene_mp4(
                        image_path=prep_png,
                        out_mp4=prep_dir / f"{tag}_ann.mp4",
                        duration=seg_dur,
                        work_dir=prep_dir,
                        tag=tag,
                        label=ann_lbl,
                        sublabel=ann_sub,
                        variant=variant,
                        motion=motion,
                        wipe_entry=(s_idx == 0 and (is_ch_start or b_idx == 0)),
                    )
                    _render_video_segment(
                        src_video=ann_raw,
                        fade_png=fade_png,
                        out_mp4=seg_mp4,
                        duration=seg_dur,
                        start_s=0.0,
                        loop_if_short=False,
                        treatment="natural",
                        era_overlay_png=None,
                        dip_in=dip_in,
                        dip_out=dip_out,
                        apply_fade=True,
                        apply_vignette=False,
                        preserve_colors=True,
                    )
                else:
                    if shot.era_stamp.strip():
                        era_png = render_era_stamp_overlay_png(
                            shot.era_stamp, prep_dir / f"era_{tag}.png", light_bg=is_light
                        )
                    _render_still_segment(
                        prep_png,
                        fade_png,
                        seg_mp4,
                        duration=seg_dur,
                        motion=motion,
                        apply_fade=not is_light,
                        gentle_motion=gentle,
                        era_overlay_png=era_png,
                        dip_in=dip_in,
                        dip_out=dip_out,
                    )
            else:
                prep_png = prep_dir / f"{tag}_fb.png"
                if shot.era_stamp.strip():
                    from src.artifacts import render_editorial_stat_png

                    render_editorial_stat_png(EditorialStatSpec(figure=shot.era_stamp), prep_png)
                elif last_good_image is not None and last_good_image.exists():
                    prepare_photo_canvas(last_good_image, prep_png, treatment="muted_warm")
                else:
                    prep_png = fallback_png
                _render_still_segment(
                    prep_png,
                    fade_png,
                    seg_mp4,
                    duration=seg_dur,
                    motion="static" if prep_png == fallback_png else "push_in",
                    apply_fade=True,
                    gentle_motion=True,
                    dip_in=dip_in,
                    dip_out=dip_out,
                )

            seg_paths.append(seg_mp4)
            shot_light_spans.append((st_s, en_s, is_light))
            attr_txt = shot.attribution.strip() or (beat.attribution.strip() if s_idx == 0 else "")
            if attr_txt:
                credit_spans.append((st_s, en_s, attr_txt, is_light))
            shot_counter += 1
            if shot_counter == 1 or shot_counter % 10 == 0 or shot_counter == total_shots:
                print(f"[render] Shot {shot_counter}/{total_shots} ({shot.id}, {seg_dur:.2f}s)", flush=True)

    hf_stats = get_hyperframes_stats()
    print(
        f"[render] Summary: total={total_shots} motion_graphic={mg_count} "
        f"annotated={annotated_count} hyperframes_cli={hf_stats['cli_ok']} "
        f"playwright_fb={hf_stats['playwright_fb']} pillow_fb={hf_stats['pillow_fb']}",
        flush=True,
    )

    concat_txt = work_dir / "concat.txt"
    concat_lines = [
        f"file '{str(p.resolve()).replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}'"
        for p in seg_paths
    ]
    concat_txt.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")

    stitched_mp4 = work_dir / "stitched_silent.mp4"
    _encode_ffmpeg(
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
        ]
    )

    ass_path = write_ass_subtitles(
        beat_timings,
        work_dir / "subtitles.ass",
        shot_light_spans=shot_light_spans,
        credit_spans=credit_spans,
    )
    escaped_ass = _escape_ffmpeg_filter_path(ass_path)

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    _encode_ffmpeg(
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
            f"ass='{escaped_ass}',tpad=stop_mode=clone:stop_duration=2.5",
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
        ]
    )
    return out_mp4
