from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from src.schema import BeatTiming, Episode

LIBRARY_PATH = Path("episodes/library.json")
HISTORY_PATH = Path("state/history.json")


def load_library(path: Path = LIBRARY_PATH) -> list[Episode]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [Episode.model_validate(item) for item in raw]


def load_history(path: Path = HISTORY_PATH) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def save_history(entries: list[dict[str, Any]], path: Path = HISTORY_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(entries, indent=2) + "\n", encoding="utf-8")


def _generate_with_gemini(used_ids: set[str]) -> Episode | None:
    """Optional live grounded episode generator using Gemini + Google Search."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    from google import genai

    model = os.getenv("GEMINI_MODEL", "gemini-4-hydrogen").strip() or "gemini-4-hydrogen"
    client = genai.Client(api_key=api_key, http_options={"timeout": 120_000})

    avoid = ", ".join(sorted(used_ids)[-30:]) if used_ids else "none"
    prompt = f"""You write calm, deeply researched 5-to-7-minute YouTube mini-documentaries (16:9 widescreen)
about the engineers, researchers, breakthroughs, and hidden history behind technology and AI.
Pick ONE compelling, globally understandable, advertiser-safe subject.
Avoid episodes already covered: {avoid}.

Editorial rules:
- Accuracy first: verify every date, number, paper, and quote with Google Search. Never fabricate quotes.
- Style: restrained, human storytelling (like a quiet Netflix tech mini-doc). No hype, no clickbait filler, no emojis.
- Length: 820 to 1,000 spoken words across 5 to 7 chapters (~5.5 to 6.5 minutes at calm documentary pace).
- Every beat matches ONE visual moment (~4-10 seconds):
  - 'portrait' for engineers/researchers (set wiki_page and specific media_queries)
  - 'archival_photo' for vintage hardware, offices, universities, launch events
  - 'diagram' for real open technical figures/paper schematics (cite attribution)
  - 'broll_video' for literal landscape real-world footage matching the sentence (zero generic abstract filler)
  - 'interview_clip' only when referencing a real verified talk/quote (set quote_text and attribution;
    also set wiki_page as fallback in case the clip isn't bundled locally)
- Never invent non-existent direct_url or direct_image_url values; leave them blank unless verified via search.
- Return valid JSON matching the provided Episode schema."""

    interaction = client.interactions.create(
        model=model,
        input=prompt,
        tools=[{"type": "google_search"}],
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": Episode.model_json_schema(),
        },
    )
    if not interaction.output_text:
        return None
    episode = Episode.model_validate_json(interaction.output_text)
    if episode.episode_id in used_ids:
        return None
    return episode


def select_next_episode(
    episode_id: str | None = None,
    use_gemini: bool = True,
    library_path: Path = LIBRARY_PATH,
    history_path: Path = HISTORY_PATH,
) -> Episode:
    """Pick an explicit episode, optional live Gemini episode, or next unused curated episode."""
    library = load_library(library_path)
    if not library:
        raise RuntimeError(f"Episode library {library_path} is empty.")

    if episode_id:
        for ep in library:
            if ep.episode_id == episode_id:
                return ep
        raise ValueError(f"Episode '{episode_id}' not found in {library_path}")

    history = load_history(history_path)
    used_ids = {str(entry.get("episode_id", "")) for entry in history}

    allow_live = os.getenv("USE_GEMINI_SCRIPTS", "false").strip().lower() in {"1", "true", "yes"}
    if use_gemini and allow_live and os.getenv("GEMINI_API_KEY", "").strip():
        try:
            generated = _generate_with_gemini(used_ids)
            if generated is not None:
                return generated
        except Exception as exc:
            print(f"[episodes] Gemini generation skipped ({exc}); falling back to curated library.", flush=True)

    for ep in library:
        if ep.episode_id not in used_ids:
            return ep

    # Recycle oldest entry cleanly once every curated episode has published.
    oldest_id = str(history[0].get("episode_id", "")) if history else ""
    for ep in library:
        if ep.episode_id == oldest_id:
            return ep
    return library[0]


def _fmt_ts(seconds: float, include_hours: bool) -> str:
    total = max(0, int(round(seconds)))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    if include_hours or h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def format_chapters(timings: list[BeatTiming]) -> str:
    """Build YouTube-compliant chapter timestamps starting at 0:00 (>=3 chapters, >=10s each)."""
    if not timings:
        return ""
    total_dur = timings[-1].end
    include_hours = total_dur >= 3600.0

    # Group contiguous beats by chapter_index to get each chapter's real [start, end] span.
    spans: list[tuple[float, float, str]] = []
    for bt in timings:
        if not spans or bt.chapter_title.strip() != spans[-1][2]:
            spans.append((bt.start, bt.end, bt.chapter_title.strip()))
        else:
            prev_s, _prev_e, prev_title = spans[-1]
            spans[-1] = (prev_s, bt.end, prev_title)

    chapters: list[tuple[float, str]] = []
    for idx, (st, en, title) in enumerate(spans):
        if idx == 0:
            chapters.append((0.0, title))
            continue
        if (en - st) < 10.0:
            continue
        if (st - chapters[-1][0]) < 10.0:
            continue
        chapters.append((st, title))

    if len(chapters) < 3:
        return ""
    return "\n".join(f"{_fmt_ts(st, include_hours)} {title}" for st, title in chapters)
