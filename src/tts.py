from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import subprocess
import urllib.request
from pathlib import Path

import edge_tts
import numpy as np
import soundfile as sf

from src.schema import Beat, BeatTiming, Chapter, WordTiming

DEFAULT_TTS_ENGINE = "auto"  # single engine per episode: gemini -> kokoro -> edge
DEFAULT_GEMINI_VOICE = "Orus"  # crisp, engaging, firm storyteller (overrides via GEMINI_TTS_VOICE)
DEFAULT_KOKORO_VOICE = "am_fenrir+am_michael"  # alert, warm narrative blend
DEFAULT_EDGE_VOICE = "en-US-AndrewNeural"
FALLBACK_EDGE_VOICES = (
    "en-US-AndrewNeural",
    "en-US-BrianNeural",
    "en-US-GuyNeural",
    "en-US-ChristopherNeural",
)
DEFAULT_RATE = "+4%"  # natural modern documentary pace (~5:00-6:00 target, not rushed)
TICKS_PER_SECOND = 10_000_000.0
# Keep Gemini TTS to 1-2 requests/video (well under Free Tier 10 RPD and 16,384 output token limit).
MAX_WORDS_PER_GEMINI_CALL = 480

KOKORO_CACHE_DIR = Path.home() / ".cache" / "kokoro"
KOKORO_MODEL_URL = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/kokoro-v1.0.fp16.onnx"
)
KOKORO_VOICES_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/voices-v1.0.bin"

_KOKORO_INSTANCE = None
_WHISPER_INSTANCE = None
_TTS_TAG_RE = re.compile(r"\s*<[^>]+>\s*")
_PAUSE_TAG_RE = re.compile(r"\s*<(?:short|long)\s+pause>\s*", re.IGNORECASE)


def strip_tts_tags(text: str, replace_pause_with: str = " ") -> str:
    """Remove inline Gemini vocal/pause tags (e.g. '<short pause>', '<breath>') cleanly."""
    cleaned = _PAUSE_TAG_RE.sub(replace_pause_with, text)
    cleaned = _TTS_TAG_RE.sub(" ", cleaned)
    if "..." in replace_pause_with:
        cleaned = re.sub(r"\.\s*\.\.\.", "...", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


_ONES = (
    "",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
)
_TENS = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
_YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")


def _two_digit_words(n: int) -> str:
    if n < 20:
        return _ONES[n]
    tens, ones = divmod(n, 10)
    return f"{_TENS[tens]}-{_ONES[ones]}" if ones else _TENS[tens]


def normalize_tts_years(text: str) -> str:
    """Convert 4-digit years (1900-2099) to natural spoken English for TTS only.

    Prevents Kokoro/espeak-ng from reading 1991 as 'nineteen hundred ninety-one'.
    Never applied to beat.narration so subtitles keep clean numerals.
    """

    def _repl(match: re.Match[str]) -> str:
        year = int(match.group(1))
        century, rem = divmod(year, 100)
        if century == 19:
            if rem == 0:
                return "nineteen hundred"
            if rem < 10:
                return f"nineteen oh {_ONES[rem]}"
            return f"nineteen {_two_digit_words(rem)}"
        # 2000-2099
        if rem == 0:
            return "two thousand"
        if rem < 10:
            return f"two thousand and {_ONES[rem]}"
        return f"twenty {_two_digit_words(rem)}"

    return _YEAR_RE.sub(_repl, text)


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
    """Convert Edge-style '+8%' string to Kokoro numeric multiplier (alert documentary pacing)."""
    cleaned = rate.strip().replace("%", "")
    try:
        pct = float(cleaned)
        return max(0.92, min(1.20, 1.0 + (pct / 100.0)))
    except ValueError:
        return 1.06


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
        return (styles[0] * 0.60) + (styles[1] * 0.40)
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
        "areverse,silenceremove=start_periods=1:start_threshold=-44dB:start_silence=0.08,areverse",
        "-ar",
        "48000",
        "-ac",
        "2",
        str(dst_wav),
    ]
    subprocess.run(cmd, check=True)


def _synthesize_chunk_kokoro(text: str, out_wav: Path, voice_spec: str, speed: float) -> None:
    kokoro = _get_kokoro()
    voice_arg = _resolve_kokoro_voice(kokoro, voice_spec)
    samples, sr = kokoro.create(strip_tts_tags(text, replace_pause_with=" ... "), voice=voice_arg, speed=speed)
    raw_wav = out_wav.with_name(out_wav.stem + "_kraw.wav")
    sf.write(str(raw_wav), samples, sr)
    _trim_and_resample(raw_wav, out_wav)
    raw_wav.unlink(missing_ok=True)


