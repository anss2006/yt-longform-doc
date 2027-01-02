# Coreplane Documentary Studio — Full Session & Episode 8 V2 Handoff for Antigravity

**Repository:** `https://github.com/anss2006/yt-longform-doc` (`main` branch)  
**Latest Verified Commit:** `93ea508` (CI #140 **Passed** — Ruff 0 errors, `29 passed`)  
**Latest Private YouTube Upload (Ep 8 V2):** `https://www.youtube.com/watch?v=WaV-0P8pMYE` (Run #31, `privacy=private`)  
**Date:** 2027-01-02  

---

## 1. Executive Summary — Current State of `main`

Everything below is committed, CI-verified, and live on `main`:

1. **Episode 7 V2 (`silicon-valley-1995-ten-to-million`)** deployed with lossless `.png` assets, CI #104 green, and Dry-Run #25 green (`36m 28s`).
2. **5 New Agent Skills** installed in `.agents/skills/` (total 18 skills in repo, all valid YAML frontmatter).
3. **Kaggle T4 ×2 GPU Media Worker (`kaggle_media_gen.yml`, `scripts/kaggle_worker.py`, `kaggle_kernels/render_media.py`)** fully debugged and verified end-to-end:
   - Fixed `KGAT_` API token auth, kernel title-to-slug matching, `from __future__ import annotations` bootstrap `SyntaxError`, SDXL-Turbo VAE float16 dtype mismatch, error `.log` dumping, and automatic `commit_plates` push-back to `episodes/bespoke/<episode_id>/media/_raw_cf/`.
   - **Kaggle GPU Run #6** generated and auto-committed **48 unique watermark-free SDXL-Turbo plates** (`1024×576`) in **`5m 23s`**.
4. **Episode 8 V2 (`isaac-newton-nothing-feels-normal` — *"Nothing About Isaac Newton Feels Normal.. Here's Why"*)** rebuilt from scratch (eliminating V1's 7-image slide-deck look and 9:16 crop bug) and uploaded to YouTube as **`private`** in **Run #31**:
   - **Run #31:** `https://github.com/anss2006/yt-longform-doc/actions/runs/53198013559` — **Success (`22m 35s`)**
   - **Final MP4:** `92.19 MB` (`1920×1080@30`, 6 bespoke HyperFrames chapters, 48 unique Kaggle plates)
   - **Custom Thumbnail:** `273 KB` (`episodes/bespoke/isaac-newton-nothing-feels-normal/thumbnail.jpg`, built from `p44_newton_elder.jpg`)
   - **Private YouTube URL:** `https://www.youtube.com/watch?v=WaV-0P8pMYE` (`state/history.json` updated to 17 total uploads)
   - **Audio Note (Important):** Run #31 hit Gemini TTS's Free Tier `10 requests/day` 429 limit (`gemini-3.8-flash-tts:Algenib`) and automatically fell back to **`kokoro-82m:am_fenrir+am_michael`** (`4.84 min / 290.6s`). Re-run `publish_video.yml` after the daily Gemini TTS quota resets if you want `Algenib` (`1.02x`) on the final cut.

---

## 2. Skills Installed in `.agents/skills/`

5 new skills were added alongside the 13 existing vendored HyperFrames skills (18 total), with YAML frontmatter verified warning-free on GitHub:

| Skill Path | Commit SHA | Purpose |
|---|---|---|
| `.agents/skills/kaggle-blender-render/SKILL.md` | `e698a3d` | Offload headless Blender Cycles (CUDA T4 ×2) 3D rendering to Kaggle with mandatory 3-frame Visual QA before full render |
| `.agents/skills/remotion-best-practices/SKILL.md` | `801a76b` | Remotion composition, animation, and asset best practices |
| `.agents/skills/video-shotcraft/SKILL.md` | `afac5d3` | Documentary pacing, shot variety, visual grammar, and editorial transitions |
| `.agents/skills/3d-web-experience/SKILL.md` | `823fd63` | High-craft Three.js / WebGL 3D web experiences |
| `.agents/skills/antislop/SKILL.md` | `b197431` | Anti-slop visual, typography, and motion quality standards |

---

## 3. Episode 7 V2 (`silicon-valley-1995-ten-to-million`) Summary

- Converted all 11 `.webp` assets losslessly to `.png` (preserving RGBA transparency on 4 cutouts) and updated 84 `.webp` → `.png` references in `build_scenes.py`.
- Commits on `main`: `081ffb6` (`media/.gitkeep`), `8ee8f27` (7 background PNGs), `d57f267` (4 cutout PNGs), `1147766` (`scene_assets.py`), `e1a4053` (`build_scenes.py`).
- **CI #104:** Passed (`54s`) — `https://github.com/anss2006/yt-longform-doc/actions/runs/53111312259`.
- **Dry-Run #25:** Passed (`36m 28s`, `Algenib 1.02x`, `privacy_status=private`) — `https://github.com/anss2006/yt-longform-doc/actions/runs/53111491750`.

---

## 4. Kaggle GPU Pipeline — All Fixes Applied on `main`

The Kaggle GPU worker is now production-ready for generating watermark-free plates (`flux_plates`) and `LTX-Video` I2V clips (`i2v_clips` / `both`):

| File | Commit SHA | Fix Implemented |
|---|---|---|
| `.github/workflows/kaggle_media_gen.yml` | `1dbc53b`, `4db0687` | Added `permissions: contents: write`, optional boolean `workflow_dispatch` input `commit_plates` (`default: false`), and a step that recursively copies `out/kaggle_media/<episode_id>/**/*.jpg` via `find` into `episodes/bespoke/<episode_id>/media/_raw_cf/`, commits as `github-actions[bot]`, and pushes to `main`. |
| `scripts/kaggle_worker.py` | `af2b3e7` | Fixed Kaggle kernel title to `slug.replace("-", " ").title()` so it matches `<username>/<slug>`, and updated `_run_kaggle()` to print CLI stdout/stderr on non-zero exit instead of swallowing it. |
| `scripts/kaggle_worker.py` | `499bc0b` | Updated `_run_kaggle()` to detect new-format `KGAT_...` tokens in `KAGGLE_KEY`, move them to `KAGGLE_API_TOKEN` in the subprocess env, pop `KAGGLE_KEY`, and delete `~/.kaggle/kaggle.json` (which Kaggle CLI rejects for `KGAT_` tokens). |
| `scripts/kaggle_worker.py` | `e919915` | Fixed `SyntaxError: from __future__ imports must occur at the beginning of the file` by placing `from __future__ import annotations` at line 1 of `bootstrap`, stripping it from `renderer_src`, making `pip install` conditional on `import diffusers`, and validating `run_job.py` with `compile(bootstrap, "run_job.py", "exec")` before pushing. |
| `scripts/kaggle_worker.py` | `9af6b27`, `b90e8fa` | Added automatic `.log` download & tail print in `poll_until_done()` on `KernelWorkerStatus.ERROR`, and wrapped line 72 to satisfy Ruff `E501` (`<= 120` chars). |
| `kaggle_kernels/render_media.py` | `323a09b`, `150b92f` | Switched `run_flux_or_sdxl_plates` to direct `pipe = pipe.to(device)` (`cuda` if available else `cpu`, `float16` on CUDA) and removed manual `pipe.upcast_vae()` which caused a `float16`/`float32` VAE dtype mismatch on `stabilityai/sdxl-turbo`. |

### Exact `kaggle_jobs.json` Schema (`episodes/bespoke/<episode_id>/kaggle_jobs.json`)
```json
{
  "style_suffix": "cinematic documentary still, moody chiaroscuro lighting, subtle 35mm film grain, rich shadow detail, editorial photography, zero watermark",
  "plates": [
    {
      "id": "p01_bodkin_eye",
      "prompt": "Description of scene without text",
      "seed": 1665
    }
  ],
  "clips": [
    {
      "id": "p01_bodkin_eye",
      "motion_prompt": "subtle camera drift, candle flicker",
      "seed": 4200,
      "num_frames": 97,
      "steps": 28
    }
  ]
}
```
- **Model:** `stabilityai/sdxl-turbo` (`1024×576`, `4` steps, `guidance_scale=0.0`, RGB JPEG quality `92`).
- **Verified Run #6:** `https://github.com/anss2006/yt-longform-doc/actions/runs/53195523623` (`Success`, `5m 23s`, 48 plates, artifact `5.54 MB`, auto-committed at `ef5e99d`).

---

## 5. Episode 8 (`isaac-newton-nothing-feels-normal`) — V1 Postmortem & V2 Rebuild

### Registered Metadata (`episodes/library.json`)
- Commits `cc4eef4`, `b75ac21`, `25f8101` (Episode #8 of 8, 919 words, 6 chapters, 18 beats, 25 schema-compliant `broll_video` shots).
- Reference style analyzed: Shonen Growth's *"Nothing About Nikola Tesla Feels Normal.. Here's Why"* (`SqIcMMJby7s`).

### V1 Bugs Found & Fixed
1. **Cloudflare Workers AI daily quota exhausted (Run #26):** 10,000 neurons/day limit tripped `_CF_QUOTA_EXHAUSTED`, producing blank dark placeholder plates (`22.50 MB` MP4). **Fixed:** Switched to Kaggle T4 GPU plates committed into `media/_raw_cf/`.
2. **9:16 vertical crop bug (Run #28):** `wrap_ep8_html()` omitted `data-width="1920" data-height="1080" data-fps="30"` on `#root`, causing HyperFrames `0.10.82` to default to `1080×1920` portrait. **Fixed** in `22f7d98` and preserved in V2.
3. **Cheap slide-deck visuals & slow pacing (Run #29):** V1 recycled only 7 plates over 5.5 minutes and filled gaps with flat PowerPoint cards (`PART 1 / 1x` red circle, flat red `3 DAYS`, mismatched crosshair over prism, speckly cutout edges). **Fixed** by complete V2 rebuild below.
4. **Python 3.12 dynamic-loader `@dataclass` crash (Run #30):** `src/bespoke.py` loads `build_scenes.py` via `importlib.util.spec_from_file_location` + `spec.loader.exec_module(mod)` without registering `mod` in `sys.modules`, causing `@dataclass` + `from __future__ import annotations` to fail with `AttributeError: 'NoneType' object has no attribute '__dict__'`. **Fixed** by replacing `@dataclass` with `NamedTuple` (`aeeab62`).
5. **Double-head portrait artifact on `p08_newton_portrait.jpg`:** Visually caught during plate QA on GitHub; swapped to clean single-portrait `p44_newton_elder.jpg` on both the Ch1 title reveal (`aeeab62`) and `thumbnail.jpg` (`93ea508`).

### V2 Architecture on `main`
- **`episodes/bespoke/isaac-newton-nothing-feels-normal/kaggle_jobs.json` (`adf9f60`):** 48 unique plates (`p01_bodkin_eye` … `p48_cosmos_finale`), mapped 1-to-1 to every beat/sentence across all 6 chapters.
- **`episodes/bespoke/isaac-newton-nothing-feels-normal/media/_raw_cf/` (`ef5e99d`):** All 48 generated watermark-free `.jpg` plates committed.
- **`episodes/bespoke/isaac-newton-nothing-feels-normal/scene_assets.py` (`4eb78de`, `93ea508`):**
  - Copies all 48 plates at `1280×720` JPEG, builds custom `1280×720` chiaroscuro `thumbnail.jpg` from `p44_newton_elder.jpg`.
  - `wrap_ep8_html()`: Enforces `data-width="1920" data-height="1080" data-fps="30"`, subtle 24px cinema letterbox bars, deep vignette, left/bottom gradient scrims, lower-left documentary chyrons, tilted primary-source quote cards with word-synced crimson highlighter sweeps, and tight 6-word bottom captions.
- **`episodes/bespoke/isaac-newton-nothing-feels-normal/build_scenes.py` (`aef2600`, `aeeab62`):**
  - Uses `CutSpec(NamedTuple)` (safe under `exec_module`), writes `hyperframes.json` (`1920×1080@30`) per chapter, applies continuous Ken Burns motion (`push_in`, `pull_out`, `pan_left`, `pan_right`, `drift_up`) to every plate so zero frames are static, and anchors cuts + 15 subtle foley cues to Whisper word timestamps.

### Run #31 Chapter Breakdown (`92.19 MB` total)
- `ch1` *The Bodkin*: `38.7s` → `16.42 MB`
- `ch2` *Part 1: The Rules*: `41.3s` → `15.07 MB`
- `ch3` *Part 2: The Plague Year*: `52.0s` → `14.19 MB`
- `ch4` *Part 3: The Secret Million Words*: `53.2s` → `16.42 MB`
- `ch5` *Part 4: The Warden & The Feuds*: `52.8s` → `17.49 MB`
- `ch6` *Part 5: The Myths & The Verdict*: `52.5s` → `19.12 MB`

---

## 6. Hard Rules & Pipeline Gotchas for Antigravity

- **Zero Gemini-watermarked images:** NEVER use nano banana / Gemini image generation for episode visuals. Always use **Kaggle GPU (`kaggle_media_gen.yml`)**, **Cloudflare Workers AI** (`src/media.py`, 10,000 neurons/day), or verified **Public-Domain** archives.
- **Never touch `anss2006/yt-shorts-automation`.**
- **Always set `data-width="1920" data-height="1080" data-fps="30"` on `#root`** AND write `hyperframes.json` in every bespoke chapter directory.
- **Never use `@dataclass` inside `episodes/bespoke/*/build_scenes.py`** unless `src/bespoke.py` registers `sys.modules[spec.name] = mod` before `exec_module(mod)`; use `NamedTuple` or plain classes.
- **Zero flat PowerPoint filler slides:** Every cut must have a unique, narration-matched visual plate or moving clip (target >= 40 unique plates/clips per 5-minute episode).
- **Pre-upload visual inspection:** Always inspect generated plates/frames before publishing, and always upload with `privacy_status=private` first.
- **CI hygiene:** Always ensure `ruff check --line-length 120` (0 errors) and `pytest` pass (`29 passed`). Note: GitHub's web uploader blocks `.webp` and `.py` files (use `.png` / `.txt` + rename if uploading via web UI).

---

## 7. Immediate Next Steps for Antigravity

1. **Review Episode 8 V2 Private Upload (`https://www.youtube.com/watch?v=WaV-0P8pMYE`):**
   - Delete superseded V1 private drafts (Runs #28 and #29) in YouTube Studio.
2. **Optional — Re-render with `Algenib` Gemini TTS:**
   - Run #31 fell back to `kokoro-82m:am_fenrir+am_michael` due to Gemini TTS's 10 req/day Free Tier limit. Once the daily quota resets, dispatch `publish_video.yml` (`episode_id=isaac-newton-nothing-feels-normal`, `privacy_status=private`, `dry_run=false`, `tts_engine=gemini`, `gemini_voice=Algenib`, `gemini_atempo=1.02`) to get the `Algenib` voice track with the same 48 Kaggle plates.
3. **Optional — Upgrade Hero Shots with Kaggle `LTX-Video` I2V Clips or Blender Cycles:**
   - Add a `"clips"` array to `kaggle_jobs.json` and run `kaggle_media_gen.yml` with `task=i2v_clips` (or use `.agents/skills/kaggle-blender-render/SKILL.md` for bespoke 3D Cycles hero shots) to mix real moving video clips into future episodes.
4. **Optional — Fix `src/bespoke.py` permanently:**
   - Register `sys.modules[spec.name] = mod` before `spec.loader.exec_module(mod)` in `src/bespoke.py` so future bespoke builders never hit the Python 3.12 `@dataclass` bug.
