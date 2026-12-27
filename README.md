# yt-longform-doc (Coreplane)

Automated **16:9 (`1920×1080`, 30fps)** editorial mini-documentary YouTube pipeline for **Coreplane** (*"The layer beneath modern engineering."*).

- **Format & cadence:** **5–7 minutes**, **2×/week** (`Tue & Fri 22:17 UTC` / 5:17 PM EST / 3:47 AM IST), global English / US high-RPM tech & engineering stories.
- **Isolation:** Completely separate public repository from `anss2006/yt-shorts-automation` (separate channel, GCP OAuth project, API keys, Actions schedule, and `state/history.json`). **Never modify `anss2006/yt-shorts-automation`.**
- **Related docs:** [`AGENTS.md`](AGENTS.md) (rules & architecture) · [`CHANGELOG.md`](CHANGELOG.md) (commit-by-commit log) · [`state/history.json`](state/history.json) (upload log).

> **Handoff note for Neon / any AI or contributor picking this up:**
> Read **§1 (What We Built So Far)** and **§2 (Mistakes & Rejected Decisions — Do NOT Repeat)** completely before editing code or regenerating videos. Every item in §2 is backed by real upload failures, user feedback, or local reproduction in this repo.

---

## 1. Current Status & Upload History

| Date (UTC) | Build / Run | Commit | Result | Key Metrics / Notes |
|---|---|---|---|---|
| 2026-12-25 | Actions `51883173502` | `612ee03` | Dry-run succeeded | First full render (`6.85 min`, `118.81 MB`, `82 KB` thumb). Exposed Wikipedia single-token false-match bugs (`Linus Sebastian`, `Budd Dairy Food Hall`). |
| 2026-12-27 | Actions `52111003173` | `8646e94` | Timed out (35m) | Resolved 24/24 media in `1m24s`, hit Gemini Free Tier hang on beat 11+ (24 separate TTS calls + silent SDK retries). |
| 2026-12-27 | **V1 Upload [`v46Ae1TTymI`](https://www.youtube.com/watch?v=v46Ae1TTymI)** (`52115830688`) | `0125ce4` | Private upload (**REJECTED**) | `6.61 min` (`396.62s`), `16.5s/shot`. Mid-video voice switch (`gemini:Charon` → `kokoro`), sleepy monotone delivery, textbook script, `Janice Shepherd` unrelated Commons leak on `b21_junio`, flat sine drone. |
| 2026-12-27 | Actions `52128157126` | `18229f2` | CI passed (`1m0s`) | `ruff` + `pytest` (17/17) green on V3 engine. |
| 2026-12-27 | **V3 Kokoro Upload [`ksCYg7ceSBs`](https://www.youtube.com/watch?v=ksCYg7ceSBs)** (`52128766594`) | `18229f2` | Private upload (**NEEDS FIXES**) | `4.56 min` (`273.75s`), `50` shots (`5.48s` avg/shot), `64.06 MB`, `83 KB` thumb, single voice `kokoro-82m:am_fenrir+am_michael`, all 3 `CC BY 3.0` clips pulled via HTTP range-seek. **User review found 4 clear issues — see §2.** |

**Current `main`:** `de900eb` (GitHub Actions auto-committed `state/history.json` after `ksCYg7ceSBs`). Always run `git pull --rebase origin main` before pushing new commits.

**Pilot episode currently in [`episodes/library.json`](episodes/library.json):**
- `linus-torvalds-pragmatist` — *"He Lost His Tool in April 2005. Ten Days Later, He Built Git."*
- `6` chapters, `22` beats (`19` narrated + `3` real `CC BY 3.0` interview clips), `50` shots, `730` narrated words.
- Duration came out to `4.56 min` (`273.75s`) on Kokoro at `+8%` — slightly under the `5–7 min` target.
- Gemini `Orus` (`tts_engine=gemini`) has **NOT** been tested end-to-end yet (free-tier `10 RPD` quota hit at `2026-12-27T13:34:31Z`; resets ~`08:00 UTC` Dec 28, 2026).

---

## 2. Mistakes & Rejected Decisions — Do NOT Repeat

### A. User-Reported Bugs on Latest Upload (`ksCYg7ceSBs`, 2026-12-27)

1. **Linus interview clip cut off before the last word (~40–46s mark)**
   - **Root cause (verified against `output/qa/k1_transcript.txt`):** The hardcoded `end_s` timestamps in [`episodes/library.json`](episodes/library.json) were **0.35s–0.75s too early** across **all three** keynote clips!
     | Beat | Hardcoded Range (`library.json`) | Transcript Line (`k1_transcript.txt`) | Shortfall |
     |---|---|---|---|
     | `b04_real_clip_plodding` | `1719.15 → 1726.35` | `1723.9 → 1726.9` (*"I don't make grandiose announcements."*) | **~0.55s early** — cuts off *"announcements"* |
     | `b10_real_clip_taste` | `721.20 → 727.55` | `721.3 → 728.3` (*"...judge other people's code."*) | **~0.75s early** |
     | `b19_real_clip_predict` | `1736.50 → 1742.55` | `1736.9 → 1742.9` (*"...how bad I am at predicting them."*) | **~0.35s early** |
   - **Compounding cuts:**
     - [`src/audio_mix.py`](src/audio_mix.py) lines 281–285 apply an **`85ms` fade-out** directly onto the end of `clip` audio segments (eating the final syllable when there is no trailing silence).
     - [`src/renderer.py`](src/renderer.py) lines 213–214 & 658 apply a **`0.22s` dip-to-black** at chapter ends (including `b04_real_clip_plodding`, which ends Chapter 1).
   - **Do this instead:** Add **+0.6s to +1.0s tail padding** to every `clip.end_s`, run `faster-whisper` (`word_timestamps=True`) on the **actual extracted WAV** to verify the final word finishes with ≥`0.25s` of room tone before the cut, and keep clip end fades short (`15–25ms`) inside trailing silence rather than over speech.

2. **Years pronounced incorrectly (~40–46s mark: `"1991"`, plus `"1992"`)**
   - **Root cause (verified directly with `kokoro_onnx.tokenizer.Tokenizer().phonemize()`):**
     - `Helsinki, 1991` → `hɛlsˈɪŋki, nˈaɪntiːnhˈʌndɹɪd nˈaɪnti wˈʌn` (**"nineteen hundred ninety-one"**!)
     - `August 25th, 1991` → `ˈɔːɡəst twˈɛnti fˈɪfθ, nˈaɪntiːnhˈʌndɹɪd nˈaɪnti wˈʌn` (**"nineteen hundred ninety-one"**!)
     - `1992` → `nˈaɪntiːnhˈʌndɹɪd nˈaɪnti tˈuː` (**"nineteen hundred ninety-two"**!)
     - `April 2005` → `ˈeɪpɹəl tˈuː θˈaʊzənd fˈaɪv` (*"two thousand five"* — stiff vs *"twenty oh five"* or natural reading)
     - `2017` → `tˈuː θˈaʊzənd sˈɛvəntˌiːn` (*"two thousand seventeen"* vs *"twenty seventeen"*)
   - Affected beats in [`episodes/library.json`](episodes/library.json): `b01_cold_open` (`2005`), `b05_helsinki_intro` (`1991`, plays immediately after `b04` around 40–46s), `b06_usenet_post` (`1991`), `b08_gnu_gpl` (`1992`), `b11_top500_explosion` (`2017`), `b12_email_hell` (`2005`, `2002`), `b15_timeline_sprint` (`2005`).
   - **Do this instead:** Normalize 4-digit years to natural spoken English **inside TTS input text only** (e.g., `1991` → `"nineteen ninety-one"`, `1992` → `"nineteen ninety-two"`, `2017` → `"twenty seventeen"`, `2005` → `"two thousand and five"` or `"twenty oh five"` — test whichever sounds most natural per engine) while keeping clean numerals (`1991`, `2005`) in `beat.narration` for subtitles.

3. **"AI slop slides" make the video look cheap; visuals & editing still feel boring**
   - **What went wrong in V3:** **18 of 50 shots (36% of the entire video!)** were generated synthetic slides rendered in [`src/artifacts.py`](src/artifacts.py):
     - `editorial_stat`: **12 shots (24%)** — stark black/obsidian screens with giant white text + animated gold line (e.g. `APRIL 2005`, `ZERO BACKUPS`, `10 DAYS`, `30s → 3s`, `500 / 500`, `23M+`). **User explicitly rejected these as cheap AI-slop slides.**
     - `terminal_snippet`: **4 shots (8%)** — dark fake monospace text slides with fading lines.
     - `text_document`: **2 shots (4%)** — synthetic cotton-paper / dark-terminal text slides with amber sweep.
   - **Other rejected visual elements (from earlier feedback):**
     - **Zero** floating cards, dark info boxes, timeline bars, progress bars, neon glows, fake macOS window chrome, film-grain overlays, flashing cuts, TikTok center captions, or pop/whoosh SFX spam.
   - **Why visuals still felt boring even with 5.48s/shot:** Too many static Wikimedia stills with slow Ken Burns drift (`portrait`: `13`, `archival_photo`: `11`, `diagram`: `5`) and only `3` real moving video shots (`interview_clip`: `3`, `broll_video`: `0`).
   - **Direction to take instead:**
     - **Eliminate `editorial_stat` black-box slides** (or cap to literally 0–1 ultra-rare title moments if justified; better: let narration + real visuals carry numbers, or overlay clean minimal typography *only* over real footage when truly needed — not blank black PowerPoint slides).
     - **Replace synthetic `terminal_snippet` / `text_document` slides** with **real archival screenshots, real photographed artifacts, real footage, or actual captured media** wherever possible (and drastically limit any text frame to at most 1–2 genuine primary-source moments per video if no real image exists).
     - **Increase real motion footage ratio (`interview_clip` + literal `broll_video`):** pull more verified `CC`/`PD` footage slices, real conference/keynote B-roll, and relevant moving shots (not generic stock fluff).
     - **Stronger edit rhythm & storytelling:** tighter hook in the first 30s, purposeful visual variety (wide → medium → detail → real video → diagram), zero filler pans on repetitive portraits (V3 reused `LinuxCon_Europe_Linus_Torvalds_01.jpg` / `_03.jpg` and `Summit_Supercomputer` multiple times!).

4. **Chapter-end → next-chapter-start audio feels weird**
   - **Four compounding root causes found in [`src/audio_mix.py`](src/audio_mix.py) & [`src/tts.py`](src/tts.py):**
     1. **Over-loud 72Hz chapter boom (`src/audio_mix.py:95-109, 204-205`):** `_add_chapter_hit()` injects a 1.0s descending sine wave (`72→46 Hz`, `amp=0.048`) right at `bt.start - 0.05` on every chapter change — **~70% as loud as the normalized music bed peak (`0.068`)**, with a sharp `32ms` attack!
     2. **Hard mood cuts with zero crossfade (`src/audio_mix.py:167-190`):** Chapter score spans switch instantaneously (e.g., `tension` 55Hz pulse @ 94 BPM → `curious` 110Hz plucks with no pulse → `build` 65.4Hz @ 104 BPM → `resolve`) with **zero overlap/crossfade**, cutting off decaying notes dead right at the chapter seam.
     3. **Silence-drop + auto-ducking collision (`src/audio_mix.py:207-218, 309-313`):** On `ch01 → ch02`, the clip silence floor (`0.08`) ramps back up to `1.0` right into the `0.40s + 0.45s = 0.85s` gap, immediately collides with the `0.048` boom + new mood start, and then slams down by `58%` (`duck_gain`) when the narrator enters.
     4. **Cross-chapter TTS chunking & Whisper slicing (`src/tts.py:360, 365, 459`):** Beats across `ch01–ch04` were concatenated with `" <short pause> "` (`" ... "` for Kokoro) into one synthesis call and sliced back at `ws[0].start - 0.04` / `nxt[0].start - 0.04`. Whisper `tiny.en` timestamps can drift by 50–150ms (clipping breaths/initial consonants or bleeding the prior word's tail), AND TTS carries continuous intra-sentence prosody across a chapter break instead of resetting naturally.
     5. **Double single-pass `loudnorm`:** [`src/tts.py:282`](src/tts.py) runs single-pass `loudnorm=I=-16` on each clip, and [`src/audio_mix.py:333`](src/audio_mix.py) runs another single-pass `loudnorm=I=-14` on the whole master mix (single-pass dynamic loudnorm pumps volume at transitions after silence).
   - **Do this instead:** Remove or attenuate the 72Hz chapter boom (at most `0.012` gentle pad swell, never `0.048`), **crossfade** music mood spans smoothly (`1.5–2.5s` cosine overlap) or use a cohesive continuous bed, give chapter transitions clean `0.7–1.2s` breathing room without hard `duck_gain` pumping, use **two-pass `loudnorm`** (or peak/RMS gain matching before one final master normalize), and pad Whisper slice cuts gently (or detect silence troughs in the WAV envelope between beats instead of blindly slicing at `word.start - 0.04`).

---

### B. Earlier Mistakes Already Fixed (Do NOT Re-Introduce)

| Trap | What happened | Rule going forward |
|---|---|---|
| **Mid-video TTS engine switch** | V1 ran 6 chapter-batched Gemini calls, hit Free Tier `10 RPD` on Ch6, and silently switched to `kokoro-82m` mid-video (`v46Ae1TTymI`). | **Strictly ONE voice per episode.** Gemini stays at **1–2 calls max** (`MAX_WORDS_PER_GEMINI_CALL = 480`). On any failure, discard partial audio and re-synthesize everything on one fallback engine (or fail hard with `TTS_STRICT_GEMINI=true`). |
| **Sleepy / over-directed Gemini TTS prompts** | V1 style asked for `"quiet... zero hype"`, making narration flat. Official Gemini 3.8 TTS docs warn long Director's Notes and meta-instructions (`"keep identical timbre"`) cause drift. | Keep `speech_metadata.style` **short and constant**. Put inline vocal cues (`<breath>`, `<short pause>`, `<chuckle>`) ONLY in `tts_text`, keeping `narration` clean sentence case for captions. |
| **Extra Google accounts for free-tier keys** | User offered extra accounts when hitting `10 RPD`. | **Never** recommend extra accounts/keys to bypass free-tier limits. 1–2 calls/video fits easily in 1 free key's `10 RPD`. |
| **YouTube scraping (`yt-dlp`) in CI** | GitHub Actions datacenter IPs get bot-blocked by YouTube. | Never add `yt-dlp` YouTube scraping to CI. Use FFmpeg HTTP range-seek (`_range_extract_remote_video` in [`src/media.py`](src/media.py)) on verified `CC`/`PD` Wikimedia Commons / Archive.org videos (pulls 1080p slices in ~9s). |
| **Non-commercial (`CC-NC`) footage** | `LinusTorvaldsOnGittechTalk` on Archive.org is **`CC BY-NC-SA 3.0`** — unsafe for a monetized channel. | Always verify license (`PD`, `CC0`, `CC BY`, `CC BY-SA` only; **zero `NC`**). The Wikimedia keynote WebM used in `library.json` is **`CC BY 3.0`**. |
| **Uninspected Wikimedia / stock URLs** | Caught in visual QA across V1–V3 (see banned list below). | **Visually inspect every single photo/frame** before pinning or shipping (`scripts/preview_frames.py`). Never trust search titles blindly. |
| **FFmpeg dynamic `crop=w='...T...'`** | Exits `234` (`Invalid argument`); `crop` does not re-evaluate `t` per frame. | Use static crops or tight bounding-box `geq` alpha wipes (`_crop_alpha_bbox` in [`src/renderer.py`](src/renderer.py)). |
| **Missing Gemini timeouts / silent retries** | Run `52111003173` hung until 35-min CI kill. | Always set explicit `timeout` (`120_000` ms for 1–2 TTS calls, `30_000` ms for clip judge) and `retry_options={"attempts": 1}`. |
| **Parallel edits on `episodes/library.json`** | Concurrent edits once accidentally reverted `Helsinki_Old_Student_House.jpg` back to the 1944 bombing photo. | Edit `episodes/library.json` sequentially and run a verification script + visual sheet check after. |
| **Dry-run ZIPs instead of YouTube preview** | User asked to stop sending dry-run artifact zips for review. | Use **private YouTube uploads** (`dry_run=false`, `privacy_status=private`) whenever giving the user a preview to watch. |

### C. Banned / Rejected Media Assets (Never Re-Use)
- `HU-main-building-1944b.jpg` — WWII bombing smoke (replaced by `Helsinki_Old_Student_House.jpg`, PD).
- `Linus-Torvalds_IEEE_Ibuka_Award_2018.jpg` — busy 3-person award photo (thumbnail uses solo `LinuxCon_Europe_Linus_Torvalds_03_(cropped).jpg`).
- `Linus_Torvalds_-_second_dunking_at_linux.conf.au_2004.jpg` — Linus in Speedos on a dunk tank.
- `Linus_Torvalds_in_Conversation_with_Dirk_Hohndel_2025.jpg` — has literal `"Click and drag to make a selection"` UI overlay baked into the image.
- `LC3_2018` casual fan-selfie / autograph photos (replaced in V3 by Tekniska museet IBM 5150 & Summit racks; note `LC3Beijing2018.jpg` CC0 is still in `s08`).
- `LinuxCon_Europe_Greg_Kroah-Hartman_03.jpg` at default `crop_y_pct=0.34` (cuts off forehead/eyes — needs `crop_y_pct: 0.04`).
- False-match search results caught earlier: `Linus Sebastian` (YouTuber), `Budd Dairy Food Hall`, `Outstanding Achievement- Janice Shepherd`, `"Atmospheric Carbon Dioxide"` video, rasterized `1280px-Git-logo.svg.png`.

---

## 3. Prioritized Fix Checklist for Neon

1. **Fix `40–46s` clip cut-off + all 3 clip tails ([`episodes/library.json`](episodes/library.json), [`src/audio_mix.py`](src/audio_mix.py), [`src/renderer.py`](src/renderer.py)):**
   - Extend `end_s` on `b04_real_clip_plodding` (`1726.35` → verify around `1727.2–1727.4`), `b10_real_clip_taste` (`727.55` → verify around `728.6+`), and `b19_real_clip_predict` (`1742.55` → verify around `1743.2+`).
   - Verify each extracted clip WAV with `faster-whisper` `word_timestamps=True` so ≥`0.25s` of room tone remains after the final word.
   - Shorten `clip` fade-out in [`src/audio_mix.py`](src/audio_mix.py) (`0.085s` → `0.02s` inside trailing silence) and avoid fading video black over an active spoken word.
2. **Fix year pronunciation in TTS ([`src/tts.py`](src/tts.py)):**
   - Add a `normalize_tts_years(text: str) -> str` helper applied in `_beat_tts_text()` (so captions in `beat.narration` keep `1991`/`2005` while Kokoro/Edge/Gemini read natural English: `1991` → `nineteen ninety-one`, `1992` → `nineteen ninety-two`, `2002` → `two thousand and two` / `twenty oh two`, `2005` → `two thousand and five` / `twenty oh five`, `2017` → `twenty seventeen`).
   - Verify phonemization with `kokoro_onnx.tokenizer.Tokenizer().phonemize()`.
3. **Replace AI-slop slides with real visual storytelling ([`episodes/library.json`](episodes/library.json), [`src/renderer.py`](src/renderer.py), [`src/media.py`](src/media.py)):**
   - Cut the **12 `editorial_stat`**, **4 `terminal_snippet`**, and most/all **`text_document`** slides (currently `18/50` = `36%` of the video).
   - Bring in more **real moving footage** (`CC`/`PD` conference talks, archival footage, literal landscape `broll_video`), **varied non-repeating real photos**, and authentic primary-source images/screenshots (not blank black text cards).
   - Consider stronger human-documentary pacing, visual contrast, and script punchiness (and bring runtime back into `5:00–6:30`, since Kokoro `+8%` landed at `4:34`).
4. **Fix weird chapter-boundary audio ([`src/audio_mix.py`](src/audio_mix.py), [`src/tts.py`](src/tts.py)):**
   - Kill or heavily soften `_add_chapter_hit()` (`amp=0.048` 72Hz boom → remove or `≤ 0.012` soft swell).
   - Crossfade music moods (`1.5–2.5s` overlap) instead of hard-cutting `spans`.
   - Smooth out silence drops + `duck_gain` attack/release so chapters transition calmly without pumping.
   - Replace double single-pass `loudnorm` with gain staging + single final loudnorm (ideally two-pass).
   - Snap inter-beat WAV slicing in `_split_words_into_beats()` to local silence/RMS troughs rather than blind `word.start - 0.04`.
5. **Re-test with Gemini `Orus` (`tts_engine=gemini`) after quota reset (~`08:00 UTC` Dec 28, 2026):**
   - Dispatch privately (`dry_run=false`, `privacy_status=private`, `tts_engine=gemini`) once visual/audio fixes are in — uses only **2 TTS API calls**.
   - Remind the user to delete old private test uploads (`v46Ae1TTymI` and `ksCYg7ceSBs`) in YouTube Studio once superseded.

---

## 4. What Already Works Well (Keep These)

- **Atomic single-voice TTS architecture** ([`src/tts.py`](src/tts.py)): 1–2 calls max/episode, zero mixed voices, inline `<breath>` / `<short pause>` / `<chuckle>` tags stripped cleanly for captions.
- **FFmpeg HTTP range-seek `CC BY 3.0` clip extraction** ([`src/media.py`](src/media.py)): pulls 1080p slices from Wikimedia Commons in ~9s without `yt-dlp` or downloading 131 MB full files.
- **Strict media filtering & creator deduplication** ([`src/media.py`](src/media.py)): `_wiki_result_is_relevant()`, Pixabay `used_authors` dedupe, `url_cache` for intentional reframes, zero random Commons fallback on `broll_video`.
- **`EB Garamond` subtitles & source credits** ([`src/subtitles.py`](src/subtitles.py)): bottom-center subtitles with automatic light/dark flipping (`shot_light_spans`), curly quotes on `clip_only` dialogue, tiny italic bottom-left attribution (`credit_spans`) only on quotes/clips/docs/diagrams.
- **Cohesive lifted-black film grade & solo portrait thumbnail** ([`src/renderer.py`](src/renderer.py), [`src/thumbnail.py`](src/thumbnail.py)): `1280×720` feathered matte charcoal fade + 2–5 word headline + real solo portrait on the right.
- **CI speed & caching** ([`.github/workflows/publish_video.yml`](.github/workflows/publish_video.yml)): caches Kokoro fp16 + Whisper `tiny.en` models; full 50-shot render + thumbnail + private YouTube upload finishes in ~`10m 44s`.
- **Test suite:** `ruff check src scripts tests` + `pytest -v` (`17/17` passing at commit `18229f2`).

---

## 5. Architecture & File Map

```text
episodes/library.json  ── pilot episode (or optional live Gemini script)
        │
        ▼
  src/episodes.py      ── selects next unused episode vs state/history.json, formats YouTube chapters
        │
        ▼
  src/media.py         ── per-shot media resolver: local/direct/HTTP range-seek CC clips
                          -> url_cache -> Wikimedia Commons (strict filter) -> Wikipedia -> Pixabay/Pexels
        │
        ▼
  src/tts.py           ── 1-2 call atomic single-voice narration (gemini-3.8-flash-tts:Orus ->
                          kokoro-82m:am_fenrir+am_michael -> edge-tts) + real clip audio + Whisper tiny.en
        │
        ▼
  src/audio_mix.py     ── act-based score, chapter hits, silence drops, EQ/compressor, micro-foley, -14 LUFS
        │
        ▼
  src/artifacts.py     ── layered text_document / terminal_snippet / editorial_stat / era_stamp PNGs
                          (NOTE: editorial_stat & terminal_snippet slides rejected by user — see §2A.3!)
        │
        ▼
  src/subtitles.py     ── EB Garamond ASS with per-shot light/dark flips & italic source credits
        │
        ▼
  src/renderer.py      ── FFmpeg 1080p30 segments, word-anchored 70ms pre-lap cuts, film grade,
                          video_crop_box close-up framing, chapter dips -> concat -> libass burn
        │
        ▼
  src/thumbnail.py     ── 1280×720 editorial JPEG thumbnail
  src/uploader.py      ── YouTube Data API v3 upload, chapters, description credits, custom thumbnail
  src/main.py          ── CLI orchestrator
```

**Other useful files:**
- [`src/schema.py`](src/schema.py) — Pydantic models (`Episode`, `Chapter`, `Beat`, `Shot`, `ClipSource`, `TreatmentStyle`, etc.).
- [`scripts/get_refresh_token.py`](scripts/get_refresh_token.py) — one-time OAuth refresh token helper (`--manual` works in Cloud Shell).
- [`scripts/preview_frames.py`](scripts/preview_frames.py) — generates contact sheets for mandatory visual QA.
- [`tests/`](tests/) — `17` unit/smoke tests covering schema, episodes, TTS single-voice fallback, tag stripping, subtitles, audio silence drops, artifacts, renderer, thumbnail, uploader.
- [`state/history.json`](state/history.json) — persisted upload log (auto-committed by GitHub Actions on non-dry-run uploads).

---

## 6. Gemini 3.8 Flash TTS Facts (From Official Docs)

- Endpoint / SDK: `google-genai` `interactions.create`, `model="gemini-3.8-flash-tts"`, `api_version="v1beta"`.
- Limits: **`8,192` input tokens / `16,384` output tokens** per call; Free Tier = **`10 requests/day`**.
- Output: unary requests return `audio/wav` (24 kHz mono 16-bit PCM with 44-byte RIFF header).
- Default voice in [`src/tts.py`](src/tts.py): **`Orus`** (override via `GEMINI_TTS_VOICE`). Other strong storytelling candidates: `Algenib`, `Sadaltager`, `Puck`.
- Keep `speech_metadata.style` short and constant; put inline tags (`<breath>`, `<short pause>`, `<chuckle>`) inside `tts_text`.
- Always pass `timeout=120_000` and `retry_options={"attempts": 1}`.

---

## 7. Schedule, Secrets, Variables & Workflow Inputs

Configured in [`.github/workflows/publish_video.yml`](.github/workflows/publish_video.yml):
- **Cron:** `17 22 * * 2,5` (**Tuesday & Friday, 22:17 UTC** · 5:17 PM EST / 6:17 PM EDT · 2:17 PM PST / 3:17 PM PDT · 3:47 AM IST).
- **Manual `workflow_dispatch` inputs:** `dry_run` (`true`/`false`), `privacy_status` (`private`/`unlisted`/`public`), `episode_id`, `tts_engine` (`auto`/`gemini`/`kokoro`/`edge`).

### GitHub Repository Secrets (all configured)
| Secret | Required | Purpose |
|---|---|---|
| `YOUTUBE_CLIENT_ID` | **Yes** | Coreplane GCP OAuth Client ID |
| `YOUTUBE_CLIENT_SECRET` | **Yes** | Coreplane GCP OAuth Client Secret |
| `YOUTUBE_REFRESH_TOKEN` | **Yes** | OAuth token (audience set to **In production**) |
| `GEMINI_API_KEY` | Optional | `gemini-3.8-flash-tts` + clip judging + optional live scripts |
| `PIXABAY_API_KEY` | Optional | Landscape 16:9 stock B-roll |
| `PEXELS_API_KEY` | Optional | Landscape 16:9 stock B-roll if configured |

### Actions Variables / Env Overrides
| Variable | Current Default | Notes |
|---|---|---|
| `PRIVACY_STATUS` | `private` | Switch to `public` only once pilot quality is approved |
| `TTS_ENGINE` | `auto` | `auto` (`gemini` → `kokoro` → `edge`), `gemini`, `kokoro`, or `edge` |
| `TTS_VOICE` | `""` | Override Kokoro/Edge voice (Gemini uses `GEMINI_TTS_VOICE`, default `Orus`) |
| `TTS_RATE` | `+8%` | Default in both `src/tts.py` and `publish_video.yml` (`+8%` gave `4:34` on Kokoro) |
| `TTS_STRICT_GEMINI` | `false` | Set `true` to abort cleanly instead of falling back if Gemini fails |
| `UPLOAD_THUMBNAIL` | `true` | Auto-uploads `1280×720` documentary thumbnail (requires phone-verified channel) |
| `USE_GEMINI_SCRIPTS` | `false` | Set `true` to generate new scripts via Gemini instead of `episodes/library.json` |
| `CONTAINS_SYNTHETIC_MEDIA` | `false` | Set `true` if uploading realistic synthetic scenes needing disclosure |

*(To re-generate `YOUTUBE_REFRESH_TOKEN`: run `python3 scripts/get_refresh_token.py --manual` against a GCP project with YouTube Data API v3 enabled and OAuth audience set to **In production**.)*

---

## 8. Local Commands & Verification

```bash
# Setup (already present in .venv if reusing existing workspace)
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt pytest ruff

# Lint & tests (MUST pass before pushing)
.venv/bin/ruff check src scripts tests
.venv/bin/pytest -v

# Dry-run render (CLI flags from src/main.py)
.venv/bin/python -m src.main --dry-run --no-gemini --engine kokoro --episode-id linus-torvalds-pragmatist

# Visual QA contact sheet (inspect EVERY shot before uploading!)
.venv/bin/python scripts/preview_frames.py output/linus-torvalds-pragmatist.mp4 --out output/qa.png --count 12

# Trigger private YouTube upload via GitHub Actions
gh workflow run publish_video.yml \
  -f dry_run=false \
  -f privacy_status=private \
  -f episode_id=linus-torvalds-pragmatist \
  -f tts_engine=kokoro   # or gemini once quota resets
```
