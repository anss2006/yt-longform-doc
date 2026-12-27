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
    client = genai.Client(
        api_key=api_key,
        http_options={
            "api_version": "v1beta",
            "timeout": 60_000,
            "retry_options": {"attempts": 1},
        },
    )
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


def _norm_tok(token: str) -> str:
    return "".join(ch for ch in token.lower() if ch.isalnum())


def _split_words_into_beats(
    texts: list[str],
    all_words: list[WordTiming],
    total_dur: float,
) -> list[tuple[float, float, list[WordTiming]]]:
    """Align a chapter-level word timing list back onto each beat's relative (start, end, words)."""
    n_beats = len(texts)
    clean_texts = [strip_tts_tags(t) for t in texts]
    if n_beats == 1:
        ws = all_words or fallback_word_timings(clean_texts[0], 0.0, total_dur)
        return [(0.0, total_dur, ws)]
    if not all_words:
        weights = [max(1, len(t.split())) for t in clean_texts]
        total_w = float(sum(weights))
        cur = 0.0
        out: list[tuple[float, float, list[WordTiming]]] = []
        for t, w in zip(clean_texts, weights, strict=True):
            seg = total_dur * (w / total_w)
            out.append((cur, min(total_dur, cur + seg), fallback_word_timings(t, cur, seg)))
            cur += seg
        return out

    expected_counts = [max(1, len(t.split())) for t in clean_texts]
    total_expected = float(sum(expected_counts))
    n_words = len(all_words)
    splits = [0]
    cum = 0
    for b_idx in range(n_beats - 1):
        cum += expected_counts[b_idx]
        approx = int(round((cum / total_expected) * n_words))
        approx = max(splits[-1] + 1, min(n_words - (n_beats - 1 - b_idx), approx))
        next_toks = [_norm_tok(x) for x in clean_texts[b_idx + 1].split()[:2]]
        first_tok = next_toks[0] if next_toks else ""
        best_idx = approx
        best_score = -1
        lo = max(splits[-1] + 1, approx - 6)
        hi = min(n_words - (n_beats - 1 - b_idx), approx + 6)
        for cand in range(lo, hi + 1):
            wt = _norm_tok(all_words[cand].text)
            score = 0
            if first_tok and wt == first_tok:
                score += 4
            elif first_tok and len(wt) >= 3 and len(first_tok) >= 3 and wt[:3] == first_tok[:3]:
                score += 2
            if cand > 0 and all_words[cand - 1].text.strip().endswith((".", "!", "?", "—")):
                score += 2
            if len(next_toks) > 1 and cand + 1 < n_words and _norm_tok(all_words[cand + 1].text) == next_toks[1]:
                score += 3
            if score > best_score or (score == best_score and abs(cand - approx) < abs(best_idx - approx)):
                best_score = score
                best_idx = cand
        splits.append(best_idx)
    splits.append(n_words)

    out = []
    for i in range(n_beats):
        ws = all_words[splits[i] : splits[i + 1]]
        st_s = 0.0 if i == 0 else (max(0.0, ws[0].start - 0.04) if ws else out[-1][1])
        if i == n_beats - 1:
            st_e = total_dur
        else:
            nxt = all_words[splits[i + 1] : splits[i + 2]]
            st_e = max(st_s + 0.3, (nxt[0].start - 0.04) if nxt else total_dur)
        out.append((st_s, st_e, ws))
    return out


def _slice_wav(src_wav: Path, dst_wav: Path, start_s: float, end_s: float) -> float:
    """Slice [start_s, end_s] from a 48kHz stereo PCM WAV cleanly via numpy/soundfile."""
    data, sr = sf.read(str(src_wav), dtype="float32", always_2d=True)
    i0 = max(0, min(len(data), int(round(start_s * sr))))
    i1 = max(i0 + 1, min(len(data), int(round(end_s * sr))))
    sf.write(str(dst_wav), data[i0:i1], sr, subtype="PCM_16")
    return (i1 - i0) / float(sr)


def _is_quota_or_rate_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(k in msg for k in ("429", "resource_exhausted", "quota", "rate limit", "ratelimit"))


