---
name: video-shotcraft
description: "Cinematic documentary and product video direction on top of Remotion—named camera moves, pacing beats, beat-synced transitions, Freesound CC0 SFX alignment, and frame-level visual QA. Upstream source: Vincentwei1021/video-shotcraft (Apache 2.0)."
---

# Video Shotcraft — Cinematic Motion & Pacing

Use this skill to direct Remotion or HyperFrames scenes so they feel like an edited documentary rather than a static slideshow.

> **Upstream full library (124 shot recipe cards & gallery):** `npx skills add Vincentwei1021/video-shotcraft`

## Core Directing Principles
1. **One Motion Idea Per Shot:** Give each shot a single clear motion arc (spotlight -> push-in -> settle -> hold). Never reuse the same signature transition (fly-in, card deal, flip) as the hero move twice in one video.
2. **Breathing Room (Hold Budget):** Key titles and data callouts must hold legible for at least `1.0s` after settling; leave `0.5s` of calm after batch entrances.
3. **Documentary Pacing Rhythm:**
   - **16:9 Long-Form:** Change visual state (camera angle, callout, highlight, or B-roll cut) every **3 to 5 seconds**.
   - **9:16 Shorts:** Change visual state every **1.5 to 2.5 seconds**.
4. **Beat-Synced Cuts & Sound Design:**
   - Lock major transitions and kinetic accents to audio transients/beats (`<= 3 frames` error).
   - Pair hero camera moves with a `riser -> impact -> settle` SFX phrase (source CC0 SFX from Freesound and log attribution).
   - Keep full-screen camera slams to `<= 3` per video; let remaining beats animate element layers only.
5. **Deterministic & Verified Delivery:**
   - Zero `Math.random()` / `Date.now()`—use fixed-seed PRNGs so every render is frame-identical.
   - Run still-frame QA (`npx remotion still`) on key frames before full render, and extract FFmpeg review frames after final export.
