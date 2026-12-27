from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from src.schema import BeatTiming, WordTiming

CANVAS_W = 1920
CANVAS_H = 1080
FONT_FAMILY = "EB Garamond 12"


@dataclass
class SubtitleCue:
    text: str
    start: float
    end: float
    is_light_bg: bool = False


def hex_luminance(hex_color: str) -> float:
    """Return perceptual luminance [0..255] of a #RRGGBB or #RGB hex string."""
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return 0.0
    try:
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except ValueError:
        return 0.0
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _ass_time(seconds: float) -> str:
    sec = max(0.0, float(seconds))
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs >= 100:
        cs -= 100
        s += 1
        if s >= 60:
            s -= 60
            m += 1
            if m >= 60:
                m -= 60
                h += 1
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _escape_ass(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    return cleaned.replace("\\", r"\\").replace("{", r"\{").replace("}", r"\}")


def _chunk_words(
    words: list[WordTiming],
    max_words: int = 9,
    max_chars: int = 58,
) -> list[list[WordTiming]]:
    if not words:
        return []
    chunks: list[list[WordTiming]] = []
    cur: list[WordTiming] = []
    for w in words:
        tok = w.text.strip()
        if not tok:
            continue
        candidate_len = len(" ".join([*[cw.text.strip() for cw in cur], tok]))
        if cur and (len(cur) >= max_words or candidate_len > max_chars):
            chunks.append(cur)
            cur = [w]
        else:
            cur.append(w)
        if tok.endswith((".", "!", "?")) or (tok.endswith((";", ":", "—")) and len(cur) >= 4):
            chunks.append(cur)
            cur = []
        elif tok.endswith(",") and len(cur) >= 6:
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    if len(chunks) >= 2 and len(chunks[-1]) == 1:
        prev_txt = " ".join(w.text.strip() for w in chunks[-2])
        last_txt = chunks[-1][0].text.strip()
        if len(f"{prev_txt} {last_txt}") <= max_chars + 10:
            chunks[-2].extend(chunks[-1])
            chunks.pop()
    return chunks


def _is_light_at(
    ts: float,
    span_light_flags: list[tuple[float, float, bool]] | None,
    fallback_flag: bool,
) -> bool:
    if span_light_flags:
        for s_start, s_end, is_light in span_light_flags:
            if s_start - 0.05 <= ts < s_end + 0.05:
                return is_light
    return fallback_flag


def build_subtitle_cues(
    timings: list[BeatTiming],
    light_bg_flags: list[bool] | None = None,
    shot_light_spans: list[tuple[float, float, bool]] | None = None,
) -> list[SubtitleCue]:
    cues: list[SubtitleCue] = []
    for idx, bt in enumerate(timings):
        fallback_light = light_bg_flags[idx] if light_bg_flags and idx < len(light_bg_flags) else False
        chunks = _chunk_words(bt.words)
        if not chunks:
            raw = bt.quote_text.strip()
            if raw:
                text = f"“{raw}”" if bt.is_quote and not raw.startswith("“") else raw
                mid = (bt.speech_start + bt.speech_end) * 0.5
                cues.append(
                    SubtitleCue(
                        text=text,
                        start=bt.speech_start,
                        end=bt.speech_end,
                        is_light_bg=_is_light_at(mid, shot_light_spans, fallback_light),
                    )
                )
            continue

        wrap_quotes = bt.is_quote and bool(bt.quote_text.strip()) and bt.audio_source == "clip"
        for c_idx, ch in enumerate(chunks):
            txt = " ".join(w.text.strip() for w in ch).strip()
            if not txt:
                continue
            if wrap_quotes:
                if c_idx == 0 and not txt.startswith(('"', "“")):
                    txt = f"“{txt}"
                if c_idx == len(chunks) - 1 and not txt.endswith(('"', "”")):
                    txt = f"{txt}”"
            c_start = ch[0].start
            c_end = ch[-1].end
            if c_idx < len(chunks) - 1:
                next_start = chunks[c_idx + 1][0].start
                if 0.0 <= next_start - c_end <= 0.25:
                    c_end = next_start - 0.02
            else:
                c_end = min(bt.end - 0.02, c_end + 0.14)
            c_end = max(c_start + 0.35, c_end)
            mid = (c_start + c_end) * 0.5
            cues.append(
                SubtitleCue(
                    text=txt,
                    start=c_start,
                    end=c_end,
                    is_light_bg=_is_light_at(mid, shot_light_spans, fallback_light),
                )
            )
    return cues


def write_ass_subtitles(
    timings: list[BeatTiming],
    out_ass: Path,
    light_bg_flags: list[bool] | None = None,
    shot_light_spans: list[tuple[float, float, bool]] | None = None,
    credit_spans: list[tuple[float, float, str, bool]] | None = None,
) -> Path:
    """Write clean 16:9 EB Garamond ASS subtitles: bottom-center text + tiny italic bottom-left credit."""
    style_fmt = (
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding"
    )
    styles = [
        f"Style: Subtitle,{FONT_FAMILY},52,&H00EEF3F5,&H00EEF3F5,&H96000000,&H64000000,"
        "0,0,0,0,100,100,0.4,0,1,1.6,1.8,2,140,140,68,1",
        f"Style: SubtitleDark,{FONT_FAMILY},52,&H00222426,&H00222426,&H00FFFFFF,&H00FFFFFF,"
        "0,0,0,0,100,100,0.4,0,1,0.0,0.0,2,140,140,68,1",
        f"Style: Credit,{FONT_FAMILY},24,&H00CCD4D8,&H00CCD4D8,&H80000000,&H40000000,"
        "0,-1,0,0,100,100,0.2,0,1,0.9,1.0,1,56,120,24,1",
        f"Style: CreditDark,{FONT_FAMILY},24,&H005A5E62,&H005A5E62,&H00FFFFFF,&H00FFFFFF,"
        "0,-1,0,0,100,100,0.2,0,1,0.0,0.0,1,56,120,24,1",
    ]
    header = "\n".join(
        [
            "[Script Info]",
            "Title: Documentary Subtitles",
            "ScriptType: v4.00+",
            f"PlayResX: {CANVAS_W}",
            f"PlayResY: {CANVAS_H}",
            "WrapStyle: 2",
            "ScaledBorderAndShadow: yes",
            "",
            "[V4+ Styles]",
            style_fmt,
            *styles,
            "",
            "[Events]",
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        ]
    )
    lines: list[str] = [header.rstrip("\n")]

    cues = build_subtitle_cues(timings, light_bg_flags=light_bg_flags, shot_light_spans=shot_light_spans)
    for cue in cues:
        style = "SubtitleDark" if cue.is_light_bg else "Subtitle"
        text = _escape_ass(cue.text)
        lines.append(
            f"Dialogue: 1,{_ass_time(cue.start)},{_ass_time(cue.end)},{style},,0,0,0,,{{\\fad(80,80)}}{text}"
        )

    if credit_spans is not None:
        for cs, ce, attr_txt, is_light in credit_spans:
            if not attr_txt.strip():
                continue
            style = "CreditDark" if is_light else "Credit"
            lines.append(
                f"Dialogue: 0,{_ass_time(cs + 0.08)},{_ass_time(max(cs + 0.58, ce - 0.08))},"
                f"{style},,0,0,0,,{{\\fad(160,160)}}{_escape_ass(attr_txt)}"
            )
    else:
        for idx, bt in enumerate(timings):
            if not bt.attribution.strip():
                continue
            light_bg = light_bg_flags[idx] if light_bg_flags and idx < len(light_bg_flags) else False
            style = "CreditDark" if light_bg else "Credit"
            attr = _escape_ass(bt.attribution)
            c_start = bt.start + 0.08
            c_end = max(c_start + 0.5, bt.end - 0.08)
            lines.append(
                f"Dialogue: 0,{_ass_time(c_start)},{_ass_time(c_end)},{style},,0,0,0,,{{\\fad(180,180)}}{attr}"
            )

    out_ass.parent.mkdir(parents=True, exist_ok=True)
    out_ass.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_ass