def _synthesize_group_audio(
    texts: list[str],
    group_wav: Path,
    chain: list[str],
    voice: str,
    rate: str,
    speed: float,
    is_opening: bool,
    gemini_state: dict[str, bool],
    audio_dir: Path,
    group_tag: str,
) -> tuple[str, list[WordTiming]]:
    """Synthesize a contiguous chapter group in ONE TTS call (keeps Gemini within free-tier RPD)."""
    combined = " ".join(t.strip() for t in texts if t.strip())
    last_err: Exception | None = None
    for eng in chain:
        if eng == "gemini" and gemini_state.get("disabled", False):
            continue
        try:
            if eng == "gemini":
                g_voice = os.getenv("GEMINI_TTS_VOICE", DEFAULT_GEMINI_VOICE).strip() or DEFAULT_GEMINI_VOICE
                _synthesize_beat_gemini(combined, group_wav, voice=g_voice, is_opening=is_opening)
                dur = get_audio_duration(group_wav)
                words = _align_words_with_whisper(group_wav, combined, offset=0.0, duration=dur)
                return f"gemini-3.8-flash-tts:{g_voice}", words
            if eng == "kokoro":
                k_voice = (
                    voice
                    if voice and (voice.startswith(("am_", "af_", "bm_", "bf_")) or "+" in voice)
                    else os.getenv("KOKORO_VOICE", DEFAULT_KOKORO_VOICE)
                )
                _synthesize_beat_kokoro(combined, group_wav, voice_spec=k_voice, speed=speed)
                dur = get_audio_duration(group_wav)
                words = _align_words_with_whisper(group_wav, combined, offset=0.0, duration=dur)
                return f"kokoro-82m:{k_voice}", words
            if eng == "edge":
                raw_mp3 = audio_dir / f"{group_tag}_raw.mp3"
                base_edge = voice if voice.startswith("en-") else DEFAULT_EDGE_VOICE
                for ev in [base_edge, *[v for v in FALLBACK_EDGE_VOICES if v != base_edge]]:
                    for retry in range(2):
                        try:
                            edge_words = asyncio.run(_synthesize_edge_raw(combined, raw_mp3, ev, rate))
                            if raw_mp3.exists() and raw_mp3.stat().st_size > 1000:
                                edge_raw_dur = get_audio_duration(raw_mp3)
                                _trim_and_resample(raw_mp3, group_wav)
                                raw_mp3.unlink(missing_ok=True)
                                clean_dur = get_audio_duration(group_wav)
                                shift = max(0.0, min(edge_words[0][1] - 0.02, edge_raw_dur - clean_dur))
                                words = [
                                    WordTiming(
                                        text=wt,
                                        start=max(0.0, ws - shift),
                                        end=min(clean_dur, max(max(0.0, ws - shift) + 0.05, we - shift)),
                                    )
                                    for wt, ws, we in edge_words
                                ]
                                return f"edge-tts:{ev}", words
                        except Exception as e_exc:
                            last_err = e_exc
                            raw_mp3.unlink(missing_ok=True)
                            if retry == 0:
                                time.sleep(0.7)
        except Exception as exc:
            last_err = exc
            if eng == "gemini" and _is_quota_or_rate_error(exc):
                gemini_state["disabled"] = True
                print(
                    f"[tts] Gemini quota/rate hit on {group_tag} ({exc}); switching remaining chapters to Kokoro.",
                    flush=True,
                )
            else:
                print(f"[tts] Engine '{eng}' failed on {group_tag} ({exc}); trying next...", flush=True)
    raise RuntimeError(f"All TTS engines failed on {group_tag}: {last_err}") from last_err


