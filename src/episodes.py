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
    prompt = f"""You write gripping, high-retention 5-to-6-minute YouTube tech documentaries (16:9 widescreen)
about the engineers, high-stakes crises, and breakthroughs behind modern computing and AI.
Pick ONE compelling, globally understandable, advertiser-safe subject.
Avoid episodes already covered: {avoid}.

Storytelling rules (critical — zero boring Wikipedia tone!):
- Open IN MEDIA RES at a concrete crisis, failure, or impossible deadline — never chronological birth/college intros.
- Rhythm: mix short punchy 4-8 word sentences with vivid narrative lines. Use open curiosity loops every 45 seconds.
- Include dry wit, ironic contrasts, concrete numbers, and human stakes. Never fabricate quotes, dates, or stats.
- Verify every date, number, paper, and quote with Google Search.
- Target 760 to 880 spoken words across 5 to 6 chapters (~5 to 6 minutes). Assign each chapter a mood:
  'tension', 'curious', 'build', 'resolve', or 'calm'.
- Use silence_before_s (0.3-0.6) right before shocking reveals or key quotes.
- Put inline vocal cues (<short pause>, <breath>) and stress caps ONLY inside tts_text, keeping narration clean.

Visual pacing rules (cut every 3.5-5.5 seconds — NO static 16-second holds!):
- Each Beat MUST define 2 to 4 sub-beat `shots` with relative `fraction` weights covering every new
  noun, number, or twist.
- Shot kinds (zero AI slop, zero floating cards/boxes):
  - 'portrait' (engineers/researchers; treatment 'bw_archival' for historical moments, 'reframe_tight' for second cut)
  - 'archival_photo' (vintage hardware, campuses, supercomputers)
  - 'diagram' (real open schematics/paper figures, cite attribution)
  - 'broll_video' (PRIORITIZE real moving landscape footage; literal queries, never generic filler)
  - 'text_document' (use sparingly — at most 1-2 genuine primary-source email/Usenet/README excerpts per episode)
  - NEVER emit 'editorial_stat' black-box stat cards or fake 'terminal_snippet' slides (explicitly rejected as AI slop)
  - 'interview_clip' (only for verified CC/public-domain direct_url with start_s/end_s, or fallback portrait)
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
    return "\n".join(f"{_fmt_ts(st, include_hours)} {title.replace(':', ' -')}" for st, title in chapters)
