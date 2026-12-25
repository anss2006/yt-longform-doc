#!/usr/bin/env python3
"""Extract a 16:9 contact sheet of rendered documentary frames for quick visual QA."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("mp4", type=Path)
    parser.add_argument("--out", type=Path, default=Path("output/preview_grid.png"))
    parser.add_argument("--count", type=int, default=9)
    args = parser.parse_args()

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(args.mp4)],
        check=True,
        capture_output=True,
        text=True,
    )
    dur = float(json.loads(probe.stdout)["format"]["duration"])
    tile_w, tile_h, pad = 480, 270, 14
    thumbs: list[Image.Image] = []
    tmp_dir = args.out.parent / "_qa_frames"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    try:
        for i in range(args.count):
            ts = min(max(0.1, dur - 0.3), max(0.2, dur * ((i + 0.5) / args.count)))
            fp = tmp_dir / f"frame_{i:02d}.png"
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-ss", f"{ts:.2f}", "-i", str(args.mp4), "-frames:v", "1", str(fp)],
                check=True,
            )
            thumbs.append(Image.open(fp).convert("RGB").resize((tile_w, tile_h), Image.Resampling.LANCZOS))
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    cols = 3
    rows = (len(thumbs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tile_w + (cols + 1) * pad, rows * tile_h + (rows + 1) * pad), (12, 14, 18))
    for i, im in enumerate(thumbs):
        r, c = divmod(i, cols)
        sheet.paste(im, (pad + c * (tile_w + pad), pad + r * (tile_h + pad)))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(args.out)
    print(f"Saved 16:9 QA contact sheet: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
