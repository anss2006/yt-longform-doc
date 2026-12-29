from __future__ import annotations

import html
import json

from src.schema import MotionGraphicSpec

W, H = 1920, 1080
CRIMSON = "#C91D2B"
INK = "#14161B"
PAPER = "#EFEFEB"


def _esc(text: str) -> str:
    return html.escape(text or "", quote=True)


def _blob(spec: MotionGraphicSpec) -> str:
    parts = [spec.title, spec.subtitle]
    for it in spec.items:
        parts.extend([it.label, it.value, it.stamp_text, it.year_or_time])
    return " ".join(parts).upper()


def _shared_eases_js() -> str:
    return """
function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
function power4Out(x) { const c = clamp(x, 0, 1); return 1 - Math.pow(1 - c, 4); }
function expoOut(x) { const c = clamp(x, 0, 1); return c >= 1 ? 1 : 1 - Math.pow(2, -10 * c); }
function power3InOut(x) {
  const c = clamp(x, 0, 1);
  return c < 0.5 ? 4 * c * c * c : 1 - Math.pow(-2 * c + 2, 3) / 2;
}
function backOut(x, s = 1.48) {
  const c = clamp(x, 0, 1) - 1;
  return 1 + c * c * ((s + 1) * c + s);
}
function drawStroke(el, len, p) {
  if (!el) return;
  const c = clamp(p, 0, 1);
  el.style.strokeDashoffset = (len * (1 - c)).toFixed(1);
  el.style.opacity = c > 0.01 ? "1" : "0";
}
function initStroke(el) {
  if (!el) return 0;
  const len = el.getTotalLength ? el.getTotalLength() : 400;
  el.style.strokeDasharray = String(len);
  el.style.strokeDashoffset = String(len);
  return len;
}
"""


def _shared_graph_css() -> str:
    return f"""
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ width: {W}px; height: {H}px; overflow: hidden; background: {PAPER};
    font-family: "Inter", "Liberation Sans", "DejaVu Sans", sans-serif; color: {INK};
    -webkit-font-smoothing: antialiased; }}
  #root {{ position: relative; width: {W}px; height: {H}px; overflow: hidden; background-color: {PAPER};
    background-image:
      linear-gradient(to right, rgba(24,26,32,0.065) 1px, transparent 1px),
      linear-gradient(to bottom, rgba(24,26,32,0.065) 1px, transparent 1px);
    background-size: 44px 44px; }}
  .hdr {{ position: absolute; left: 92px; top: 54px; z-index: 20; overflow: hidden; }}
  .hdr-sub {{ font-size: 14px; font-weight: 800; letter-spacing: 0.22em; color: {CRIMSON};
    text-transform: uppercase; margin-bottom: 6px; }}
  .hdr-title {{ font-family: "EB Garamond", "Georgia", serif; font-size: 52px; font-weight: 700;
    letter-spacing: -0.015em; color: {INK}; line-height: 1.04; }}
  .hdr-rule {{ width: 92px; height: 3px; background: {CRIMSON}; margin-top: 8px; transform-origin: left center; }}
"""


def _timeline_footer_js() -> str:
    return """
window.__setFrame = setFrame;
window.__timelines = {
  main: {
    paused: true,
    progress: (p) => { if (typeof p === "number") setFrame(p); },
  },
};
setFrame(0);
"""


