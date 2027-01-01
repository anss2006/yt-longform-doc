---
name: remotion-best-practices
description: "Core Remotion (React) video creation skill covering frame-accurate animations, compositions, maps, elements, synced captions, OffthreadVideo compositing, and MP4/OTIO rendering. Upstream source: remotion-dev/skills."
---

# Remotion Best Practices (Documentary & Motion Graphics)

Use this skill when building or editing Remotion compositions (2D motion graphics, kinetic typography, animated maps, data callouts, synced captions, and compositing Kaggle Blender `.mp4` hero shots).

> **Upstream full bundle:** Run `npx skills add remotion-dev/skills` (or `npx remotion skills add` inside a Remotion project) to pull all 30+ modular rule files and scripts locally.

## Core Rules
1. **Frame-Accurate Only:** Drive all motion from `useCurrentFrame()` and `useVideoConfig()`. Never use CSS animations/transitions or `Date.now()` / `Math.random()` (use deterministic seeded randomness via `random(seed)`).
2. **Smooth Easing:** Prefer `spring({ fps, frame, config: { damping: 14–20, stiffness: 120–180 } })` or `interpolate()` with `Easing.bezier(0.22, 1, 0.36, 1)` and `{ extrapolateLeft: 'clamp', extrapolateRight: 'clamp' }`. Never use robotic linear easing for UI or camera moves.
3. **Think in Seconds:** Multiply time in seconds by `fps` for all frame calculations (`Math.round(seconds * fps)`).
4. **Compositing 3D Hero Shots:** Always use `<OffthreadVideo>` (never `<Video>`) for Kaggle-rendered Blender `.mp4` clips stored in `public/assets/3d/` to prevent frame drops during headless rendering.
5. **No Frame-0 Fade-Ins:** Start scenes with immediate visual presence or crisp physical motion, not generic fade-ins from black.

## Sub-Skills Covered
- **`/remotion-best-practices`:** Compositions, `<Sequence>`, `<AbsoluteFill>`, `calculateMetadata`, `staticFile()`, fonts (`@remotion/google-fonts`), audio ducking/trimming, and TailwindCSS.
- **`/remotion-maps`:** Animated historical routes, markers, GeoJSON overlays, Mapbox/MapLibre, MapTiler, and 3D CesiumJS flyovers.
- **`/remotion-elements`:** Reusable lower thirds, callouts, title cards, and data charts.
- **`/remotion-captions`:** Word-level synced captions/subtitles (`@remotion/captions`, SRT import, active-word highlighting).
- **`/remotion-render`:** Final MP4 rendering (`npx remotion render MainDocumentary out/final_video.mp4`), still frame QA (`npx remotion still`), and OpenTimelineIO exports. On low-core headless Linux, pass `--concurrency=1` and use `chrome-headless-shell`.