def _synthesize_chunk_gemini(text: str, out_wav: Path, voice: str) -> None:
    """Expressive single-voice Gemini 3.8 Flash TTS call following official prompting best practices.

    Uses a SHORT, constant style string (no long Director's Notes paragraph, no meta-instructions)
    so voice identity stays locked across 1-2 calls per episode while sounding genuinely human.
    """
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY not set")
    from google import genai

    # Crisp, natural documentary delivery (no slow breathy whisper drag).
    default_style = (
        "Crisp, natural, engaging modern YouTube documentary narrator. "
        "Conversational and grounded, speaking briskly with forward momentum. "
        "Clean articulation, subtle tension, zero melodrama, zero breathy whispering, "
        "and no slow dramatic pauses."
    )
    style = os.getenv("GEMINI_TTS_STYLE", "").strip() or default_style
    client = genai.Client(
        api_key=api_key,
        http_options={
            "api_version": "v1beta",
            "timeout": 120_000,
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
    raw_atempo = os.getenv("GEMINI_TTS_ATEMPO", "").strip()
    if raw_atempo:
        try:
            tempo = float(raw_atempo)
        except ValueError:
            tempo = 1.0
        if 0.75 <= tempo <= 1.35 and abs(tempo - 1.0) >= 0.01:
            paced_wav = out_wav.with_name(out_wav.stem + "_paced.wav")
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-v",
                    "error",
                    "-i",
                    str(out_wav),
                    "-af",
                    f"atempo={tempo:.4f}",
                    "-ar",
                    "48000",
                    "-ac",
                    "2",
                    str(paced_wav),
                ],
                check=True,
            )
            paced_wav.replace(out_wav)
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
        "highpass=f=85,lowpass=f=13500,acompressor=threshold=-20dB:ratio=2.4:attack=10:release=140:makeup=2.0",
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
    """Align a contiguous narration chunk's word timestamps back onto each beat slice."""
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
        next_toks = [_norm_tok(x) for x in clean_texts[b_idx + 1].split()[:3]]
        prev_end_tok = _norm_tok(clean_texts[b_idx].split()[-1]) if clean_texts[b_idx].split() else ""
        first_tok = next_toks[0] if next_toks else ""
        best_idx = approx
        best_score = -1
        # Generous search window (±12 words) keeps beat boundaries crisp even across 400-word chunks.
        lo = max(splits[-1] + 1, approx - 12)
        hi = min(n_words - (n_beats - 1 - b_idx), approx + 12)
        for cand in range(lo, hi + 1):
            wt = _norm_tok(all_words[cand].text)
            score = 0
            if first_tok and wt == first_tok:
                score += 5
            elif first_tok and len(wt) >= 3 and len(first_tok) >= 3 and wt[:3] == first_tok[:3]:
                score += 2
            if cand > 0 and prev_end_tok and _norm_tok(all_words[cand - 1].text) == prev_end_tok:
                score += 4
            if cand > 0 and all_words[cand - 1].text.strip().endswith((".", "!", "?", "—")):
                score += 2
            if len(next_toks) > 1 and cand + 1 < n_words and _norm_tok(all_words[cand + 1].text) == next_toks[1]:
                score += 4
            if len(next_toks) > 2 and cand + 2 < n_words and _norm_tok(all_words[cand + 2].text) == next_toks[2]:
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