def build_lab_schematic_html(spec: MotionGraphicSpec) -> str:
    """Architectural Yale Lab floorplan & cutaway schematic with animated crimson intercom/cable."""
    is_cutaway = any(
        k in _blob(spec) for k in ("CUTAWAY", "UNPLUG", "ZERO CURRENT", "HIDDEN", "NO ELECTRICITY", "FAKE")
    )
    items = list(spec.items[:3])
    cards_html = []
    for idx, it in enumerate(items):
        acc = " is-acc" if it.accent else ""
        stamp = f'<span class="sc-pill">{_esc(it.stamp_text)}</span>' if it.stamp_text else ""
        cards_html.append(
            f'<div class="sc-card{acc}" id="sc-card-{idx}">'
            f'<div class="sc-top"><span class="sc-lbl">{_esc(it.label)}</span>{stamp}</div>'
            f'<div class="sc-val">{_esc(it.value)}</div>'
            f'<div class="sc-det">{_esc(it.detail)}</div></div>'
        )

    if is_cutaway:
        cable_svg = (
            '<path id="wire-stub" class="d-stroke" d="M 556 500 L 792 500" '
            'stroke="#4A4E59" stroke-width="6" stroke-dasharray="14 10" fill="none" />'
            '<path id="wire-x1" class="d-stroke" d="M 812 478 L 856 522" '
            f'stroke="{CRIMSON}" stroke-width="7" stroke-linecap="round" fill="none" />'
            '<path id="wire-x2" class="d-stroke" d="M 856 478 L 812 522" '
            f'stroke="{CRIMSON}" stroke-width="7" stroke-linecap="round" fill="none" />'
            '<g id="hidden-tape" transform="translate(1068,542)">'
            '<rect x="0" y="0" width="150" height="82" rx="10" fill="#14161B" stroke="#C91D2B" stroke-width="3" />'
            '<circle cx="48" cy="41" r="21" fill="none" stroke="#F6F5F0" stroke-width="3" />'
            '<circle cx="102" cy="41" r="21" fill="none" stroke="#F6F5F0" stroke-width="3" />'
            '<circle cx="48" cy="41" r="5" fill="#C91D2B" /><circle cx="102" cy="41" r="5" fill="#C91D2B" />'
            '<text x="75" y="106" text-anchor="middle" font-size="14" font-weight="800" '
            f'letter-spacing="2" fill="{CRIMSON}">HIDDEN TAPE DECK</text></g>'
            '<path id="intercom-line" class="d-stroke" d="M 1068 575 C 990 575, 990 362, 540 362" '
            f'stroke="{CRIMSON}" stroke-width="5" stroke-linecap="round" fill="none" />'
            '<text x="834" y="454" text-anchor="middle" font-size="15" font-weight="900" '
            f'letter-spacing="2" fill="{CRIMSON}">NO CURRENT</text>'
        )
    else:
        cable_svg = (
            '<path id="intercom-line" class="d-stroke" d="M 556 382 C 780 326, 1140 326, 1320 382" '
            f'stroke="{CRIMSON}" stroke-width="5.5" stroke-linecap="round" fill="none" />'
            '<path id="wire-stub" class="d-stroke" d="M 556 502 L 1300 502" '
            'stroke="#6A6E78" stroke-width="4" stroke-dasharray="10 10" fill="none" />'
            '<text x="960" y="318" text-anchor="middle" font-size="15" font-weight="800" '
            f'letter-spacing="2.2" fill="{CRIMSON}">INTERCOM AUDIO LINE</text>'
            '<text x="960" y="534" text-anchor="middle" font-size="13" font-weight="700" '
            'letter-spacing="2" fill="#5A5E69">PARTITION WALL · ONE-WAY ISOLATION</text>'
        )

    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  {_shared_graph_css()}
  #plan-wrap {{ position: absolute; left: 92px; right: 92px; top: 196px; height: 530px;
    background: #FFFFFF; border-radius: 22px; border: 1.5px solid rgba(20,22,28,0.12);
    box-shadow: 0 26px 56px rgba(15,16,22,0.12); overflow: hidden; }}
  #plan-svg {{ width: 100%; height: 100%; display: block; }}
  .sc-row {{ position: absolute; left: 92px; right: 92px; bottom: 56px; display: flex; gap: 28px; }}
  .sc-card {{ flex: 1; background: #FFFFFF; border-radius: 18px; padding: 22px 26px;
    border: 1px solid rgba(20,22,28,0.09); box-shadow: 0 18px 38px rgba(15,16,22,0.10);
    opacity: 0; transform: translateY(34px); }}
  .sc-card.is-acc {{ background: {INK}; color: #F6F5F0; border: 1px solid rgba(201,29,43,0.5); }}
  .sc-top {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }}
  .sc-lbl {{ font-size: 13px; font-weight: 800; letter-spacing: 0.16em; color: #6B6E78; text-transform: uppercase; }}
  .sc-card.is-acc .sc-lbl {{ color: #E28890; }}
  .sc-pill {{ font-size: 11px; font-weight: 800; letter-spacing: 0.14em; padding: 4px 10px;
    border-radius: 999px; background: {CRIMSON}; color: #FFFFFF; }}
  .sc-val {{ font-family: "EB Garamond", "Georgia", serif; font-size: 36px; font-weight: 700; margin-bottom: 4px; }}
  .sc-det {{ font-size: 16px; line-height: 1.4; color: #4A4D57; }}
  .sc-card.is-acc .sc-det {{ color: #CFD3DD; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main">
  <div class="hdr" id="hdr">
    <div class="hdr-sub">{_esc(spec.subtitle)}</div>
    <div class="hdr-title">{_esc(spec.title)}</div>
    <div class="hdr-rule" id="hdr-rule"></div>
  </div>
  <div id="plan-wrap">
    <svg id="plan-svg" viewBox="0 0 1736 530">
      <defs>
        <pattern id="bp-grid" width="32" height="32" patternUnits="userSpaceOnUse">
          <path d="M 32 0 L 0 0 0 32" fill="none" stroke="rgba(20,22,28,0.055)" stroke-width="1" />
        </pattern>
      </defs>
      <rect width="1736" height="530" fill="url(#bp-grid)" />
      <g id="room-frames">
        <rect x="78" y="64" width="760" height="404" rx="8" fill="#FAF9F5" stroke="{INK}" stroke-width="6" />
        <rect x="898" y="64" width="760" height="404" rx="8" fill="#F2F1EC" stroke="{INK}" stroke-width="6" />
        <rect x="838" y="48" width="60" height="436" fill="{INK}" />
        <rect x="859" y="156" width="18" height="190" fill="#D9DCE2" />
      </g>
      <text x="116" y="110" font-size="18" font-weight="800" letter-spacing="3" fill="{INK}">
        ROOM A · TEACHER</text>
      <text x="936" y="110" font-size="18" font-weight="800" letter-spacing="3" fill="{INK}">
        ROOM B · LEARNER</text>
      <text x="116" y="138" font-size="14" font-weight="600" fill="#6B6E78">
        Linsly-Chittenden Hall · Console Station</text>
      <text x="936" y="138" font-size="14" font-weight="600" fill="#6B6E78">
        Isolated Acoustic Partition · Mr. Wallace</text>
      <g id="teacher-desk">
        <rect x="260" y="348" width="296" height="100" rx="8" fill="{INK}" />
        <rect x="284" y="366" width="248" height="24" rx="4" fill="#2A2D36" />
        <text x="408" y="422" text-anchor="middle" font-size="14" font-weight="800"
          letter-spacing="2" fill="#FFFFFF">30-SWITCH GENERATOR</text>
        <circle cx="408" cy="288" r="30" fill="#FFFFFF" stroke="{INK}" stroke-width="5" />
        <text x="408" y="294" text-anchor="middle" font-size="15" font-weight="900" fill="{INK}">T</text>
        <circle cx="212" cy="252" r="24" fill="#E3E5EA" stroke="#4A4E59" stroke-width="3.5" />
        <text x="212" y="258" text-anchor="middle" font-size="12" font-weight="800" fill="#323640">EXP</text>
      </g>
      <g id="learner-chair">
        <rect x="1302" y="340" width="160" height="118" rx="14" fill="#DEDCD4" stroke="{INK}" stroke-width="4" />
        <circle cx="1382" cy="282" r="30" fill="#FFFFFF" stroke="{INK}" stroke-width="5" />
        <text x="1382" y="288" text-anchor="middle" font-size="15" font-weight="900" fill="{INK}">L</text>
        <text x="1382" y="410" text-anchor="middle" font-size="13" font-weight="800"
          letter-spacing="1.6" fill="#4A4E59">{"ACTOR · NO SHOCK" if is_cutaway else "ELECTRODE CHAIR"}</text>
      </g>
      {cable_svg}
      <circle id="sig-dot" r="10" fill="{CRIMSON}" stroke="#FFFFFF" stroke-width="3.5" cx="0" cy="0" opacity="0" />
    </svg>
  </div>
  <div class="sc-row">{"".join(cards_html)}</div>
</div>
<script>
{_shared_eases_js()}
const hdr = document.getElementById("hdr");
const hdrRule = document.getElementById("hdr-rule");
const planWrap = document.getElementById("plan-wrap");
const intercom = document.getElementById("intercom-line");
const wireStub = document.getElementById("wire-stub");
const wx1 = document.getElementById("wire-x1");
const wx2 = document.getElementById("wire-x2");
const tape = document.getElementById("hidden-tape");
const sigDot = document.getElementById("sig-dot");
const cards = Array.from(document.querySelectorAll(".sc-card"));

const lInter = initStroke(intercom);
const lWire = initStroke(wireStub);
const lX1 = initStroke(wx1);
const lX2 = initStroke(wx2);

function setFrame(p) {{
  const f = clamp(p, 0, 1);
  const hp = power4Out(clamp(f / 0.16, 0, 1));
  hdr.style.opacity = hp.toFixed(3);
  hdr.style.transform = `translateY(${{((1 - hp) * 24).toFixed(1)}}px)`;
  hdrRule.style.transform = `scaleX(${{expoOut(clamp((f - 0.06) / 0.22, 0, 1)).toFixed(4)}})`;

  const pp = backOut(clamp(f / 0.24, 0, 1), 1.32);
  planWrap.style.opacity = clamp(f / 0.14, 0, 1).toFixed(3);
  planWrap.style.transform = `scale(${{(0.96 + 0.04 * pp).toFixed(4)}})`;

  drawStroke(wireStub, lWire, power4Out(clamp((f - 0.16) / 0.28, 0, 1)));
  drawStroke(wx1, lX1, power4Out(clamp((f - 0.36) / 0.16, 0, 1)));
  drawStroke(wx2, lX2, power4Out(clamp((f - 0.44) / 0.16, 0, 1)));

  if (tape) {{
    const tp = backOut(clamp((f - 0.26) / 0.24, 0, 1), 1.55);
    tape.style.opacity = clamp((f - 0.26) / 0.12, 0, 1).toFixed(3);
    tape.style.transformOrigin = "1143px 583px";
    tape.setAttribute("transform", `translate(1068,542) scale(${{(0.84 + 0.16 * tp).toFixed(3)}})`);
  }}

  const ip = power3InOut(clamp((f - 0.24) / 0.46, 0, 1));
  drawStroke(intercom, lInter, ip);
  if (intercom && intercom.getPointAtLength && ip > 0.02) {{
    const pt = intercom.getPointAtLength(lInter * ip);
    sigDot.setAttribute("cx", pt.x.toFixed(1));
    sigDot.setAttribute("cy", pt.y.toFixed(1));
    sigDot.setAttribute("opacity", "1");
  }} else {{
    sigDot.setAttribute("opacity", "0");
  }}

  cards.forEach((c, idx) => {{
    const raw = clamp((f - 0.32 - idx * 0.14) / 0.24, 0, 1);
    const sp = backOut(raw, 1.38);
    c.style.opacity = clamp(raw / 0.45, 0, 1).toFixed(3);
    c.style.transform = `translateY(${{((1 - sp) * 36).toFixed(1)}}px)`;
  }});
}}
{_timeline_footer_js()}
</script>
</body>
</html>"""


def build_rigged_slips_html(spec: MotionGraphicSpec) -> str:
    """Two tactile parchment paper slips unfolding in 3D spring motion, both stamped TEACHER."""
    items = list(spec.items[:2])
    s1_lbl = items[0].label if len(items) > 0 else "SLIP 01 · DRAWN FIRST"
    s1_val = items[0].value if len(items) > 0 else "TEACHER"
    s2_lbl = items[1].label if len(items) > 1 else "SLIP 02 · LEFT IN HAT"
    s2_val = items[1].value if len(items) > 1 else "TEACHER"
    s1_note = items[0].detail if len(items) > 0 else "Volunteer drew this slip."
    s2_note = items[1].detail if len(items) > 1 else "Mr. Wallace kept this slip unread."

    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  {_shared_graph_css()}
  .stage {{ position: absolute; inset: 170px 100px 150px 100px; display: flex;
    align-items: center; justify-content: center; gap: 96px; perspective: 1400px; }}
  .slip-slot {{ width: 610px; height: 470px; position: relative; perspective: 1200px; }}
  .slip {{ width: 100%; height: 100%; background: linear-gradient(180deg, #FDFBF5 0%, #F3EFE2 100%);
    border: 1.5px solid rgba(20,22,28,0.16); border-radius: 10px;
    box-shadow: 0 34px 70px rgba(15,16,22,0.16), 0 8px 18px rgba(15,16,22,0.08);
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    position: relative; overflow: hidden; transform-origin: center top; opacity: 0; }}
  .fold-line {{ position: absolute; left: 0; right: 0; top: 50%; height: 2px;
    background: linear-gradient(90deg, transparent, rgba(20,22,28,0.14), transparent); }}
  .slip-kicker {{ position: absolute; top: 34px; left: 38px; font-size: 13px; font-weight: 800;
    letter-spacing: 0.2em; color: #6B6E78; text-transform: uppercase; }}
  .slip-num {{ position: absolute; top: 30px; right: 38px; font-family: "EB Garamond", serif;
    font-size: 24px; font-weight: 700; color: rgba(20,22,28,0.34); }}
  .stamp {{ border: 7px solid {CRIMSON}; border-radius: 12px; padding: 18px 40px;
    font-family: "Inter", sans-serif; font-size: 74px; font-weight: 900; letter-spacing: 0.08em;
    color: {CRIMSON}; text-transform: uppercase; opacity: 0;
    box-shadow: inset 0 0 0 2px rgba(201,29,43,0.22); }}
  .slip-note {{ position: absolute; bottom: 36px; left: 38px; right: 38px; text-align: center;
    font-family: "EB Garamond", "Georgia", serif; font-size: 26px; font-style: italic; color: #3D404A; }}
  .twist-bar {{ position: absolute; left: 190px; right: 190px; bottom: 58px; height: 74px;
    background: {INK}; color: #FFFFFF; border-radius: 14px; display: flex; align-items: center;
    justify-content: center; gap: 20px; border: 1px solid rgba(201,29,43,0.5);
    box-shadow: 0 22px 44px rgba(15,16,22,0.25); opacity: 0; transform: translateY(28px); }}
  .tw-pill {{ background: {CRIMSON}; color: #FFFFFF; padding: 6px 14px; border-radius: 999px;
    font-size: 13px; font-weight: 800; letter-spacing: 0.16em; }}
  .tw-txt {{ font-size: 21px; font-weight: 600; letter-spacing: 0.02em; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main">
  <div class="hdr" id="hdr">
    <div class="hdr-sub">{_esc(spec.subtitle)}</div>
    <div class="hdr-title">{_esc(spec.title)}</div>
    <div class="hdr-rule" id="hdr-rule"></div>
  </div>
  <div class="stage">
    <div class="slip-slot">
      <div class="slip" id="slip-0">
        <div class="fold-line"></div>
        <div class="slip-kicker">{_esc(s1_lbl)}</div>
        <div class="slip-num">01</div>
        <div class="stamp" id="stamp-0">{_esc(s1_val)}</div>
        <div class="slip-note">{_esc(s1_note)}</div>
      </div>
    </div>
    <div class="slip-slot">
      <div class="slip" id="slip-1">
        <div class="fold-line"></div>
        <div class="slip-kicker">{_esc(s2_lbl)}</div>
        <div class="slip-num">02</div>
        <div class="stamp" id="stamp-1">{_esc(s2_val)}</div>
        <div class="slip-note">{_esc(s2_note)}</div>
      </div>
    </div>
  </div>
  <div class="twist-bar" id="twist-bar">
    <span class="tw-pill">RIGGED DRAW</span>
    <span class="tw-txt">Zero chance of drawing Learner &mdash; both slips carried the exact same word.</span>
  </div>
</div>
<script>
{_shared_eases_js()}
const hdr = document.getElementById("hdr");
const hdrRule = document.getElementById("hdr-rule");
const slip0 = document.getElementById("slip-0");
const slip1 = document.getElementById("slip-1");
const stamp0 = document.getElementById("stamp-0");
const stamp1 = document.getElementById("stamp-1");
const twist = document.getElementById("twist-bar");

function setFrame(p) {{
  const f = clamp(p, 0, 1);
  const hp = power4Out(clamp(f / 0.16, 0, 1));
  hdr.style.opacity = hp.toFixed(3);
  hdr.style.transform = `translateY(${{((1 - hp) * 24).toFixed(1)}}px)`;
  hdrRule.style.transform = `scaleX(${{expoOut(clamp((f - 0.06) / 0.2, 0, 1)).toFixed(4)}})`;

  const u0 = backOut(clamp((f - 0.08) / 0.26, 0, 1), 1.32);
  slip0.style.opacity = clamp((f - 0.08) / 0.10, 0, 1).toFixed(3);
  slip0.style.transform =
    `rotateX(${{((1 - u0) * -78).toFixed(1)}}deg) rotate(${{((1 - u0) * -5 - 1.5).toFixed(2)}}deg)`;

  const u1 = backOut(clamp((f - 0.26) / 0.26, 0, 1), 1.32);
  slip1.style.opacity = clamp((f - 0.26) / 0.10, 0, 1).toFixed(3);
  slip1.style.transform =
    `rotateX(${{((1 - u1) * -78).toFixed(1)}}deg) rotate(${{((1 - u1) * 5 + 1.5).toFixed(2)}}deg)`;

  const st0 = expoOut(clamp((f - 0.36) / 0.12, 0, 1));
  stamp0.style.opacity = clamp((f - 0.36) / 0.05, 0, 1).toFixed(3);
  stamp0.style.transform = `scale(${{(1.75 - 0.75 * st0).toFixed(3)}}) rotate(-7deg)`;

  const st1 = expoOut(clamp((f - 0.56) / 0.12, 0, 1));
  stamp1.style.opacity = clamp((f - 0.56) / 0.05, 0, 1).toFixed(3);
  stamp1.style.transform = `scale(${{(1.75 - 0.75 * st1).toFixed(3)}}) rotate(5deg)`;

  const tw = power4Out(clamp((f - 0.68) / 0.20, 0, 1));
  twist.style.opacity = tw.toFixed(3);
  twist.style.transform = `translateY(${{((1 - tw) * 32).toFixed(1)}}px)`;
}}
{_timeline_footer_js()}
</script>
</body>
</html>"""


def build_shock_switchboard_html(spec: MotionGraphicSpec) -> str:
    """30 numbered toggle switches flipping sequentially with live voltage readout and danger surge."""
    is_danger = any(k in _blob(spec) for k in ("330", "SURGE", "DANGER ZONE", "SILENCE", "450V XXX"))
    switches_html = []
    for i in range(30):
        v = (i + 1) * 15
        lbl = f"{v}V"
        tag_cls = " is-xxx" if v >= 435 else (" is-danger" if v >= 315 else "")
        switches_html.append(
            f'<div class="sw{tag_cls}" id="sw-{i}" data-v="{v}">'
            f'<div class="led" id="led-{i}"></div>'
            f'<div class="slot"><div class="lever" id="lev-{i}"></div></div>'
            f'<div class="sw-v">{lbl}</div></div>'
        )
    start_idx = 18 if is_danger else 0

    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  {_shared_graph_css()}
  .readout {{ position: absolute; right: 92px; top: 48px; background: {INK}; color: #FFFFFF;
    padding: 18px 34px; border-radius: 18px; display: flex; align-items: center; gap: 26px;
    border: 1px solid rgba(201,29,43,0.5); box-shadow: 0 22px 48px rgba(15,16,22,0.24); }}
  .rd-label {{ font-size: 12px; font-weight: 800; letter-spacing: 0.2em; color: #9DA3B0; text-transform: uppercase; }}
  .rd-band {{ font-size: 16px; font-weight: 900; letter-spacing: 0.14em; color: #FFFFFF;
    padding: 6px 14px; border-radius: 8px; background: #2A2E38; text-transform: uppercase; }}
  .rd-num {{ font-size: 74px; font-weight: 900; letter-spacing: -0.04em; line-height: 0.95;
    font-variant-numeric: tabular-nums; min-width: 210px; text-align: right; color: #FFFFFF; }}
  .console {{ position: absolute; left: 92px; right: 92px; top: 208px; bottom: 88px;
    background: linear-gradient(180deg, #1F222A 0%, #101216 100%); border-radius: 26px;
    border: 2px solid #2D313B; box-shadow: 0 36px 76px rgba(15,16,22,0.34);
    padding: 40px 44px; display: flex; flex-direction: column; justify-content: space-between; }}
  .bands {{ display: grid; grid-template-columns: repeat(15, 1fr); gap: 10px; margin-bottom: 10px; }}
  .band-tag {{ font-size: 11px; font-weight: 800; letter-spacing: 0.12em; color: #A6AAB5;
    text-transform: uppercase; border-top: 3px solid #4A4E59; padding-top: 6px; text-align: center; }}
  .band-tag.red {{ color: #F5B4BA; border-top-color: {CRIMSON}; }}
  .row-grid {{ display: grid; grid-template-columns: repeat(15, 1fr); gap: 12px; }}
  .sw {{ background: #23262F; border-radius: 12px; padding: 16px 6px 14px 6px;
    border: 1px solid rgba(255,255,255,0.08); display: flex; flex-direction: column;
    align-items: center; gap: 14px; }}
  .sw.is-danger {{ border-color: rgba(201,29,43,0.45); }}
  .sw.is-xxx {{ background: #2C0B10; border-color: {CRIMSON}; }}
  .led {{ width: 14px; height: 14px; border-radius: 50%; background: #3A3E49;
    border: 2px solid #14161B; }}
  .led.on {{ background: {CRIMSON}; box-shadow: 0 0 14px rgba(201,29,43,0.85); }}
  .slot {{ width: 22px; height: 92px; border-radius: 6px; background: #0B0C10;
    border: 1px solid rgba(255,255,255,0.12); position: relative; }}
  .lever {{ position: absolute; left: 2px; right: 2px; top: 8px; height: 34px; border-radius: 4px;
    background: linear-gradient(180deg, #E2E5EC 0%, #8F95A3 100%);
    box-shadow: 0 4px 10px rgba(0,0,0,0.45); transform: translateY(0px); }}
  .sw-v {{ font-size: 13px; font-weight: 800; letter-spacing: 0.04em; color: #C5C9D3;
    font-variant-numeric: tabular-nums; }}
  .sw.is-xxx .sw-v {{ color: #FF8C96; }}
  .meter-wrap {{ margin-top: 10px; }}
  .meter-bg {{ width: 100%; height: 22px; border-radius: 999px; background: #0B0C10;
    border: 1px solid rgba(255,255,255,0.1); overflow: hidden; }}
  .meter-fill {{ width: 0%; height: 100%; border-radius: 999px;
    background: linear-gradient(90deg, #4F5563 0%, #B44852 58%, {CRIMSON} 100%); }}
  .meter-scale {{ display: flex; justify-content: space-between; margin-top: 10px;
    font-size: 13px; font-weight: 800; letter-spacing: 0.14em; color: #8A909E; }}
  .meter-scale .hot {{ color: #FF7E89; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main">
  <div class="hdr" id="hdr">
    <div class="hdr-sub">{_esc(spec.subtitle)}</div>
    <div class="hdr-title">{_esc(spec.title)}</div>
    <div class="hdr-rule" id="hdr-rule"></div>
  </div>
  <div class="readout" id="readout">
    <div>
      <div class="rd-label">DIAL SETTING</div>
      <div class="rd-band" id="rd-band">SLIGHT SHOCK</div>
    </div>
    <div class="rd-num" id="rd-num">15V</div>
  </div>
  <div class="console" id="console">
    <div>
      <div class="bands">
        <div class="band-tag" style="grid-column:span 4;">SLIGHT (15&ndash;60V)</div>
        <div class="band-tag" style="grid-column:span 4;">MODERATE (75&ndash;120V)</div>
        <div class="band-tag" style="grid-column:span 4;">STRONG (135&ndash;180V)</div>
        <div class="band-tag" style="grid-column:span 3;">V. STRONG (195&ndash;225V)</div>
      </div>
      <div class="row-grid">{"".join(switches_html[:15])}</div>
    </div>
    <div>
      <div class="bands">
        <div class="band-tag" style="grid-column:span 4;">INTENSE (240&ndash;285V)</div>
        <div class="band-tag red" style="grid-column:span 4;">EXTREME (300&ndash;345V)</div>
        <div class="band-tag red" style="grid-column:span 5;">DANGER: SEVERE (360&ndash;420V)</div>
        <div class="band-tag red" style="grid-column:span 2;">XXX</div>
      </div>
      <div class="row-grid">{"".join(switches_html[15:])}</div>
    </div>
    <div class="meter-wrap">
      <div class="meter-bg"><div class="meter-fill" id="meter-fill"></div></div>
      <div class="meter-scale">
        <span>15V</span><span>150V &middot; HEART PLEA</span>
        <span class="hot">300V &middot; WALL POUND</span>
        <span class="hot">330V &middot; SILENCE</span>
        <span class="hot">450V &middot; XXX</span>
      </div>
    </div>
  </div>
</div>
<script>
{_shared_eases_js()}
const START_IDX = {start_idx};
const hdr = document.getElementById("hdr");
const hdrRule = document.getElementById("hdr-rule");
const con = document.getElementById("console");
const rdNum = document.getElementById("rd-num");
const rdBand = document.getElementById("rd-band");
const fill = document.getElementById("meter-fill");
const leds = Array.from({{ length: 30 }}, (_, i) => document.getElementById("led-" + i));
const levs = Array.from({{ length: 30 }}, (_, i) => document.getElementById("lev-" + i));

function bandFor(v) {{
  if (v >= 435) return ["XXX · LETHAL LABEL", "{CRIMSON}"];
  if (v >= 360) return ["DANGER: SEVERE", "{CRIMSON}"];
  if (v >= 300) return ["EXTREME INTENSITY", "#A61B27"];
  if (v >= 195) return ["VERY STRONG", "#5C2A30"];
  if (v >= 135) return ["STRONG SHOCK", "#3A3E49"];
  if (v >= 75) return ["MODERATE SHOCK", "#2E323C"];
  return ["SLIGHT SHOCK", "#2A2E38"];
}}

function setFrame(p) {{
  const f = clamp(p, 0, 1);
  const hp = power4Out(clamp(f / 0.14, 0, 1));
  hdr.style.opacity = hp.toFixed(3);
  hdr.style.transform = `translateY(${{((1 - hp) * 20).toFixed(1)}}px)`;
  hdrRule.style.transform = `scaleX(${{expoOut(clamp((f - 0.05) / 0.2, 0, 1)).toFixed(4)}})`;

  const cp = backOut(clamp(f / 0.20, 0, 1), 1.25);
  con.style.transform = `scale(${{(0.97 + 0.03 * cp).toFixed(4)}})`;

  const sweep = power3InOut(clamp((f - 0.08) / 0.80, 0, 1));
  const curFloat = START_IDX + sweep * (30 - START_IDX);
  const activeCount = Math.min(30, Math.max(START_IDX, Math.floor(curFloat + 0.001)));
  const volts = Math.max(15, activeCount * 15);

  rdNum.textContent = volts + "V";
  rdNum.style.color = volts >= 330 ? "#FF5C6A" : "#FFFFFF";
  const [bText, bCol] = bandFor(volts);
  rdBand.textContent = bText;
  rdBand.style.background = bCol;
  fill.style.width = ((curFloat / 30) * 100).toFixed(1) + "%";

  for (let i = 0; i < 30; i++) {{
    const on = i < activeCount;
    const lp = i < START_IDX ? 1 : clamp((curFloat - i) * 3.0, 0, 1);
    levs[i].style.transform = `translateY(${{(lp * 40).toFixed(1)}}px)`;
    if (on) {{
      leds[i].classList.add("on");
    }} else {{
      leds[i].classList.remove("on");
    }}
  }}
}}
{_timeline_footer_js()}
</script>
</body>
</html>"""


def build_tape_waveform_html(spec: MotionGraphicSpec) -> str:
    """Spinning vintage reel-to-reel tape deck + live oscillating waveform (collapses to flatline if silence)."""
    is_flatline = any(k in _blob(spec) for k in ("FLATLINE", "SILENCE", "NO RESPONSE", "330V"))
    badge_txt = "330V · DEAD SILENCE" if is_flatline else "PRE-RECORDED TAPE · 0V ACTUAL"
    detail_txt = (
        spec.items[0].detail
        if spec.items and spec.items[0].detail
        else (
            "At 330 volts, the cries vanished completely. Only dead room tone came through the wall."
            if is_flatline
            else "Every scream and plea came from magnetic tape spinning quietly behind the partition."
        )
    )

    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  {_shared_graph_css()}
  .deck {{ position: absolute; left: 92px; right: 92px; top: 204px; bottom: 84px;
    background: linear-gradient(180deg, #1E2129 0%, #101216 100%); border-radius: 28px;
    border: 2px solid #2D313B; box-shadow: 0 36px 80px rgba(15,16,22,0.34);
    padding: 40px 56px; display: flex; flex-direction: column; justify-content: space-between; }}
  .deck-top {{ display: flex; align-items: center; justify-content: space-around; height: 390px; }}
  .tape-svg {{ width: 100%; height: 390px; display: block; }}
  .scope-row {{ display: flex; gap: 36px; align-items: stretch; height: 228px; }}
  .scope {{ flex: 1; background: #090A0D; border-radius: 18px; border: 1.5px solid rgba(255,255,255,0.12);
    padding: 18px 24px; display: flex; flex-direction: column; justify-content: space-between;
    position: relative; overflow: hidden; }}
  .sc-head {{ display: flex; justify-content: space-between; align-items: center; }}
  .sc-tag {{ font-size: 13px; font-weight: 800; letter-spacing: 0.2em; color: #9DA3B0; text-transform: uppercase; }}
  .sc-badge {{ font-size: 13px; font-weight: 900; letter-spacing: 0.14em; color: #FFFFFF;
    background: {CRIMSON}; padding: 5px 14px; border-radius: 999px; opacity: 0; }}
  .wave-svg {{ width: 100%; height: 145px; display: block; }}
  .vu-card {{ width: 320px; background: #F5F4EE; border-radius: 18px; padding: 18px 22px;
    display: flex; flex-direction: column; justify-content: space-between; align-items: center; }}
  .vu-lbl {{ font-size: 13px; font-weight: 800; letter-spacing: 0.18em; color: #555966; }}
  .vu-svg {{ width: 260px; height: 140px; }}
  .caption-strip {{ font-family: "EB Garamond", "Georgia", serif; font-size: 28px; font-style: italic;
    color: #D2D5DE; text-align: center; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main">
  <div class="hdr" id="hdr">
    <div class="hdr-sub">{_esc(spec.subtitle)}</div>
    <div class="hdr-title">{_esc(spec.title)}</div>
    <div class="hdr-rule" id="hdr-rule"></div>
  </div>
  <div class="deck" id="deck">
    <div class="deck-top">
      <svg class="tape-svg" viewBox="0 0 1620 390">
        <path d="M 410 318 L 690 318 L 810 296 L 930 318 L 1210 318"
          stroke="{CRIMSON}" stroke-width="6" fill="none" stroke-linecap="round" />
        <rect x="752" y="270" width="116" height="58" rx="8" fill="#2A2E38" stroke="#686D7C" stroke-width="2.5" />
        <text x="810" y="305" text-anchor="middle" font-size="12" font-weight="800"
          letter-spacing="2" fill="#E6E8EE">PLAYHEAD</text>
        <g id="reel-l" transform="translate(410,185)">
          <circle r="154" fill="#262A34" stroke="#9EA4B3" stroke-width="8" />
          <circle r="126" fill="#0E1015" />
          <circle r="48" fill="#D5D8E0" />
          <rect x="-12" y="-120" width="24" height="56" rx="10" fill="#F2F3F6" />
          <rect x="-12" y="-120" width="24" height="56" rx="10" fill="#F2F3F6" transform="rotate(120)" />
          <rect x="-12" y="-120" width="24" height="56" rx="10" fill="#F2F3F6" transform="rotate(240)" />
          <circle r="18" fill="{INK}" />
          <circle r="7" fill="{CRIMSON}" />
        </g>
        <g id="reel-r" transform="translate(1210,185)">
          <circle r="154" fill="#262A34" stroke="#9EA4B3" stroke-width="8" />
          <circle r="110" fill="#0E1015" />
          <circle r="48" fill="#D5D8E0" />
          <rect x="-12" y="-120" width="24" height="56" rx="10" fill="#F2F3F6" />
          <rect x="-12" y="-120" width="24" height="56" rx="10" fill="#F2F3F6" transform="rotate(120)" />
          <rect x="-12" y="-120" width="24" height="56" rx="10" fill="#F2F3F6" transform="rotate(240)" />
          <circle r="18" fill="{INK}" />
          <circle r="7" fill="{CRIMSON}" />
        </g>
      </svg>
    </div>
    <div class="scope-row">
      <div class="scope">
        <div class="sc-head">
          <span class="sc-tag">INTERCOM AUDIO MONITOR &middot; CH 01</span>
          <span class="sc-badge" id="sc-badge">{_esc(badge_txt)}</span>
        </div>
        <svg class="wave-svg" viewBox="0 0 1160 140">
          <line x1="0" y1="70" x2="1160" y2="70" stroke="rgba(255,255,255,0.14)" stroke-width="1.5" />
          <path id="wave-path" d="M 0 70 L 1160 70" fill="none" stroke="{CRIMSON}"
            stroke-width="4.5" stroke-linejoin="round" stroke-linecap="round" />
        </svg>
      </div>
      <div class="vu-card">
        <div class="vu-lbl">OUTPUT &middot; dB</div>
        <svg class="vu-svg" viewBox="-130 -120 260 135">
          <path d="M -96 -10 A 96 96 0 0 1 96 -10" fill="none" stroke="#CFD2DA" stroke-width="10" />
          <path d="M 38 -88 A 96 96 0 0 1 96 -10" fill="none" stroke="{CRIMSON}" stroke-width="10" />
          <line id="vu-needle" x1="0" y1="0" x2="0" y2="-88" stroke="{INK}" stroke-width="5"
            stroke-linecap="round" transform="rotate(-55)" />
          <circle r="10" fill="{INK}" />
        </svg>
      </div>
    </div>
    <div class="caption-strip">{_esc(detail_txt)}</div>
  </div>
</div>
<script>
{_shared_eases_js()}
const FLATLINE = {"true" if is_flatline else "false"};
const hdr = document.getElementById("hdr");
const hdrRule = document.getElementById("hdr-rule");
const deck = document.getElementById("deck");
const reelL = document.getElementById("reel-l");
const reelR = document.getElementById("reel-r");
const wave = document.getElementById("wave-path");
const needle = document.getElementById("vu-needle");
const badge = document.getElementById("sc-badge");

function setFrame(p) {{
  const f = clamp(p, 0, 1);
  const hp = power4Out(clamp(f / 0.14, 0, 1));
  hdr.style.opacity = hp.toFixed(3);
  hdr.style.transform = `translateY(${{((1 - hp) * 20).toFixed(1)}}px)`;
  hdrRule.style.transform = `scaleX(${{expoOut(clamp((f - 0.06) / 0.2, 0, 1)).toFixed(4)}})`;

  const dp = backOut(clamp(f / 0.20, 0, 1), 1.26);
  deck.style.transform = `scale(${{(0.97 + 0.03 * dp).toFixed(4)}})`;

  // Deterministic reel rotation driven by cumulative progress (slows to stop after flatline).
  const spin = FLATLINE ? power4Out(clamp(f / 0.48, 0, 1)) * 220 : f * 520;
  reelL.setAttribute("transform", `translate(410,185) rotate(${{spin.toFixed(1)}})`);
  reelR.setAttribute("transform", `translate(1210,185) rotate(${{(spin * 1.12).toFixed(1)}})`);

  // Waveform path: lively tape voice bursts vs abrupt collapse to dead flatline at 330V.
  const ampScale = FLATLINE ? Math.max(0, 1 - expoOut(clamp((f - 0.28) / 0.14, 0, 1))) : 1.0;
  const pts = [];
  const N = 116;
  for (let i = 0; i <= N; i++) {{
    const x = i * 10;
    const t = i / N;
    const env = Math.sin(t * Math.PI);
    const sig = (Math.sin(t * 42 + f * 34) * 0.55 + Math.sin(t * 97 - f * 48) * 0.35 +
      Math.cos(t * 17 + f * 18) * 0.25);
    const y = 70 + sig * env * 56 * ampScale;
    pts.push(`${{i === 0 ? "M" : "L"}} ${{x}} ${{y.toFixed(1)}}`);
  }}
  wave.setAttribute("d", pts.join(" "));

  const vuDeg = FLATLINE
    ? -62 + 96 * ampScale
    : -10 + Math.sin(f * 26) * 28 + Math.cos(f * 41) * 14;
  needle.setAttribute("transform", `rotate(${{clamp(vuDeg, -66, 60).toFixed(1)}})`);

  const bTrig = FLATLINE ? 0.38 : 0.26;
  const bp = backOut(clamp((f - bTrig) / 0.18, 0, 1), 1.5);
  badge.style.opacity = clamp((f - bTrig) / 0.10, 0, 1).toFixed(3);
  badge.style.transform = `scale(${{(0.85 + 0.15 * bp).toFixed(3)}})`;
}}
{_timeline_footer_js()}
</script>
</body>
</html>"""


def build_newspaper_clip_html(spec: MotionGraphicSpec) -> str:
    """Editorial newspaper classified ad highlight wipe OR Milgram clipboard occupation checklist."""
    is_checklist = (
        any(k in _blob(spec) for k in ("CLIPBOARD", "CHECKLIST", "OCCUPATION", "WHO CAME"))
        or len(spec.items) >= 3
    )
    if is_checklist:
        rows_html = []
        items = list(spec.items[:5])
        for idx, it in enumerate(items):
            rows_html.append(
                f'<div class="ck-row" id="ck-row-{idx}">'
                f'<svg class="ck-box" viewBox="0 0 36 36">'
                f'<rect x="3" y="3" width="30" height="30" rx="6" fill="#FFFFFF" stroke="{INK}" stroke-width="2.5" />'
                f'<path id="ck-mark-{idx}" class="ck-mark" d="M 9 19 L 15 25 L 27 11" '
                f'fill="none" stroke="{CRIMSON}" stroke-width="4.5" stroke-linecap="round" '
                'stroke-linejoin="round" /></svg>'
                f'<div class="ck-txt"><div class="ck-job">{_esc(it.label)}</div>'
                f'<div class="ck-det">{_esc(it.detail)}</div></div>'
                f'<div class="ck-cnt">{_esc(it.value)}</div></div>'
            )
        return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  {_shared_graph_css()}
  .board {{ position: absolute; left: 320px; right: 320px; top: 186px; bottom: 64px;
    background: #1B1E26; border-radius: 26px; padding: 34px 36px 36px 36px;
    box-shadow: 0 36px 80px rgba(15,16,22,0.28); transform-origin: center top; }}
  .clip-clamp {{ position: absolute; left: 50%; top: -24px; transform: translateX(-50%);
    width: 240px; height: 50px; border-radius: 12px;
    background: linear-gradient(180deg, #D5D8E0 0%, #868C9B 100%);
    border: 2px solid #5D6270; box-shadow: 0 10px 22px rgba(0,0,0,0.28); }}
  .sheet {{ width: 100%; height: 100%; background: #FAF8F2; border-radius: 14px;
    padding: 40px 52px; display: flex; flex-direction: column; justify-content: space-between; }}
  .sh-top {{ display: flex; justify-content: space-between; align-items: baseline;
    border-bottom: 2px solid {INK}; padding-bottom: 14px; }}
  .sh-kicker {{ font-size: 15px; font-weight: 900; letter-spacing: 0.2em; color: {INK}; }}
  .sh-date {{ font-size: 14px; font-weight: 700; letter-spacing: 0.14em; color: {CRIMSON}; }}
  .ck-list {{ display: flex; flex-direction: column; gap: 18px; margin: 18px 0; }}
  .ck-row {{ display: flex; align-items: center; gap: 22px; padding: 14px 18px; border-radius: 12px;
    background: #FFFFFF; border: 1px solid rgba(20,22,28,0.09); opacity: 0; transform: translateX(-28px); }}
  .ck-box {{ width: 38px; height: 38px; flex-shrink: 0; }}
  .ck-txt {{ flex: 1; }}
  .ck-job {{ font-family: "EB Garamond", "Georgia", serif; font-size: 32px; font-weight: 700; color: {INK}; }}
  .ck-det {{ font-size: 15px; color: #5B5F6B; }}
  .ck-cnt {{ font-size: 15px; font-weight: 800; letter-spacing: 0.14em; color: {CRIMSON};
    text-transform: uppercase; }}
  .sh-foot {{ display: flex; justify-content: space-between; align-items: center;
    border-top: 1.5px solid rgba(20,22,28,0.16); padding-top: 14px; }}
  .sh-note {{ font-family: "EB Garamond", serif; font-size: 24px; font-style: italic; color: #4A4D57; }}
  .sh-total {{ font-size: 28px; font-weight: 900; letter-spacing: -0.02em; color: {INK};
    font-variant-numeric: tabular-nums; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main">
  <div class="hdr" id="hdr">
    <div class="hdr-sub">{_esc(spec.subtitle)}</div>
    <div class="hdr-title">{_esc(spec.title)}</div>
    <div class="hdr-rule" id="hdr-rule"></div>
  </div>
  <div class="board" id="board">
    <div class="clip-clamp"></div>
    <div class="sheet">
      <div class="sh-top">
        <span class="sh-kicker">YALE VOLUNTEER INTAKE LOG</span>
        <span class="sh-date">JULY 1961 &middot; NEW HAVEN</span>
      </div>
      <div class="ck-list">{"".join(rows_html)}</div>
      <div class="sh-foot">
        <span class="sh-note">Paid $4.00 + 50&cent; carfare. No special skills required.</span>
        <span class="sh-total" id="sh-total">0 / 40 MEN</span>
      </div>
    </div>
  </div>
</div>
<script>
{_shared_eases_js()}
const hdr = document.getElementById("hdr");
const hdrRule = document.getElementById("hdr-rule");
const board = document.getElementById("board");
const totalEl = document.getElementById("sh-total");
const rows = Array.from(document.querySelectorAll(".ck-row"));
const marks = rows.map((_, i) => document.getElementById("ck-mark-" + i));
const markLens = marks.map((m) => initStroke(m));

function setFrame(p) {{
  const f = clamp(p, 0, 1);
  const hp = power4Out(clamp(f / 0.14, 0, 1));
  hdr.style.opacity = hp.toFixed(3);
  hdr.style.transform = `translateY(${{((1 - hp) * 20).toFixed(1)}}px)`;
  hdrRule.style.transform = `scaleX(${{expoOut(clamp((f - 0.05) / 0.2, 0, 1)).toFixed(4)}})`;

  const bp = backOut(clamp(f / 0.22, 0, 1), 1.3);
  board.style.transform = `translateY(${{((1 - bp) * 60).toFixed(1)}}px) scale(${{(0.95 + 0.05 * bp).toFixed(4)}})`;

  rows.forEach((r, idx) => {{
    const trig = 0.16 + idx * 0.11;
    const rp = power4Out(clamp((f - trig) / 0.18, 0, 1));
    r.style.opacity = rp.toFixed(3);
    r.style.transform = `translateX(${{((1 - rp) * -32).toFixed(1)}}px)`;
    drawStroke(marks[idx], markLens[idx], expoOut(clamp((f - trig - 0.08) / 0.16, 0, 1)));
  }});

  const cnt = Math.round(40 * expoOut(clamp((f - 0.18) / 0.62, 0, 1)));
  totalEl.textContent = `${{cnt}} / 40 MEN`;
}}
{_timeline_footer_js()}
</script>
</body>
</html>"""

    # Newspaper classified box-ad variant (s1_hook_ad).
    it = spec.items[0] if spec.items else None
    hl = (it.highlight_phrase or "$4.00 FOR ONE HOUR") if it else "$4.00 FOR ONE HOUR"
    ad_body = (
        it.detail
        if it and it.detail
        else "We will pay you four dollars for one hour of your time, plus 50¢ carfare. Memory study at Yale."
    )
    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  {_shared_graph_css()}
  .paper {{ position: absolute; left: 260px; right: 260px; top: 184px; bottom: 72px;
    background: #F7F3E8; border: 1.5px solid rgba(20,22,28,0.18); border-radius: 8px;
    box-shadow: 0 36px 80px rgba(15,16,22,0.18), 0 8px 22px rgba(15,16,22,0.09);
    padding: 44px 66px; display: flex; flex-direction: column; transform-origin: center center; }}
  .mast {{ text-align: center; border-top: 4px double {INK}; border-bottom: 2px solid {INK};
    padding: 12px 0; margin-bottom: 28px; }}
  .mast-name {{ font-family: "EB Garamond", "Georgia", serif; font-size: 56px; font-weight: 700;
    letter-spacing: 0.06em; color: {INK}; }}
  .mast-meta {{ font-size: 13px; font-weight: 700; letter-spacing: 0.24em; color: #555966; margin-top: 2px; }}
  .cols {{ flex: 1; display: grid; grid-template-columns: 1fr 2.2fr 1fr; gap: 38px; align-items: center; }}
  .filler {{ display: flex; flex-direction: column; gap: 13px; opacity: 0.26; }}
  .fl {{ height: 9px; background: {INK}; border-radius: 2px; }}
  .ad-wrap {{ position: relative; padding: 34px 36px; background: #FFFDF8; border: 4px solid {INK};
    text-align: center; }}
  .ad-kicker {{ font-size: 15px; font-weight: 900; letter-spacing: 0.26em; color: {INK};
    border-bottom: 1.5px solid {INK}; padding-bottom: 10px; margin-bottom: 20px; }}
  .ad-hl {{ position: relative; display: inline-block; font-family: "EB Garamond", "Georgia", serif;
    font-size: 62px; font-weight: 700; line-height: 1.06; color: {INK}; padding: 6px 18px; margin-bottom: 18px; }}
  .ad-hl-bg {{ position: absolute; inset: 4px 0 4px 0; background: {CRIMSON}; border-radius: 6px;
    transform-origin: left center; transform: scaleX(0); z-index: 1; }}
  .ad-hl-txt {{ position: relative; z-index: 2; }}
  .ad-copy {{ font-family: "EB Garamond", "Georgia", serif; font-size: 26px; line-height: 1.42; color: #2D3038; }}
  .ad-foot {{ margin-top: 18px; font-size: 14px; font-weight: 800; letter-spacing: 0.16em; color: #5A5E69; }}
  #ad-oval {{ position: absolute; inset: -34px -38px; width: calc(100% + 76px); height: calc(100% + 68px);
    pointer-events: none; overflow: visible; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main">
  <div class="hdr" id="hdr">
    <div class="hdr-sub">{_esc(spec.subtitle)}</div>
    <div class="hdr-title">{_esc(spec.title)}</div>
    <div class="hdr-rule" id="hdr-rule"></div>
  </div>
  <div class="paper" id="paper">
    <div class="mast">
      <div class="mast-name">NEW HAVEN REGISTER</div>
      <div class="mast-meta">TUESDAY &middot; JULY 1961 &middot; CLASSIFIED ANNOUNCEMENTS</div>
    </div>
    <div class="cols">
      <div class="filler">{"".join('<div class="fl"></div>' for _ in range(14))}</div>
      <div class="ad-wrap">
        <div class="ad-kicker">PUBLIC ANNOUNCEMENT</div>
        <div class="ad-hl">
          <span class="ad-hl-bg" id="ad-hl-bg"></span>
          <span class="ad-hl-txt" id="ad-hl-txt">{_esc(hl)}</span>
        </div>
        <div class="ad-copy">{_esc(ad_body)}</div>
        <div class="ad-foot">LINSLY-CHITTENDEN HALL &middot; YALE UNIVERSITY</div>
        <svg id="ad-oval" viewBox="0 0 760 440">
          <path id="oval-path" d="M 105 40 C 300 -6, 620 6, 722 96 C 788 188, 766 362, 540 412
            C 280 462, 22 406, 20 232 C 18 112, 82 54, 148 34"
            fill="none" stroke="{CRIMSON}" stroke-width="6.5" stroke-linecap="round" />
        </svg>
      </div>
      <div class="filler">{"".join('<div class="fl"></div>' for _ in range(14))}</div>
    </div>
  </div>
</div>
<script>
{_shared_eases_js()}
const hdr = document.getElementById("hdr");
const hdrRule = document.getElementById("hdr-rule");
const paper = document.getElementById("paper");
const hlBg = document.getElementById("ad-hl-bg");
const hlTxt = document.getElementById("ad-hl-txt");
const oval = document.getElementById("oval-path");
const ovalLen = initStroke(oval);

function setFrame(p) {{
  const f = clamp(p, 0, 1);
  const hp = power4Out(clamp(f / 0.14, 0, 1));
  hdr.style.opacity = hp.toFixed(3);
  hdr.style.transform = `translateY(${{((1 - hp) * 20).toFixed(1)}}px)`;
  hdrRule.style.transform = `scaleX(${{expoOut(clamp((f - 0.05) / 0.2, 0, 1)).toFixed(4)}})`;

  const pp = backOut(clamp(f / 0.26, 0, 1), 1.24);
  paper.style.opacity = clamp(f / 0.12, 0, 1).toFixed(3);
  paper.style.transform = `scale(${{(0.93 + 0.07 * pp).toFixed(4)}}) rotate(${{((1 - pp) * -2.6).toFixed(2)}}deg)`;

  const wipe = expoOut(clamp((f - 0.34) / 0.26, 0, 1));
  hlBg.style.transform = `scaleX(${{wipe.toFixed(4)}})`;
  hlTxt.style.color = wipe > 0.30 ? "#FFFFFF" : "{INK}";

  drawStroke(oval, ovalLen, power4Out(clamp((f - 0.54) / 0.30, 0, 1)));
}}
{_timeline_footer_js()}
</script>
</body>
</html>"""


def build_obedience_grid_html(spec: MotionGraphicSpec) -> str:
    """40-person obedience silhouette grid (1% vs 26/40 = 65%) OR variation drop comparison bars."""
    blob = _blob(spec)
    is_bars = any(k in blob for k in ("BRIDGEPORT", "REBEL", "VARIATION", "DROP", "PROXIMITY", "COMPARE"))
    if is_bars:
        items = list(spec.items[:4])
        rows_html = []
        for idx, it in enumerate(items):
            is_hi = " is-hi" if it.accent else ""
            stamp = f'<span class="br-delta">{_esc(it.stamp_text)}</span>' if it.stamp_text else ""
            rows_html.append(
                f'<div class="br-row{is_hi}" id="br-row-{idx}">'
                f'<div class="br-meta"><div class="br-name">{_esc(it.label)}</div>'
                f'<div class="br-sub">{_esc(it.detail)}</div></div>'
                f'<div class="br-track"><div class="br-fill" id="br-fill-{idx}" '
                f'data-pct="{float(it.numeric_value):.1f}"></div>'
                f'<div class="br-ref" style="left:65%;"></div></div>'
                f'<div class="br-val-col"><span class="br-val">{_esc(it.value)}</span>{stamp}</div></div>'
            )
        return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  {_shared_graph_css()}
  .chart-card {{ position: absolute; left: 92px; right: 92px; top: 204px; bottom: 88px;
    background: #FFFFFF; border-radius: 26px; padding: 52px 58px;
    border: 1.5px solid rgba(20,22,28,0.1); box-shadow: 0 30px 64px rgba(15,16,22,0.12);
    display: flex; flex-direction: column; justify-content: space-between; }}
  .ref-legend {{ display: flex; justify-content: flex-end; gap: 22px; font-size: 13px;
    font-weight: 800; letter-spacing: 0.16em; color: #6B6E78; text-transform: uppercase; }}
  .ref-key {{ display: inline-flex; align-items: center; gap: 8px; color: {CRIMSON}; }}
  .ref-dash {{ width: 22px; height: 0; border-top: 3px dashed {CRIMSON}; }}
  .bars {{ display: flex; flex-direction: column; gap: 36px; flex: 1; justify-content: center; }}
  .br-row {{ display: grid; grid-template-columns: 440px 1fr 220px; gap: 34px; align-items: center;
    opacity: 0; transform: translateX(-26px); }}
  .br-name {{ font-size: 18px; font-weight: 900; letter-spacing: 0.12em; color: {INK};
    text-transform: uppercase; margin-bottom: 4px; }}
  .br-row.is-hi .br-name {{ color: {CRIMSON}; }}
  .br-sub {{ font-size: 16px; color: #5D616E; line-height: 1.35; }}
  .br-track {{ position: relative; height: 48px; border-radius: 10px;
    background: #ECEDE8; overflow: visible; }}
  .br-fill {{ height: 100%; width: 0%; border-radius: 10px; background: #2D313B; }}
  .br-row.is-hi .br-fill {{ background: {CRIMSON}; }}
  .br-ref {{ position: absolute; top: -18px; bottom: -18px; width: 0;
    border-left: 3px dashed rgba(201,29,43,0.72); }}
  .br-val-col {{ display: flex; flex-direction: column; align-items: flex-end; gap: 6px; }}
  .br-val {{ font-size: 46px; font-weight: 900; letter-spacing: -0.03em; line-height: 1;
    color: {INK}; font-variant-numeric: tabular-nums; }}
  .br-row.is-hi .br-val {{ color: {CRIMSON}; }}
  .br-delta {{ font-size: 12px; font-weight: 800; letter-spacing: 0.14em; padding: 4px 10px;
    border-radius: 999px; background: {INK}; color: #FFFFFF; }}
  .br-row.is-hi .br-delta {{ background: {CRIMSON}; }}
  .axis {{ display: grid; grid-template-columns: 440px 1fr 220px; gap: 34px; }}
  .ax-ticks {{ display: flex; justify-content: space-between; font-size: 13px; font-weight: 800;
    letter-spacing: 0.14em; color: #7C808C; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main">
  <div class="hdr" id="hdr">
    <div class="hdr-sub">{_esc(spec.subtitle)}</div>
    <div class="hdr-title">{_esc(spec.title)}</div>
    <div class="hdr-rule" id="hdr-rule"></div>
  </div>
  <div class="chart-card">
    <div class="ref-legend">
      <span class="ref-key"><span class="ref-dash"></span> YALE BASELINE: 65%</span>
      <span>PERCENT DELIVERING 450V</span>
    </div>
    <div class="bars">{"".join(rows_html)}</div>
    <div class="axis"><div></div>
      <div class="ax-ticks"><span>0%</span><span>25%</span><span>50%</span><span>75%</span><span>100%</span></div>
      <div></div></div>
  </div>
</div>
<script>
{_shared_eases_js()}
const hdr = document.getElementById("hdr");
const hdrRule = document.getElementById("hdr-rule");
const rows = Array.from(document.querySelectorAll(".br-row"));
const fills = rows.map((_, i) => document.getElementById("br-fill-" + i));

function setFrame(p) {{
  const f = clamp(p, 0, 1);
  const hp = power4Out(clamp(f / 0.14, 0, 1));
  hdr.style.opacity = hp.toFixed(3);
  hdr.style.transform = `translateY(${{((1 - hp) * 20).toFixed(1)}}px)`;
  hdrRule.style.transform = `scaleX(${{expoOut(clamp((f - 0.05) / 0.2, 0, 1)).toFixed(4)}})`;

  rows.forEach((r, idx) => {{
    const trig = 0.12 + idx * 0.14;
    const sp = backOut(clamp((f - trig) / 0.20, 0, 1), 1.32);
    r.style.opacity = clamp((f - trig) / 0.10, 0, 1).toFixed(3);
    r.style.transform = `translateX(${{((1 - sp) * -32).toFixed(1)}}px)`;
    const bp = expoOut(clamp((f - trig - 0.06) / 0.30, 0, 1));
    const pct = parseFloat(fills[idx].getAttribute("data-pct") || "0");
    fills[idx].style.width = (pct * bp).toFixed(1) + "%";
  }});
}}
{_timeline_footer_js()}
</script>
</body>
</html>"""

    # 40-person grid variant (s10_experts -> 1 sliver, s10_crowd_red -> 26/40 crimson).
    is_expert = any(k in blob for k in ("PSYCHIATRIST", "EXPERT", "PREDICT", "1%"))
    lit_count = 1 if is_expert else 26
    hero_pct = "<1%" if is_expert else "65%"
    hero_sub = (
        "40 psychiatrists predicted only the sadistic fringe would hit 450V."
        if is_expert
        else "26 out of 40 ordinary New Haven men flipped the final 450V switch."
    )
    figs_html = []
    for i in range(40):
        col = i % 8
        row = i // 8
        x = 68 + col * 114
        y = 58 + row * 124
        figs_html.append(
            f'<g class="fig" id="fig-{i}" transform="translate({x},{y})">'
            '<circle cx="28" cy="18" r="15" class="fig-part" />'
            '<path d="M 8 82 L 10 46 Q 10 38 28 38 Q 46 38 46 46 L 48 82 Z" class="fig-part" />'
            '</g>'
        )

    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  {_shared_graph_css()}
  .layout {{ position: absolute; left: 92px; right: 92px; top: 204px; bottom: 84px;
    display: flex; gap: 60px; align-items: center; }}
  .stat-col {{ width: 540px; flex-shrink: 0; background: {INK}; color: #FFFFFF; border-radius: 26px;
    padding: 56px 50px; border: 1.5px solid rgba(201,29,43,0.5);
    box-shadow: 0 32px 68px rgba(15,16,22,0.28); }}
  .st-kicker {{ font-size: 14px; font-weight: 800; letter-spacing: 0.22em; color: #E28890;
    text-transform: uppercase; margin-bottom: 14px; }}
  .st-big {{ font-size: 146px; font-weight: 900; letter-spacing: -0.05em; line-height: 0.92;
    color: #FFFFFF; font-variant-numeric: tabular-nums; margin-bottom: 12px; }}
  .st-frac {{ font-size: 32px; font-weight: 800; letter-spacing: 0.04em; color: {CRIMSON};
    font-variant-numeric: tabular-nums; margin-bottom: 26px; }}
  .st-det {{ font-family: "EB Garamond", "Georgia", serif; font-size: 30px; line-height: 1.36; color: #D7DAE3; }}
  .grid-card {{ flex: 1; height: 100%; background: #FFFFFF; border-radius: 26px;
    border: 1.5px solid rgba(20,22,28,0.1); box-shadow: 0 28px 60px rgba(15,16,22,0.12);
    display: flex; align-items: center; justify-content: center; padding: 24px; }}
  .grid-svg {{ width: 100%; height: 100%; }}
  .fig-part {{ fill: #D2D5DC; transition: none; }}
  .fig.is-lit .fig-part {{ fill: {CRIMSON}; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main">
  <div class="hdr" id="hdr">
    <div class="hdr-sub">{_esc(spec.subtitle)}</div>
    <div class="hdr-title">{_esc(spec.title)}</div>
    <div class="hdr-rule" id="hdr-rule"></div>
  </div>
  <div class="layout">
    <div class="stat-col" id="stat-col">
      <div class="st-kicker">{"EXPERT FORECAST" if is_expert else "OBSERVED AT 450 VOLTS"}</div>
      <div class="st-big" id="st-big">{"<1%" if is_expert else "0%"}</div>
      <div class="st-frac" id="st-frac">0 / 40 PARTICIPANTS</div>
      <div class="st-det">{_esc(hero_sub)}</div>
    </div>
    <div class="grid-card">
      <svg class="grid-svg" viewBox="0 0 980 680">{"".join(figs_html)}</svg>
    </div>
  </div>
</div>
<script>
{_shared_eases_js()}
const LIT_TARGET = {lit_count};
const IS_EXPERT = {"true" if is_expert else "false"};
const HERO_PCT = {json.dumps(hero_pct)};
const hdr = document.getElementById("hdr");
const hdrRule = document.getElementById("hdr-rule");
const statCol = document.getElementById("stat-col");
const stBig = document.getElementById("st-big");
const stFrac = document.getElementById("st-frac");
const figs = Array.from({{ length: 40 }}, (_, i) => document.getElementById("fig-" + i));

function setFrame(p) {{
  const f = clamp(p, 0, 1);
  const hp = power4Out(clamp(f / 0.14, 0, 1));
  hdr.style.opacity = hp.toFixed(3);
  hdr.style.transform = `translateY(${{((1 - hp) * 20).toFixed(1)}}px)`;
  hdrRule.style.transform = `scaleX(${{expoOut(clamp((f - 0.05) / 0.2, 0, 1)).toFixed(4)}})`;

  const sp = backOut(clamp(f / 0.22, 0, 1), 1.3);
  statCol.style.transform = `scale(${{(0.93 + 0.07 * sp).toFixed(4)}})`;

  const wave = power3InOut(clamp((f - 0.16) / 0.64, 0, 1));
  const curLit = Math.min(LIT_TARGET, Math.round(LIT_TARGET * wave));

  for (let i = 0; i < 40; i++) {{
    const baseScale = backOut(clamp((f - 0.06 - i * 0.006) / 0.18, 0, 1), 1.45);
    const col = i % 8;
    const row = Math.floor(i / 8);
    const x = 68 + col * 114;
    const y = 58 + row * 124;
    figs[i].setAttribute(
      "transform",
      `translate(${{x}},${{y}}) translate(28,42) scale(${{Math.max(0.01, baseScale).toFixed(3)}}) translate(-28,-42)`
    );
    if (i < curLit) {{
      figs[i].classList.add("is-lit");
    }} else {{
      figs[i].classList.remove("is-lit");
    }}
  }}

  if (IS_EXPERT) {{
    stBig.textContent = HERO_PCT;
    stFrac.textContent = curLit > 0 ? "< 1 / 40 PREDICTED" : "0 / 40 PREDICTED";
  }} else {{
    const pct = Math.round((curLit / 40) * 100);
    stBig.textContent = pct + "%";
    stFrac.textContent = `${{curLit}} / 40 PARTICIPANTS`;
  }}
}}
{_timeline_footer_js()}
</script>
</body>
</html>"""
