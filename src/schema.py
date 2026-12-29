from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

BeatKind = Literal[
    "portrait",
    "archival_photo",
    "diagram",
    "broll_video",
    "interview_clip",
    "text_document",
    "terminal_snippet",
    "editorial_stat",
    "motion_graphic",
]
AudioMode = Literal["narration", "clip_only", "muted_broll"]
MotionStyle = Literal["auto", "push_in", "pull_out", "pan_left", "pan_right", "reframe_tight", "static"]
TreatmentStyle = Literal["natural", "bw_archival", "muted_warm"]
ChapterMood = Literal["tension", "curious", "build", "resolve", "calm"]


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
    """Real interview/talk/archival video clip source (supports direct HTTP range seeking via FFmpeg)."""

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


class TextDocumentSpec(BaseModel):
    """Authentic raw archival document (Usenet post, mailing-list email, or README excerpt)."""

    header_lines: list[str] = Field(default_factory=list, max_length=8)
    body_lines: list[str] = Field(min_length=1, max_length=18)
    highlight_substr: str = Field(default="", max_length=160)
    theme: Literal["paper", "dark_terminal"] = "paper"


class TerminalSnippetSpec(BaseModel):
    """Minimal raw dark monospace console readout (no fake window chrome or traffic lights)."""

    lines: list[str] = Field(min_length=1, max_length=16)
    accent_tokens: list[str] = Field(default_factory=list, max_length=12)


class EditorialStatSpec(BaseModel):
    """Stark full-bleed typographic figure or contrast held 2.5-3.5s for punctuation (zero boxes)."""

    figure: str = Field(min_length=1, max_length=28)
    label: str = Field(default="", max_length=90)
    detail: str = Field(default="", max_length=110)
    accent_color: str = Field(default="#D6B26B", max_length=16)


class MotionGraphicItem(BaseModel):
    """Structured data point rendered inside a programmatic HTML/SVG motion graphic."""

    label: str = Field(min_length=1, max_length=60)
    value: str = Field(min_length=1, max_length=80)
    detail: str = Field(default="", max_length=240)
    numeric_value: float = Field(default=50.0, ge=0.0, le=100.0)
    accent: bool = False
    image_url: str = Field(default="", max_length=500)
    highlight_phrase: str = Field(default="", max_length=140)
    stamp_text: str = Field(default="", max_length=32)
    year_or_time: str = Field(default="", max_length=24)


class MotionGraphicSpec(BaseModel):
    """Programmatic 1080p HTML/CSS/SVG motion graphic rendered via Playwright + FFmpeg."""

    template: Literal[
        "intel_desk",
        "evidence_board",
        "data_cascade",
        "doc_highlight",
        "annotated_scene",
        "lab_schematic",
        "rigged_slips",
        "shock_switchboard",
        "tape_waveform",
        "newspaper_clip",
        "obedience_grid",
        "custom_html",
        "timeline",
        "chart_bar",
        "callout_collage",
    ] = "intel_desk"
    html_path: str = Field(default="", max_length=260)
    title: str = Field(default="", max_length=120)
    subtitle: str = Field(default="", max_length=90)
    items: list[MotionGraphicItem] = Field(default_factory=list, max_length=8)
    accent_hex: str = Field(default="#C9A24D", max_length=16)
    theme: Literal["editorial_paper", "slate"] = "slate"
    fps: Literal[12, 30] = 30


class Shot(BaseModel):
    """Single visual cut (~2.5-6s) inside a Beat so visuals change on every new noun, number, or twist."""

    id: str = Field(min_length=2, max_length=48)
    kind: BeatKind
    fraction: float = Field(default=1.0, gt=0.0, le=10.0)
    wiki_page: str = Field(default="", max_length=100)
    direct_image_url: str = Field(default="", max_length=500)
    ai_image_prompt: str = Field(default="", max_length=600)
    media_queries: list[str] = Field(default_factory=list)
    clip: ClipSource | None = None
    motion: MotionStyle = "auto"
    treatment: TreatmentStyle = "natural"
    diagram_bg: str = Field(default="", max_length=16)
    attribution: str = Field(default="", max_length=160)
    era_stamp: str = Field(default="", max_length=64)
    visual_goal: str = Field(default="", max_length=220)
    crop_x_pct: float = Field(default=0.5, ge=0.0, le=1.0)
    crop_y_pct: float = Field(default=0.34, ge=0.0, le=1.0)
    anchor_phrase: str = Field(default="", max_length=64)
    video_crop_box: tuple[float, float, float, float] | None = None
    document: TextDocumentSpec | None = None
    terminal: TerminalSnippetSpec | None = None
    stat: EditorialStatSpec | None = None
    motion_graphic: MotionGraphicSpec | None = None

    @field_validator("direct_image_url")
    @classmethod
    def _validate_shot_image_url(cls, v: str) -> str:
        if v and not (v.startswith("https://") or v.startswith("http://")):
            raise ValueError("Shot.direct_image_url must start with http:// or https://")
        return v


