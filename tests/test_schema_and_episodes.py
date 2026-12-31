from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from src.bespoke import has_bespoke_builder
from src.episodes import format_chapters, load_library, select_next_episode
from src.media import _wiki_result_is_relevant
from src.schema import Beat, BeatTiming, Chapter, WordTiming
from src.tts import (
    _partition_narration_chunks,
    _snap_cut_to_silence_trough,
    _split_words_into_beats,
    normalize_tts_years,
    strip_tts_tags,
    synthesize_episode_beats,
)


def test_wiki_relevance_rejects_false_matches() -> None:
    assert not _wiki_result_is_relevant("Linus Sebastian", "Canadian YouTuber", ["linus", "torvalds"])
    assert not _wiki_result_is_relevant("Budd Dairy Food Hall", "Food hall in Columbus, Ohio", ["modern", "server"])
    assert not _wiki_result_is_relevant(
        "Atmospheric Carbon Dioxide Tagged by Source.webm", "", ["data", "center", "corridor"]
    )
    assert not _wiki_result_is_relevant(
        "Outstanding Achievement- Janice Shepherd, Grand", "", ["laptop", "coding", "desk"]
    )
    assert _wiki_result_is_relevant("Linus Torvalds", "Finnish software engineer", ["linus", "torvalds"])
    assert _wiki_result_is_relevant("Intel 80386", "Microprocessor", ["intel", "80386"])


def test_strip_tts_tags_cleans_vocal_and_pause_markers() -> None:
    raw = "Overnight. <breath> No backup plan. <short pause> None. <chuckle>"
    assert strip_tts_tags(raw) == "Overnight. No backup plan. None."
    assert strip_tts_tags(raw, replace_pause_with=" ... ") == "Overnight. No backup plan... None."


def test_partition_narration_chunks_caps_api_calls() -> None:
    ch = Chapter(
        id="c1",
        title="Test",
        beats=[
            Beat(id=f"b{i}", kind="editorial_stat", narration=" ".join(["word"] * 120))
            for i in range(6)
        ],
    )
    tuples = [(0, ch, b) for b in ch.beats]
    chunks = _partition_narration_chunks([0, 1, 2, 3, 4, 5], tuples, max_words=480)
    assert len(chunks) == 2
    assert sum(len(c) for c in chunks) == 6


def test_single_voice_invariant_never_mixes_engines(tmp_path: Path) -> None:
    """If Gemini fails mid-episode (e.g. 429 on part 2), ENTIRE episode must fall back to one voice."""
    import numpy as np
    import soundfile as sf

    ch = Chapter(
        id="c1",
        title="Hook",
        beats=[Beat(id=f"b{i}", kind="editorial_stat", narration=" ".join(["word"] * 120)) for i in range(5)],
    )
    tuples = [(0, ch, b) for b in ch.beats]
    gemini_calls = 0

    def fake_gemini(text: str, out_wav: Path, voice: str) -> None:
        nonlocal gemini_calls
        gemini_calls += 1
        if gemini_calls == 2:
            raise RuntimeError("429 Rate limit exceeded")
        sf.write(str(out_wav), np.zeros((4800, 2), dtype=np.float32), 48000, subtype="PCM_16")

    def fake_kokoro(text: str, out_wav: Path, voice_spec: str, speed: float) -> None:
        sf.write(str(out_wav), np.zeros((4800, 2), dtype=np.float32), 48000, subtype="PCM_16")

    with (
        patch.dict("os.environ", {"GEMINI_API_KEY": "fake-key"}),
        patch("src.tts._synthesize_chunk_gemini", side_effect=fake_gemini),
        patch("src.tts._synthesize_chunk_kokoro", side_effect=fake_kokoro),
        patch("src.tts._align_words_with_whisper", return_value=[]),
    ):
        timings, total_dur, voice_label = synthesize_episode_beats(
            tuples,
            beat_media=[None] * 5,
            work_dir=tmp_path,
            engine="auto",
        )
    assert gemini_calls == 2
    assert "," not in voice_label, f"Mixed voices detected: {voice_label}"
    assert voice_label.startswith("kokoro-82m:")
    assert len(timings) == 5
    assert total_dur > 0.1


def test_split_words_into_beats() -> None:
    texts = ["First sentence ends here.", "Second beat starts now."]
    words = [
        WordTiming(text="First", start=0.0, end=0.2),
        WordTiming(text="sentence", start=0.2, end=0.5),
        WordTiming(text="ends", start=0.5, end=0.7),
        WordTiming(text="here.", start=0.7, end=1.0),
        WordTiming(text="Second", start=1.2, end=1.5),
        WordTiming(text="beat", start=1.5, end=1.8),
        WordTiming(text="starts", start=1.8, end=2.1),
        WordTiming(text="now.", start=2.1, end=2.4),
    ]
    slices = _split_words_into_beats(texts, words, total_dur=2.6)
    assert len(slices) == 2
    assert slices[0][2][-1].text == "here."
    assert slices[1][2][0].text == "Second"
    assert abs(slices[0][1] - slices[1][0]) < 0.01


