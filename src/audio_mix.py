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


def generate_documentary_underscore(duration: float, seed: int = 17) -> np.ndarray:
    """Subtle, warm, restrained documentary ambient underscore (no beats, no plucks, no hype).

    Uses slowly drifting A-minor / D-minor low-register harmonic swells felt quietly beneath speech.
    """
    n_samples = int(np.ceil(duration * SAMPLE_RATE))
    t = np.arange(n_samples, dtype=np.float32) / SAMPLE_RATE
    rng = np.random.default_rng(seed)

    # Gentle warm harmonic chords transitioning every ~24 seconds.
    # Am9 -> Fmaj7 -> Dm9 -> Em7 (calm reflective documentary mood)
    chord_freqs = [
        (55.00, 110.00, 130.81, 196.00),
        (43.65, 87.31, 130.81, 164.81),
        (73.42, 110.00, 130.81, 174.61),
        (82.41, 123.47, 146.83, 196.00),
    ]
    seg_len = 24.0
    left = np.zeros(n_samples, dtype=np.float32)
    right = np.zeros(n_samples, dtype=np.float32)

    # Smooth cross-faded chord weights so transitions never click or jump.
    for c_idx, freqs in enumerate(chord_freqs):
        phase = ((t / seg_len) - c_idx) % len(chord_freqs)
        dist = np.minimum(phase, len(chord_freqs) - phase)
        weight = np.clip(1.0 - dist, 0.0, 1.0)
        weight = weight * weight * (3.0 - 2.0 * weight)
        pad_l = np.zeros(n_samples, dtype=np.float32)
        pad_r = np.zeros(n_samples, dtype=np.float32)
        for i, freq in enumerate(freqs):
            amp = (0.34, 0.22, 0.14, 0.09)[i]
            drift = 0.72 + 0.28 * np.sin(2.0 * np.pi * (0.045 + i * 0.017) * t + c_idx + i)
            detune = 1.0 + (0.0014 if i % 2 == 0 else -0.0014)
            pad_l += amp * drift * np.sin(2.0 * np.pi * freq * t + rng.uniform(0.0, 0.2))
            pad_r += amp * drift * np.sin(2.0 * np.pi * freq * detune * t + 0.45)
        left += weight * pad_l
        right += weight * pad_r

    stereo = np.stack([left, right], axis=1)
    fade_in = min(n_samples, int(1.6 * SAMPLE_RATE))
    fade_out = min(n_samples, int(2.4 * SAMPLE_RATE))
    if fade_in > 0:
        stereo[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)[:, None]
    if fade_out > 0:
        stereo[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)[:, None]
    peak = float(np.max(np.abs(stereo))) or 1.0
    return (stereo / peak) * 0.040  # ~ -28 dBFS before ducking (ultra-clean, never distracts)


def _process_narrator_eq(raw_wav: Path, out_wav: Path) -> None:
    """Warm, intimate documentary voice chain (natural low-mid body, clear presence, soft leveling)."""
    af = (
        "highpass=f=76,"
        "equalizer=f=155:t=q:w=1.1:g=2.0,"
        "equalizer=f=3100:t=q:w=1.2:g=1.6,"
        "treble=g=1.0:f=8500,"
        "lowpass=f=15000,"
        "acompressor=threshold=-21dB:ratio=2.6:attack=10:release=140:makeup=1.8"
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
) -> Path:
    """Mix warm-EQ narration + real interview clip audio + subtle ducked underscore at -14 LUFS."""
    n_total = int(np.ceil((total_duration + 0.15) * SAMPLE_RATE))
    narrator_track = np.zeros((n_total, 2), dtype=np.float32)
    clip_track = np.zeros((n_total, 2), dtype=np.float32)

    for bt in beat_timings:
        clip = _read_wav_stereo(Path(bt.audio_path))
        start_idx = max(0, int(bt.speech_start * SAMPLE_RATE))
        end_idx = min(n_total, start_idx + len(clip))
        if end_idx <= start_idx:
            continue
        segment = clip[: end_idx - start_idx]
        # Tiny 12ms fade edges avoid any micro-click at clip boundaries.
        fade = min(len(segment) // 4, int(0.012 * SAMPLE_RATE))
        if fade > 0:
            segment = segment.copy()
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
        bed = generate_documentary_underscore(n_total / SAMPLE_RATE, seed=seed)[:n_total]
        mag = np.max(np.abs(speech_mix), axis=1)
        win_len = int(0.18 * SAMPLE_RATE)
        win = np.ones(win_len, dtype=np.float32) / float(win_len)
        activity = np.clip(np.convolve(mag, win, mode="same") * 7.5, 0.0, 1.0)
        duck_gain = 1.0 - 0.62 * activity
        mixed = speech_mix + bed * duck_gain[:, None]
    else:
        mixed = speech_mix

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
