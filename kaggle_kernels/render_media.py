"""Kaggle T4x2/P100 GPU worker for Coreplane V16 plates (SDXL/FLUX) and I2V hero clips (LTX-Video)."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

JOB_MANIFEST = Path("/kaggle/working/kaggle_jobs.json")
OUT_DIR = Path("/kaggle/working/output")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def run_flux_or_sdxl_plates(jobs: list[dict], style_suffix: str, base_seed: int = 1983) -> None:
    import torch
    from diffusers import AutoPipelineForText2Image

    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32
    model_id = os.environ.get("COREPLANE_IMG_MODEL", "stabilityai/sdxl-turbo")
    steps = int(os.environ.get("COREPLANE_IMG_STEPS", "4"))
    pipe = AutoPipelineForText2Image.from_pretrained(
        model_id,
        torch_dtype=dtype,
        variant="fp16" if device == "cuda" else None,
    )
    pipe = pipe.to(device)

    plates_dir = OUT_DIR / "plates"
    plates_dir.mkdir(parents=True, exist_ok=True)

    for idx, job in enumerate(jobs):
        shot_id = job["id"]
        prompt = f"{job['prompt'].strip()}, {style_suffix}, strictly no text, no letters, no words, no labels"
        gen = torch.Generator(device=device).manual_seed(int(job.get("seed", base_seed + idx)))
        image = pipe(
            prompt=prompt,
            num_inference_steps=steps,
            guidance_scale=0.0 if "turbo" in model_id.lower() else 3.5,
            width=1024,
            height=576,
            generator=gen,
        ).images[0]
        out_path = plates_dir / f"{shot_id}.jpg"
        image.convert("RGB").save(out_path, format="JPEG", quality=92)
        print(f"[kaggle-plates] Saved {out_path.name}", flush=True)


def run_ltx_i2v_clips(jobs: list[dict]) -> None:
    import torch
    from diffusers import LTXImageToVideoPipeline
    from diffusers.utils import export_to_video, load_image

    device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cuda" and torch.cuda.is_bf16_supported():
        dtype = torch.bfloat16
    elif device == "cuda":
        dtype = torch.float16
    else:
        dtype = torch.float32
    pipe = LTXImageToVideoPipeline.from_pretrained(
        "Lightricks/LTX-Video",
        torch_dtype=dtype,
    )
    pipe.enable_model_cpu_offload()

    plates_dir = OUT_DIR / "plates"
    clips_dir = OUT_DIR / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)

    for idx, job in enumerate(jobs):
        shot_id = job["id"]
        img_path = plates_dir / f"{shot_id}.jpg"
        if not img_path.exists():
            print(f"[kaggle-i2v] Skipping {shot_id}: missing plate {img_path}", flush=True)
            continue
        image = load_image(str(img_path))
        gen = torch.Generator(device=device).manual_seed(int(job.get("seed", 4200 + idx)))
        frames = pipe(
            image=image,
            prompt=job.get("motion_prompt", "subtle 2D hand-drawn animation motion, steady camera, clean ink lines"),
            negative_prompt="worst quality, morphing face, flickering lines, text, watermark, blurry",
            width=768,
            height=448,
            num_frames=int(job.get("num_frames", 97)),
            num_inference_steps=int(job.get("steps", 28)),
            generator=gen,
        ).frames[0]

        raw_mp4 = clips_dir / f"{shot_id}_raw.mp4"
        final_mp4 = clips_dir / f"{shot_id}.mp4"
        export_to_video(frames, str(raw_mp4), fps=24)
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(raw_mp4),
                "-vf", "scale=1920:1080:flags=lanczos,fps=30",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
                str(final_mp4),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        raw_mp4.unlink(missing_ok=True)
        print(f"[kaggle-i2v] Rendered {final_mp4.name} (1080p@30)", flush=True)


def main() -> None:
    if not JOB_MANIFEST.exists():
        raise FileNotFoundError(f"Missing {JOB_MANIFEST}")
    manifest = json.loads(JOB_MANIFEST.read_text(encoding="utf-8"))
    task = manifest.get("task", "flux_plates")
    style_suffix = manifest.get("style_suffix", "flat hand-inked editorial illustration on warm paper")

    if task in {"flux_plates", "both"} and manifest.get("plates"):
        run_flux_or_sdxl_plates(manifest["plates"], style_suffix=style_suffix)
    if task in {"i2v_clips", "both"} and manifest.get("clips"):
        run_ltx_i2v_clips(manifest["clips"])


if __name__ == "__main__":
    main()
