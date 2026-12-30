from __future__ import annotations

import argparse
import json
import os
from datetime import UTC, datetime
from pathlib import Path

from src.audio_mix import build_master_audio
from src.bespoke import collect_bespoke_foley_events, has_bespoke_builder, render_bespoke_episode
from src.episodes import HISTORY_PATH, LIBRARY_PATH, format_chapters, load_history, save_history, select_next_episode
from src.media import BeatMedia, fetch_shot_media
from src.renderer import render_documentary_video
from src.schema import Shot
from src.thumbnail import build_thumbnail
from src.tts import DEFAULT_RATE, synthesize_episode_beats
from src.uploader import upload_episode


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render and optionally upload a 16:9 tech mini-documentary.")
    parser.add_argument("--dry-run", action="store_true", help="Render video & thumbnail without uploading.")
    parser.add_argument("--episode-id", default=None, help="Explicit episode_id from episodes/library.json.")
    parser.add_argument("--no-gemini", action="store_true", help="Skip live Gemini script generation.")
    parser.add_argument("--no-media", action="store_true", help="Skip downloading media (plain/artifact frames).")
    parser.add_argument("--no-underscore", action="store_true", help="Disable dynamic background music score.")
    parser.add_argument("--no-bespoke", action="store_true", help="Skip bespoke per-episode HyperFrames builder.")
    parser.add_argument("--privacy", default=os.getenv("PRIVACY_STATUS", "private"), help="private/unlisted/public.")
    parser.add_argument("--engine", default=os.getenv("TTS_ENGINE", "auto"), help="auto, gemini, kokoro, or edge.")
    parser.add_argument("--voice", default=os.getenv("TTS_VOICE", ""), help="Optional TTS voice override.")
    parser.add_argument("--rate", default=os.getenv("TTS_RATE", DEFAULT_RATE), help="Narration rate (e.g. +8%).")
    parser.add_argument("--out-dir", default="output", help="Output directory for MP4, thumbnail, and manifest.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    out_dir = Path(args.out_dir)
    work_dir = out_dir / "work"
    media_dir = work_dir / "media"
    out_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)
    media_dir.mkdir(parents=True, exist_ok=True)

    episode = select_next_episode(
        episode_id=args.episode_id,
        use_gemini=not args.no_gemini,
        library_path=LIBRARY_PATH,
        history_path=HISTORY_PATH,
    )
    beat_tuples = episode.all_beats()
    beats = [b for _, _, b in beat_tuples]
    total_shots = sum(len(b.resolved_shots()) for b in beats)
    print(
        f"[main] Episode: {episode.episode_id} | '{episode.title}' "
        f"({len(episode.chapters)} chapters, {len(beats)} beats, {total_shots} shots)",
        flush=True,
    )

    used_urls: set[str] = set()
    used_authors: set[str] = set()
    url_cache: dict[str, Path] = {}
    shot_media_by_beat: list[list[BeatMedia | None]] = []
    first_shot_media: list[BeatMedia | None] = []
    shot_idx = 0
    for b_idx, beat in enumerate(beats):
        shots = beat.resolved_shots()
        resolved_list: list[BeatMedia | None] = []
        for shot in shots:
            shot_idx += 1
            if args.no_media and shot.kind not in {"text_document", "terminal_snippet", "editorial_stat"}:
                resolved_list.append(None)
                continue
            sm = fetch_shot_media(
                shot,
                out_stem=media_dir / f"b{b_idx:02d}_{shot.id}",
                used_urls=used_urls,
                used_authors=used_authors,
                url_cache=url_cache,
            )
            if sm is not None:
                print(
                    f"[media] {shot_idx}/{total_shots} {shot.id} ({shot.kind}) -> "
                    f"{sm.kind}:{sm.source} ({sm.credit[:48]})",
                    flush=True,
                )
            else:
                print(f"[media] {shot_idx}/{total_shots} {shot.id} ({shot.kind}) -> fallback frame", flush=True)
            resolved_list.append(sm)
        shot_media_by_beat.append(resolved_list)
        first_shot_media.append(resolved_list[0] if resolved_list else None)

    timings, total_duration, voice_label = synthesize_episode_beats(
        beat_tuples,
        beat_media=first_shot_media,
        work_dir=work_dir,
        voice=args.voice,
        rate=args.rate,
        engine=args.engine,
    )
    print(
        f"[main] Audio ready: {len(timings)} beats | "
        f"{total_duration / 60.0:.2f} min ({total_duration:.1f}s) | {voice_label}",
        flush=True,
    )

    if total_duration > 900.0:
        raise RuntimeError(f"Generated video is {total_duration:.1f}s (>15 min safety cap).")

    use_bespoke = has_bespoke_builder(episode.episode_id) and not args.no_bespoke
    if use_bespoke:
        foley_events = collect_bespoke_foley_events(episode, timings)
    else:
        from src.renderer import collect_foley_events

        foley_events = collect_foley_events(beats, timings)
    master_wav = work_dir / "master.wav"
    build_master_audio(
        timings,
        total_duration,
        out_wav=master_wav,
        seed=abs(hash(episode.episode_id)) % 1000,
        enable_underscore=not args.no_underscore,
        foley_events=foley_events,
    )

    video_path = out_dir / f"{episode.episode_id}.mp4"
    if use_bespoke:
        print(f"[main] Using bespoke themed HyperFrames + GSAP scenes for '{episode.episode_id}'", flush=True)
        render_bespoke_episode(
            episode=episode,
            beat_timings=timings,
            shot_media_by_beat=shot_media_by_beat,
            master_audio_wav=master_wav,
            out_mp4=video_path,
            work_dir=work_dir,
            total_duration=total_duration,
        )
    else:
        render_documentary_video(
            beats=beats,
            beat_timings=timings,
            shot_media_by_beat=shot_media_by_beat,
            master_audio_wav=master_wav,
            out_mp4=video_path,
            work_dir=work_dir,
        )
    size_mb = video_path.stat().st_size / (1024 * 1024)
    avg_shot = total_duration / max(1, total_shots)
    print(f"[main] Rendered video: {video_path} ({size_mb:.2f} MB, avg {avg_shot:.1f}s/shot)", flush=True)

    thumb_path = out_dir / f"{episode.episode_id}_thumb.jpg"
    bespoke_thumb = Path("episodes/bespoke") / episode.episode_id / "thumbnail.jpg"
    if bespoke_thumb.exists() and not args.no_bespoke:
        import shutil

        thumb_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(bespoke_thumb, thumb_path)
        kb = thumb_path.stat().st_size // 1024
        print(f"[main] Using bespoke episode thumbnail: {bespoke_thumb} ({kb} KB)", flush=True)
    else:
        thumb_hero: Path | None = None
        if not args.no_media:
            thumb_shot = Shot(
                id="thumbnail_hero",
                kind="portrait",
                wiki_page=episode.thumbnail.wiki_page,
                direct_image_url=episode.thumbnail.direct_image_url,
                ai_image_prompt=episode.thumbnail.ai_image_prompt,
                media_queries=episode.thumbnail.media_queries,
            )
            t_media = fetch_shot_media(thumb_shot, out_stem=media_dir / "thumb_hero", used_urls=set())
            if t_media is not None and t_media.kind == "image":
                thumb_hero = t_media.path
        build_thumbnail(episode.thumbnail, hero_image_path=thumb_hero, out_jpg=thumb_path)
        print(f"[main] Generated thumbnail: {thumb_path} ({thumb_path.stat().st_size // 1024} KB)", flush=True)

    chapters_text = format_chapters(timings)
    manifest_path = out_dir / f"{episode.episode_id}.json"
    manifest_path.write_text(
        json.dumps(
            {
                "episode_id": episode.episode_id,
                "title": episode.title,
                "duration_sec": round(total_duration, 2),
                "total_shots": total_shots,
                "avg_shot_sec": round(avg_shot, 2),
                "voice": voice_label,
                "chapters": chapters_text,
                "video_path": str(video_path),
                "thumbnail_path": str(thumb_path),
                "media": [
                    {
                        "beat_id": b.id,
                        "shots": [
                            {
                                "shot_id": s.id,
                                "kind": s.kind,
                                "resolved": None
                                if sm is None
                                else {
                                    "kind": sm.kind,
                                    "source": sm.source,
                                    "credit": sm.credit,
                                    "is_diagram": sm.is_diagram,
                                },
                            }
                            for s, sm in zip(b.resolved_shots(), sm_list, strict=True)
                        ],
                    }
                    for b, sm_list in zip(beats, shot_media_by_beat, strict=True)
                ],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    if args.dry_run:
        print("[main] Dry-run enabled; skipping YouTube upload and history update.", flush=True)
        return 0

    synth_override = os.getenv("CONTAINS_SYNTHETIC_MEDIA", "").strip().lower()
    synth_flag = None if not synth_override else synth_override in {"1", "true", "yes"}
    upload_thumb_flag = os.getenv("UPLOAD_THUMBNAIL", "true").strip().lower() in {"1", "true", "yes"}

    print(f"[main] Uploading to YouTube with privacy='{args.privacy}'...", flush=True)
    resp = upload_episode(
        video_path=video_path,
        episode=episode,
        chapters_text=chapters_text,
        thumbnail_path=thumb_path if upload_thumb_flag else None,
        privacy_status=args.privacy,
        contains_synthetic_media=synth_flag,
    )
    video_id = str(resp.get("id", ""))
    print(f"[main] Uploaded! https://www.youtube.com/watch?v={video_id}", flush=True)

    history = load_history(HISTORY_PATH)
    history.append(
        {
            "video_id": video_id,
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "episode_id": episode.episode_id,
            "title": episode.title,
            "voice": voice_label,
            "duration_sec": round(total_duration, 2),
            "avg_shot_sec": round(avg_shot, 2),
            "privacy_status": args.privacy,
            "thumbnail_uploaded": bool(resp.get("thumbnail_uploaded", False)),
            "sources_count": len(episode.sources),
            "uploaded_at_utc": datetime.now(UTC).isoformat(),
        }
    )
    save_history(history, HISTORY_PATH)
    print(f"[main] Updated {HISTORY_PATH} ({len(history)} total uploads).", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
