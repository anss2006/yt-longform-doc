# yt-longform-doc

Automated **16:9 (`1920×1080`, 30fps)** editorial mini-documentary YouTube pipeline (**5–7 minutes**, **2×/week**) covering the engineers, breakthroughs, and hidden history behind technology and AI.

> **New contributor or AI assistant?** Read [`AGENTS.md`](AGENTS.md) and [`CHANGELOG.md`](CHANGELOG.md) first.

## Editorial Style (Zero AI Slop)
- **Full-bleed real photography & archival imagery** (Wikipedia, Wikimedia Commons) with ultra-subtle slow camera drift.
- **Original technical diagrams & paper figures** contained on their matching paper edge color — never cropped or placed inside dark cards.
- **Real talk/interview clip slots** (`local_path`, `direct_url`, Internet Archive MP4, Wikimedia video) with original audio passthrough and graceful portrait fallback.
- **Clean bottom-center `EB Garamond` subtitles** over a soft bottom fade + tiny italic bottom-left attribution only on quotes, diagrams, and interview clips.
- **Zero floating cards, zero timeline bars, zero HUD chrome, zero pop/whoosh SFX.**
- **Auto `1280×720` documentary thumbnail**, auto **YouTube chapter timestamps (`0:00 ...`)**, and full **source credits**.

## Schedule
Configured in [`.github/workflows/publish_video.yml`](.github/workflows/publish_video.yml):
- **Cron:** `17 22 * * 2,5` (**Tuesday & Friday, 22:17 UTC**)
  - 5:17 PM EST / 6:17 PM EDT · 2:17 PM PST / 3:17 PM PDT · 3:47 AM IST

## Isolated API Setup (No Shared Limits)
Create a **separate** Google Cloud project and API keys for this channel so quotas never collide with any other automation repo.

### 1. Generate `YOUTUBE_REFRESH_TOKEN`
1. In the new GCP project, enable **YouTube Data API v3**.
2. Set **Google Auth platform → Audience** to **In production** (prevents 7-day token expiry).
3. Create an **OAuth 2.0 Desktop Client** and copy its Client ID & Secret.
4. Run [`scripts/get_refresh_token.py`](scripts/get_refresh_token.py) locally (or `--manual` in Google Cloud Shell on your phone):
   ```bash
   python3 -m pip install --user requests
   python3 scripts/get_refresh_token.py --manual
   ```
5. Sign in with **Channel #2's Gmail**, approve, paste the redirect URL back, and copy the refresh token.

> **Custom thumbnails:** Make sure Channel #2 is **phone-verified** in YouTube Studio so `thumbnails.set` succeeds.

### 2. GitHub Repository Secrets
**Settings → Secrets and variables → Actions → New repository secret**:

| Secret | Required? | Purpose |
|---|---|---|
| `YOUTUBE_CLIENT_ID` | **Yes** | Channel #2 GCP OAuth Client ID |
| `YOUTUBE_CLIENT_SECRET` | **Yes** | Channel #2 GCP OAuth Client Secret |
| `YOUTUBE_REFRESH_TOKEN` | **Yes** | Token from Step 1 |
| `GEMINI_API_KEY` | Optional (separate free key) | Unlocks `gemini-3.8-flash-tts` (`Charon`) + clip judging + optional live scripts |
| `PIXABAY_API_KEY` | Optional (separate free key) | Landscape 16:9 stock B-roll |
| `PEXELS_API_KEY` | Optional | Landscape 16:9 stock B-roll if you hold a key |

### 3. Optional Actions Variables
| Variable | Default | Notes |
|---|---|---|
| `PRIVACY_STATUS` | `private` | Review first uploads as `private`, switch to `public` when ready |
| `TTS_ENGINE` | `auto` | `auto` (`gemini` → `kokoro` → `edge`), `kokoro`, `gemini`, or `edge` |
| `TTS_RATE` | `+2%` | Measured calm documentary pace |
| `UPLOAD_THUMBNAIL` | `true` | Auto-uploads `1280×720` documentary thumbnail |
| `USE_GEMINI_SCRIPTS` | `false` | Set `true` to generate new grounded scripts via Gemini instead of curated library |
| `CONTAINS_SYNTHETIC_MEDIA` | `false` | Set `true` if uploading realistic synthetic scenes/voices needing disclosure |

## Adding Optional Real Interview Clips
Because YouTube blocks datacenter IPs (`yt-dlp` bot checks), automated CI never scrapes YouTube. When you want a specific iconic 4–10s keynote/interview moment:
1. Either pass a direct MP4 URL in `clip.direct_url`, **or** place an approved trimmed clip under `assets/clips/<name>.mp4` and set `clip.local_path` (add `git add -f` only for tiny clips you have rights to store, or host on a release/direct URL).
2. If the clip isn't present during a CI run, the beat automatically falls back to a real portrait + `quote_text` subtitle so the pipeline never breaks.

## Local Testing
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt pytest ruff
.venv/bin/python -m src.main --dry-run --no-gemini --episode-id linus-torvalds-pragmatist
.venv/bin/python scripts/preview_frames.py output/linus-torvalds-pragmatist.mp4 --out output/qa.png --count 9
.venv/bin/ruff check src scripts tests
.venv/bin/pytest -v
```
