# AGENTS.md — Orientation Guide for AI Assistants & Contributors

Read this file first before modifying anything in `yt-longform-doc`.

## What This Repository Is
An automated **16:9 (`1920×1080`, 30fps) mini-documentary YouTube pipeline** focused on deep-dive stories of the **engineers, breakthroughs, and hidden history behind technology & AI** (5–7 minutes, **2 videos/week**, targeting a global English / US high-RPM audience).

This repository is intentionally **completely isolated** from `anss2006/yt-shorts-automation`:
- Separate YouTube channel & Google Cloud OAuth project/credentials
- Separate `GEMINI_API_KEY`, `PIXABAY_API_KEY`, `PEXELS_API_KEY` secrets (no shared quota)
- Separate GitHub Actions schedule (Tue & Fri `22:17 UTC`), history log (`state/history.json`), and visual language

## Non-Negotiable Aesthetic Rules (Zero AI Slop)
1. **No floating cards, no dark info boxes, no timeline bars, no progress bars, no neon glows, no HUD chrome, no film-grain overlay, no flashing transitions, no pop/whoosh SFX clutter.**
2. Every visual beat matches the **exact thing being spoken**:
   - `portrait` — real photo of the engineer/researcher, full-bleed 16:9, upper-weighted crop so heads aren't cut, ultra-subtle slow drift.
   - `archival_photo` — real historical hardware/office/campus/event photo, full-bleed 16:9, slow smooth pan/zoom.
   - `diagram` — real book/paper/open-docs diagram or schematic, **contained (`fit`) on its own matching corner/paper background color** so labels are never cropped or shoved into a dark card.
   - `broll_video` — clean landscape (`16:9`) footage matching the spoken line, muted.
   - `interview_clip` — real keynote/talk/interview clip with optional **original audio passthrough** (`audio_mode: "clip_only"`) and automatic fallback to a portrait + quote subtitle if no clip source is reachable in CI.
3. **Typography:**
   - **Bottom-center subtitles:** `EB Garamond` Regular, warm white (`#F5F3EE`), single readable line (~6–10 words), soft bottom dark fade only on non-diagram shots or light shadow/halo for legibility. NO giant yellow/ALL-CAPS TikTok popping captions.
   - **Verbatim quotes:** wrapped in curly quotes `“...”`.
   - **Bottom-left attribution (ONLY on `interview_clip`, `diagram`, or attributed quote beats):** tiny italic `EB Garamond` muted warm grey (`#D8D4CC`), formatted `Name · Role · Source (Month Year)`.
4. **Thumbnail (`1280×720`):** Real high-res portrait on the right with subtle left fade, **2–5 words max** clean headline, zero badges/arrows/emojis, bottom-right clear of YouTube's duration badge, `< 2 MB` JPEG.

## Architecture & Data Flow
```
episodes/library.json (or optional live Gemini script)
        │
        ▼
  src/episodes.py ── picks next unused episode vs state/history.json
        │
        ▼
  src/media.py    ── resolves per-beat 16:9 media:
                     local_clip / direct_url -> Archive.org MP4 -> Wikimedia Commons
                     video/photo -> Wikipedia pageimages/search -> Pixabay/Pexels landscape
                     (+ optional Gemini contact-sheet director with explicit timeouts)
        │
        ▼
  src/tts.py      ── per-beat narration via 3-tier TTS:
                     gemini-3.8-flash-tts (Charon) -> Kokoro-82M fp16 -> edge-tts
                     (skipped for interview_clip beats with real audio_mode="clip_only")
                     + faster-whisper tiny.en word alignment via FFmpeg PCM decode
        │
        ▼
  src/audio_mix.py ─ calm documentary underscore + podcast EQ + real clip audio passthrough
                     + voice-activity ducking + -14 LUFS loudnorm
        │
        ▼
  src/subtitles.py ─ generates ASS subtitle script (EB Garamond bottom-center + italic credit)
        │
        ▼
  src/renderer.py ── FFmpeg-native per-beat 1920x1080 30fps segment render (no slow Pillow pipe!)
                     -> concat -> mux master WAV -> burn ASS subtitles via libass
        │
        ▼
  src/thumbnail.py ─ crisp 1280x720 portrait + minimal headline JPEG
        │
        ▼
  src/uploader.py ── YouTube Data API v3 resumable videos.insert + auto chapter timestamps
                     + sources block + thumbnails.set -> logs to state/history.json
```

## Critical Invariants & Lessons Learned
- **Always set explicit HTTP timeouts** on Gemini calls (`90s` TTS, `30s` clip judge) and keep `PYTHONUNBUFFERED=1` in GitHub Actions so logs stream immediately.
- **Do NOT add YouTube scraping (`yt-dlp`) to GitHub Actions.** YouTube blocks datacenter runner IPs with bot checks (`"Sign in to confirm you're not a bot"`). Use `local_clip`, `direct_url`, Internet Archive MP4, Wikimedia Commons, or graceful portrait fallback instead.
- **Never add generic default `media_queries`** in `src/schema.py` — empty defaults prevent unrelated filler leaks.
- **Never commit secrets, `.env`, `client_secret*.json`, `token.json`, or large video binaries** (this repo is **public**). All credentials live strictly in GitHub Actions Secrets.
- **Keep `diagram` beats on `fit` (pad) scaling**, never `cover` crop, so edge labels remain intact.
- **Run `ruff check src scripts tests` and `pytest -v`** before pushing any change.
- **Record architectural changes, design pivots, and notable CI fixes in `CHANGELOG.md`.**

## Key Commands
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt pytest ruff

# Full dry-run (no YouTube upload, no Gemini required)
.venv/bin/python -m src.main --dry-run --no-gemini

# Quick QA contact sheet (16:9 frames)
.venv/bin/python scripts/preview_frames.py output/<episode_id>.mp4 --out output/qa.png --count 9

# Lint & tests
.venv/bin/ruff check src scripts tests
.venv/bin/pytest -v
```
