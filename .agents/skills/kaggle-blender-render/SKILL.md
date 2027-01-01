---
name: kaggle-blender-render
description: Offloads heavy 3D Cycles rendering to Kaggle's free T4 x2 GPUs via headless Blender Python (bpy) scripts, enforces a 3-frame visual QA check, and drops final MP4 clips into Remotion's public assets folder.
---

# Kaggle Headless Blender Render Pipeline

Use this skill whenever a scene requires photorealistic 3D environments, volumetric lighting, physical depth-of-field, or complex simulations that exceed local hardware or Three.js capabilities.

## Core Rules (Non-Negotiable)

1. **Never render a full animation blind.** Always execute Phase 1 (3-Frame Visual QA) before Phase 2 (Full Render).

2. **GPU Cycles Only:** Always configure `CYCLES` with `CUDA` (T4 x2) and OpenImageDenoise (`use_denoising = True`). Never leave the render engine on CPU or Eevee (headless Eevee fails without an X11 display).

3. **Anti-Slop 3D Standards:**

   * Never use flat default gray lighting or harsh single point lights. Use three-point lighting, area lights, or HDRI/volumetric fog (`Principled Volume`).

   * Enable physical Depth of Field (`camera.data.dof.use_dof = True`) focused on the hero subject.

   * Use smooth Bezier interpolation (`BEZIER`) on all camera and object keyframes—never linear robotic movement.

   * Set color management to `AgX` (or `Filmic`) with `AgX - Medium High Contrast` look.

## Phase 1: 3-Frame Visual QA (Fast & Cheap)

Before rendering all frames, generate a Kaggle kernel that:

1. Installs headless Blender if not cached (`wget` official Linux `.tar.xz` or `apt-get update && apt-get install -y blender ffmpeg`).

2. Runs your `scene.py` script in `--background --python scene.py` mode.

3. Renders **only 3 test frames**: Frame 1 (Start), Middle Frame, and Last Frame at **1280×720**, **32 samples**, PNG format.

### Kaggle Kernel Setup

Create a temporary folder `kaggle_job/` containing:

* `kernel-metadata.json` (read `<KAGGLE_USERNAME>` from `~/.kaggle/kaggle.json`—do not hardcode credentials):

```
{
  "id": "<KAGGLE_USERNAME>/antigravity-blender-render",
  "title": "Antigravity Blender Render",
  "code_file": "run_render.py",
  "language": "python",
  "kernel_type": "script",
  "is_private": "true",
  "enable_gpu": "true",
  "enable_tpu": "false",
  "enable_internet": "true"
}

```

* `run_render.py`: Downloads/runs Blender headless, executes `scene.py`, and writes outputs to `/kaggle/working/`.

### Execution & Inspection

1. Push job: `kaggle kernels push -p kaggle_job/`

2. Poll status until complete: `kaggle kernels status <KAGGLE_USERNAME>/antigravity-blender-render`

3. Pull outputs: `kaggle kernels output <KAGGLE_USERNAME>/antigravity-blender-render -p ./render_qa/`

4. **Visually inspect all 3 PNGs.** Check framing, lighting, text legibility, and clipping. If anything looks off, fix `scene.py` and re-run Phase 1.

## Phase 2: Full Production Render

Only proceed after Phase 1 passes visual inspection.

1. Update `scene.py` render settings:

   * Resolution: **1920×1080** (16:9) or **1080×1920** (9:16 Shorts) at **30fps** or **60fps**.

   * Samples: **128** (`use_adaptive_sampling = True` and `use_denoising = True`).

   * Output: PNG image sequence to `/kaggle/working/frames/frame_####.png`.

2. In `run_render.py`, stitch the PNG sequence into a high-bitrate MP4 using FFmpeg after Blender finishes and clean up the temporary PNGs before kernel exit to stay well under Kaggle's 20 GB output limit:

```
ffmpeg -y -framerate 30 -i /kaggle/working/frames/frame_%04d.png \
  -c:v libx264 -crf 16 -pix_fmt yuv420p /kaggle/working/final_scene.mp4
rm -rf /kaggle/working/frames

```

3. Push, poll, and pull the final `.mp4` directly into the Remotion project:

   * Destination: `public/assets/3d/<scene_name>.mp4`

## Required `bpy` GPU Boilerplate

Always include this block at the top of `scene.py` to ensure Kaggle's T4 GPUs are actually utilized:

```
import bpy

scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'GPU'
scene.cycles.use_denoising = True
scene.cycles.use_adaptive_sampling = True

prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'CUDA'
prefs.get_devices()
for device in prefs.devices:
    device.use = (device.type == 'CUDA')

scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'

```
