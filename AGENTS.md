# AGENTS.md — Complete AI Handoff & Production Playbook (`yt-longform-doc`)

Read this entire file before touching a single line of code or drafting a new episode.

## 1. Channel & Workflow Overview
- **Channel:** **Coreplane** — *"The layer beneath modern engineering."*
- **Format:** 16:9 (`1920x1080`, 30fps) high-retention tech/engineering documentaries (5–7 min, global English / US high-RPM audience).
- **Production Model (2×/week Hybrid):**
  - Blind cron scheduling is **permanently disabled** in `.github/workflows/publish_video.yml`.
  - Episodes are directed collaboratively with AI (script + verified visuals + V6 continuous-camera motion sequences), pushed to `main`, and rendered/uploaded via manual `workflow_dispatch` with `privacy_status=private` for review before publishing.
- **Isolation:** Completely separate from `anss2006/yt-shorts-automation`. Never touch `yt-shorts-automation`.

## 2. Version History & Post-Mortem of Rejected Uploads (DO NOT REPEAT!)
| Version | Upload / Outcome | Why It Failed (User Feedback) | Fix Applied |
| --- | --- | --- | --- |
| **V1–V3** | `v46Ae1TTymI`, `ksCYg7ceSBs` (Rejected) | 36% synthetic black stat cards (`editorial_stat`) & fake `terminal_snippet` slides; early-clipped interview audio (`b04`/`b10`/`b19`); `1991` read as "nineteen hundred ninety-one"; loud chapter booms. | **V4 (`b789839`):** Removed all `editorial_stat`/`terminal_snippet` from library, padded clip ends, added `normalize_tts_years()`, two-pass `-14 LUFS` `loudnorm`, silence-trough slicing. |
| **V5** | Episode 2 `ariane-5-flight-501` Run #7 (Rejected) | **1) Lifeless audio:** `assets/music/` was empty so `audio_mix.py` fell back to a flat math-wave drone at `-23 dBFS` with tiny inaudible foley. **2) Cheap PowerPoint graphics:** V5 `motion.py` rendered flat CSS dark boxes (`timeline`, `chart_bar`, `callout_collage`) that looked like cheap slides. **3) Encyclopedic pacing:** Long flat narration lines with no dramatic pauses or cinematic hooks. | **V6 (Current):** Replaced flat slide templates with **Continuous 2.5D Cinematic Camera Worlds** (`intel_desk`, `evidence_board`, `data_cascade`, `doc_highlight`), committed 4 real **CC BY 4.0** music stems into `assets/music/`, raised real-music bed level (`-15.6 dBFS` in pauses, 52% ducking), added layered cinematic SFX (`whoosh`, `sub_boom`, `pen_circle`, `stamp_hit`, `shutter`), and rewrote Episode 2 with high-hook rhythmic beats. |

## 3. Target Visual & Audio Benchmark (Locked Reference Standard)
Every episode MUST match the **Hybrid Cinematic Standard** derived from our two locked references:
1. **Zane Hoyer Continuous-Camera Documentary Style:**
   - **NO boxed UI cards or PowerPoint slides.**
   - Use `intel_desk` (dark intelligence map/desk) and `evidence_board` (warm corkboard detective wall) so **one continuous 2.5D camera** glides smoothly across real base64-embedded archival Polaroid prints, primary-source clippings, animated crimson connection threads, animated red ink circles (`highlight_phrase`), and rubber stamps (`stamp_text`), with subtle handheld micro-sway, depth-of-field dimming, film grain, vignette, and a bottom timeline scrubber.
   - Use `data_cascade` for dramatic live-ticking numbers (`32,767` -> `OVERFLOW`, `$370M`) paired with an animated Canvas node/telemetry stream.
2. **The Coding Gopher Editorial Style:**
   - Use `doc_highlight` for primary-source reports/posts/licenses with animated warm-yellow highlighter sweeps across the exact cited sentence.
   - Keep narration punchy, rhythmic, and human — short declarative lines with deliberate `<short pause>` beats and `silence_before_s: 0.35` before major twists.
3. **Real Music + Layered Cinematic SFX (`src/audio_mix.py`):**
   - `assets/music/` holds 4 real mastered CC BY 4.0 tracks by Kevin MacLeod (`curious.mp3` = *Crypto*, `build.mp3` = *Rising Tide*, `tension.mp3` = *Black Vortex*, `resolve.mp3` = *Clean Soul*). `src/uploader.py` auto-appends the required CC BY 4.0 credit to every YouTube description.
   - `collect_foley_events()` in `src/renderer.py` auto-places `whoosh`, `sub_boom`, `pen_circle`, `stamp_hit`, and `shutter` SFX on exact camera glides, highlights, stamps, and reveals.

