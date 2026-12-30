from __future__ import annotations

import base64
import json
import os
import subprocess
from pathlib import Path

from google import genai

SAMPLE_TEXT = (
    "Twelve fourteen in the morning, September twenty-sixth, nineteen eighty-three. "
    "Inside a secret concrete bunker south of Moscow, a siren tears through the room. "
    "On the wall, a red backlit screen flashes one word: launch. "
    "Five American nuclear missiles are supposedly airborne, "
    "and one officer has twenty-five minutes to decide whether to end the world."
)

STYLE = (
    "Crisp, natural, engaging modern YouTube documentary narrator. "
    "Conversational and grounded, speaking briskly with energetic forward momentum "
    "around 175 words per minute. Clean articulation, subtle tension, zero melodrama, "
    "zero breathy whispering, and no slow dramatic pauses."
)

DEFAULT_VOICES = [
    ("Charon", "Informative — crisp analytical storyteller"),
    ("Schedar", "Even — calm investigative documentary tone"),
    ("Rasalgethi", "Informative — sharp history and engineering host"),
    ("Algenib", "Gravelly — grounded thriller weight"),
]


def _to_mp3(src_wav: Path, dst_mp3: Path) -> float:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(src_wav),
            "-af",
            "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.05,"
            "loudnorm=I=-16:TP=-1.5:LRA=9",
            "-codec:a",
            "libmp3lame",
            "-b:a",
            "128k",
            "-ar",
            "44100",
            str(dst_mp3),
        ],
        check=True,
    )
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(dst_mp3),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return float(out.stdout.strip())


def main() -> None:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is required")

    raw_voices = os.environ.get("AUDITION_VOICES", "").strip()
    voices = (
        [(v.strip(), "Requested voice") for v in raw_voices.split(",") if v.strip()]
        if raw_voices
        else DEFAULT_VOICES
    )
    style = os.environ.get("AUDITION_STYLE", "").strip() or STYLE
    text = os.environ.get("AUDITION_TEXT", "").strip() or SAMPLE_TEXT

    out_dir = Path("output/audition")
    out_dir.mkdir(parents=True, exist_ok=True)

    client = genai.Client(
        api_key=api_key,
        http_options={
            "api_version": "v1beta",
            "timeout": 90_000,
            "retry_options": {"attempts": 1},
        },
    )

    # Catalog a few English Extended Voice Library options for future selection (free read).
    catalog: list[dict[str, str]] = []
    try:
        resp = client.voices.list(
            language_code=["en-US", "en-GB"],
            gender=["male"],
            contexts=["Conversational", "News", "Audiobook"],
            type_=["prebuilt"],
            page_size=25,
        )
        for v in (resp.voices or [])[:25]:
            catalog.append(
                {
                    "id": str(getattr(v, "id", "")),
                    "name": str(getattr(v, "display_name", "")),
                    "accent": str(getattr(v, "accent", "")),
                    "pitch": str(getattr(v, "pitch", "")),
                    "desc": str(getattr(v, "description", ""))[:120],
                }
            )
    except Exception as exc:
        print(f"[audition] Voice catalog listing skipped: {exc}", flush=True)

    results: list[dict[str, object]] = []
    word_count = len(text.split())
    for voice_name, desc in voices:
        print(f"[audition] Synthesizing {voice_name} ...", flush=True)
        try:
            interaction = client.interactions.create(
                model="gemini-3.8-flash-tts",
                input=[
                    {
                        "type": "user_input",
                        "content": [
                            {
                                "type": "text",
                                "text": text,
                                "annotations": [{"type": "speech_metadata", "style": style}],
                            }
                        ],
                    }
                ],
                response_format={"type": "audio"},
                generation_config={"speech_config": [{"voice": voice_name}]},
            )
            if not interaction.output_audio or not interaction.output_audio.data:
                raise RuntimeError("Empty audio response")
            wav_path = out_dir / f"{voice_name.lower()}.wav"
            mp3_path = out_dir / f"{voice_name.lower()}.mp3"
            wav_path.write_bytes(base64.b64decode(interaction.output_audio.data))
            dur = _to_mp3(wav_path, mp3_path)
            wav_path.unlink(missing_ok=True)
            wpm = round((word_count / dur) * 60.0, 1) if dur > 0 else 0.0
            print(f"[audition] OK {voice_name}: {dur:.2f}s ({wpm} WPM)", flush=True)
            results.append(
                {
                    "voice": voice_name,
                    "desc": desc,
                    "file": mp3_path.name,
                    "duration_s": round(dur, 2),
                    "wpm": wpm,
                    "ok": True,
                }
            )
        except Exception as exc:
            print(f"[audition] FAILED {voice_name}: {exc}", flush=True)
            results.append({"voice": voice_name, "desc": desc, "ok": False, "error": str(exc)[:200]})

    manifest = {
        "sample_text": text,
        "style": style,
        "word_count": word_count,
        "results": results,
        "library_sample": catalog,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
