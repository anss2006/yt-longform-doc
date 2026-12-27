from __future__ import annotations

import subprocess
import wave
from pathlib import Path

import numpy as np

from src.schema import BeatTiming

SAMPLE_RATE = 48_000


def _write_stereo_wav(path: Path, samples: np.ndarray) -> None:
    safe = np.nan_to_num(samples, nan=0.0, posinf=1.0, neginf=-1.0)
    clipped = np.clip(safe, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype(np.int16)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


def _read_wav_stereo(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        frames = wf.readframes(wf.getnframes())
        channels = wf.getnchannels()
        arr = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
        if channels == 1:
            return np.stack([arr, arr], axis=1)
        return arr.reshape(-1, channels)[:, :2]


def _add_felt_pluck_layer(
    buf_l: np.ndarray,
    buf_r: np.ndarray,
    start_s: float,
    end_s: float,
    notes_hz: tuple[float, ...],
    step_s: float,
    amp: float,
) -> None:
    """Add soft, warm, low-register felt-piano/Rhodes-like decaying harmonic tones (zero harsh sine drone)."""
    cursor = start_s
    idx = 0
    while cursor < end_s - 0.15:
        freq = notes_hz[idx % len(notes_hz)]
        dur = min(step_s * 1.6, end_s - cursor)
        i0 = max(0, int(cursor * SAMPLE_RATE))
        n = min(len(buf_l) - i0, int(dur * SAMPLE_RATE))
        if n <= 10:
            break
        t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
        env = (1.0 - np.exp(-t / 0.018)) * np.exp(-t / (step_s * 0.65))
        tone = (
            0.70 * np.sin(2.0 * np.pi * freq * t)
            + 0.22 * np.sin(2.0 * np.pi * freq * 2.0 * t) * np.exp(-t / 0.45)
            + 0.08 * np.sin(2.0 * np.pi * freq * 3.0 * t) * np.exp(-t / 0.22)
        )
        pan = 0.42 if idx % 2 == 0 else 0.58
        buf_l[i0 : i0 + n] += tone * env * amp * (1.0 - pan * 0.35)
        buf_r[i0 : i0 + n] += tone * env * amp * (0.65 + pan * 0.35)
        cursor += step_s
        idx += 1


def _add_sub_pulse_layer(
    buf_l: np.ndarray,
    buf_r: np.ndarray,
    start_s: float,
    end_s: float,
    root_hz: float,
    bpm: float,
    amp: float,
) -> None:
    """Add an understated documentary tension pulse (felt low-end heartbeat, no cheesy EDM kicks)."""
    beat_s = 60.0 / bpm
    cursor = start_s
    while cursor < end_s - 0.1:
        dur = min(0.42, end_s - cursor)
        i0 = max(0, int(cursor * SAMPLE_RATE))
        n = min(len(buf_l) - i0, int(dur * SAMPLE_RATE))
        if n <= 10:
            break
        t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
        env = (1.0 - np.exp(-t / 0.022)) * np.exp(-t / 0.13)
        pulse = (np.sin(2.0 * np.pi * root_hz * t) + 0.35 * np.sin(2.0 * np.pi * root_hz * 1.5 * t)) * env * amp
        buf_l[i0 : i0 + n] += pulse
        buf_r[i0 : i0 + n] += pulse
        cursor += beat_s


def _add_chapter_hit(buf: np.ndarray, at_s: float, amp: float = 0.048) -> None:
    """Restrained low muffled swell at major act pivots only (zero whoosh/pop clutter)."""
    if at_s < 0.08:
        return
    i0 = int(at_s * SAMPLE_RATE)
    n = min(len(buf) - i0, int(1.0 * SAMPLE_RATE))
    if n <= 20:
        return
    t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
    env = (1.0 - np.exp(-t / 0.032)) * np.exp(-t / 0.40)
    freq = 72.0 - 26.0 * (t / 1.0)
    phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    sig = np.sin(phase) * env * amp
    buf[i0 : i0 + n, 0] += sig
    buf[i0 : i0 + n, 1] += sig


def _add_micro_foley(buf: np.ndarray, events: list[tuple[float, str]], seed: int = 23) -> None:
    """Add ultra-restrained tactile foley ONLY on physical primary artifacts (-27 to -32 dBFS).

    'paper' = soft muffled paper brush on text_document entry.
    'tick'  = quiet low mechanical click when a terminal line appears.
    'stat'  = damped low tactile thump on monumental editorial_stat entry.
    """
    if not events:
        return
    rng = np.random.default_rng(seed)
    n_total = len(buf)
    for at_s, kind in events:
        i0 = int(max(0.0, at_s) * SAMPLE_RATE)
        if i0 >= n_total - 100:
            continue
        if kind == "paper":
            n = min(n_total - i0, int(0.24 * SAMPLE_RATE))
            raw = rng.normal(0.0, 1.0, size=n).astype(np.float32)
            # Soft moving-average lowpass approximates brushed cotton paper (no harsh hiss).
            kernel = np.ones(18, dtype=np.float32) / 18.0
            smooth = np.convolve(raw, kernel, mode="same")
            diff = np.diff(smooth, prepend=smooth[0]) * 3.0
            t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
            env = np.sin(np.pi * np.clip(t / 0.24, 0.0, 1.0)) ** 1.3
            sig = diff * env * 0.026
            buf[i0 : i0 + n, 0] += sig
            buf[i0 : i0 + n, 1] += sig * 0.92
        elif kind == "tick":
            n = min(n_total - i0, int(0.024 * SAMPLE_RATE))
            t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
            env = np.exp(-t / 0.0045)
            body = np.sin(2.0 * np.pi * 620.0 * t) * 0.5 + rng.normal(0.0, 0.25, size=n).astype(np.float32)
            sig = body * env * 0.024
            buf[i0 : i0 + n, 0] += sig
            buf[i0 : i0 + n, 1] += sig
        elif kind == "stat":
            n = min(n_total - i0, int(0.28 * SAMPLE_RATE))
            t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
            env = (1.0 - np.exp(-t / 0.008)) * np.exp(-t / 0.085)
            sig = np.sin(2.0 * np.pi * (82.0 - 30.0 * (t / 0.28)) * t) * env * 0.036
            buf[i0 : i0 + n, 0] += sig
            buf[i0 : i0 + n, 1] += sig


def generate_documentary_underscore(
    duration: float,
    seed: int = 17,
    beat_timings: list[BeatTiming] | None = None,
) -> np.ndarray:
    """Dynamic act-based documentary score with mood shifts, subtle tension pulses, and silence drops."""
    n_samples = int(np.ceil(duration * SAMPLE_RATE))
    rng = np.random.default_rng(seed)
    left = np.zeros(n_samples, dtype=np.float32)
    right = np.zeros(n_samples, dtype=np.float32)

    spans: list[tuple[float, float, str]] = []
    if beat_timings:
        for bt in beat_timings:
            if not spans or spans[-1][2] != bt.chapter_mood or (bt.start - spans[-1][1] > 2.5):
                spans.append((bt.start, bt.end, bt.chapter_mood))
            else:
                spans[-1] = (spans[-1][0], bt.end, bt.chapter_mood)
    else:
        spans = [(0.0, duration, "curious")]

    for st, en, mood in spans:
        if mood == "tension":
            _add_sub_pulse_layer(left, right, st, en, root_hz=55.0, bpm=94.0, amp=0.22)
            _add_felt_pluck_layer(left, right, st, en, (110.0, 130.81, 123.47, 110.0), step_s=1.28, amp=0.14)
        elif mood == "build":
            _add_sub_pulse_layer(left, right, st, en, root_hz=65.41, bpm=104.0, amp=0.16)
            _add_felt_pluck_layer(left, right, st, en, (130.81, 164.81, 196.0, 174.61), step_s=1.15, amp=0.18)
        elif mood == "resolve":
            _add_felt_pluck_layer(
                left, right, st, en, (130.81, 196.0, 220.0, 246.94, 174.61, 220.0), step_s=1.9, amp=0.20
            )
        else:
            notes = (110.0, 164.81, 196.0, 146.83, 130.81, 196.0)
            _add_felt_pluck_layer(left, right, st, en, notes, step_s=1.65, amp=0.16)

    t = np.arange(n_samples, dtype=np.float32) / SAMPLE_RATE
    warm = 0.045 * np.sin(2.0 * np.pi * 55.0 * t + rng.uniform(0.0, 0.2))
    left += warm
    right += warm * 0.96

    stereo = np.stack([left, right], axis=1)
    peak = float(np.max(np.abs(stereo))) or 1.0
    stereo = (stereo / peak) * 0.068

    if beat_timings:
        prev_ch = beat_timings[0].chapter_index
        for bt in beat_timings[1:]:
            if bt.chapter_index != prev_ch:
                _add_chapter_hit(stereo, max(0.0, bt.start - 0.05), amp=0.048)
                prev_ch = bt.chapter_index
            if bt.silence_before_s > 0.05 or bt.audio_source == "clip":
                drop_start = max(0.0, bt.speech_start - max(0.55, bt.silence_before_s))
                drop_end = min(duration, bt.speech_end if bt.audio_source == "clip" else bt.speech_start + 0.35)
                i0, i1 = int(drop_start * SAMPLE_RATE), int(drop_end * SAMPLE_RATE)
                fade_in_n = min((i1 - i0) // 2, int(0.24 * SAMPLE_RATE))
                fade_out_n = min((i1 - i0) // 2, int(0.30 * SAMPLE_RATE))
                if fade_in_n > 10 and i1 > i0:
                    floor = 0.08 if bt.audio_source == "clip" else 0.0
                    gain = np.full(i1 - i0, floor, dtype=np.float32)
                    gain[:fade_in_n] = np.linspace(1.0, floor, fade_in_n, dtype=np.float32)
                    gain[-fade_out_n:] = np.linspace(floor, 1.0, fade_out_n, dtype=np.float32)
                    stereo[i0:i1] *= gain[:, None]

    fade_in = min(n_samples, int(1.0 * SAMPLE_RATE))
    fade_out = min(n_samples, int(2.2 * SAMPLE_RATE))
    if fade_in > 0:
        stereo[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)[:, None]
    if fade_out > 0:
        stereo[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)[:, None]
    return stereo


def _process_narrator_eq(raw_wav: Path, out_wav: Path) -> None:
    """Crisp, warm, modern documentary voice chain (natural body, articulate presence, clean leveling)."""
    af = (
        "highpass=f=78,"
        "equalizer=f=150:t=q:w=1.1:g=2.2,"
        "equalizer=f=320:t=q:w=1.5:g=-1.2,"
        "equalizer=f=3200:t=q:w=1.1:g=2.0,"
        "treble=g=1.4:f=9000,"
        "lowpass=f=15500,"
        "acompressor=threshold=-20dB:ratio=2.8:attack=8:release=120:makeup=2.0"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(raw_wav),
            "-af",
            af,
            "-ar",
            str(SAMPLE_RATE),
            "-ac",
            "2",
            str(out_wav),
        ],
        check=True,
    )


def build_master_audio(
    beat_timings: list[BeatTiming],
    total_duration: float,
    out_wav: Path,
    seed: int = 17,
    enable_underscore: bool = True,
    foley_events: list[tuple[float, str]] | None = None,
) -> Path:
    """Mix warm-EQ narration + real interview clips + J-cut crossfades + dynamic score + micro-foley at -14 LUFS."""
    n_total = int(np.ceil((total_duration + 0.15) * SAMPLE_RATE))
    narrator_track = np.zeros((n_total, 2), dtype=np.float32)
    clip_track = np.zeros((n_total, 2), dtype=np.float32)

    for bt in beat_timings:
        clip = _read_wav_stereo(Path(bt.audio_path))
        start_idx = max(0, int(bt.speech_start * SAMPLE_RATE))
        end_idx = min(n_total, start_idx + len(clip))
        if end_idx <= start_idx:
            continue
        segment = clip[: end_idx - start_idx].copy()
        # Slightly longer smooth J-cut fade on real interview stage room tone (no digital cliff).
        fade_s = 0.085 if bt.audio_source == "clip" else 0.014
        fade = min(len(segment) // 4, int(fade_s * SAMPLE_RATE))
        if fade > 0:
            segment[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)[:, None]
            segment[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
        if bt.audio_source == "clip":
            clip_track[start_idx:end_idx] += segment
        else:
            narrator_track[start_idx:end_idx] += segment

    raw_narr = out_wav.with_name(out_wav.stem + "_narr_raw.wav")
    eq_narr = out_wav.with_name(out_wav.stem + "_narr_eq.wav")
    _write_stereo_wav(raw_narr, narrator_track)
    _process_narrator_eq(raw_narr, eq_narr)
    narr_eq = _read_wav_stereo(eq_narr)[:n_total]
    raw_narr.unlink(missing_ok=True)
    eq_narr.unlink(missing_ok=True)
    if len(narr_eq) < n_total:
        narr_eq = np.pad(narr_eq, ((0, n_total - len(narr_eq)), (0, 0)))

    speech_mix = narr_eq * 1.02 + clip_track * 1.00

    if enable_underscore:
        bed = generate_documentary_underscore(
            n_total / SAMPLE_RATE,
            seed=seed,
            beat_timings=beat_timings,
        )[:n_total]
        mag = np.max(np.abs(speech_mix), axis=1)
        win_len = int(0.16 * SAMPLE_RATE)
        win = np.ones(win_len, dtype=np.float32) / float(win_len)
        activity = np.clip(np.convolve(mag, win, mode="same") * 7.5, 0.0, 1.0)
        duck_gain = 1.0 - 0.58 * activity
        mixed = speech_mix + bed * duck_gain[:, None]
    else:
        mixed = speech_mix

    if foley_events:
        _add_micro_foley(mixed, foley_events, seed=seed + 7)

    raw_mix = out_wav.with_name(out_wav.stem + "_raw.wav")
    _write_stereo_wav(raw_mix, mixed)

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(raw_mix),
            "-af",
            "loudnorm=I=-14:TP=-1.5:LRA=11",
            "-ar",
            str(SAMPLE_RATE),
            "-ac",
            "2",
            str(out_wav),
        ],
        check=True,
    )
    raw_mix.unlink(missing_ok=True)
    return out_wav