def _snap_cut_to_silence_trough(
    wav_data: np.ndarray,
    sr: int,
    target_s: float,
    min_s: float,
    max_s: float,
) -> float:
    """Snap a beat slice boundary to the quietest 15ms RMS trough in [min_s, max_s]."""
    n_samples = len(wav_data)
    if n_samples == 0 or max_s <= min_s + 0.015:
        return target_s
    lo = max(0, min(n_samples - 1, int(round(min_s * sr))))
    hi = max(lo + 1, min(n_samples, int(round(max_s * sr))))
    win = max(1, int(round(0.015 * sr)))
    if hi - lo <= win:
        return target_s
    mono_sq = np.mean(wav_data[lo:hi] ** 2, axis=1)
    kernel = np.ones(win, dtype=np.float32) / float(win)
    energy = np.convolve(mono_sq, kernel, mode="valid")
    if len(energy) == 0:
        return target_s
    best_rel = int(np.argmin(energy))
    return (lo + best_rel + win // 2) / float(sr)


def _slice_wav(src_wav: Path, dst_wav: Path, start_s: float, end_s: float) -> float:
    """Slice [start_s, end_s] from a 48kHz stereo PCM WAV cleanly with 6ms click-free edge fades."""
    data, sr = sf.read(str(src_wav), dtype="float32", always_2d=True)
    i0 = max(0, min(len(data), int(round(start_s * sr))))
    i1 = max(i0 + 1, min(len(data), int(round(end_s * sr))))
    seg = data[i0:i1].copy()
    fade_n = min(len(seg) // 6, int(round(0.018 * sr)))
    if fade_n > 1:
        lin = np.linspace(0.0, 1.0, fade_n, dtype=np.float32)
        ramp = (0.5 * (1.0 - np.cos(np.pi * lin))).astype(np.float32)[:, None]
        seg[:fade_n] *= ramp
        seg[-fade_n:] *= ramp[::-1]
    sf.write(str(dst_wav), seg, sr, subtype="PCM_16")
    return (i1 - i0) / float(sr)


def _beat_tts_text(beat: Beat) -> str:
    """Return expressive TTS transcript with spoken-year normalization (subtitles stay clean)."""
    raw = beat.tts_text.strip() or beat.narration.strip() or beat.quote_text.strip()
    return normalize_tts_years(raw)


def _beat_caption_text(beat: Beat) -> str:
    """Return clean sentence-case caption reference text (tags stripped)."""
    return strip_tts_tags(beat.narration.strip() or beat.quote_text.strip())


def _partition_narration_chunks(
    narr_indices: list[int],
    beats: list[tuple[int, Chapter, Beat]],
    max_words: int = MAX_WORDS_PER_GEMINI_CALL,
) -> list[list[int]]:
    """Split ALL narrated beats into 1-2 balanced calls regardless of chapter/clip interleaving."""
    if not narr_indices:
        return []
    word_counts = [len(strip_tts_tags(_beat_tts_text(beats[i][2])).split()) for i in narr_indices]
    total_words = sum(word_counts)
    if total_words <= max_words:
        return [list(narr_indices)]

    # Split cleanly at the beat boundary closest to total_words / n_parts.
    n_parts = max(2, (total_words + max_words - 1) // max_words)
    target = total_words / float(n_parts)
    chunks: list[list[int]] = []
    cur: list[int] = []
    cur_w = 0
    for idx, wc in zip(narr_indices, word_counts, strict=True):
        is_chapter_break = bool(cur) and beats[idx][0] != beats[cur[-1]][0]
        near_target_chapter = is_chapter_break and (0.78 * target <= cur_w <= max_words)
        if cur and cur_w + wc > max_words and len(chunks) < n_parts - 1:
            chunks.append(cur)
            cur = [idx]
            cur_w = wc
        elif cur and len(chunks) < n_parts - 1 and near_target_chapter:
            chunks.append(cur)
            cur = [idx]
            cur_w = wc
        elif cur and len(chunks) < n_parts - 1 and cur_w >= target and (cur_w + wc - target) > (target - cur_w):
            chunks.append(cur)
            cur = [idx]
            cur_w = wc
        else:
            cur.append(idx)
            cur_w += wc
    if cur:
        chunks.append(cur)
    return chunks


def _synthesize_all_chunks_with_engine(
    eng: str,
    chunks: list[list[int]],
    beats: list[tuple[int, Chapter, Beat]],
    audio_dir: Path,
    voice: str,
    rate: str,
    speed: float,
) -> tuple[str, dict[int, tuple[Path, float, list[WordTiming]]]]:
    """Synthesize EVERY narration chunk using ONE single engine & voice.

    Raises on any failure so the caller can atomically fall back for the ENTIRE episode —
    guaranteeing zero mid-video voice switching.
    """
    if eng == "gemini":
        g_voice = os.getenv("GEMINI_TTS_VOICE", DEFAULT_GEMINI_VOICE).strip() or DEFAULT_GEMINI_VOICE
        eng_label = f"gemini-3.8-flash-tts:{g_voice}"
    elif eng == "kokoro":
        k_voice = (
            voice
            if voice and (voice.startswith(("am_", "af_", "bm_", "bf_")) or "+" in voice)
            else os.getenv("KOKORO_VOICE", DEFAULT_KOKORO_VOICE)
        )
        eng_label = f"kokoro-82m:{k_voice}"
    elif eng == "edge":
        ev = voice if voice.startswith("en-") else DEFAULT_EDGE_VOICE
        eng_label = f"edge-tts:{ev}"
    else:
        raise ValueError(f"Unknown TTS engine: {eng}")

    per_beat: dict[int, tuple[Path, float, list[WordTiming]]] = {}
    for c_idx, idx_list in enumerate(chunks):
        raw_texts = [_beat_tts_text(beats[i][2]) for i in idx_list]
        caption_texts = [_beat_caption_text(beats[i][2]) for i in idx_list]
        combined = " <short pause> ".join(t for t in raw_texts if t)
        chunk_wav = audio_dir / f"{eng}_part_{c_idx:02d}.wav"
        print(
            f"[tts] Synthesizing {eng_label} part {c_idx + 1}/{len(chunks)} ({len(idx_list)} beat(s))...",
            flush=True,
        )
        if eng == "gemini":
            _synthesize_chunk_gemini(combined, chunk_wav, voice=g_voice)
            dur = get_audio_duration(chunk_wav)
            rel_words = _align_words_with_whisper(chunk_wav, " ".join(caption_texts), offset=0.0, duration=dur)
        elif eng == "kokoro":
            _synthesize_chunk_kokoro(combined, chunk_wav, voice_spec=k_voice, speed=speed)
            dur = get_audio_duration(chunk_wav)
            rel_words = _align_words_with_whisper(chunk_wav, " ".join(caption_texts), offset=0.0, duration=dur)
        else:
            raw_mp3 = audio_dir / f"{eng}_part_{c_idx:02d}_raw.mp3"
            edge_words = asyncio.run(_synthesize_edge_raw(combined, raw_mp3, ev, rate))
            if not raw_mp3.exists() or raw_mp3.stat().st_size <= 1000:
                raise RuntimeError(f"Edge TTS returned empty audio for part {c_idx + 1}")
            edge_raw_dur = get_audio_duration(raw_mp3)
            _trim_and_resample(raw_mp3, chunk_wav)
            raw_mp3.unlink(missing_ok=True)
            dur = get_audio_duration(chunk_wav)
            shift = max(0.0, min((edge_words[0][1] - 0.02) if edge_words else 0.0, edge_raw_dur - dur))
            rel_words = [
                WordTiming(
                    text=wt,
                    start=max(0.0, ws - shift),
                    end=min(dur, max(max(0.0, ws - shift) + 0.05, we - shift)),
                )
                for wt, ws, we in edge_words
            ]

        slices = _split_words_into_beats(caption_texts, rel_words, dur)
        if len(slices) > 1 and chunk_wav.exists():
            chunk_data, chunk_sr = sf.read(str(chunk_wav), dtype="float32", always_2d=True)
            refined = list(slices)
            for si in range(len(refined) - 1):
                cur_s, cur_e, cur_ws = refined[si]
                nxt_s, nxt_e, nxt_ws = refined[si + 1]
                prev_word_end = cur_ws[-1].end if cur_ws else max(cur_s + 0.1, cur_e - 0.1)
                next_word_start = nxt_ws[0].start if nxt_ws else min(nxt_e - 0.1, nxt_s + 0.1)
                mid = 0.5 * (prev_word_end + next_word_start) if next_word_start > prev_word_end else cur_e
                win_lo = max(cur_s + 0.15, min(prev_word_end, mid) - 0.04)
                win_hi = min(nxt_e - 0.15, max(next_word_start, mid) + 0.04)
                cut_s = _snap_cut_to_silence_trough(chunk_data, chunk_sr, cur_e, win_lo, win_hi)
                refined[si] = (cur_s, cut_s, cur_ws)
                refined[si + 1] = (cut_s, nxt_e, nxt_ws)
            slices = refined
        print(f"[tts] Ready part {c_idx + 1}/{len(chunks)}: {dur:.2f}s [{eng_label}]", flush=True)
        for idx, (rs, re_s, ws) in zip(idx_list, slices, strict=True):
            beat = beats[idx][2]
            beat_wav = audio_dir / f"beat_{idx:03d}_{beat.id}.wav"
            seg_dur = _slice_wav(chunk_wav, beat_wav, rs, re_s)
            norm_words = [
                WordTiming(
                    text=w.text,
                    start=max(0.0, w.start - rs),
                    end=min(seg_dur, max(max(0.0, w.start - rs) + 0.05, w.end - rs)),
                )
                for w in ws
            ]
            per_beat[idx] = (beat_wav, seg_dur, norm_words)

    return eng_label, per_beat


def synthesize_episode_beats(
    beats: list[tuple[int, Chapter, Beat]],
    beat_media: list,
    work_dir: Path,
    voice: str = "",
    rate: str = DEFAULT_RATE,
    engine: str = "",
) -> tuple[list[BeatTiming], float, str]:
    """Synthesize ALL narration with strictly ONE consistent voice (1-2 Gemini calls/episode) + real clip audio."""
    chosen = (engine or os.getenv("TTS_ENGINE", DEFAULT_TTS_ENGINE)).strip().lower()
    strict_gemini = os.getenv("TTS_STRICT_GEMINI", "false").strip().lower() in {"1", "true", "yes"}
    if chosen == "auto":
        chain = ["gemini", "kokoro", "edge"] if os.getenv("GEMINI_API_KEY", "").strip() else ["kokoro", "edge"]
    elif chosen == "gemini" and strict_gemini:
        chain = ["gemini"]
    else:
        chain = [chosen, *[e for e in ("kokoro", "edge") if e != chosen]]

    audio_dir = work_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    speed = _rate_to_speed(rate)

    narr_indices: list[int] = []
    clip_indices: set[int] = set()
    for idx, (_ch_idx, _ch, beat) in enumerate(beats):
        sm = beat_media[idx] if idx < len(beat_media) else None
        is_real_clip = (
            beat.audio_mode == "clip_only"
            and sm is not None
            and sm.kind == "video"
            and getattr(sm, "has_audio", False)
        )
        if is_real_clip:
            clip_indices.add(idx)
        else:
            narr_indices.append(idx)

    # Atomic single-engine synthesis: never mix two voices inside one video.
    voice_label = "clip-only"
    narr_audio: dict[int, tuple[Path, float, list[WordTiming]]] = {}
    if narr_indices:
        chunks = _partition_narration_chunks(narr_indices, beats)
        last_err: Exception | None = None
        for eng in chain:
            try:
                voice_label, narr_audio = _synthesize_all_chunks_with_engine(
                    eng=eng,
                    chunks=chunks,
                    beats=beats,
                    audio_dir=audio_dir,
                    voice=voice,
                    rate=rate,
                    speed=speed,
                )
                break
            except Exception as exc:
                last_err = exc
                print(
                    f"[tts] Engine '{eng}' failed ({exc}); retrying ENTIRE narration on next single voice...",
                    flush=True,
                )
                narr_audio = {}
        if not narr_audio:
            raise RuntimeError(f"All single-voice TTS engines failed: {last_err}") from last_err

    timings: list[BeatTiming] = []
    cursor = 0.05
    prev_chapter_idx = -1
    for idx, (ch_idx, chapter, beat) in enumerate(beats):
        if ch_idx != prev_chapter_idx and idx > 0:
            cursor += chapter.pause_before_s
        if beat.silence_before_s > 0 and idx > 0:
            cursor += beat.silence_before_s
        prev_chapter_idx = ch_idx

        if idx in clip_indices:
            sm = beat_media[idx]
            out_wav = audio_dir / f"beat_{idx:03d}_{beat.id}.wav"
            clip_dur = extract_clip_audio(sm.path, out_wav, start_s=sm.start_s, end_s=sm.end_s)
            caption_ref = beat.quote_text.strip() or _beat_caption_text(beat)
            words = _align_words_with_whisper(out_wav, caption_ref, offset=cursor, duration=clip_dur)
            beat_start = 0.0 if idx == 0 else cursor
            speech_end = cursor + clip_dur
            beat_end = speech_end + beat.pause_after_s
            timings.append(
                BeatTiming(
                    beat_id=beat.id,
                    chapter_index=ch_idx,
                    chapter_title=chapter.title,
                    chapter_mood=chapter.mood,
                    start=beat_start,
                    end=beat_end,
                    speech_start=cursor,
                    speech_end=speech_end,
                    silence_before_s=beat.silence_before_s,
                    j_cut_s=beat.j_cut_s,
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

        beat_wav, seg_dur, rel_words = narr_audio[idx]
        beat_start = 0.0 if idx == 0 else cursor
        speech_start = cursor
        speech_end = cursor + seg_dur
        is_last = idx == len(beats) - 1
        extra_tail = 0.70 if is_last else beat.pause_after_s
        beat_end = speech_end + extra_tail
        shifted_words = [
            WordTiming(text=w.text, start=speech_start + w.start, end=speech_start + w.end) for w in rel_words
        ]
        timings.append(
            BeatTiming(
                beat_id=beat.id,
                chapter_index=ch_idx,
                chapter_title=chapter.title,
                chapter_mood=chapter.mood,
                start=beat_start,
                end=beat_end,
                speech_start=speech_start,
                speech_end=speech_end,
                silence_before_s=beat.silence_before_s,
                    j_cut_s=beat.j_cut_s,
                audio_path=str(beat_wav),
                audio_source="tts",
                is_quote=bool(beat.quote_text.strip()),
                quote_text=beat.quote_text.strip(),
                attribution=beat.attribution.strip(),
                words=shifted_words,
            )
        )
        cursor = beat_end

    return timings, cursor, voice_label
