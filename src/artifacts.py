from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from src.schema import EditorialStatSpec, TerminalSnippetSpec, TextDocumentSpec

CANVAS_OV_W, CANVAS_OV_H = 2304, 1296
STAGE_W, STAGE_H = 1920, 1080

_FONT_PATHS: dict[str, list[str]] = {
    "mono": [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    ],
    "mono_bold": [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
    ],
    "serif": [
        "/usr/share/fonts/opentype/ebgaramond/EBGaramond12-Regular.otf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
    ],
    "serif_bold": [
        "/usr/share/fonts/opentype/ebgaramond/EBGaramond12-Bold.otf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
    ],
    "serif_italic": [
        "/usr/share/fonts/opentype/ebgaramond/EBGaramond12-Italic.otf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf",
    ],
    "display": [
        "/usr/share/fonts/opentype/inter/InterDisplay-ExtraBold.otf",
        "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ],
    "sans": [
        "/usr/share/fonts/opentype/inter/Inter-Medium.otf",
        "/usr/share/fonts/opentype/inter/Inter-Regular.otf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ],
}


@lru_cache(maxsize=48)
def _font(role: str, size: int) -> ImageFont.FreeTypeFont:
    for path in _FONT_PATHS[role]:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def _hex_rgb(hex_color: str, fallback: tuple[int, int, int] = (214, 178, 107)) -> tuple[int, int, int]:
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return fallback
    try:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except ValueError:
        return fallback


def _obsidian_studio_bg(w: int, h: int) -> Image.Image:
    """Flat matte charcoal background with whisper-soft vignette (zero neon, zero boxes)."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx / w - 0.5) * 2.0
    ny = (yy / h - 0.46) * 2.0
    r2 = np.clip(nx * nx * 0.72 + ny * ny * 1.1, 0.0, 1.5)
    luma = 18.0 - 7.5 * r2
    rgb = np.zeros((h, w, 3), dtype=np.uint8)
    rgb[:, :, 0] = np.clip(luma - 1.0, 8, 26).astype(np.uint8)
    rgb[:, :, 1] = np.clip(luma, 9, 28).astype(np.uint8)
    rgb[:, :, 2] = np.clip(luma + 3.0, 11, 32).astype(np.uint8)
    return Image.fromarray(rgb, mode="RGB")


def _paper_studio_bg(w: int, h: int) -> Image.Image:
    """Warm matte cotton paper backdrop with ultra-subtle radial edge falloff (feels physical, not flat PDF)."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx / w - 0.5) * 2.0
    ny = (yy / h - 0.46) * 2.0
    r2 = np.clip(nx * nx * 0.55 + ny * ny * 0.75, 0.0, 1.6)
    shade = r2 * 8.5
    rgb = np.zeros((h, w, 3), dtype=np.uint8)
    rgb[:, :, 0] = np.clip(243.0 - shade, 224, 244).astype(np.uint8)
    rgb[:, :, 1] = np.clip(240.0 - shade, 220, 241).astype(np.uint8)
    rgb[:, :, 2] = np.clip(232.0 - shade * 1.1, 210, 234).astype(np.uint8)
    return Image.fromarray(rgb, mode="RGB")


def _wrap_mono_lines(
    draw: ImageDraw.ImageDraw,
    lines: list[str],
    font: ImageFont.FreeTypeFont,
    max_w: int,
) -> list[str]:
    out: list[str] = []
    for raw in lines:
        if not raw.strip():
            out.append("")
            continue
        words = raw.split(" ")
        cur = words[0]
        for word in words[1:]:
            cand = f"{cur} {word}"
            if draw.textlength(cand, font=font) <= max_w:
                cur = cand
            else:
                out.append(cur)
                cur = word
        out.append(cur)
    return out


def render_text_document_layers(
    spec: TextDocumentSpec,
    out_dir: Path,
    tag: str,
    width: int = STAGE_W,
    height: int = STAGE_H,
) -> tuple[Path, Path, Path, bool, int, int]:
    """Render layered primary-source document for animated left-to-right marker highlight sweep.

    Returns (base_png, hl_rgba_png, text_rgba_png, is_light_bg, sweep_x0, sweep_x1).
    """
    is_paper = spec.theme == "paper"
    if is_paper:
        base_img = _paper_studio_bg(width, height).convert("RGBA")
        ink_rgb = (28, 30, 34)
        meta_rgb = (96, 100, 106)
        rule_rgb = (198, 191, 178)
        hl_rgba = (232, 190, 92, 130)
    else:
        base_img = _obsidian_studio_bg(width, height).convert("RGBA")
        ink_rgb = (228, 232, 238)
        meta_rgb = (132, 141, 152)
        rule_rgb = (58, 64, 72)
        hl_rgba = (214, 178, 107, 88)

    hl_img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    txt_img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    bd = ImageDraw.Draw(base_img)
    hd = ImageDraw.Draw(hl_img)
    td = ImageDraw.Draw(txt_img)

    margin_x = int(width * 0.11)
    max_w = width - margin_x * 2
    hdr_font = _font("mono", int(width * 0.015))
    body_size = int(width * 0.0182)
    body_font = _font("mono", body_size)
    wrapped_body = _wrap_mono_lines(bd, spec.body_lines, body_font, max_w)
    while len(wrapped_body) > 13 and body_size > 22:
        body_size -= 2
        body_font = _font("mono", body_size)
        wrapped_body = _wrap_mono_lines(bd, spec.body_lines, body_font, max_w)

    hdr_step = int(hdr_font.size * 1.55)
    body_step = int(body_size * 1.62)
    sep_gap = 30 if spec.header_lines else 0
    total_h = len(spec.header_lines) * hdr_step + sep_gap + len(wrapped_body) * body_step
    safe_center_y = int(height * 0.42)
    y0 = max(int(height * 0.10), safe_center_y - total_h // 2)
    y = y0

    for ln in spec.header_lines:
        bd.text((margin_x, y), ln, font=hdr_font, fill=(*meta_rgb, 255))
        y += hdr_step
    if spec.header_lines:
        y += 8
        bd.line((margin_x, y, width - margin_x, y), fill=(*rule_rgb, 255), width=2)
        y += sep_gap - 8

    hl_target = spec.highlight_substr.strip().lower()
    sweep_x0, sweep_x1 = width, width
    for ln in wrapped_body:
        if hl_target and ln:
            low_ln = ln.lower()
            idx = low_ln.find(hl_target)
            if idx != -1:
                prefix_w = bd.textlength(ln[:idx], font=body_font)
                match_w = bd.textlength(ln[idx : idx + len(hl_target)], font=body_font)
                hx0 = int(margin_x + prefix_w - 6)
                hx1 = int(margin_x + prefix_w + match_w + 8)
                hd.rectangle((hx0, y - 4, hx1, y + body_size + 8), fill=hl_rgba)
                sweep_x0 = min(sweep_x0, hx0)
                sweep_x1 = hx1 if sweep_x1 == width else max(sweep_x1, hx1)
            elif any(chunk in low_ln for chunk in hl_target.split(", ") if len(chunk) >= 12):
                line_w = bd.textlength(ln, font=body_font)
                hx0, hx1 = margin_x - 6, int(margin_x + line_w + 8)
                hd.rectangle((hx0, y - 4, hx1, y + body_size + 8), fill=hl_rgba)
                sweep_x0 = min(sweep_x0, hx0)
                sweep_x1 = hx1 if sweep_x1 == width else max(sweep_x1, hx1)
        if ln:
            td.text((margin_x, y), ln, font=body_font, fill=(*ink_rgb, 255))
        y += body_step

    if sweep_x0 >= sweep_x1:
        sweep_x0, sweep_x1 = margin_x, width - margin_x

    out_dir.mkdir(parents=True, exist_ok=True)
    base_png = out_dir / f"{tag}_base.png"
    hl_png = out_dir / f"{tag}_hl.png"
    txt_png = out_dir / f"{tag}_txt.png"
    base_img.convert("RGB").save(base_png, format="PNG")
    hl_img.save(hl_png, format="PNG")
    txt_img.save(txt_png, format="PNG")
    return base_png, hl_png, txt_png, is_paper, max(0, sweep_x0), min(width, sweep_x1)


def render_text_document_png(
    spec: TextDocumentSpec,
    out_png: Path,
    width: int = CANVAS_OV_W,
    height: int = CANVAS_OV_H,
) -> tuple[Path, bool]:
    """Convenience flattened single-PNG wrapper for previews and tests."""
    base_p, hl_p, txt_p, is_light, _, _ = render_text_document_layers(
        spec, out_png.parent, out_png.stem + "_lyr", width=width, height=height
    )
    composed = Image.open(base_p).convert("RGBA")
    composed = Image.alpha_composite(composed, Image.open(hl_p).convert("RGBA"))
    composed = Image.alpha_composite(composed, Image.open(txt_p).convert("RGBA"))
    composed.convert("RGB").save(out_png, format="PNG")
    for p in (base_p, hl_p, txt_p):
        p.unlink(missing_ok=True)
    return out_png, is_light


def render_terminal_line_layers(
    spec: TerminalSnippetSpec,
    out_dir: Path,
    tag: str,
    width: int = STAGE_W,
    height: int = STAGE_H,
) -> tuple[Path, list[Path]]:
    """Render obsidian backdrop + individual transparent line PNGs for progressive narration-synced reveals."""
    bg = _obsidian_studio_bg(width, height)
    tmp_draw = ImageDraw.Draw(bg)
    margin_x = int(width * 0.13)
    font_size = int(width * 0.020)
    font = _font("mono", font_size)
    bold_font = _font("mono_bold", font_size)
    max_w = width - margin_x * 2
    while font_size > 20 and any(tmp_draw.textlength(ln, font=font) > max_w for ln in spec.lines):
        font_size -= 2
        font = _font("mono", font_size)
        bold_font = _font("mono_bold", font_size)

    line_step = int(font_size * 1.72)
    total_h = len(spec.lines) * line_step
    y = max(int(height * 0.12), int(height * 0.42) - total_h // 2)

    accent_list = [tok for tok in spec.accent_tokens if tok]
    base_col = (220, 226, 234, 255)
    comment_col = (128, 140, 154, 255)
    prompt_col = (146, 198, 162, 255)
    accent_col = (226, 186, 108, 255)

    out_dir.mkdir(parents=True, exist_ok=True)
    bg_png = out_dir / f"{tag}_tbg.png"
    bg.save(bg_png, format="PNG")
    line_paths: list[Path] = []

    for idx, ln in enumerate(spec.lines):
        if not ln.strip():
            y += line_step
            continue
        layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        stripped = ln.lstrip()
        if stripped.startswith("#"):
            d.text((margin_x, y), ln, font=font, fill=comment_col)
        elif stripped.startswith("$ "):
            x = margin_x
            d.text((x, y), "$ ", font=bold_font, fill=prompt_col)
            x += int(d.textlength("$ ", font=bold_font))
            d.text((x, y), ln[ln.index("$ ") + 2 :], font=font, fill=(244, 241, 234, 255))
        else:
            x = margin_x
            rem = ln
            while rem:
                best_pos = -1
                best_tok = ""
                for tok in accent_list:
                    pos = rem.find(tok)
                    if pos != -1 and (best_pos == -1 or pos < best_pos):
                        best_pos = pos
                        best_tok = tok
                if best_pos == -1:
                    d.text((x, y), rem, font=font, fill=base_col)
                    break
                if best_pos > 0:
                    pre = rem[:best_pos]
                    d.text((x, y), pre, font=font, fill=base_col)
                    x += int(d.textlength(pre, font=font))
                d.text((x, y), best_tok, font=bold_font, fill=accent_col)
                x += int(d.textlength(best_tok, font=bold_font))
                rem = rem[best_pos + len(best_tok) :]
        lp = out_dir / f"{tag}_ln{idx:02d}.png"
        layer.save(lp, format="PNG")
        line_paths.append(lp)
        y += line_step
    return bg_png, line_paths


def render_terminal_snippet_png(
    spec: TerminalSnippetSpec,
    out_png: Path,
    width: int = CANVAS_OV_W,
    height: int = CANVAS_OV_H,
) -> Path:
    """Flattened single-PNG wrapper for previews and tests."""
    bg_p, line_ps = render_terminal_line_layers(spec, out_png.parent, out_png.stem + "_lyr", width=width, height=height)
    comp = Image.open(bg_p).convert("RGBA")
    for lp in line_ps:
        comp = Image.alpha_composite(comp, Image.open(lp).convert("RGBA"))
        lp.unlink(missing_ok=True)
    bg_p.unlink(missing_ok=True)
    comp.convert("RGB").save(out_png, format="PNG")
    return out_png


def render_editorial_stat_layers(
    spec: EditorialStatSpec,
    out_dir: Path,
    tag: str,
    width: int = STAGE_W,
    height: int = STAGE_H,
) -> tuple[Path, Path, Path]:
    """Render obsidian backdrop + text layer + center-wipe gold hairline layer."""
    bg = _obsidian_studio_bg(width, height)
    txt_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    rule_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    td = ImageDraw.Draw(txt_layer)
    rd = ImageDraw.Draw(rule_layer)
    accent = _hex_rgb(spec.accent_color)

    max_w = int(width * 0.80)
    fig_size = int(width * 0.115)
    fig_font = _font("display", fig_size)
    while fig_size > 68 and td.textlength(spec.figure, font=fig_font) > max_w:
        fig_size -= 10
        fig_font = _font("display", fig_size)

    label_font = _font("sans", int(width * 0.017))
    detail_font = _font("serif_italic", int(width * 0.022))

    fb = td.textbbox((0, 0), spec.figure, font=fig_font)
    fig_h = fb[3] - fb[1]
    extra_h = 0
    if spec.label.strip():
        extra_h += 58 + int(label_font.size * 1.4)
    if spec.detail.strip():
        extra_h += 18 + int(detail_font.size * 1.35)
    y = int(height * 0.42) - (fig_h + extra_h) // 2

    fig_w = fb[2] - fb[0]
    td.text(((width - fig_w) // 2 - fb[0], y - fb[1]), spec.figure, font=fig_font, fill=(246, 243, 236, 255))
    y += fig_h + 30

    rule_half = max(44, int(width * 0.028))
    rd.rectangle((width // 2 - rule_half, y, width // 2 + rule_half, y + 4), fill=(*accent, 255))
    y += 26

    if spec.label.strip():
        lbl = spec.label.strip().upper()
        tracked = "  ".join(lbl) if len(lbl) <= 26 else lbl
        lb = td.textbbox((0, 0), tracked, font=label_font)
        lw = lb[2] - lb[0]
        td.text(((width - lw) // 2, y), tracked, font=label_font, fill=(210, 206, 198, 255))
        y += int(label_font.size * 1.65)

    if spec.detail.strip():
        det = spec.detail.strip()
        db = td.textbbox((0, 0), det, font=detail_font)
        dw = db[2] - db[0]
        td.text(((width - dw) // 2, y), det, font=detail_font, fill=(152, 150, 146, 255))

    out_dir.mkdir(parents=True, exist_ok=True)
    bg_p = out_dir / f"{tag}_sbg.png"
    tx_p = out_dir / f"{tag}_stxt.png"
    rl_p = out_dir / f"{tag}_srule.png"
    bg.save(bg_p, format="PNG")
    txt_layer.save(tx_p, format="PNG")
    rule_layer.save(rl_p, format="PNG")
    return bg_p, tx_p, rl_p


def render_editorial_stat_png(
    spec: EditorialStatSpec,
    out_png: Path,
    width: int = CANVAS_OV_W,
    height: int = CANVAS_OV_H,
) -> Path:
    """Flattened single-PNG wrapper for previews and tests."""
    bg_p, tx_p, rl_p = render_editorial_stat_layers(
        spec, out_png.parent, out_png.stem + "_lyr", width=width, height=height
    )
    comp = Image.open(bg_p).convert("RGBA")
    comp = Image.alpha_composite(comp, Image.open(rl_p).convert("RGBA"))
    comp = Image.alpha_composite(comp, Image.open(tx_p).convert("RGBA"))
    for p in (bg_p, tx_p, rl_p):
        p.unlink(missing_ok=True)
    comp.convert("RGB").save(out_png, format="PNG")
    return out_png


def render_era_stamp_overlay_png(
    stamp_text: str,
    out_png: Path,
    light_bg: bool = False,
    width: int = STAGE_W,
    height: int = STAGE_H,
) -> Path:
    """Create a quiet fading top-left date/location stamp overlay (no box, no pill, no border)."""
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    txt = stamp_text.strip().upper()
    font = _font("sans", 22)
    x0, y0 = 64, 52
    if not light_bg:
        yy, xx = np.mgrid[0:180, 0:680].astype(np.float32)
        fade = np.clip(1.0 - np.sqrt((xx / 660.0) ** 2 + (yy / 170.0) ** 2), 0.0, 1.0) ** 1.6
        scrim = np.zeros((180, 680, 4), dtype=np.uint8)
        scrim[:, :, 0] = 8
        scrim[:, :, 1] = 10
        scrim[:, :, 2] = 14
        scrim[:, :, 3] = (fade * 125.0).astype(np.uint8)
        canvas.paste(Image.fromarray(scrim, mode="RGBA"), (0, 0))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((x0, y0 + 2, x0 + 3, y0 + 26), fill=(214, 178, 107, 240))
    fill = (42, 46, 52, 235) if light_bg else (242, 239, 232, 245)
    if not light_bg:
        draw.text((x0 + 17, y0 + 2), txt, font=font, fill=(0, 0, 0, 170))
    draw.text((x0 + 16, y0 + 1), txt, font=font, fill=fill)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG")
    return out_png
