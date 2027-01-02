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
- **Zero-Watermark Cloudflare FLUX (`src/media.py`):** `Shot.ai_image_prompt` and `ThumbnailSpec.ai_image_prompt` call Cloudflare Workers AI `@cf/black-forest-labs/flux-1-schnell` via `CF_ACCOUNT_ID` and `CF_API_TOKEN` at Priority 0.
  - **CRITICAL API FACT (fixed in `d03d1e7`):** `flux-1-schnell` strictly accepts ONLY `{prompt, steps}` (`steps` 1–8, default **4**). Passing `width`/`height` returns **HTTP 400** (`Additional or unevaluated properties '/width, /height' at '/' not allowed`). It always returns `1024×1024`, which `prepare_photo_canvas()` cleanly center-crops to `16:9` full-bleed.
- **Glowing 2-Element Thumbnail (`src/thumbnail.py`):** Playwright-first glowing amber-on-obsidian split-screen thumbnail backed by Cloudflare FLUX hero imagery with identical Pillow GaussianBlur fallback.

## V10 Locked Aesthetic: *Kind of Burgundy* + *hux* Hybrid (Dec 2026 — LOVED BY USER)
- **Story scenes:** Cloudflare FLUX bold hand-drawn comic-ink visual metaphors (*Kind of Burgundy* style: thick black outlines, alternating dark spotlight & warm parchment frames, crimson `#C91D2B` accent).
- **Motion cards (`src/motion.py`):** *hux*-grade architectural graph-paper canvas (`#EFEFEB`), sweeping crimson SVG curves, tactile white/obsidian cards, cream paper quotes with crimson highlight wipe, and matte-black radial dials. **Do NOT scrap this style.**

## Vendored HyperFrames Skills (`.agents/skills/`, commit `8eb97b5`)
- All 13 skills from `heygen-com/hyperframes` (`Apache-2.0`, telemetry lines stripped) are vendored under [`.agents/skills/`](.agents/skills/README.md) so Antigravity/Neon auto-discovers them (`motion-doctrine`, `cut-the-curve`, `seam-craft`, `captions-overlay`, `hyperframes`, `hyperframes-cli`, `hyperframes-registry`, `media-use`, `style-sampling`, `reverse-any-video`, `figma`, `remotion-to-hyperframes`, `slideshow`).
- **Rule precedence:** `AGENTS.md` overrides generic upstream skill defaults (no `npx skills add` in remote VM, no `yt-dlp`, keep Cloudflare FLUX & Coreplane palette).

