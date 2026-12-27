from __future__ import annotations

from pathlib import Path

from src.episodes import format_chapters, load_library, select_next_episode
from src.media import _wiki_result_is_relevant
from src.schema import BeatTiming
from src.tts import _split_words_into_beats, strip_tts_tags


def test_wiki_relevance_rejects_false_matches() -> None:
    assert not _wiki_result_is_relevant("Linus Sebastian", "Canadian YouTuber", ["linus", "torvalds"])
    assert not _wiki_result_is_relevant("Budd Dairy Food Hall", "Food hall in Columbus, Ohio", ["modern", "server"])
    assert not _wiki_result_is_relevant(
        "Atmospheric Carbon Dioxide Tagged by Source.webm", "", ["data", "center", "corridor"]
    )
    assert _wiki_result_is_relevant("Linus Torvalds", "Finnish software engineer", ["linus", "torvalds"])
    assert _wiki_result_is_relevant("Intel 80386", "Microprocessor", ["intel", "80386"])


def test_split_words_into_beats() -> None:
    from src.schema import WordTiming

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
        total_words = sum(
            len(strip_tts_tags(b.narration or b.quote_text).split()) for _, _, b in ep.all_beats()
        )
        assert 650 <= total_words <= 1250, f"{ep.episode_id} word count outside 5-7 min range: {total_words}"
        assert all(s.url.startswith("https://") for s in ep.sources)


def test_select_next_episode_skips_history(tmp_path: Path) -> None:
    lib = load_library(Path("episodes/library.json"))
    hist = tmp_path / "history.json"
    hist.write_text(f'[{{"episode_id": "{lib[0].episode_id}"}}]', encoding="utf-8")
    picked = select_next_episode(use_gemini=False, library_path=Path("episodes/library.json"), history_path=hist)
    assert picked.episode_id == lib[0].episode_id  # recycles cleanly when only 1 episode exists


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
