from __future__ import annotations

from pathlib import Path

import src.bespoke as bespoke


def test_load_builder_module_supports_dataclass_with_future_annotations(tmp_path: Path, monkeypatch) -> None:
    ep_id = "tmp-dataclass-test"
    ep_dir = tmp_path / ep_id
    ep_dir.mkdir(parents=True)
    (ep_dir / "build_scenes.py").write_text(
        "from __future__ import annotations\n"
        "from dataclasses import dataclass\n\n"
        "@dataclass(frozen=True)\n"
        "class CutSpec:\n"
        "    cut_id: str\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(bespoke, "BESPOKE_ROOT", tmp_path)

    mod = bespoke._load_builder_module(ep_id)
    assert mod.CutSpec("c1").cut_id == "c1"
