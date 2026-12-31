from __future__ import annotations

import json
from pathlib import Path

from scripts.kaggle_worker import build_kernel_metadata, stage_kernel_bundle


def test_kaggle_kernel_bundle_staging(tmp_path: Path) -> None:
    meta = build_kernel_metadata("anss2006", "coreplane-ep7-gpu", "Coreplane EP7")
    assert meta["id"] == "anss2006/coreplane-ep7-gpu"
    assert meta["enable_gpu"] is True
    assert meta["is_private"] is True

    fake_renderer = tmp_path / "render_media.py"
    fake_renderer.write_text("print('hello kaggle')\n", encoding="utf-8")
    bundle = stage_kernel_bundle(
        work_dir=tmp_path / "bundle",
        username="anss2006",
        slug="coreplane-ep7-gpu",
        manifest={"task": "flux_plates", "plates": [{"id": "s1", "prompt": "warm paper room"}]},
        renderer_script=fake_renderer,
    )
    assert (bundle / "kernel-metadata.json").exists()
    run_py = (bundle / "run_job.py").read_text(encoding="utf-8")
    assert "kaggle_jobs.json" in run_py
    assert "hello kaggle" in run_py
    loaded = json.loads((bundle / "kernel-metadata.json").read_text(encoding="utf-8"))
    assert loaded["code_file"] == "run_job.py"