def synthesize_episode_beats(
    beats: list[tuple[int, Chapter, Beat]],
    beat_media: list,
    work_dir: Path,
    voice: str = "",
    rate: str = DEFAULT_RATE,
    engine: str = "",
) -> tuple[list[BeatTiming], float, str]:
    """Batch narrated beats per chapter (1 TTS call/chapter) + real clip audio with exact word timings."""
    chosen = (engine or os.getenv("TTS_ENGINE", DEFAULT_TTS_ENGINE)).strip().lower()
    if chosen == "auto":
        chain = ["gemini", "kokoro", "edge"] if os.getenv("GEMINI_API_KEY", "").strip() else ["kokoro", "edge"]
    else:
        chain = [chosen, *[e for e in ("kokoro", "edge") if e != chosen]]

    audio_dir = work_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    speed = _rate_to_speed(rate)
    gemini_state: dict[str, bool] = {"disabled": False}

    # Partition beats into contiguous runs: either a single real-audio clip or a chapter narration batch.
    runs: list[tuple[str, list[int]]] = []
    for idx, (ch_idx, _ch, beat) in enumerate(beats):
        sm = beat_media[idx] if idx < len(beat_media) else None
        is_real_clip = (
            beat.audio_mode == "clip_only"
            and sm is not None
            and sm.kind == "video"
            and getattr(sm, "has_audio", False)
        )
        if is_real_clip:
            runs.append(("clip", [idx]))
        elif runs and runs[-1][0] == "tts" and beats[runs[-1][1][0]][0] == ch_idx:
            runs[-1][1].append(idx)
        else:
            runs.append(("tts", [idx]))

    timings: list[BeatTiming] = []
    engines_used: list[str] = []
    cursor = 0.05
    prev_chapter_idx = -1

    for r_idx, (kind, indices) in enumerate(runs):
        first_ch_idx, first_ch, _ = beats[indices[0]]
        if first_ch_idx != prev_chapter_idx and r_idx > 0:
            cursor += first_ch.pause_before_s
        prev_chapter_idx = first_ch_idx

        if kind == "clip":
            idx = indices[0]
            ch_idx, chapter, beat = beats[idx]
            sm = beat_media[idx]
            out_wav = audio_dir / f"beat_{idx:03d}_{beat.id}.wav"
            clip_dur = extract_clip_audio(sm.path, out_wav, start_s=sm.start_s, end_s=sm.end_s)
            caption_ref = beat.quote_text.strip() or strip_tts_tags(beat.narration)
            words = _align_words_with_whisper(out_wav, caption_ref, offset=cursor, duration=clip_dur)
            beat_start = 0.0 if idx == 0 else cursor
            speech_end = cursor + clip_dur
            beat_end = speech_end + beat.pause_after_s
            timings.append(
                BeatTiming(
                    beat_id=beat.id,
                    chapter_index=ch_idx,
                    chapter_title=chapter.title,
                    start=beat_start,
                    end=beat_end,
                    speech_start=cursor,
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
            print(f"[tts] Clip {idx + 1}/{len(beats)} ({beat.id}): {clip_dur:.2f}s [clip]", flush=True)
            continue

        group_tag = f"ch_{first_ch_idx:02d}_g{r_idx:02d}"
        group_wav = audio_dir / f"{group_tag}.wav"
        texts = [(beats[i][2].narration.strip() or beats[i][2].quote_text.strip()) for i in indices]
        print(f"[tts] Synthesizing {group_tag} ({len(indices)} beat(s))...", flush=True)
        eng_label, rel_words = _synthesize_group_audio(
            texts=texts,
            group_wav=group_wav,
            chain=chain,
            voice=voice,
            rate=rate,
            speed=speed,
            is_opening=(r_idx == 0),
            gemini_state=gemini_state,
            audio_dir=audio_dir,
            group_tag=group_tag,
        )
        if eng_label not in engines_used:
            engines_used.append(eng_label)
        group_dur = get_audio_duration(group_wav)
        slices = _split_words_into_beats(texts, rel_words, group_dur)
        print(f"[tts] Ready {group_tag}: {group_dur:.2f}s [{eng_label}]", flush=True)

        for local_i, (idx, (rs, re_s, ws)) in enumerate(zip(indices, slices, strict=True)):
            ch_idx, chapter, beat = beats[idx]
            beat_wav = audio_dir / f"beat_{idx:03d}_{beat.id}.wav"
            seg_dur = _slice_wav(group_wav, beat_wav, rs, re_s)
            beat_start = 0.0 if idx == 0 else cursor
            shifted_words = [
                WordTiming(
                    text=w.text,
                    start=cursor + max(0.0, w.start - rs),
                    end=cursor + min(seg_dur, max(max(0.0, w.start - rs) + 0.05, w.end - rs)),
                )
                for w in ws
            ]
            speech_start = cursor
            speech_end = cursor + seg_dur
            is_last_beat = idx == len(beats) - 1
            extra_tail = 0.65 if is_last_beat else (beat.pause_after_s if local_i == len(indices) - 1 else 0.04)
            beat_end = speech_end + extra_tail
            is_quote_display = bool(beat.quote_text.strip() and not beat.narration.strip())
            timings.append(
                BeatTiming(
                    beat_id=beat.id,
                    chapter_index=ch_idx,
                    chapter_title=chapter.title,
                    start=beat_start,
                    end=beat_end,
                    speech_start=speech_start,
                    speech_end=speech_end,
                    audio_path=str(beat_wav),
                    audio_source="tts",
                    is_quote=is_quote_display or bool(beat.quote_text.strip()),
                    quote_text=beat.quote_text.strip(),
                    attribution=beat.attribution.strip(),
                    words=shifted_words,
                )
            )
            cursor = beat_end

    voice_summary = ", ".join(engines_used) if engines_used else "clip-only"
    return timings, cursor, voice_summary