class Beat(BaseModel):
    """One cohesive spoken thought (~6-15s) backed by 1-4 rapid editorial Shot cuts."""

    id: str = Field(min_length=2, max_length=48)
    kind: BeatKind
    narration: str = Field(default="", max_length=750)
    tts_text: str = Field(default="", max_length=900)
    quote_text: str = Field(default="", max_length=320)
    attribution: str = Field(default="", max_length=160)
    audio_mode: AudioMode = "narration"
    wiki_page: str = Field(default="", max_length=100)
    direct_image_url: str = Field(default="", max_length=500)
    media_queries: list[str] = Field(default_factory=list)
    clip: ClipSource | None = None
    motion: MotionStyle = "auto"
    treatment: TreatmentStyle = "natural"
    diagram_bg: str = Field(default="", max_length=16)
    era_stamp: str = Field(default="", max_length=64)
    visual_goal: str = Field(default="", max_length=220)
    pause_after_s: float = Field(default=0.16, ge=0.0, le=2.0)
    silence_before_s: float = Field(default=0.0, ge=0.0, le=2.5)
    j_cut_s: float = Field(default=0.0, ge=0.0, le=1.2)
    document: TextDocumentSpec | None = None
    terminal: TerminalSnippetSpec | None = None
    stat: EditorialStatSpec | None = None
    motion_graphic: MotionGraphicSpec | None = None
    shots: list[Shot] = Field(default_factory=list, max_length=8)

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

    def resolved_shots(self) -> list[Shot]:
        """Return explicit sub-shots if defined, otherwise synthesize one shot from legacy beat fields."""
        if self.shots:
            return self.shots
        return [
            Shot(
                id=self.id,
                kind=self.kind,
                fraction=1.0,
                wiki_page=self.wiki_page,
                direct_image_url=self.direct_image_url,
                media_queries=list(self.media_queries),
                clip=self.clip,
                motion=self.motion,
                treatment=self.treatment,
                diagram_bg=self.diagram_bg,
                attribution=self.attribution,
                era_stamp=self.era_stamp,
                visual_goal=self.visual_goal,
                crop_y_pct=0.28 if self.kind in {"portrait", "interview_clip"} else 0.40,
                document=self.document,
                terminal=self.terminal,
                stat=self.stat,
                motion_graphic=self.motion_graphic,
            )
        ]


class Chapter(BaseModel):
    """Logical chapter driving scoring mood, subtle dip-to-black transitions, and YouTube timestamps."""

    id: str = Field(min_length=2, max_length=48)
    title: str = Field(min_length=2, max_length=80)
    mood: ChapterMood = "curious"
    pause_before_s: float = Field(default=0.38, ge=0.0, le=2.0)
    beats: list[Beat] = Field(min_length=1, max_length=25)


class ThumbnailSpec(BaseModel):
    """Clean 1280x720 documentary thumbnail: real portrait + 2-5 word headline, zero clutter."""

    headline: str = Field(min_length=2, max_length=42)
    subline: str = Field(default="", max_length=32)
    wiki_page: str = Field(default="", max_length=100)
    direct_image_url: str = Field(default="", max_length=500)
    ai_image_prompt: str = Field(default="", max_length=600)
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
    chapter_mood: ChapterMood = "curious"
    start: float
    end: float
    speech_start: float
    speech_end: float
    silence_before_s: float = 0.0
    j_cut_s: float = 0.0
    audio_path: str
    audio_source: str  # "tts" or "clip"
    is_quote: bool = False
    quote_text: str = ""
    attribution: str = ""
    words: list[WordTiming] = Field(default_factory=list)
