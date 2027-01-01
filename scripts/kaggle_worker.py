"""Push a Coreplane GPU media generation job to Kaggle API, poll completion, and download outputs."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path


def build_kernel_metadata(username: str, slug: str, title: str) -> dict:
    return {
        "id": f"{username}/{slug}",
        "title": title,
        "code_file": "run_job.py",
        "language": "python",
        "kernel_type": "script",
        "is_private": True,
        "enable_gpu": True,
        "enable_tpu": False,
        "enable_internet": True,
        "dataset_sources": [],
        "competition_sources": [],
        "kernel_sources": [],
        "model_sources": [],
    }


def _run_kaggle(args: list[str]) -> str:
    env = os.environ.copy()
    key = env.get("KAGGLE_KEY", "").strip()
    if key.startswith("KGAT_"):
        env.pop("KAGGLE_KEY", None)
        env["KAGGLE_API_TOKEN"] = key
        kaggle_json = Path.home() / ".kaggle" / "kaggle.json"
        if kaggle_json.exists():
            kaggle_json.unlink()
    proc = subprocess.run(["kaggle", *args], capture_output=True, text=True, env=env)
    out = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
    if proc.returncode != 0:
        print(f"[kaggle_worker] command failed ({proc.returncode}): kaggle {' '.join(args)}", flush=True)
        if out:
            print(out, flush=True)
        raise subprocess.CalledProcessError(proc.returncode, proc.args, output=proc.stdout, stderr=proc.stderr)
    return out

def stage_kernel_bundle(
    work_dir: Path,
    username: str,
    slug: str,
    manifest: dict,
    renderer_script: Path,
) -> Path:
    work_dir.mkdir(parents=True, exist_ok=True)
    meta = build_kernel_metadata(username=username, slug=slug, title=slug.replace("-", " ").title())
    (work_dir / "kernel-metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    manifest_json = json.dumps(manifest, ensure_ascii=False)
    renderer_src = renderer_script.read_text(encoding="utf-8")
    renderer_body = renderer_src.replace("from __future__ import annotations\n", "")
    bootstrap = (
        "from __future__ import annotations\n"
        "import subprocess, sys\n"
        "from pathlib import Path\n"
        "try:\n"
        "    import diffusers  # noqa: F401\n"
        "except ImportError:\n"
        "    subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'diffusers', "
        "'transformers', 'accelerate', 'safetensors', 'imageio-ffmpeg'], check=True)\n"
        f"Path('/kaggle/working/kaggle_jobs.json').write_text({manifest_json!r}, encoding='utf-8')\n\n"
        + renderer_body
    )
    compile(bootstrap, "run_job.py", "exec")
    (work_dir / "run_job.py").write_text(bootstrap, encoding="utf-8")
    return work_dir


def poll_until_done(kernel_ref: str, timeout_s: int = 3600, poll_s: int = 25) -> str:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        out = _run_kaggle(["kernels", "status", kernel_ref]).strip()
        print(f"[kaggle] {out}", flush=True)
        low = out.lower()
        if "complete" in low:
            return "complete"
        if "error" in low or "cancel" in low:
            try:
                with tempfile.TemporaryDirectory(prefix="coreplane_kaggle_log_") as tmp:
                    log_dir = Path(tmp)
                    _run_kaggle(["kernels", "output", kernel_ref, "-p", str(log_dir)])
                    for log_file in sorted(log_dir.glob("*.log")):
                        text = log_file.read_text(encoding="utf-8", errors="replace")
                        tail = text[-4000:] if len(text) > 4000 else text
                        print(f"[kaggle] Log {log_file.name}:\n{tail}", flush=True)
            except Exception as exc:
                print(f"[kaggle] Could not fetch kernel log: {exc}", flush=True)
            raise RuntimeError(f"Kaggle kernel failed: {out}")
        time.sleep(poll_s)
    raise TimeoutError(f"Kaggle kernel timed out after {timeout_s}s")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Coreplane media generation on Kaggle GPU.")
    parser.add_argument("--episode-id", required=True)
    parser.add_argument("--task", choices=["flux_plates", "i2v_clips", "both"], default="both")
    parser.add_argument("--out-dir", default="out/kaggle_media")
    parser.add_argument("--timeout-s", type=int, default=3600)
    args = parser.parse_args()

    username = os.environ.get("KAGGLE_USERNAME", "").strip()
    if not username:
        raise SystemExit("KAGGLE_USERNAME environment variable is required.")

    manifest_path = Path("episodes/bespoke") / args.episode_id / "kaggle_jobs.json"
    if not manifest_path.exists():
        raise SystemExit(f"Missing job manifest: {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["task"] = args.task
    slug = f"coreplane-{args.episode_id[:24]}-gpu".lower().replace("_", "-")
    kernel_ref = f"{username}/{slug}"

    with tempfile.TemporaryDirectory(prefix="coreplane_kaggle_") as tmp:
        bundle_dir = stage_kernel_bundle(
            work_dir=Path(tmp),
            username=username,
            slug=slug,
            manifest=manifest,
            renderer_script=Path("kaggle_kernels/render_media.py"),
        )
        print(_run_kaggle(["kernels", "push", "-p", str(bundle_dir)]), flush=True)

    poll_until_done(kernel_ref, timeout_s=args.timeout_s)

    out_path = Path(args.out_dir) / args.episode_id
    if out_path.exists():
        shutil.rmtree(out_path)
    out_path.mkdir(parents=True, exist_ok=True)
    print(_run_kaggle(["kernels", "output", kernel_ref, "-p", str(out_path)]), flush=True)
    print(f"[kaggle] Downloaded outputs to {out_path}", flush=True)


if __name__ == "__main__":
    main()
