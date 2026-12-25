from __future__ import annotations

from pathlib import Path

import pytest

from src.episodes import load_library
from src.uploader import build_video_metadata


def test_build_video_metadata_longform_no_shorts() -> None:
    ep = load_library(Path("episodes/library.json"))[0]
    chapters = "0:00 The Pothole in Front of Him\n1:05 Helsinki, 1991\n2:20 April 2005"
    body = build_video_metadata(ep, chapters_text=chapters, privacy_status="private", contains_synthetic_media=False)
    snippet = body["snippet"]
    status = body["status"]

    assert len(snippet["title"]) <= 100
    assert "#shorts" not in snippet["description"].lower()
    assert "Chapters\n0:00 The Pothole in Front of Him" in snippet["description"]
    assert "Sources & References" in snippet["description"]
    assert ep.sources[0].url in snippet["description"]
    assert status["privacyStatus"] == "private"
    assert status["selfDeclaredMadeForKids"] is False
    assert status["containsSyntheticMedia"] is False


def test_build_video_metadata_rejects_bad_privacy() -> None:
    ep = load_library(Path("episodes/library.json"))[0]
    with pytest.raises(ValueError, match="Invalid privacy_status"):
        build_video_metadata(ep, privacy_status="members_only")