def test_library_episodes_valid_and_unique() -> None:
    library = load_library(Path("episodes/library.json"))
    assert len(library) >= 1
    seen_ids: set[str] = set()
    for ep in library:
        assert ep.episode_id not in seen_ids
        seen_ids.add(ep.episode_id)
        assert len(ep.title) <= 100
        assert "#shorts" not in ep.title.lower()
        assert len(ep.chapters) >= 3
        beats = ep.all_beats()
        total_words = sum(len(strip_tts_tags(b.narration or b.quote_text).split()) for _, _, b in beats)
        assert 650 <= total_words <= 1800, f"{ep.episode_id} word count outside range: {total_words}"
        if not has_bespoke_builder(ep.episode_id):
            total_shots = sum(len(b.resolved_shots()) for _, _, b in beats)
            assert total_shots >= len(beats) * 1.8, f"Expected sub-beat rapid cutting, got {total_shots} shots"
        assert all(s.url.startswith("https://") for s in ep.sources)


def test_select_next_episode_skips_history(tmp_path: Path) -> None:
    lib = load_library(Path("episodes/library.json"))
    hist = tmp_path / "history.json"
    hist.write_text(f'[{{"episode_id": "{lib[0].episode_id}"}}]', encoding="utf-8")
    picked = select_next_episode(use_gemini=False, library_path=Path("episodes/library.json"), history_path=hist)
    assert picked.episode_id == (lib[1].episode_id if len(lib) > 1 else lib[0].episode_id)


def test_format_chapters_starts_at_zero_and_skips_short() -> None:
    timings = [
        BeatTiming(
            beat_id="b1",
            chapter_index=0,
            chapter_title="Opening",
            start=0.0,
            end=25.0,
            speech_start=0.0,
            speech_end=24.5,
            audio_path="a.wav",
            audio_source="tts",
        ),
        BeatTiming(
            beat_id="b2",
            chapter_index=1,
            chapter_title="Too Short",
            start=25.0,
            end=30.0,
            speech_start=25.0,
            speech_end=29.5,
            audio_path="b.wav",
            audio_source="tts",
        ),
        BeatTiming(
            beat_id="b3",
            chapter_index=2,
            chapter_title="Origins",
            start=30.0,
            end=95.0,
            speech_start=30.0,
            speech_end=94.0,
            audio_path="c.wav",
            audio_source="tts",
        ),
        BeatTiming(
            beat_id="b4",
            chapter_index=3,
            chapter_title="Legacy",
            start=95.0,
            end=200.0,
            speech_start=95.0,
            speech_end=199.0,
            audio_path="d.wav",
            audio_source="tts",
        ),
    ]
    text = format_chapters(timings)
    assert text.startswith("0:00 Opening\n")
    assert "Too Short" not in text
    assert "0:30 Origins" in text
    assert "1:35 Legacy" in text


def test_normalize_tts_years_handles_1900s_and_2000s() -> None:
    assert normalize_tts_years("Helsinki, 1991.") == "Helsinki, nineteen ninety-one."
    assert normalize_tts_years("In 1992 and 2002.") == "In nineteen ninety-two and two thousand and two."
    assert normalize_tts_years("April 2005.") == "April two thousand and five."
    assert normalize_tts_years("November 2017.") == "November twenty seventeen."
    assert normalize_tts_years("In 1905 and 2000.") == "In nineteen oh five and two thousand."
    # Must not mangle non-year tokens like resolutions
    assert normalize_tts_years("1920px image") == "1920px image"


def test_snap_cut_to_silence_trough_finds_quietest_point() -> None:
    import numpy as np

    sr = 1000
    wav = np.ones((1000, 2), dtype=np.float32) * 0.5
    # Quiet trough centered at 0.50s (samples 460..540)
    wav[460:540] = 0.001
    cut = _snap_cut_to_silence_trough(wav, sr, target_s=0.40, min_s=0.35, max_s=0.65)
    assert 0.46 <= cut <= 0.54


def test_library_has_no_banned_ai_slop_slides() -> None:
    library = load_library(Path("episodes/library.json"))
    for ep in library:
        shots = [s for _, _, b in ep.all_beats() for s in b.resolved_shots()]
        assert not any(s.kind == "editorial_stat" for s in shots)
        assert not any(s.kind == "terminal_snippet" for s in shots)
        assert sum(1 for s in shots if s.kind == "text_document") <= 2
        assert sum(1 for s in shots if s.kind in {"broll_video", "interview_clip"}) >= 10

def test_broll_shots_have_media_queries() -> None:
    library = load_library(Path("episodes/library.json"))
    for ep in library:
        for _, _, b in ep.all_beats():
            for s in b.resolved_shots():
                if s.kind == "broll_video" and s.clip is None:
                    assert len(s.media_queries) >= 1, f"Shot {s.id} is missing media_queries"


