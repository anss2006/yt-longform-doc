from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

BeatKind = Literal["portrait", "archival_photo", "diagram", "broll_video", "interview_clip"]
AudioMode = Literal["narration", "clip_only", "muted_broll"]
MotionStyle = Literal["auto", "push_in", "pull_out", "pan_left", "pan_right", "static"]


class SourceRef(BaseModel):
    """Fact-check or media attribution link emitted in the YouTube description."""

    name: str = Field(min_length=2, max_length=120)
    url: str = Field(min_length=8, max_length=400)

    @field_validator("url")
    @classmethod
    def _validate_http(cls, v: str) -> str:
        if not (v.startswith("https://") or v.startswith("http://")):
            raise ValueError("SourceRef.url must start with http:// or https://")
        return v


class ClipSource(BaseModel):
    """Optional real interview/talk/archival video clip source (no fragile CI YouTube scraping)."""

    local_path: str = Field(default="", max_length=260)
    direct_url: str = Field(default="", max_length=500)
    archive_query: str = Field(default="", max_length=120)
    start_s: float = Field(default=0.0, ge=0.0)
    end_s: float | None = Field(default=None, gt=0.0)

    @field_validator("direct_url")
    @classmethod
    def _validate_direct_url(cls, v: str) -> str:
        if v and not (v.startswith("https://") or v.startswith("http://")):
            raise ValueError("ClipSource.direct_url must start with http:// or https://")
        return v

    @model_validator(mode="after")
    def _validate_range(self) -> ClipSource:
        if self.end_s is not None and self.end_s <= self.start_s:
            raise ValueError("ClipSource.end_s must be greater than start_s")
        return self


class Beat(BaseModel):
    """One editorial shot (~4-10s) matching a single spoken sentence or real clip moment."""

    id: str = Field(min_length=2, max_length=48)
    kind: BeatKind
    narration: str = Field(default="", max_length=650)
    quote_text: str = Field(default="", max_length=280)
    attribution: str = Field(default="", max_length=140)
    audio_mode: AudioMode = "narration"
    wiki_page: str = Field(default="", max_length=100)
    direct_image_url: str = Field(default="", max_length=500)
    media_queries: list[str] = Field(default_factory=list)
    clip: ClipSource | None = None
    motion: MotionStyle = "auto"
    diagram_bg: str = Field(default="", max_length=16)
    visual_goal: str = Field(default="", max_length=220)
    pause_after_s: float = Field(default=0.18, ge=0.0, le=2.0)

    @field_validator("direct_image_url")
    @classmethod
    def _validate_image_url(cls, v: str) -> str:
        if v and not (v.startswith("https://") or v.startswith("http://")):
            raise ValueError("Beat.direct_image_url must start with http:// or https://")
        return v

    @model_validator(mode="after")
    def _validate_spoken_content(self) -> Beat:
        if not self.narration.strip() and not self.quote_text.strip():
            raise ValueError(f"Beat '{self.id}' must define narration or quote_text")
        if self.diagram_bg and not (self.diagram_bg.startswith("#") and len(self.diagram_bg) in {7, 4}):
            raise ValueError(f"Beat '{self.id}' diagram_bg must be a hex color like #F7F6F2")
        return self


class Chapter(BaseModel):
    """Logical chapter used ONLY for pacing & YouTube description timestamps (no on-screen cards)."""

    id: str = Field(min_length=2, max_length=48)
    title: str = Field(min_length=2, max_length=80)
    pause_before_s: float = Field(default=0.35, ge=0.0, le=2.0)
    beats: list[Beat] = Field(min_length=1, max_length=25)


class ThumbnailSpec(BaseModel):
    """Clean 1280x720 documentary thumbnail: real portrait + 2-5 word headline, zero clutter."""

    headline: str = Field(min_length=2, max_length=42)
    subline: str = Field(default="", max_length=32)
    wiki_page: str = Field(default="", max_length=100)
    direct_image_url: str = Field(default="", max_length=500)
    media_queries: list[str] = Field(default_factory=list)
    focus_x_pct: float = Field(default=0.68, ge=0.1, le=0.9)

    @field_validator("direct_image_url")
    @classmethod
    def _validate_thumb_url(cls, v: str) -> str:
        if v and not (v.startswith("https://") or v.startswith("http://")):
            raise ValueError("ThumbnailSpec.direct_image_url must start with http:// or https://")
        return v


class Episode(BaseModel):
    """Full 16:9 5-7 minute editorial tech/engineering documentary episode."""

    episode_id: str = Field(min_length=3, max_length=64)
    title: str = Field(min_length=10, max_length=100)
    description: str = Field(min_length=20, max_length=4200)
    tags: list[str] = Field(min_length=3, max_length=20)
    category_id: str = Field(default="28")  # Science & Technology
    sources: list[SourceRef] = Field(min_length=1, max_length=30)
    thumbnail: ThumbnailSpec
    contains_synthetic_media: bool = False
    chapters: list[Chapter] = Field(min_length=3, max_length=14)

    @field_validator("tags")
    @classmethod
    def _validate_tags_length(cls, tags: list[str]) -> list[str]:
        cleaned = [t.strip() for t in tags if t.strip()]
        if sum(len(t) for t in cleaned) + max(0, len(cleaned) - 1) > 480:
            raise ValueError("Combined tags length must stay under 480 characters")
        return cleaned

    def all_beats(self) -> list[tuple[int, Chapter, Beat]]:
        out: list[tuple[int, Chapter, Beat]] = []
        for ch_idx, ch in enumerate(self.chapters):
            for beat in ch.beats:
                out.append((ch_idx, ch, beat))
        return out


class WordTiming(BaseModel):
    text: str
    start: float
    end: float


class BeatTiming(BaseModel):
    beat_id: str
    chapter_index: int
    chapter_title: str
    start: float
    end: float
    speech_start: float
    speech_end: float
    audio_path: str
    audio_source: str  # "tts" or "clip"
    is_quote: bool = False
    quote_text: str = ""
    attribution: str = ""
    words: list[WordTiming] = Field(default_factory=list)
