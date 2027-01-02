from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.media import BeatMedia
from src.schema import BeatTiming, Episode

REPO_ROOT = Path(__file__).resolve().parent.parent
BESPOKE_ROOT = REPO_ROOT / "episodes" / "bespoke"
HYPERFRAMES_PIN = "hyperframes@0.10.82"
OUT_FPS = 30


@dataclass(frozen=True)
class BespokeChapterSpec:
    chapter_index: int
    chapter_id: str
    title: str
    project_dir: Path
    duration_s: float


def bespoke_dir(episode_id: str) -> Path:
    return BESPOKE_ROOT / episode_id


def has_bespoke_builder(episode_id: str) -> bool:
    return (bespoke_dir(episode_id) / "build_scenes.py").exists()


def _load_builder_module(episode_id: str) -> Any:
    script = bespoke_dir(episode_id) / "build_scenes.py"
    if not script.exists():
        raise FileNotFoundError(f"No bespoke builder for '{episode_id}': {script}")
    mod_name = f"bespoke_{episode_id.replace('-', '_')}"
    spec = importlib.util.spec_from_file_location(mod_name, script)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to load bespoke builder module: {script}")
    mod = importlib.util.module_from_spec(spec)
    # Register before exec_module so Python 3.12 @dataclass resolves string annotations.
    sys.modules[mod_name] = mod
    try:
        spec.loader.exec_module(mod)
    except Exception:
        sys.modules.pop(mod_name, None)
        raise
    return mod


def collect_bespoke_foley_events(
    episode: Episode,
    beat_timings: list[BeatTiming],
) -> list[tuple[float, str]]:
    """Return subtle word-synced documentary foley cues from a bespoke episode builder, if supported."""
    if not has_bespoke_builder(episode.episode_id):
        return []
    mod = _load_builder_module(episode.episode_id)
    fn = getattr(mod, "collect_foley_events", None)
    if fn is None:
        return []
    return list(fn(episode, beat_timings))


def _hyperframes_cmd() -> list[str]:
    direct = shutil.which("hyperframes")
    if direct:
        return [direct]
    npx = shutil.which("npx")
    if npx:
        return [npx, "--yes", HYPERFRAMES_PIN]
    raise RuntimeError("Neither 'hyperframes' nor 'npx' found on PATH.")


def render_hyperframes_chapter(
    spec: BespokeChapterSpec,
    out_mp4: Path,
    quality: str = "standard",
    workers: int = 2,
    timeout_s: int = 600,
) -> Path:
    """Render one self-contained HyperFrames + GSAP 3 chapter composition to 1080p30 MP4."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd_base = _hyperframes_cmd()
    env = os.environ.copy()
    env["HYPERFRAMES_NO_TELEMETRY"] = "1"

    last_err = ""
    for attempt_workers in (workers, 1) if workers > 1 else (1,):
        cmd = [
            *cmd_base,
            "render",
            str(spec.project_dir),
            "--output",
            str(out_mp4),
            "--fps",
            str(OUT_FPS),
            "--quality",
            quality,
            "--no-browser-gpu",
            "--workers",
            str(attempt_workers),
            "--quiet",
        ]
        res = subprocess.run(cmd, env=env, timeout=timeout_s, capture_output=True, text=True)
        if res.returncode == 0 and out_mp4.exists() and out_mp4.stat().st_size > 20_000:
            size_mb = out_mp4.stat().st_size / (1024 * 1024)
            print(
                f"[bespoke] Rendered ch{spec.chapter_index + 1} '{spec.title}' "
                f"({spec.duration_s:.1f}s -> {size_mb:.2f} MB, workers={attempt_workers})",
                flush=True,
            )
            return out_mp4
        tail = (res.stderr or res.stdout or "").strip().splitlines()
        last_err = " | ".join(tail[-4:]) if tail else f"rc={res.returncode}"
        print(
            f"[bespoke] ch{spec.chapter_index + 1} failed with workers={attempt_workers}: {last_err}",
            flush=True,
        )
    raise RuntimeError(f"HyperFrames chapter render failed for '{spec.chapter_id}': {last_err}")


def render_bespoke_episode(
    episode: Episode,
    beat_timings: list[BeatTiming],
    shot_media_by_beat: list[list[BeatMedia | None]],
    master_audio_wav: Path,
    out_mp4: Path,
    work_dir: Path,
    total_duration: float,
    quality: str = "standard",
    workers: int = 2,
) -> Path:
    """Build themed per-chapter HyperFrames + GSAP compositions, render them, concat, and mux audio."""
    mod = _load_builder_module(episode.episode_id)
    bespoke_work = work_dir / "bespoke"
    chapters_root = bespoke_work / "chapters"
    segs_dir = bespoke_work / "segments"
    chapters_root.mkdir(parents=True, exist_ok=True)
    segs_dir.mkdir(parents=True, exist_ok=True)

    specs: list[BespokeChapterSpec] = mod.build_chapters(
        episode=episode,
        beat_timings=beat_timings,
        shot_media_by_beat=shot_media_by_beat,
        out_root=chapters_root,
        total_duration=total_duration,
    )
    print(
        f"[bespoke] Built {len(specs)} themed HyperFrames chapter compositions for '{episode.episode_id}'",
        flush=True,
    )

    seg_paths: list[Path] = []
    for spec in specs:
        seg_mp4 = segs_dir / f"ch_{spec.chapter_index:02d}_{spec.chapter_id}.mp4"
        render_hyperframes_chapter(spec, seg_mp4, quality=quality, workers=workers)
        seg_paths.append(seg_mp4)

    concat_txt = bespoke_work / "concat.txt"
    concat_lines = [
        f"file '{str(p.resolve()).replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}'"
        for p in seg_paths
    ]
    concat_txt.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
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
            "-i",
            str(master_audio_wav),
            "-vf",
            "tpad=stop_mode=clone:stop_duration=2.5",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "19",
            "-pix_fmt",
            "yuv420p",
            "-profile:v",
            "high",
            "-r",
            str(OUT_FPS),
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
