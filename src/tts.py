from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import subprocess
import time
import urllib.request
from pathlib import Path

import edge_tts
import numpy as np
import soundfile as sf

from src.schema import Beat, BeatTiming, Chapter, WordTiming

DEFAULT_TTS_ENGINE = "auto"  # gemini (if key) -> kokoro (local fp16) -> edge fallback
DEFAULT_KOKORO_VOICE = "am_michael+am_fenrir"  # calm warm documentary narrator blend
DEFAULT_GEMINI_VOICE = "Charon"  # rich, understated documentary narrator
DEFAULT_EDGE_VOICE = "en-US-AndrewNeural"
FALLBACK_EDGE_VOICES = (
    "en-US-AndrewNeural",
    "en-US-BrianNeural",
    "en-US-GuyNeural",
    "en-US-ChristopherNeural",
)
DEFAULT_RATE = "+2%"  # calm, measured long-form documentary pace
TICKS_PER_SECOND = 10_000_000.0

KOKORO_CACHE_DIR = Path.home() / ".cache" / "kokoro"
KOKORO_MODEL_URL = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/kokoro-v1.0.fp16.onnx"
)
KOKORO_VOICES_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/voices-v1.0.bin"

_KOKORO_INSTANCE = None
_WHISPER_INSTANCE = None
_TTS_TAG_RE = re.compile(r"\s*<[^>]+>\s*")


def strip_tts_tags(text: str, replace_pause_with: str = " ") -> str:
    """Remove inline pause/direction tags (e.g. '<short pause>') for clean captions and fallback TTS."""
    cleaned = _TTS_TAG_RE.sub(replace_pause_with, text)
    if "..." in replace_pause_with:
        cleaned = re.sub(r"\.\s*\.\.\.", "...", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def get_audio_duration(audio_path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "json",
        str(audio_path),
    ]
    res = subprocess.run(cmd, check=True, capture_output=True, text=True)
    return float(json.loads(res.stdout)["format"]["duration"])


def _rate_to_speed(rate: str) -> float:
    """Convert Edge-style '+2%' string to Kokoro numeric multiplier (gentle documentary pacing)."""
    cleaned = rate.strip().replace("%", "")
    try:
        pct = float(cleaned)
        return max(0.86, min(1.16, 1.0 + (pct / 120.0)))
    except ValueError:
        return 1.00


def fallback_word_timings(text: str, start_offset: float, duration: float) -> list[WordTiming]:
    words = [w for w in strip_tts_tags(text).split() if w.strip()]
    if not words:
        return []
    weights = [max(2, len(w)) for w in words]
    total_weight = sum(weights)
    cursor = start_offset
    timings: list[WordTiming] = []
    for word, weight in zip(words, weights, strict=True):
        seg = max(0.08, duration * (weight / total_weight))
        timings.append(WordTiming(text=word, start=cursor, end=min(start_offset + duration, cursor + seg)))
        cursor += seg
    return timings


def _load_audio_16k_mono(wav_path: Path) -> np.ndarray:
    """Decode WAV to 16kHz mono float32 via FFmpeg (avoids PyAV API drift)."""
    res = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(wav_path), "-f", "f32le", "-ar", "16000", "-ac", "1", "-"],
        check=True,
        capture_output=True,
    )
    return np.frombuffer(res.stdout, dtype=np.float32)


def _align_words_with_whisper(wav_path: Path, script_text: str, offset: float, duration: float) -> list[WordTiming]:
    """Use faster-whisper tiny.en for accurate word timestamps on any TTS or real interview clip."""
    global _WHISPER_INSTANCE
    clean_text = strip_tts_tags(script_text)
    try:
        from faster_whisper import WhisperModel

        if _WHISPER_INSTANCE is None:
            _WHISPER_INSTANCE = WhisperModel("tiny.en", device="cpu", compute_type="int8")
        audio_16k = _load_audio_16k_mono(wav_path)
        segments, _ = _WHISPER_INSTANCE.transcribe(
            audio_16k,
            word_timestamps=True,
            language="en",
            vad_filter=False,
        )
        words: list[WordTiming] = []
        for seg in segments:
            for w in seg.words or []:
                wt = str(w.word).strip()
                if not wt:
                    continue
                ws = max(0.0, float(w.start))
                we = min(duration, max(ws + 0.05, float(w.end)))
                words.append(WordTiming(text=wt, start=offset + ws, end=offset + we))
        if words:
            return words
    except Exception as exc:
        print(f"[tts] Whisper word alignment fallback ({exc})", flush=True)
    return fallback_word_timings(clean_text, offset, duration)


