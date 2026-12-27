# AGENTS.md — Orientation Guide for AI Assistants & Contributors

Read this file first before modifying anything in `yt-longform-doc`.

## What This Repository Is
An automated **16:9 (`1920×1080`, 30fps) mini-documentary YouTube pipeline** (channel: **Coreplane** — *"The layer beneath modern engineering."*) focused on gripping, factual deep-dive stories of the **engineers, crises, and breakthroughs behind technology & AI** (5–7 minutes, **2 videos/week**, targeting a global English / US high-RPM audience).

Completely isolated from `anss2006/yt-shorts-automation`: separate YouTube channel, Google Cloud OAuth project, `GEMINI_API_KEY` / `PIXABAY_API_KEY` / `PEXELS_API_KEY` secrets, GitHub Actions schedule (Tue & Fri `22:17 UTC`), and `state/history.json`.

## Non-Negotiable Quality & Aesthetic Rules (Zero AI Slop)
> **READ [`README.md`](README.md) §2 FIRST** for the full post-mortem of rejected uploads (`v46Ae1TTymI` and `ksCYg7ceSBs`), banned media assets, and exact verified root causes.

1. **No AI-slop slides, floating cards, dark info boxes, timeline bars, progress bars, neon glows, fake macOS window chrome, film-grain overlay, flashing cuts, or pop/whoosh SFX spam.**
   - **REJECTED in `ksCYg7ceSBs` review:** `editorial_stat` black-screen stat slides (`12/50` shots) and fake `terminal_snippet` slides (`4/50` shots) looked cheap / AI-slop (`18/50` = `36%` synthetic slides total). Do NOT overuse or lean on synthetic slides — prioritize **real moving footage, real keynote/interview clips, real archival screenshots, and varied real photography**!
2. **Visual Pacing (sub-beat cuts):** Every `Beat` (`6–14s`) splits into **2–4 purposeful `Shot` cuts** (`~3.5–5.5s` each — never 16s static holds, and avoid repeating the same photo across shots!):
   - `portrait` — real photo (solo subject for thumbnails!), `bw_archival` / `muted_warm` / `natural` grading, `reframe_tight` punch-in option.
   - `archival_photo` — real historical hardware/campus/supercomputer photo.
   - `diagram` — real commercially-safe (`CC0`/`PD`/`CC BY`/`CC BY-SA`, NO `NC`) schematic contained (`fit`) on its edge color with gentle zoom/pan drift.
   - `interview_clip` — real `CC`/`PD` keynote/interview clip pulled cleanly via FFmpeg HTTP range-seek (`clip.direct_url` + `start_s`/`end_s`) with **original audio passthrough** (`audio_mode: "clip_only"`). **Pad `end_s` by +0.6s–1.0s and verify the final word finishes with ≥0.25s room tone before cutting** (`b04`, `b10`, `b19` were cut 0.35–0.75s early in `ksCYg7ceSBs`).
   - `broll_video` — literal landscape footage only (never generic stock spam; creator deduplication enforced; zero random Commons photo fallback).
   - `text_document` — **use sparingly** (only for authentic primary-source excerpts when no real screenshot exists; avoid blank paper/obsidian filler).
   - `terminal_snippet` / `editorial_stat` — **legacy/deprecated per user feedback on `ksCYg7ceSBs`**. Do NOT use blank stat cards or fake terminal slides as filler.
   - `era_stamp` — optional quiet fading top-left date/location stamp with feathered readability scrim.
3. **Typography:**
   - Bottom-center subtitles: `EB Garamond 12`, auto-switching light/dark per shot (`shot_light_spans`).
   - Verbatim `clip_only` quotes wrapped in curly quotes `“...”`.
   - Bottom-left italic attribution credit per shot (`credit_spans`) ONLY on attributed quotes, clips, documents, or diagrams.
