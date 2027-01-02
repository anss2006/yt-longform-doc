# Coreplane — Long-Form Documentary Studio (`yt-longform-doc`)

16:9 (`1920×1080`, `30fps`), **5–7 minute** global-English mini-documentaries produced in a **2×/week hybrid** workflow (AI-assisted direction + bespoke per-episode HyperFrames/GSAP/Three.js scenes + Kaggle GPU / Cloudflare FLUX / verified PD archives + manual `workflow_dispatch` uploads set to `private` for review).

> **Read [`AGENTS.md`](AGENTS.md) first** before editing code or building an episode. Keep this repo strictly isolated from `anss2006/yt-shorts-automation`.

---

## Current Status (V16 — 2027-01-02)

- **Channel:** **Coreplane** (*"The layer beneath modern engineering."*)
- **Latest Engine:** Per-episode bespoke **HyperFrames (`0.10.82`) + GSAP 3 + Three.js WebGL** builder (`src/bespoke.py`, `episodes/bespoke/<episode_id>/build_scenes.py`), with **Kaggle T4 GPU** plate generation (`stabilityai/sdxl-turbo`, watermark-free) and **Cloudflare Workers AI** (`@cf/black-forest-labs/flux-1-schnell`) / verified **PD, CC0, CC BY, CC BY-SA** archives.
- **Total Uploads Logged:** **17** in [`state/history.json`](state/history.json) (blind cron permanently disabled).
- **Latest Private Review Builds:**
  - **Ep 8 V2 (`isaac-newton-nothing-feels-normal`):** [`WaV-0P8pMYE`](https://www.youtube.com/watch?v=WaV-0P8pMYE) — Run #31 (`92.19 MB`, `290.6s`, `47` unique Kaggle plates across `48` cuts, custom chiaroscuro thumbnail, **Kokoro fallback** due to Gemini TTS 10 RPD 429).
  - **Ep 6 V15.1 (`petrov-1983-nuclear-false-alarm`):** [`uu59jj083pM`](https://www.youtube.com/watch?v=uu59jj083pM) — Run #21 (`104.92 MB`, `265.9s`, `68` cuts / `~3.9s` avg, real Three.js polar & CRT radar WebGL shots, PD Minuteman III `GT-245` launch clip, `Algenib 0.95×`, Option D thumbnail).
  - **Ep 5 V12 (`milgram-obedience-1961`):** [`29iCzzy4aso`](https://www.youtube.com/watch?v=29iCzzy4aso) — published publicly by channel owner (`kokoro-82m`, `225.7s`, `18/52` *hux* motion graphics).
- **Ep 7 V2 (`silicon-valley-1995-ten-to-million`):** Registered in [`episodes/library.json`](episodes/library.json) (`1,491` words, 6 chapters, 11 lossless PNGs in `episodes/bespoke/silicon-valley-1995-ten-to-million/media/`). CI & Dry-Run #25 green; **not uploaded yet** (note: still needs a bespoke `thumbnail.jpg` before uploading).

---

## Episodes & Upload History (`state/history.json`)

| # | Episode ID | Title | Key Uploads | Status |
| :---: | --- | --- | --- | --- |
| 1 | `linus-torvalds-pragmatist` | *He Lost His Tool in April 2005. Ten Days Later, He Built Git.* | `v46Ae1TTymI` (V1), `ksCYg7ceSBs` (V3) | Superseded early tests |
| 2 | `ariane-5-flight-501` | *37 Seconds: The 16-Bit Bug That Vaporized $370 Million* | `QvmL31Z8Tsk` (V5), `vVEi9ArIHO8` (V6) | Private |
| 3 | `psychology-of-obsession` | *The Psychology of Obsession* | *(library only; pivoted away from listicles)* | Retired format |
| 4 | `agent-garbo-dday-deception` | *The Chicken Farmer Who Fooled Hitler (And Changed D-Day)* | `DQdyqykqs6U` (`Orus`, `290.1s`) | Private |
| 5 | `milgram-obedience-1961` | *The Silent Experiment That Broke Human Obedience (Yale, 1961)* | `Ryd5FR8v8Gk`, `7EpXyMjwnNU`, `-mrXfJJpI1U`, `YCCKpb4hqa8`, `JO28pJkO2N8`, **`29iCzzy4aso`** (V12) | **`29iCzzy4aso` published** |
| 6 | `petrov-1983-nuclear-false-alarm` | *The 5-Minute Mistake That Almost Ended Humanity (1983)* | `Pm1-Lnd6p4g` (V14, rejected), `SQNb8fLQGyk` (V15), **`uu59jj083pM`** (V15.1) | **Latest Ep 6 private** |
| 7 | `silicon-valley-1995-ten-to-million` | *Could You Turn $10 Into $1,000,000 in 1995 Silicon Valley?* | Dry-Run #25 green (`Algenib 1.02×`) | Not uploaded (needs bespoke thumb) |
| 8 | `isaac-newton-nothing-feels-normal` | *Nothing About Isaac Newton Feels Normal.. Here's Why* | `2XU8YU3yNvQ` (V1), `SIxxW5OMh_w` (V1), **`WaV-0P8pMYE`** (V2) | **Latest Ep 8 private** |

---

## Core Architecture

```text
.github/workflows/
  ci.yml                  # Ruff check (src scripts tests) + pytest -v
  publish_video.yml       # Manual render & private YouTube upload (Node 22 + hyperframes@0.10.82)
  voice_audition.yml      # Manual Gemini 3.8 Flash TTS voice & pace audition generator
  kaggle_media_gen.yml    # Manual Kaggle T4 GPU plate/clip worker (optional commit_plates)
kaggle_kernels/
  render_media.py         # stabilityai/sdxl-turbo plates + Lightricks/LTX-Video I2V (untested)
scripts/
  kaggle_worker.py        # Stages, pushes, polls, and fetches Kaggle kernel outputs (KGAT_ safe)
  audition_voices.py      # Generates short MP3 voice comparisons using GEMINI_API_KEY
  preview_frames.py       # Frame extraction helper
  get_refresh_token.py    # One-time YouTube OAuth setup helper
src/
  main.py                 # Orchestrates TTS -> audio_mix -> bespoke/generic render -> thumb -> upload
  bespoke.py              # Dynamic loader (sys.modules registered) + HyperFrames CLI chapter renderer
  tts.py                  # Atomic single-voice synthesis (Gemini 3.8 -> Kokoro -> Edge), year normalization, atempo
  audio_mix.py            # CC BY 4.0 mood stems, two-pass -14 LUFS loudnorm, J-cuts, subtle foley
  media.py                # Cloudflare FLUX cache/429 breaker + verified Wikimedia/Pixabay fallback
  renderer.py             # Fallback/generic FFmpeg shot renderer
  motion.py / motion_hux.py / hyperframes_motion.py  # Legacy/fallback templates
  thumbnail.py            # Legacy fallback thumbnailer (overridden by episodes/bespoke/<id>/thumbnail.jpg)
  uploader.py / episodes.py / schema.py / subtitles.py / artifacts.py
episodes/
  library.json            # Episode scripts, sources, metadata, and fallback shots
  bespoke/<episode_id>/   # Per-episode theme, build_scenes.py, scene_assets.py, media/, thumbnail.jpg
assets/
  3d/                     # Vendored Three.js r170, NASA Blue Marble/Night, Natural Earth 110m
  fonts/                  # Offline OFL WOFF2 font families (incl. Ep 6 Barlow/Space Grotesk/JetBrains Mono)
  ep6_media/              # Ep 6 plates, PD Minuteman GT-245 clip, verified PD/CC archives & credits.json
  music/                  # 4 CC BY 4.0 Kevin MacLeod mood stems (attributed in src/uploader.py)
  textures/ vendor/       # Walnut desk, cotton paper, offline GSAP 3
.agents/skills/           # 37 vendored agent skills (HyperFrames, Remotion, Shotcraft, 3D, Anti-Slop, Kaggle Blender)
```

---

## Non-Negotiable Production Rules

1. **Unique identity per episode:** Distinct palette, OFL fonts, captions, and `episodes/bespoke/<episode_id>/thumbnail.jpg`. Never recycle a prior episode's look or the old amber-left/black-right thumbnail formula.
2. **Zero Gemini-watermarked images:** Do **not** use nano banana / Gemini image generation for episode visuals. Use **Kaggle GPU (`kaggle_media_gen.yml`)**, **Cloudflare Workers AI** (`10,000` neurons/day, prompt-hash cached), or verified **PD / CC0 / CC BY / CC BY-SA** archives (zero `NC` assets).
3. **Zero flat slide filler:** Target `>= 40` unique plates/clips per 5-minute episode; no crude SVG hardware/continents or PowerPoint cards.
4. **HyperFrames viewport & video contract:** Every bespoke chapter HTML sets `data-width="1920" data-height="1080" data-fps="30"` on `#root` plus `hyperframes.json`. Never set `video.currentTime` in inline `<script>`. Always pass `HYPERFRAMES_NO_TELEMETRY=1`.
5. **Single atomic voice:** Never mix TTS engines mid-video. Use `voice_audition.yml` before full renders; current Ep 6/8 target voice is `gemini-3.8-flash-tts:Algenib` (`GEMINI_TTS_ATEMPO` `0.95`–`1.02`). Free-tier limit is `10 RPD` (each episode uses `2` calls).
6. **No account pooling / no `yt-dlp` / no `npx skills add`:** Never pool friends' API accounts to bypass quotas, never scrape YouTube in CI, and vendor skills cleanly into `.agents/skills/`.
7. **Always upload `privacy_status=private` first** and inspect plates/frames before publishing.

---

## GitHub Actions Workflows & Secrets

- **Secrets:** `CF_ACCOUNT_ID`, `CF_API_TOKEN`, `GEMINI_API_KEY`, `KAGGLE_USERNAME`, `KAGGLE_KEY` (supports `KGAT_...` tokens via `KAGGLE_API_TOKEN`), `PIXABAY_API_KEY`, `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN`.
- **Generate Kaggle plates:** Dispatch `kaggle_media_gen.yml` with `episode_id`, `task=flux_plates`, and `commit_plates=true` (manifest lives at `episodes/bespoke/<episode_id>/kaggle_jobs.json`).
- **Audition voices:** Dispatch `voice_audition.yml`.
- **Render/upload documentary:** Dispatch `publish_video.yml` with `episode_id`, `privacy_status=private`, `dry_run=true|false`, `tts_engine=auto|gemini|kokoro`, `gemini_voice=Algenib`, `gemini_atempo=0.95|1.02`.

## Local Checks

```bash
ruff check src scripts tests
.venv/bin/python -m pytest -v
```

## Known Open Items

- **Ep 7 (`silicon-valley-1995-ten-to-million`):** Needs a bespoke `thumbnail.jpg` before uploading (otherwise falls back to `src/thumbnail.py`).
- **Ep 8 (`WaV-0P8pMYE`):** Optional re-render on `Algenib` once Gemini TTS `10 RPD` resets; delete superseded V1 private drafts (`2XU8YU3yNvQ`, `SIxxW5OMh_w`) in Studio.
- **Kaggle `LTX-Video` I2V (`i2v_clips`):** Dtype is now guarded (`bfloat16` only when native CUDA `bf16` is supported, else `float16`), but the I2V path has not been executed in CI yet.
- **`avg_shot_sec` in `state/history.json`:** [`src/main.py`](src/main.py) divides `duration_sec` by `library.json` shot count (`25`), not bespoke cut count (`48`).
- **Ep 7 / future episode craft goals:** More real moving clips (`35–50%`), zero recycled stills, deeper `1,050–1,300+` word scripts, and stronger sound design (ambience beds, silence drops, mechanical ticks).