def test_cloudflare_flux_payload_omits_width_height(tmp_path: Path, monkeypatch) -> None:
    import base64
    from io import BytesIO
    from types import SimpleNamespace

    from PIL import Image

    from src import media

    media.reset_cf_quota_breaker()
    monkeypatch.setenv("CF_FLUX_CACHE_DIR", str(tmp_path / "cf_cache"))
    monkeypatch.delenv("CF_FLUX_STEPS", raising=False)

    big_buf = BytesIO()
    Image.effect_noise((256, 256), 60).convert("RGB").save(big_buf, format="JPEG", quality=95)
    b64_img = base64.b64encode(big_buf.getvalue()).decode("ascii")

    captured: dict = {}

    def fake_post(url: str, headers: dict, json: dict, timeout: int):
        captured["url"] = url
        captured["json"] = json
        return SimpleNamespace(
            status_code=200,
            headers={"content-type": "application/json"},
            json=lambda: {"result": {"image": b64_img}},
            content=b"",
            text="",
        )

    monkeypatch.setenv("CF_ACCOUNT_ID", "acct-test")
    monkeypatch.setenv("CF_API_TOKEN", "tok-test")
    monkeypatch.setattr(media.requests, "post", fake_post)

    out_jpg = tmp_path / "flux.jpg"
    assert media.generate_cloudflare_flux_image("dimly lit 1961 Yale laboratory", out_jpg)
    assert out_jpg.exists()
    assert set(captured["json"].keys()) == {"prompt", "steps"}
    assert captured["json"]["steps"] == 4
    assert "width" not in captured["json"]
    assert "height" not in captured["json"]


def test_cloudflare_flux_cache_and_quota_breaker(tmp_path: Path, monkeypatch) -> None:
    import base64
    from io import BytesIO
    from types import SimpleNamespace

    from PIL import Image

    from src import media

    media.reset_cf_quota_breaker()
    monkeypatch.setenv("CF_FLUX_CACHE_DIR", str(tmp_path / "cf_cache"))
    monkeypatch.setenv("CF_ACCOUNT_ID", "acct-test")
    monkeypatch.setenv("CF_API_TOKEN", "tok-test")
    monkeypatch.delenv("CF_FLUX_STEPS", raising=False)

    big_buf = BytesIO()
    Image.effect_noise((256, 256), 60).convert("RGB").save(big_buf, format="JPEG", quality=95)
    b64_img = base64.b64encode(big_buf.getvalue()).decode("ascii")
    calls = {"n": 0}

    def fake_post(url: str, headers: dict, json: dict, timeout: int):
        calls["n"] += 1
        if json["prompt"] == "trigger-quota":
            return SimpleNamespace(
                status_code=429,
                headers={"content-type": "application/json"},
                json=lambda: {},
                content=b"",
                text='{"errors":[{"message":"you have used up your daily free allocation of 10,000 neurons"}]}',
            )
        return SimpleNamespace(
            status_code=200,
            headers={"content-type": "application/json"},
            json=lambda: {"result": {"image": b64_img}},
            content=b"",
            text="",
        )

    monkeypatch.setattr(media.requests, "post", fake_post)

    # First call populates cache; second call hits cache with 0 extra HTTP requests.
    assert media.generate_cloudflare_flux_image("cached-prompt", tmp_path / "a.jpg")
    assert media.generate_cloudflare_flux_image("cached-prompt", tmp_path / "b.jpg")
    assert calls["n"] == 1
    assert (tmp_path / "b.jpg").exists()

    # Daily-quota 429 trips breaker immediately (no retry, no call on subsequent uncached prompt).
    assert not media.generate_cloudflare_flux_image("trigger-quota", tmp_path / "c.jpg")
    assert not media.generate_cloudflare_flux_image("after-quota", tmp_path / "d.jpg")
    assert calls["n"] == 2

    # Cached prompt STILL succeeds even after the quota breaker has tripped!
    assert media.generate_cloudflare_flux_image("cached-prompt", tmp_path / "e.jpg")
    assert calls["n"] == 2
    media.reset_cf_quota_breaker()


def test_milgram_v12_hybrid_motion_ratio_and_hat_prompt() -> None:
    library = load_library(Path("episodes/library.json"))
    ep = next(e for e in library if e.episode_id == "milgram-obedience-1961")
    shots = [s for _, _, b in ep.all_beats() for s in b.resolved_shots()]
    assert len(shots) == 52
    assert sum(1 for s in shots if s.kind == "motion_graphic") == 18
    assert sum(1 for s in shots if s.kind == "broll_video") == 31
    used_templates = {s.motion_graphic.template for s in shots if s.motion_graphic is not None}
    for required in (
        "intel_desk",
        "doc_highlight",
        "data_cascade",
        "lab_schematic",
        "rigged_slips",
        "shock_switchboard",
        "tape_waveform",
        "newspaper_clip",
        "obedience_grid",
    ):
        assert required in used_templates, f"Missing template {required}"
    hat = next(s for s in shots if s.id == "s4_hat_draw")
    assert "fedora hat" in hat.ai_image_prompt.lower()
    assert "stern researcher" not in hat.ai_image_prompt.lower()



