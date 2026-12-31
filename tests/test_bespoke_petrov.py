from __future__ import annotations

import importlib.util
import re
import shutil
import subprocess
from pathlib import Path

from src.bespoke import collect_bespoke_foley_events, has_bespoke_builder
from src.episodes import load_library
from src.schema import BeatTiming, WordTiming


def _make_fake_timings(episode) -> tuple[list[BeatTiming], float]:
    timings: list[BeatTiming] = []
    cursor = 0.0
    for ch_idx, ch, beat in episode.all_beats():
        tokens = (beat.narration or beat.quote_text).replace("<short pause>", "").replace("<breath>", "").split()
        words: list[WordTiming] = []
        t = cursor + 0.1
        for tok in tokens:
            words.append(WordTiming(text=tok, start=t, end=t + 0.28))
            t += 0.31
        end = max(cursor + 6.0, t + 0.35)
        timings.append(
            BeatTiming(
                beat_id=beat.id,
                chapter_index=ch_idx,
                chapter_title=ch.title,
                chapter_mood=ch.mood,
                start=cursor,
                end=end,
                speech_start=cursor + 0.1,
                speech_end=end - 0.3,
                audio_path="fake.wav",
                audio_source="tts",
                words=words,
            )
        )
        cursor = end
    return timings, cursor


def test_bespoke_petrov_v15_segments_offline_3d_and_valid(tmp_path: Path) -> None:
    assert has_bespoke_builder("petrov-1983-nuclear-false-alarm")
    assert (Path("episodes/bespoke/petrov-1983-nuclear-false-alarm/thumbnail.jpg")).exists()

    lib = load_library(Path("episodes/library.json"))
    ep = next(e for e in lib if e.episode_id == "petrov-1983-nuclear-false-alarm")

    # Verify Montana factual fix (Malmstrom AFB is in Montana, not North Dakota).
    ep_dump = ep.model_dump_json()
    assert "north dakota" not in ep_dump.lower()
    assert "montana" in ep_dump.lower()
    assert "CC BY-SA 4.0" in ep.description

    timings, total_dur = _make_fake_timings(ep)
    foley = collect_bespoke_foley_events(ep, timings)
    assert len(foley) >= 6
    assert all(0.0 <= t <= total_dur for t, _ in foley)

    script = Path("episodes/bespoke/petrov-1983-nuclear-false-alarm/build_scenes.py")
    spec = importlib.util.spec_from_file_location("petrov_build_test", script)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    empty_media = [[None] * len(b.resolved_shots()) for _, _, b in ep.all_beats()]
    chapter_specs = mod.build_chapters(
        episode=ep,
        beat_timings=timings,
        shot_media_by_beat=empty_media,
        out_root=tmp_path / "chapters",
        total_duration=total_dur,
    )
    assert len(chapter_specs) == 10

    node = shutil.which("node")
    ids = [cs.chapter_id for cs in chapter_specs]
    assert "ch02b_polar_3d" in ids
    assert "ch03a_radar_3d" in ids
    assert "ch02c_strike" in ids
    for cs in chapter_specs:
        if cs.chapter_id.endswith("_3d"):
            assert cs.duration_s <= 9.0, f"{cs.chapter_id} too long: {cs.duration_s:.1f}s"

    for cs in chapter_specs:
        html_path = cs.project_dir / "index.html"
        assert html_path.exists()
        assert (cs.project_dir / "hyperframes.json").exists()
        html_doc = html_path.read_text(encoding="utf-8")

        assert 'data-width="1920"' in html_doc
        assert 'data-height="1080"' in html_doc
        assert 'data-fps="30"' in html_doc
        assert "window.__timelines" in html_doc
        assert "https://" not in html_doc and "http://" not in html_doc.replace("http://www.w3.org/2000/svg", "")
        assert "north dakota" not in html_doc.lower()
        assert "kind of burgundy" not in html_doc.lower()
        assert "playfair" not in html_doc.lower()

        # Verify every referenced local asset exists inside the self-contained chapter directory.
        for ref in re.findall(r'(?:src|url)\(["\']?(?:\./)?(assets/[^"\')]+)["\']?\)', html_doc):
            assert (cs.project_dir / ref).exists(), f"{cs.chapter_id} missing {ref}"

        # Validate inline timeline JS syntax via node --check (supports classic & ES module scripts).
        if cs.chapter_id.endswith("_3d"):
            assert (cs.project_dir / "assets" / "3d" / "countries-110m.json").exists()
            assert (cs.project_dir / "assets" / "3d" / "earth-day.jpg").exists()
            m_mod = re.search(r'<script type="module">\s*(.*?)\s*</script>', html_doc, re.DOTALL)
            assert m_mod is not None, f"{cs.chapter_id} missing module script"
            if node:
                mjs_file = tmp_path / f"{cs.chapter_id}.mjs"
                mjs_file.write_text(m_mod.group(1), encoding="utf-8")
                subprocess.run([node, "--check", str(mjs_file)], check=True)
        else:
            m = re.search(r"<script>\s*(.*?)\s*</script>", html_doc, re.DOTALL)
            assert m is not None, f"{cs.chapter_id} missing inline <script>"
            if node:
                js_file = tmp_path / f"{cs.chapter_id}.js"
                js_file.write_text(m.group(1), encoding="utf-8")
                subprocess.run([node, "--check", str(js_file)], check=True)
