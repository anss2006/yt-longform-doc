# Workspace Skills (`.agents/skills/`)

Auto-discovered by Antigravity (including Neon) and compatible CLI agents when working in `yt-longform-doc`. All **37 skills** are vendored directly inside this repository (never run `npx skills add` / `npx skills update` inside remote VMs).

## Sources & Licenses

| Group | Count | Upstream Source | License |
| --- | :---: | --- | --- |
| HyperFrames | 13 | [`heygen-com/hyperframes`](https://github.com/heygen-com/hyperframes) (`npx hyperframes events` telemetry stripped) | Apache-2.0 |
| Remotion Official | 14 | [`remotion-dev/skills`](https://github.com/remotion-dev/skills) (`v4.0.553`; see `remotion-best-practices/LICENSE.md`) | Remotion License (free for individuals/small teams) |
| Video Shotcraft | 1 | [`Vincentwei1021/video-shotcraft`](https://github.com/Vincentwei1021/video-shotcraft) (`SKILL.md`, `references/` 124 shot recipe cards, `agents/`, `assets/lib/`, `assets/scripts/`; heavy demo videos/audio omitted) | Apache-2.0 |
| 3D Web Experience | 1 | [`davila7/claude-code-templates`](https://github.com/davila7/claude-code-templates) (`vibeship-spawner-skills`) | Apache-2.0 |
| Anti-Slop | 7 | [`miqdadbadjuber/anti-slop`](https://github.com/miqdadbadjuber/anti-slop) (`LICENSE` + `antislop-rules.md` included in `antislop/`) | MIT |
| Kaggle Blender Render | 1 | Local Coreplane workflow skill (`kaggle-blender-render/SKILL.md`) | Repo-local |

## Included Skills (37 total)

- **HyperFrames motion & craft (13):** `motion-doctrine`, `cut-the-curve`, `seam-craft`, `captions-overlay`, `hyperframes`, `hyperframes-cli`, `hyperframes-registry`, `media-use`, `style-sampling`, `reverse-any-video`, `figma`, `remotion-to-hyperframes`, `slideshow`
- **Remotion official (14):** `remotion-best-practices`, `remotion-maps`, `remotion-elements`, `remotion-captions`, `remotion-render`, `remotion-create`, `remotion-docs`, `remotion-interactivity`, `remotion-license`, `remotion-markup`, `remotion-multimedia`, `remotion-saas`, `remotion-studio`, `remotion-upgrade`
- **Direction & 3D (3):** `video-shotcraft`, `3d-web-experience`, `kaggle-blender-render`
- **Anti-Slop quality filters (7):** `antislop`, `antislop-ui`, `antislop-copywriting`, `antislop-human`, `antislop-layoutmobile`, `antislop-code`, `antislop-pixel`

> **Rule precedence:** Repo-level rules in [`AGENTS.md`](../../AGENTS.md) override generic upstream skill defaults (zero Gemini-watermarked images, unique theme/fonts/thumbnail per episode, single-voice TTS, no `yt-dlp`, `CC BY 4.0` music attribution, and no `npx skills add`). Bundled `*.mp3` / `*.wav` SFX remain ignored by `.gitignore`.