## V11 HyperFrames Living Animation + FLUX Cache & Quota Guards (Dec 2026)
- **Fast 52-shot pacing (`a915b0b`):** Episode 5 (`milgram-obedience-1961`) doubled from `26` → **`52` shots** (`4.97s` avg/shot in Run #16).
- **Living scene framing (`src/hyperframes_motion.py`, `src/schema.py`, `src/renderer.py`):** Added `annotated_scene` template + automatic wrapping of up to **12** key non-diagram image/FLUX shots per episode (cold open, `era_stamp`, chapter openers, every 4th non-diagram image, `seg_dur >= 2.2s`) with deterministic offline HTML/JS 2.5D parallax, crimson `#C91D2B` SVG draw-on callouts (`corner_brackets`, `accent_rule`, `ink_ring`, `arrow_arc`), and waterfall kinetic corner labels — exposing `window.__setFrame(p)` and `window.__timelines["main"]` (zero CDN, zero vignette, zero bottom red bar, zero idle wobble).
- **Spring-physics *hux* cards + fast JPEG pipe (`src/motion.py`):** Upgraded all 3 *hux* templates with GSAP-equivalent `backOut` / `expoOut` / `power4Out` / `power3InOut` curves (curve traveler bead + staggered reveals on `intel_desk`; waterfall entry + stillness-before-climax + descender padding + crimson wipe on `doc_highlight`; dial spring settle + needle tip + 45° tick illumination on `data_cascade`). Switched Playwright `image2pipe` from PNG → **JPEG (`quality=92`, `-vcodec mjpeg`, `-preset veryfast`)** — rendered `52` shots in **`4m 52s`**.
- **Un-vignetted crisp graphics (`src/renderer.py`):** `_render_video_segment()` now accepts `apply_fade`, `apply_vignette`, and `preserve_colors` so `#EFEFEB` *hux* paper & `#C91D2B` crimson stay exact edge-to-edge without black bottom fades or corner vignetting.
- **FLUX disk/Actions cache + `steps=4` + `429` breaker (`6c63b45`):**
  - Prompt-hash cache at `~/.cache/coreplane-flux/<sha256>.jpg` (`CF_FLUX_CACHE_DIR` override) persisted across GitHub Actions runs via `actions/cache@v4` (`coreplane-flux-${{ github.run_id }}` + `restore-keys: coreplane-flux-`). Re-renders of unchanged prompts cost **0 Neurons** and work even when the daily quota breaker is tripped!
  - Default `steps=4` (`CF_FLUX_STEPS` env/var override, official `flux-1-schnell` default).
  - First daily-quota `HTTP 429` (`10,000 neurons` exhausted) trips `_CF_QUOTA_EXHAUSTED` immediately (zero wasted retries/sleeps).
  - **NEVER** pool multiple/friends' Cloudflare or Gemini accounts to bypass free-tier limits; Cloudflare resets daily at **`00:00 UTC` (`5:30 AM IST`)**.
- **Run #17 (`52537471420`, commit `48f5e0a`, upload `JO28pJkO2N8`, private):** Succeeded (`4.57 min` / `274.09s`, `5.27s/shot`, `Orus`, thumbnail uploaded) and populated warm cache `coreplane-flux-52537471420` (`10.9 MB`). Only FLUX failure was `s4_hat_draw` returning `HTTP 400 code: 8007` (*NSFW false-positive*).

## V12 Combined *hux* 50/50 + Real HyperFrames CLI (Dec 2026)
- **Programmatic *hux* expansion (`4/52 → 18/52` shots):** Added `src/motion_hux.py` and 6 new `MotionGraphicSpec.template` literals in `src/schema.py` (`lab_schematic`, `rigged_slips`, `shock_switchboard`, `tape_waveform`, `newspaper_clip`, `obedience_grid`), routed in `src/motion.py`. All stay on crisp `#EFEFEB` architectural graph paper with `#C91D2B` crimson accents, `#14161B` obsidian surfaces, `backOut`/`expoOut`/`power4Out`/`power3InOut` easing, zero vignette, zero bottom red bar, zero idle wobble, and zero CDN fetches.
- **Milgram Episode 5 (`milgram-obedience-1961`) ratio:** `18` `motion_graphic` + `31` `broll_video` (FLUX; 30 prompts kept byte-for-byte identical to hit `coreplane-flux-52537471420` at **0 Neurons**) + `2` `portrait` + `1` `archival_photo` = `52` shots. Reworded `s4_hat_draw` to eliminate Cloudflare NSFW `8007` false-positive and added contextual `era_stamp` voltage/location tags (`LINSLY-CHITTENDEN HALL`, `150 VOLTS`, `300 VOLTS`, `330 VOLTS`, `450 VOLTS · XXX`, `YALE ARCHIVE · 60 YEARS LATER`).
- **Real HyperFrames CLI (`hyperframes@0.10.81`, NOT `@heygen/hyperframes`):**
  - `.github/workflows/publish_video.yml` installs Node 22 + `hyperframes@0.10.81` globally, runs `hyperframes browser ensure`, caches `~/.npm` + `~/.cache/hyperframes`, and sets `HYPERFRAMES_NO_TELEMETRY=1`.
  - `src/hyperframes_motion.py` builds a self-contained composition directory (`index.html` + `hyperframes.json` + relative `assets/hero.jpg`, `data-fps="30"`, `data-width="1920"`, `data-height="1080"`, full GSAP-compatible `window.__timelines["main"]`, `clip-path` mask-wipe stamps, leading-edge chapter wipe) and renders via `hyperframes render --fps 30 --quality draft --crf 19 --no-browser-gpu --workers 2 --quiet`, falling back automatically to fast Playwright JPEG-pipe + FFmpeg (and Pillow) if CLI fails/times out.
  - Removed the `annotated_count < 12` cap in `src/renderer.py` so every non-diagram FLUX/image shot (`seg_dur >= 2.2s`) gets living HyperFrames motion. Summary log prints `[render] Summary: ... hyperframes_cli=X playwright_fb=Y pillow_fb=Z`.
- **Verification:** `ruff check src scripts tests` clean, **`27/27` pytest** passed (including `node --check` on all 12 new *hux* template mode variants + annotated CLI HTML).
- **Run #18 (`52551042313`, attempt 2, commit `1fe8264`, upload `29iCzzy4aso`, private):**
  - `completed:success` (`3.76 min` / `225.71s`, **`4.34s/shot`**, `65.7 MB` artifact `documentary-52551042313`, thumbnail uploaded).
  - Render breakdown: `total=52 motion_graphic=18 annotated=34 hyperframes_cli=34 playwright_fb=0 pillow_fb=0`.
  - FLUX: `30/30` cache hits from `coreplane-flux-52537471420` + `1/1` fresh `s4_hat_draw` (`1024×1024`, `steps=4`, `0` NSFW `8007` errors, `0` HTTP `429` errors). Both `coreplane-flux-52551042313` and `hyperframes-v0.10.81-Linux` caches saved cleanly.
  - Voice: `gemini-3.8-flash-tts:Orus` hit transient `503 service_unavailable` (high demand), so the atomic single-voice guard cleanly rendered the entire video on **`kokoro-82m:am_fenrir+am_michael`**. Re-dispatch once Gemini load clears (0 FLUX neurons, warm HyperFrames cache) if you want an `Orus` vocal cut of V12.
- **Quota note:** Keep an eye on Gemini TTS free-tier `10 RPD` (each episode uses `2` calls) and transient `503` spikes — fallback is always atomic single-voice `kokoro-82m`.

## V14 Bespoke Themed HyperFrames + GSAP 3 Scene Engine (Dec 2026)
- **Architecture (`src/bespoke.py`, `src/main.py`):** Per-episode themed scenes live under `episodes/bespoke/<episode_id>/build_scenes.py` (`--no-bespoke` opts out). When present, `src/main.py` skips the generic renderer and renders modular 16:9 `1920×1080@30` chapter compositions directly via `hyperframes@0.10.82` + offline **GSAP 3** (`assets/vendor/gsap.min.js`) + 14 vendored OFL WOFF2 fonts (`assets/fonts/`) + real walnut desk / cotton paper textures (`assets/textures/`). Also fixed `src/main.py` to pass `ai_image_prompt=episode.thumbnail.ai_image_prompt` to `thumbnail_hero`.
- **Visual craft (ported from `yt-shorts-us-maps/episodes/carter-lake`):** Tactile archival surfaces, masking tape, `4%` `feTurbulence` film grain, volumetric spotlight/beacon washes, drifting dust motes, fibrous torn-paper rip reveals (`setRip`), warm archival flash cuts, amber felt highlighter sweeps (`mix-blend-mode: multiply`), distressed rubber stamp slams with card recoil, and Word-synced mixed-font captions (`IBM Plex Sans 500` + warm gold `Playfair Display Italic` emphasis words) baked directly in HyperFrames HTML.
- **Episode 6 (`petrov-1983-nuclear-false-alarm`):** Cold War Bunker theme (`episodes/bespoke/petrov-1983-nuclear-false-alarm/{scene_assets.py,build_scenes.py}`). Fixed `"North Dakota"` → `"Montana"` (`Malmstrom AFB, MT`) for historical accuracy. Includes 5 bespoke chapters featuring backlit `LAUNCH → MISSILE STRIKE` lightbox, dual countdown dials, war-scare walnut desk dossier, Oko Molniya orbit, 29-layer diagnostic lamp matrix, polar missile map (5 ballistic arcs firing on exact Whisper cues), phosphor CRT ground radar (`0 CONTACTS` stamp), torn-paper `FALSE ALARM` & `REPRIMANDED` stamp slams with recoil, 18-minute analog bunker clock, and sunlight-on-clouds physics scene.
- **Visual QA:** Verified via `hyperframes@0.10.82 snapshot` across all 5 chapters (`14/14` offline fonts loaded), catching and fixing dial centering, relay conduit `z-index`, clock bezel ticks/readout backing, and sunlight diagram label spacing before pushing.
- **V10 Historical Note (SUPERSEDED by V15):** The global *Kind of Burgundy* + *hux* template was retired after Episode 6 review because reusing the same comic-ink prompts, walnut desk, amber-on-black thumbnail, and caption styling across episodes risks YouTube templated/reused-content demonetization.

## V15 Per-Episode Unique Identity, Real 3D WebGL & Archival Cinema (Dec 2026 — CURRENT)
1. **Unique Theme Per Episode (HARD RULE):** Every episode gets its own distinct color palette, OFL font pairing, caption style, and custom thumbnail (`episodes/bespoke/<episode_id>/thumbnail.jpg`, read directly by `src/main.py`). **NEVER** reuse the hardcoded black-left/amber-right thumbnail or previous episode's surface/font kit.
2. **NO Crude Hand-Drawn SVG Objects or Continents:** Use **real Three.js WebGL** (`assets/3d/`: NASA Blue Marble / Night Lights + Natural Earth `countries-110m.json` + `topojson-client`) for globes, trajectories, and radar sweeps; **photorealistic NASA/35mm plates** for complex spacecraft/bunkers; and **verified PD / CC0 / CC BY-SA real footage & photos** (zero `NC` assets, always credit CC BY-SA in description).
3. **HyperFrames `<video>` Contract:** Never mutate `video.currentTime` inside inline `<script>` (`StaticGuard` rejects imperative seeks). Declare `<video muted playsinline data-start="..." data-duration="...">` and let HyperFrames own playback deterministically.
4. **Crisp Conversational Narration & Pace Control (`src/tts.py`, `voice_audition.yml`):** Replaced slow breathy `"Warm, intimate, quiet gravity..."` style prompt (`~147 WPM` drag) with crisp conversational documentary pacing. Supports `GEMINI_TTS_VOICE` (Episode 6: **`Algenib`**) and pitch-preserved `GEMINI_TTS_ATEMPO` (Episode 6: **`0.95` → `~153 WPM`**). Use `.github/workflows/voice_audition.yml` to audition voices *before* full episode renders.
5. **Pre-Render User Approval Gate:** Show real thumbnail options, voice auditions, and `hyperframes snapshot` frames in chat **before** spending CI minutes or YouTube uploads.
6. **Episode 6 V15 Rebuild (`petrov-1983-nuclear-false-alarm`):** 8 modular 1080p30 segments combining 2 real 3D WebGL segments (`ch02b_polar_3d`, `ch03a_radar_3d`), real U.S. Space Force PD Minuteman III `GT-245` launch `<video>`, 13 verified PD/CC0/CC BY-SA archival photos (incl. `Stanislav Petrov 2016` CC BY-SA 4.0, `KAL 007`, `NORAD`, `CIA 1984 memo`), 11 unified 35mm/NASA IMAX plates (`assets/ep6_media/`), unique fonts (`Barlow Condensed` / `Space Grotesk` / `JetBrains Mono`), and approved `Option D` thumbnail (`1 FALSE GLITCH.`).
   - **Run #20 (`52861273305`, commit `ca3021a`, upload `SQNb8fLQGyk`, private):** `completed:success` (`4.38 min` / `262.8s`, **`91.17 MB`**, `avg 5.3s/shot`, single voice **`gemini-3.8-flash-tts:Algenib`** with `atempo=0.95`, `131 KB` bespoke `Option D` thumbnail uploaded). All 8 segments rendered first try at `workers=2` (`ch1` `28.50 MB`, `ch2` `5.22 MB`, `ch3` polar 3D `31.81 MB`, `ch4` PD launch video `4.57 MB`, `ch5` radar 3D `31.17 MB`, `ch6` `8.10 MB`, `ch7` `9.69 MB`, `ch8` `10.34 MB`), zero errors or fallbacks.
   - **V15.1 Rapid-Cut Edit:** Feedback on `SQNb8fLQGyk` flagged slow shot holds (`32` cuts = `8.2s` avg, `24.2s` missile globe, `21.7s` radar sweep). Tightened to **10 segments / `68` distinct cuts (`~3.9s` avg/cut)** with `ch02b_polar_3d` capped at **`8.5s`** (rapid 1→5 arcs) and `ch03a_radar_3d` capped at **`8.0s`** (`2.25 rad/s` sweep), cutting back fast into real Minuteman III `GT-245` launch footage, tight macro punch-ins, and archival photos.
   - **Run #21 (`52867100823`, commit `ee1a465`, upload `uu59jj083pM`, private):** `completed:success` in **`16m 23s`** (`4.43 min` / `265.9s`, **`104.92 MB`**, single voice **`gemini-3.8-flash-tts:Algenib`** with `atempo=0.95`, `131 KB` bespoke `Option D` thumbnail uploaded). All 10 segments rendered first try at `workers=2` (`ch3` polar 3D `8.5s -> 11.78 MB`, `ch6` radar 3D `8.0s -> 11.88 MB`), cutting total CI render time by `12+ min` vs. Run #20.

## V16 Kaggle GPU Media Pipeline, Ep 7/8 V2 & Full Skills Suite (Jan 2027 — CURRENT)
1. **Zero Gemini-Watermarked Images (HARD RULE, supersedes Ep 6 plate workflow):** NEVER use nano banana / Gemini image generation for episode visuals. Generate plates with **Kaggle T4 GPU (`kaggle_media_gen.yml`)**, **Cloudflare Workers AI** (`10,000` neurons/day + prompt-hash cache), or verified **PD / CC0 / CC BY / CC BY-SA** archives.
2. **Kaggle GPU Worker (`.github/workflows/kaggle_media_gen.yml`, `scripts/kaggle_worker.py`, `kaggle_kernels/render_media.py`):**
   - Verified end-to-end on `stabilityai/sdxl-turbo` (`1024×576`, `4` steps, `guidance_scale=0.0`, `fp16` CUDA direct `.to(device)` without `upcast_vae()`). Run #6 (`53195523623`) generated & auto-committed 48 plates in **`5m 23s`** (`ef5e99d`).
   - Supports new `KGAT_...` tokens via `KAGGLE_API_TOKEN` (workflow skips writing `kaggle.json` when `KAGGLE_KEY` starts with `KGAT_`), validates `run_job.py` with `compile()` before push, dumps kernel `.log` tail on error, and rebases onto `origin/main` before pushing committed plates.
   - `LTX-Video` I2V (`i2v_clips`) dtype is guarded (`bfloat16` only if native CUDA `bf16` is supported, else `float16`), but **remains untested in CI**.
3. **HyperFrames Viewport & Python 3.12 Dynamic Loader Fixes:**
   - Every bespoke chapter HTML MUST set `data-width="1920" data-height="1080" data-fps="30"` on `#root` AND write `hyperframes.json` (fixes HyperFrames `0.10.82` defaulting to `1080×1920` portrait).
   - `src/bespoke.py` now registers `sys.modules[mod_name] = mod` before `spec.loader.exec_module(mod)` (with cleanup on error), permanently fixing Python 3.12 `@dataclass` + `from __future__ import annotations` crashes (regression test: `tests/test_bespoke_loader.py`).
4. **Episode 7 V2 (`silicon-valley-1995-ten-to-million`):** `1,491` words, 6 ch, 19 beats, 11 lossless PNGs (`10.18 MB`), 84 `.png` refs (`0` `.webp`). CI #104 & Dry-Run #25 green (`Algenib 1.02×`, `36m 28s`). **Not uploaded yet; still needs a bespoke `thumbnail.jpg`.** Orphan `episodes/bespoke/ep7_build_scenes.txt` removed.
5. **Episode 8 V2 (`isaac-newton-nothing-feels-normal`):** `953` words (TTS tags stripped), 6 ch, 18 beats, **`47` unique Kaggle SDXL-Turbo plates across `48` cuts** (`p44_newton_elder` used for Ch1 title reveal, Ch6, and `thumbnail.jpg`; defective double-head `p08_newton_portrait.jpg` and 7 V1 leftover JPGs removed from `media/_raw_cf/`, `V2_PLATE_IDS`, and `kaggle_jobs.json`). Run #31 (`53198013559`, upload **`WaV-0P8pMYE`**, private, `92.19 MB`, `290.56s`, `273 KB` thumb, **Kokoro fallback** due to Gemini TTS 10 RPD 429). Superseded V1 drafts: `2XU8YU3yNvQ`, `SIxxW5OMh_w`.
6. **37 Vendored Agent Skills (`.agents/skills/README.md`, `8.8 MB` total):** Replaced 4 summary stubs with full upstream repositories (no `npx skills add`): all **14** official `remotion-dev/skills` (`v4.0.553`), full `Vincentwei1021/video-shotcraft` (124 shot cards + references + helpers), full `3d-web-experience`, and all **7** `miqdadbadjuber/anti-slop` skills (+ `antislop-rules.md`), alongside 13 HyperFrames skills and `kaggle-blender-render`. All 37 `SKILL.md` YAML frontmatters verified.
7. **Historical note:** Earlier V6 (`intel_desk`/cards), V10 (*Kind of Burgundy* lock), and V14 (single theme) rules above are preserved strictly as historical post-mortem context and are **superseded by V15–V16**. `state/history.json` `avg_shot_sec` still divides `duration_sec` by `library.json` shot count rather than bespoke cut count.