def _download_if_missing(url: str, dest: Path) -> Path:
    if dest.exists() and dest.stat().st_size > 1_000_000:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".tmp")
    print(f"[tts] Downloading {dest.name} ...", flush=True)
    urllib.request.urlretrieve(url, tmp)
    tmp.replace(dest)
    return dest


def _get_kokoro():
    global _KOKORO_INSTANCE
    if _KOKORO_INSTANCE is None:
        from kokoro_onnx import Kokoro

        model_path = _download_if_missing(KOKORO_MODEL_URL, KOKORO_CACHE_DIR / "kokoro-v1.0.fp16.onnx")
        voices_path = _download_if_missing(KOKORO_VOICES_URL, KOKORO_CACHE_DIR / "voices-v1.0.bin")
        _KOKORO_INSTANCE = Kokoro(str(model_path), str(voices_path))
    return _KOKORO_INSTANCE


def _resolve_kokoro_voice(kokoro, spec: str):
    if "+" not in spec:
        return spec.strip()
    parts = [p.strip() for p in spec.split("+") if p.strip()]
    styles = [kokoro.get_voice_style(p) for p in parts]
    if len(styles) == 2:
        return (styles[0] * 0.62) + (styles[1] * 0.38)
    return np.mean(styles, axis=0)


def _trim_and_resample(src_audio: Path, dst_wav: Path) -> None:
    """Trim dead TTS padding and resample cleanly to 48kHz stereo WAV."""
    cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-i",
        str(src_audio),
        "-af",
        "silenceremove=start_periods=1:start_threshold=-44dB:start_silence=0.04,"
        "areverse,silenceremove=start_periods=1:start_threshold=-44dB:start_silence=0.09,areverse",
        "-ar",
        "48000",
        "-ac",
        "2",
        str(dst_wav),
    ]
    subprocess.run(cmd, check=True)


def _synthesize_beat_kokoro(text: str, out_wav: Path, voice_spec: str, speed: float) -> None:
    kokoro = _get_kokoro()
    voice_arg = _resolve_kokoro_voice(kokoro, voice_spec)
    samples, sr = kokoro.create(strip_tts_tags(text, replace_pause_with=" ... "), voice=voice_arg, speed=speed)
    raw_wav = out_wav.with_name(out_wav.stem + "_kraw.wav")
    sf.write(str(raw_wav), samples, sr)
    _trim_and_resample(raw_wav, out_wav)
    raw_wav.unlink(missing_ok=True)


def _synthesize_beat_gemini(text: str, out_wav: Path, voice: str, is_opening: bool) -> None:
    """Tier 1 calm documentary narrator via Gemini 3.8 Flash TTS (requires GEMINI_API_KEY)."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY not set")
    from google import genai

    style = (
        "Calm, thoughtful, grounded American documentary narrator. Quiet authority, crisp diction, "
        "natural breathing pauses, zero hype, zero announcer tone."
        if not is_opening
        else (
            "Intimate, quietly compelling American documentary narrator opening a film essay. "
            "Measured pace, warm depth, crisp emphasis on contrast words, zero YouTube hype."
        )
    )
    client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta", "timeout": 90_000})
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
        generation_config={"speech_config": [{"voice": voice}]},
    )
    if not interaction.output_audio or not interaction.output_audio.data:
        raise RuntimeError("Gemini TTS returned empty audio")
    raw_wav = out_wav.with_name(out_wav.stem + "_graw.wav")
    raw_wav.write_bytes(base64.b64decode(interaction.output_audio.data))
    _trim_and_resample(raw_wav, out_wav)
    raw_wav.unlink(missing_ok=True)


async def _synthesize_edge_raw(text: str, out_mp3: Path, voice: str, rate: str) -> list[tuple[str, float, float]]:
    clean = strip_tts_tags(text, replace_pause_with=" ... ")
    communicate = edge_tts.Communicate(clean, voice=voice, rate=rate, boundary="WordBoundary")
    raw_words: list[tuple[str, float, float]] = []
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    with out_mp3.open("wb") as f:
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                f.write(chunk["data"])
            elif chunk.get("type") == "WordBoundary":
                st = float(chunk["offset"]) / TICKS_PER_SECOND
                du = max(0.05, float(chunk["duration"]) / TICKS_PER_SECOND)
                wt = str(chunk["text"]).strip()
                if wt:
                    raw_words.append((wt, st, st + du))
    return raw_words


def extract_clip_audio(
    video_path: Path,
    out_wav: Path,
    start_s: float = 0.0,
    end_s: float | None = None,
) -> float:
    """Extract and resample a real interview/keynote clip's audio track to 48kHz stereo WAV."""
    cmd = ["ffmpeg", "-y", "-v", "error"]
    if start_s > 0:
        cmd += ["-ss", f"{start_s:.3f}"]
    cmd += ["-i", str(video_path)]
    if end_s is not None and end_s > start_s:
        cmd += ["-t", f"{end_s - start_s:.3f}"]
    cmd += [
        "-vn",
        "-af",
        "highpass=f=80,lowpass=f=14000,loudnorm=I=-16:TP=-1.5:LRA=10",
        "-ar",
        "48000",
        "-ac",
        "2",
        str(out_wav),
    ]
    subprocess.run(cmd, check=True)
    return get_audio_duration(out_wav)