4. **Thumbnail (`1280×720`):** Real solo portrait on the right, seamless matte charcoal fade left, **2–5 words max** clean headline, gold hairline, bottom-right clear.
5. **Single Consistent Expressive Voice (CRITICAL):**
   - Synthesize ALL narration in **1–2 API calls max per episode** (`MAX_WORDS_PER_GEMINI_CALL = 480`, fits way under Gemini Free Tier `10 RPD` and `16,384` output token limits).
   - **NEVER mix two TTS engines/voices inside one video.** On any Gemini failure, atomically discard partial audio and re-synthesize the ENTIRE narration on one fallback engine (`TTS_STRICT_GEMINI=true` aborts cleanly instead).
   - Put inline vocal cues (`<breath>`, `<short pause>`, `<chuckle>`) and stress caps ONLY in `tts_text`, keeping `narration` clean sentence case for captions.
   - Keep `speech_metadata.style` short and constant (no long Director's Notes paragraphs or meta-instructions, per official Gemini 3.8 TTS docs).

## Architecture & Data Flow
```
episodes/library.json (or optional live Gemini script)
        │
        ▼
  src/episodes.py  ── picks next unused episode vs state/history.json
        │
        ▼
  src/media.py     ── per-shot resolver: editorial artifacts -> local/direct/range-seek CC clips
                      -> url_cache (intentional reframes) -> Wikimedia Commons (strict relevance!)
                      -> Wikipedia pageimages/search -> Pixabay/Pexels (creator-deduped)
        │
        ▼
  src/tts.py       ── 1-2 call atomic single-voice narration (gemini-3.8-flash-tts:Orus ->
                      kokoro-82m -> edge-tts) + real clip audio passthrough + Whisper tiny.en align
        │
        ▼
  src/audio_mix.py ── act-based dynamic scoring (tension/build/curious/resolve moods, muffled
                      chapter pivot hits, dramatic silence drops before twists/clips) + -14 LUFS
        │
        ▼
  src/artifacts.py ── layered text_document / terminal_snippet / editorial_stat / era_stamp PNGs
                      (NOTE: editorial_stat & terminal_snippet rejected by user on ksCYg7ceSBs)
        │
        ▼
  src/subtitles.py ── EB Garamond ASS with per-shot light/dark contrast & italic source credits
        │
        ▼
  src/renderer.py  ── FFmpeg 1080p30 word-anchored (70ms pre-lap) segments, lifted-black cohesive film grade
                      + optical vignette, bounding-box geq sweeps, multi-cam video_crop_box, chapter dips
                      -> concat -> libass burn
        │
        ▼
  src/thumbnail.py & src/uploader.py ── 1280x720 JPEG + YouTube Data API v3 upload & chapters
```

## Critical Invariants & Lessons Learned
- **Normalize 4-digit years in TTS input text only (`src/tts.py`)** — Kokoro/`espeak-ng` reads `1991` as *"nineteen hundred ninety-one"* and `1992` as *"nineteen hundred ninety-two"*. Keep clean digits in `beat.narration` for subtitles.
- **Pad real interview clip `end_s` by +0.6s–1.0s** and verify the final spoken word finishes with ≥0.25s trailing room tone (no 85ms fade-out over speech).
- **Avoid loud chapter booms & hard mood cuts (`src/audio_mix.py`)** — `_add_chapter_hit()` at `amp=0.048` is ~70% of the normalized bed peak (`0.068`); crossfade moods cleanly and avoid double single-pass `loudnorm`.
- **Always run `git pull --rebase origin main` before pushing** — GitHub Actions commits `state/history.json` on non-dry-run uploads.
- **Always set explicit HTTP timeouts & `retry_options={"attempts": 1}`** on Gemini TTS calls (`120s` timeout for 1–2 long calls, `30s` clip judge).
- **Do NOT add YouTube scraping (`yt-dlp`) to GitHub Actions.** Use FFmpeg HTTP range-seek on verified `CC`/`PD` Wikimedia Commons / Archive.org videos instead (zero bot-blocks, pulls 1080p 7s clip in ~9s).
- **Check licenses before pinning URLs.** Avoid `CC BY-NC` / `NC` assets on a monetized channel.
- **Keep `diagram` beats on `fit` (pad) scaling**, never `cover` crop.
- **Use private YouTube uploads** (not dry-run artifact zips) for user video reviews.
- **Run `ruff check src scripts tests` and `pytest -v`** before pushing any change.
- **Update `CHANGELOG.md`** on every architectural change or CI finding.
