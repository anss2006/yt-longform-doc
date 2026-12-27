# Changelog & Decision Log

Human- and AI-readable log of architectural choices, design constraints, and notable updates.

## [0.1.0] — 2026-12-25 (Initial Build)
### Decisions
- **Separate public repository (`anss2006/yt-longform-doc`)**: isolated from `anss2006/yt-shorts-automation` so both channels have independent schedules, `state/history.json`, and completely separate API keys / YouTube OAuth quotas. Public visibility provides unlimited free GitHub Actions minutes while keeping secrets strictly in Actions Secrets.
- **Format & cadence**: `16:9` (`1920×1080`, 30fps), **5–7 minutes** (`~750–1,050` words), **2×/week** (`Tue & Fri 22:17 UTC` = 5:17 PM EST / 3:47 AM IST) targeting high-RPM global English tech/engineering audiences.
- **Zero-AI-slop visual system**: rejected floating cards, timeline bars, progress HUDs, neon gradients, film grain, and pop/whoosh SFX. Uses full-bleed real photos (`portrait`/`archival_photo`), contain-fitted original diagrams (`diagram`) on their natural edge/paper color, clean landscape B-roll (`broll_video`), and optional real interview clips with original audio (`interview_clip`).
- **Typography**: `EB Garamond` Regular bottom-center editorial subtitles + tiny italic `EB Garamond` bottom-left attribution only on quotes, diagrams, and interview clips (via FFmpeg `libass` / ASS).
- **FFmpeg-native rendering**: renders each beat directly to H.264 segment MP4s (smooth Ken Burns `zoompan` / `scale+crop`, exact diagram padding, video trim/loop) and concatenates before burning ASS subtitles. Far faster and cleaner at 1080p for 5–7 min videos than per-frame Pillow piping.
- **No `yt-dlp` in CI**: GitHub Actions datacenter IPs are routinely bot-blocked by YouTube. Clip resolution prioritizes `local_path` → `direct_url` → Internet Archive MP4 → Wikimedia Commons video, with graceful fallback to a portrait + quote subtitle when no clip is available.
- **Per-beat TTS synthesis**: synthesizes each narrated beat individually (`gemini-3.8-flash-tts` → `Kokoro-82M fp16` → `edge-tts`) rather than single-pass so long-form episodes never hit TTS timeouts and real interview audio slots cleanly between beats.
- **Auto chapters & thumbnail**: computes exact `0:00` YouTube chapter timestamps from realized beat durations, injects full source credits in description, and uploads a clean `1280×720` documentary thumbnail via `thumbnails.set` (covered by `youtube.upload` scope on phone-verified channels).
- **Carried-over lessons from `yt-shorts-automation`**: explicit Gemini timeouts (`90s` TTS, `30s` clip judge), `PYTHONUNBUFFERED=1` in Actions, no generic default media queries, `faster-whisper tiny.en` word alignment via FFmpeg PCM decode, and strict library schema tests.

### Visual QA & Reliability Fixes (Pre-Push Verification)
- **YouTube chapter filtering bug (`src/episodes.py`)**: fixed `format_chapters()` to filter short chapters (< 10s) by each candidate chapter's *own* span rather than the previous chapter's span.
- **Wikimedia busy error handling (`src/media.py`)**: `_http_get_json()` now retries HTTP 429/502/503/504 and HTTP-200 MediaWiki JSON error payloads (`cirrussearch-too-busy-error`, `maxlag`, `ratelimited`).
- **Vertical portrait framing (`src/renderer.py`)**: strongly vertical Wikipedia headshots (`w/h < 0.95`) now preserve full head and shoulders over a softly darkened blurred ambient backdrop instead of over-cropping faces.
- **Thumbnail feathering (`src/thumbnail.py`)**: anchored the left-to-right matte charcoal gradient dynamically to the hero image's actual left edge (eliminating seam lines) and narrowed headline wrap width to `450px` so text never covers the subject.

### Media Relevance Fixes (After First Scheduled Render `51883173502`)
- **First full render succeeded**: `linus-torvalds-pragmatist` rendered end-to-end (`6.85 min`, `118.81 MB`, `82 KB` thumbnail) before OAuth secrets were added.
- **Wikipedia single-token false-match bug (`src/media.py`)**: `_search_wikipedia_images()` previously accepted any 1 matching word, allowing `Linus Sebastian` (YouTuber) and `Budd Dairy Food Hall`. Added `_wiki_result_is_relevant()` requiring multi-token match + `wikibase-shortdesc` filtering, and blocked `.svg`/logo URLs inside rasterized Wikipedia `pageimages` thumbnails (`1280px-Git-logo.svg.png`).
- **Pilot episode upgrades (`episodes/library.json`)**: switched atmospheric shots to `broll_video` (so Pixabay HD landscape clips + Gemini contact-sheet director run), and pinned verified Wikimedia Commons assets for University of Helsinki (`Public domain`), Linus Torvalds IEEE 2018 (`CC BY-SA 4.0`), and Git data-flow diagram (`CC BY-SA 3.0`).

### Chapter-Batched TTS & Timeout Fix (After Run `52111003173`)
- **Root cause**: `52111003173` resolved all 24 media items in `1m24s` (including real Pixabay HD clips and verified Wikimedia Commons assets), succeeded on beats 1–10 with `gemini-3.8-flash-tts:Charon`, then hung indefinitely on beat 11+ (Gemini free-tier RPD/RPM limit + silent SDK retries) until GitHub's 35-min timeout cancelled the job.
- **Fix (`src/tts.py`)**: switched from 24 separate TTS calls to **1 TTS call per chapter** (6 calls total, fitting inside Gemini free-tier limits, sliced cleanly back to per-beat WAVs via Whisper word alignment + `soundfile`/`numpy`). Added `retry_options: {"attempts": 1}`, `timeout: 60_000`, and an instant `429`/`RESOURCE_EXHAUSTED` circuit breaker that switches remaining chapters straight to local `Kokoro-82M`.
- **Media polish (`src/media.py`, `episodes/library.json`)**: added `_wiki_result_is_relevant()` filtering to Wikimedia video titles (prevents `"Atmospheric Carbon Dioxide"` mismatch on `b24_closing`), skipped generic Pixabay photo fallback on named `portrait` beats, pinned verified Commons photo on `b03_portland`, and tightened `b24_closing` queries.

### Pilot Episode
- `linus-torvalds-pragmatist`: *How One Pragmatic Engineer Quietly Built Modern Computing* (6 chapters, 24 beats, 966 spoken words ≈ 6.4 min, fact-checked sources, zero cards, diagram contain-fit, interview-clip slot with portrait fallback).