def synthesize_episode_beats(
    beats: list[tuple[int, Chapter, Beat]],
    beat_media: list,
    work_dir: Path,
    voice: str = "",
    rate: str = DEFAULT_RATE,
    engine: str = "",
) -> tuple[list[BeatTiming], float, str]:
    """Synthesize narrated beats and extract real interview audio beats with exact word timings."""
    chosen = (engine or os.getenv("TTS_ENGINE", DEFAULT_TTS_ENGINE)).strip().lower()
    if chosen == "auto":
        chain = ["gemini", "kokoro", "edge"] if os.getenv("GEMINI_API_KEY", "").strip() else ["kokoro", "edge"]
    else:
        chain = [chosen, *[e for e in ("kokoro", "edge") if e != chosen]]

    audio_dir = work_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    speed = _rate_to_speed(rate)

    timings: list[BeatTiming] = []
    engines_used: list[str] = []
    cursor = 0.05
    prev_chapter_idx = -1

    for idx, (ch_idx, chapter, beat) in enumerate(beats):
        # Clean quiet breath before a new logical chapter (no flashy title card needed).
        if ch_idx != prev_chapter_idx and idx > 0:
            cursor += chapter.pause_before_s
        prev_chapter_idx = ch_idx

        sm = beat_media[idx] if idx < len(beat_media) else None
        use_real_clip_audio = (
            beat.audio_mode == "clip_only"
            and sm is not None
            and sm.kind == "video"
            and getattr(sm, "has_audio", False)
        )
        out_wav = audio_dir / f"beat_{idx:03d}_{beat.id}.wav"
        beat_start = 0.0 if idx == 0 else cursor

        if use_real_clip_audio:
            clip_dur = extract_clip_audio(sm.path, out_wav, start_s=sm.start_s, end_s=sm.end_s)
            caption_ref = beat.quote_text.strip() or strip_tts_tags(beat.narration)
            words = _align_words_with_whisper(out_wav, caption_ref, offset=cursor, duration=clip_dur)
            speech_start = cursor
            speech_end = cursor + clip_dur
            beat_end = speech_end + beat.pause_after_s
            timings.append(
                BeatTiming(
                    beat_id=beat.id,
                    chapter_index=ch_idx,
                    chapter_title=chapter.title,
                    start=beat_start,
                    end=beat_end,
                    speech_start=speech_start,
                    speech_end=speech_end,
                    audio_path=str(out_wav),
                    audio_source="clip",
                    is_quote=bool(beat.quote_text.strip()),
                    quote_text=beat.quote_text.strip(),
                    attribution=beat.attribution.strip(),
                    words=words,
                )
            )
            cursor = beat_end
            print(f"[tts] Beat {idx + 1}/{len(beats)} ({beat.id}): real clip audio ({clip_dur:.2f}s)", flush=True)
            continue

        # Narrated beat (also seamless fallback if an interview_clip wasn't available).
        spoken_text = beat.narration.strip() or beat.quote_text.strip()
        is_quote_display = bool(beat.quote_text.strip() and not beat.narration.strip())
        edge_words: list[tuple[str, float, float]] | None = None
        edge_raw_dur = 0.0
        succeeded = False
        last_err: Exception | None = None
        beat_engine_label = ""

        for eng in chain:
            try:
                if eng == "gemini":
                    g_voice = os.getenv("GEMINI_TTS_VOICE", DEFAULT_GEMINI_VOICE).strip() or DEFAULT_GEMINI_VOICE
                    _synthesize_beat_gemini(spoken_text, out_wav, voice=g_voice, is_opening=(idx == 0))
                    beat_engine_label = f"gemini-3.8-flash-tts:{g_voice}"
                    succeeded = True
                    break
                if eng == "kokoro":
                    k_voice = (
                        voice
                        if voice and (voice.startswith(("am_", "af_", "bm_", "bf_")) or "+" in voice)
                        else os.getenv("KOKORO_VOICE", DEFAULT_KOKORO_VOICE)
                    )
                    _synthesize_beat_kokoro(spoken_text, out_wav, voice_spec=k_voice, speed=speed)
                    beat_engine_label = f"kokoro-82m:{k_voice}"
                    succeeded = True
                    break
                if eng == "edge":
                    raw_mp3 = audio_dir / f"beat_{idx:03d}_raw.mp3"
                    base_edge = voice if voice.startswith("en-") else DEFAULT_EDGE_VOICE
                    for ev in [base_edge, *[v for v in FALLBACK_EDGE_VOICES if v != base_edge]]:
                        for retry in range(2):
                            try:
                                edge_words = asyncio.run(_synthesize_edge_raw(spoken_text, raw_mp3, ev, rate))
                                if raw_mp3.exists() and raw_mp3.stat().st_size > 1000:
                                    edge_raw_dur = get_audio_duration(raw_mp3)
                                    _trim_and_resample(raw_mp3, out_wav)
                                    raw_mp3.unlink(missing_ok=True)
                                    beat_engine_label = f"edge-tts:{ev}"
                                    succeeded = True
                                    break
                            except Exception as e_exc:
                                last_err = e_exc
                                raw_mp3.unlink(missing_ok=True)
                                if retry == 0:
                                    time.sleep(0.7)
                        if succeeded:
                            break
                    if succeeded:
                        break
            except Exception as exc:
                last_err = exc
                print(f"[tts] Engine '{eng}' failed on beat {beat.id} ({exc}); trying next...", flush=True)

        if not succeeded:
            raise RuntimeError(f"All TTS engines failed on beat '{beat.id}': {last_err}") from last_err

        if beat_engine_label and beat_engine_label not in engines_used:
            engines_used.append(beat_engine_label)

        clean_dur = get_audio_duration(out_wav)
        if edge_words:
            shift = max(0.0, min(edge_words[0][1] - 0.02, edge_raw_dur - clean_dur))
            words = [
                WordTiming(
                    text=wt,
                    start=cursor + max(0.0, ws - shift),
                    end=cursor + min(clean_dur, max(max(0.0, ws - shift) + 0.05, we - shift)),
                )
                for wt, ws, we in edge_words
            ]
        else:
            words = _align_words_with_whisper(out_wav, spoken_text, offset=cursor, duration=clean_dur)

        speech_start = cursor
        speech_end = cursor + clean_dur
        extra_tail = 0.65 if idx == len(beats) - 1 else beat.pause_after_s
        beat_end = speech_end + extra_tail
        timings.append(
            BeatTiming(
                beat_id=beat.id,
                chapter_index=ch_idx,
                chapter_title=chapter.title,
                start=beat_start,
                end=beat_end,
                speech_start=speech_start,
                speech_end=speech_end,
                audio_path=str(out_wav),
                audio_source="tts",
                is_quote=is_quote_display or bool(beat.quote_text.strip()),
                quote_text=beat.quote_text.strip(),
                attribution=beat.attribution.strip(),
                words=words,
            )
        )
        cursor = beat_end
        if (idx + 1) % 5 == 0 or idx == 0 or idx == len(beats) - 1:
            print(
                f"[tts] Beat {idx + 1}/{len(beats)} ({beat.id}): {clean_dur:.2f}s [{beat_engine_label}]",
                flush=True,
            )

    voice_summary = ", ".join(engines_used) if engines_used else "clip-only"
    return timings, cursor, voice_summary
