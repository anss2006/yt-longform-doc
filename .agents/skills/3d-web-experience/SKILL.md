---
name: 3d-web-experience
description: "Expert in building stylized 3D diagrams and web scenes with Three.js, React Three Fiber, WebGL, GLTF/GLB pipelines, and GSAP camera choreography. Upstream source: vibeship-spawner-skills / davila7/claude-code-templates (Apache 2.0)."
---

# 3D Web Experience (Three.js & React Three Fiber)

Use this skill for **Tier 2 stylized 3D diagrams** and procedural 60fps 3D explainers inside HyperFrames or Remotion (`@remotion/three`)—when a scene needs crisp geometric depth without full Kaggle Blender Cycles photorealism.

## Stack Selection
- **React / Remotion (`@remotion/three`):** Use React Three Fiber (`@react-three/fiber` + `@react-three/drei`) driven by `useCurrentFrame()`.
- **HyperFrames / Vanilla HTML:** Use Three.js + GSAP timelines (`window.__timelines["main"]`) with explicit camera keyframes.
- **Photorealistic / Volumetric / Heavy Physics:** Escalate to `kaggle-blender-render` (Tier 3 Cycles on Kaggle T4 x2 GPUs).

## 3D Model & Optimization Pipeline
1. Model or prepare meshes in Blender; keep poly count `< 100K` for real-time WebGL.
2. Bake materials/textures and export as `.glb` (smallest standard web format).
3. Compress with `gltf-transform optimize input.glb output.glb --compress draco --texture-compress webp` (target `< 5 MB`).
4. Always provide lighting hierarchy (key + fill + rim or environment map) and explicit camera framing—never unlit primitive spheres/cubes floating in empty space.

## Anti-Patterns
- **3D for 3D's sake:** If a crisp 2D motion graphic or illustrated plate communicates the idea faster, use 2D.
- **No loading / readiness gate:** Ensure GLB textures and fonts finish loading before frame capture (`delayRender` in Remotion or `document.fonts.ready` in HyperFrames).