## 4. Hard DO NOT DO Rules for Future AI Assistants
1. **NEVER** use `editorial_stat`, `terminal_snippet`, or legacy boxed CSS cards (`timeline`, `chart_bar`, `callout_collage`) in new episodes.
2. **NEVER** delete `assets/music/*.mp3` or remove the Kevin MacLeod CC BY 4.0 attribution from `src/uploader.py`.
3. **NEVER** add `yt-dlp` or YouTube scraping to GitHub Actions (use direct verified Wikimedia Commons / NASA / ESA / Archive.org URLs).
4. **NEVER** use `CC BY-NC` / non-commercial assets on this monetized channel.
5. **NEVER** mix two TTS engines inside one video (`src/tts.py` enforces atomic single-voice synthesis).
6. **NEVER** re-enable blind cron triggers in `.github/workflows/publish_video.yml` without explicit user approval.
7. **ALWAYS** run `ruff check src scripts tests && python3 -m pytest -v` before pushing, and always dispatch new renders with `privacy_status=private` first.

## V7 Engine Rules (Mandatory QA Fixes from Episode 2 Review)
1. **Zero dark `#vignette` overlays** on any motion graphic (`src/motion.py`).
2. **Zero bottom red `#timeline-bar`** on `intel_desk` / `evidence_board`. Use kinetic 3D perspective card-drop spring reveals (`rotateX` + `translateY` + `easeOutBack` scale pop) instead of boring opacity fades.
3. **Zero AI-slop neon dot-networks** in `data_cascade`. Use the V7 Aperture/Shonen-Growth editorial typographic reveal with crisp studio grid, live counter, expanding accent rule, and kinetic right-hand metric ledger.
4. **Zero blank dark fallback frames** (`src/renderer.py`): when a `broll_video` shot fails to resolve, reuse `last_good_image` (Ken Burns) instead of rendering `fallback_png`.
5. **Zero harsh swoosh/pen_circle SFX** (`src/renderer.py`): removed from `collect_foley_events`.
6. **Zero cut-off endings** (`src/renderer.py`): pad the final concatenated video stream by `+2.5s` via `tpad=stop_mode=clone:stop_duration=2.5` before `-shortest`, and always write a warm spoken Coreplane outro beat.
7. **YouTube Chapters Compatibility** (`src/episodes.py`): strip `:` from chapter titles (`0:00 Title`, never `0:00 Act I: Title`) so YouTube auto-chapters render on the progress bar.
8. **Zero slogan/logo SVGs** (e.g., `Ada_horizon_green_logo_with_slogan.svg.png`): use only high-res photographic portraits, archival photos, or clean B-roll.
9. **High-CTR Thumbnails** (`src/thumbnail.py`): full-bleed Aperture/Shonen Growth layout (114px bold uppercase headline with `#F5B841` gold punch line, deep directional obsidian gradient, zero grey left-half boxes).
10. **Emotional, Humane Voice** (`src/tts.py`): Gemini TTS style directs warm, intimate, deeply human storytelling with natural breaths and emotional dynamics.

## V8 Cinema Overhaul (Zero AI Cards, Zero Blank Opening, Zero Audio Glitches)
1. **Zero floating CSS cards / Polaroids / progress bars (`src/motion.py`)**: Replaced with Lemmino/Aperture full-bleed darkened archival cinema sequences, stark centered serif kinetic counters, and full-bleed declassified quote reveals.
2. **Zero blank opening seconds (`src/renderer.py`)**: Pre-seed `last_good_image` from the first available image in `beat_media` before Shot 1 renders.
3. **Zero random mismatched Wikimedia videos (`src/media.py`)**: Skip `_search_wikimedia_commons_video` whenever a `broll_video` shot carries a verified `direct_image_url` fallback.
4. **Zero audio splice glitches (`src/tts.py`, `src/renderer.py`)**: Upgraded `_slice_wav` to an 18ms raised-cosine (Hann) fade and removed harsh synthetic `shutter` and `stamp_hit` white-noise SFX bursts.
5. **1-Second / 2-Element Viral Thumbnails (`src/thumbnail.py`)**: Full-bleed dramatic hero subject + 1–2 massive curiosity-gap words (`146px`), zero subline or accent-bar clutter.
6. **Single-Story High-CTR Topics (`episodes/library.json`)**: No generic multi-person motivational listicles. Focus on one gripping, high-stakes true story (e.g., Episode 4 `agent-garbo-dday-deception`).


## V9 Cloudflare FLUX + Sleek 2.5D Card-to-Card Glide (Dec 2026)
- **Zero-Watermark Cloudflare FLUX (`src/media.py`)**: `Shot.ai_image_prompt` and `ThumbnailSpec.ai_image_prompt` call Cloudflare Workers AI `@cf/black-forest-labs/flux-1-schnell` (`1344x768`, 6 steps) via `CF_ACCOUNT_ID` and `CF_API_TOKEN` at Priority 0, ensuring 100% theme-matched, watermark-free 16:9 visuals.
- **Restored Sleek 2.5D Card-to-Card Glide (`src/motion.py`)**: `intel_desk` uses matte-obsidian editorial cards (`#11161f`) with amber `#F5B841` threads/pins, kinetic 3D spring-drop settle, zero vignette, and zero bottom red bar.
- **Glowing 2-Element Thumbnail (`src/thumbnail.py`)**: Playwright-first glowing amber-on-obsidian split-screen thumbnail backed by Cloudflare FLUX hero imagery with identical Pillow GaussianBlur fallback.
