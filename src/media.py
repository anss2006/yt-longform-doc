from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Literal

import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFont

from src.schema import Beat, ClipSource

USER_AGENT = "yt-longform-doc/1.0 (https://github.com/anss2006/yt-longform-doc)"
MAX_CLIP_BYTES = 80 * 1024 * 1024  # 80 MB cap for downloaded clips

BAD_PHOTO_WORDS = (
    "icon",
    "logo",
    "coat of arms",
    "flag of",
    "locator",
    "signature",
    "watermark",
    "favicon",
    "symbol",
    "wordmark",
    "diagram",
    "chart",
    "graph",
    "map of",
)

BAD_DIAGRAM_WORDS = (
    "icon",
    "logo",
    "coat of arms",
    "flag of",
    "favicon",
    "watermark",
    "signature",
)

TECH_STOP_WORDS = {
    "the",
    "and",
    "for",
    "with",
    "from",
    "into",
    "that",
    "this",
    "old",
    "new",
    "vintage",
    "retro",
    "modern",
    "dark",
    "slow",
    "motion",
    "close",
    "wide",
    "shot",
    "view",
    "aerial",
    "cinematic",
}


@dataclass
class BeatMedia:
    kind: Literal["video", "image", "artifact"]
    path: Path
    source: str
    credit: str = ""
    has_audio: bool = False
    is_diagram: bool = False
    bg_hex: str = ""
    crop_x_pct: float = 0.5
    crop_y_pct: float = 0.36
    start_s: float = 0.0
    end_s: float | None = None
    already_trimmed: bool = False


def _http_get_json(url: str, params: dict | None = None, timeout: int = 14) -> dict:
    last_data: dict = {}
    for attempt in range(3):
        resp = requests.get(url, params=params, headers={"User-Agent": USER_AGENT}, timeout=timeout)
        if resp.status_code in {429, 502, 503, 504} and attempt < 2:
            time.sleep(1.2 * (attempt + 1))
            continue
        resp.raise_for_status()
        data = resp.json()
        err_code = str((data.get("error") or {}).get("code", ""))
        if err_code in {"cirrussearch-too-busy-error", "maxlag", "ratelimited"} and attempt < 2:
            time.sleep(1.4 * (attempt + 1))
            last_data = data
            continue
        return data
    return last_data


def sample_edge_bg_hex(image_path: Path) -> str:
    """Sample median outer-border RGB color of a diagram so contain-padding blends seamlessly."""
    try:
        with Image.open(image_path) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            arr = np.asarray(rgb, dtype=np.uint8)
            pad_x = max(2, min(16, w // 32))
            pad_y = max(2, min(16, h // 32))
            border_pixels = np.concatenate(
                [
                    arr[:pad_y, :, :].reshape(-1, 3),
                    arr[-pad_y:, :, :].reshape(-1, 3),
                    arr[:, :pad_x, :].reshape(-1, 3),
                    arr[:, -pad_x:, :].reshape(-1, 3),
                ],
                axis=0,
            )
            r, g, b = (int(np.median(border_pixels[:, c])) for c in range(3))
            return f"#{r:02X}{g:02X}{b:02X}"
    except Exception:
        return "#F7F6F2"


def _has_audio_stream(video_path: Path) -> bool:
    try:
        res = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "a:0",
                "-show_entries",
                "stream=codec_type",
                "-of",
                "csv=p=0",
                str(video_path),
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
        return "audio" in res.stdout.lower()
    except Exception:
        return False


_CF_QUOTA_EXHAUSTED = False


def reset_cf_quota_breaker() -> None:
    """Reset the per-process Cloudflare Workers AI daily-quota circuit breaker."""
    global _CF_QUOTA_EXHAUSTED
    _CF_QUOTA_EXHAUSTED = False


def _cf_flux_cache_dir() -> Path:
    custom = os.environ.get("CF_FLUX_CACHE_DIR", "").strip()
    if custom:
        return Path(custom)
    return Path.home() / ".cache" / "coreplane-flux"


def _resolve_cf_flux_steps(steps: int | None) -> int:
    if steps is not None:
        return max(1, min(8, int(steps)))
    raw = os.environ.get("CF_FLUX_STEPS", "4").strip()
    try:
        return max(1, min(8, int(raw)))
    except ValueError:
        return 4


def _is_cf_daily_quota_error(status_code: int, body: str) -> bool:
    if status_code != 429:
        return False
    low = (body or "").lower()
    return (
        "daily free allocation" in low
        or "10,000 neurons" in low
        or ("neurons" in low and ("upgrade" in low or "used up" in low or "quota" in low))
    )


def generate_cloudflare_flux_image(
    prompt: str,
    out_path: Path,
    steps: int | None = None,
    timeout: int = 45,
) -> bool:
    """Generate a watermark-free 1024x1024 image via Cloudflare Workers AI FLUX-1-schnell.

    Uses a persistent prompt-hash disk cache (~/.cache/coreplane-flux or CF_FLUX_CACHE_DIR),
    defaults to 4 steps (CF_FLUX_STEPS override), and trips a circuit breaker on daily-quota
    HTTP 429 responses so reruns never hammer exhausted free-tier quota.
    """
    global _CF_QUOTA_EXHAUSTED
    clean_prompt = prompt.strip()
    if not clean_prompt:
        return False

    if len(clean_prompt) >= 24 and "no text" not in clean_prompt.lower():
        clean_prompt = (
            f"{clean_prompt}, strictly no text, no letters, no words, no numbers, no labels, no signage"
        )

    eff_steps = _resolve_cf_flux_steps(steps)
    cache_key = hashlib.sha256(f"{eff_steps}:{clean_prompt}".encode()).hexdigest()[:24]
    cache_file = _cf_flux_cache_dir() / f"{cache_key}.jpg"
    if cache_file.exists() and cache_file.stat().st_size > 10_000:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(cache_file, out_path)
        print(f"[media] Cloudflare FLUX cache hit {out_path.name} ({cache_key[:8]})", flush=True)
        return True

    if _CF_QUOTA_EXHAUSTED:
        return False

    account_id = os.environ.get("CF_ACCOUNT_ID", "").strip()
    api_token = os.environ.get("CF_API_TOKEN", "").strip()
    if not account_id or not api_token:
        return False

    url = (
        f"https://api.cloudflare.com/client/v4/accounts/{account_id}"
        "/ai/run/@cf/black-forest-labs/flux-1-schnell"
    )
    headers = {
        "Authorization": f"Bearer {api_token}",
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
    }
    payload = {
        "prompt": clean_prompt,
        "steps": eff_steps,
    }

    for attempt in range(2):
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
            if _is_cf_daily_quota_error(resp.status_code, resp.text):
                _CF_QUOTA_EXHAUSTED = True
                print(
                    "[media] Cloudflare Workers AI daily quota exhausted — "
                    "skipping remaining FLUX calls for this run.",
                    flush=True,
                )
                return False
            if resp.status_code in {429, 502, 503, 504} and attempt == 0:
                time.sleep(2.0)
                continue
            if resp.status_code != 200:
                print(
                    f"[media] Cloudflare FLUX HTTP {resp.status_code}: {resp.text[:160]}",
                    flush=True,
                )
                return False

            ctype = (resp.headers.get("content-type") or "").lower()
            raw_bytes: bytes | None = None
            if "application/json" in ctype:
                data = resp.json()
                b64_img = (data.get("result") or {}).get("image") or data.get("image") or ""
                if b64_img:
                    raw_bytes = base64.b64decode(b64_img)
            else:
                raw_bytes = resp.content

            if not raw_bytes or len(raw_bytes) < 10_000:
                return False

            im = Image.open(BytesIO(raw_bytes))
            im.load()
            rgb = im.convert("RGB")
            out_path.parent.mkdir(parents=True, exist_ok=True)
            rgb.save(out_path, format="JPEG", quality=93)
            try:
                cache_file.parent.mkdir(parents=True, exist_ok=True)
                tmp_cache = cache_file.with_suffix(".tmp")
                shutil.copy2(out_path, tmp_cache)
                tmp_cache.replace(cache_file)
            except Exception:
                pass
            print(
                f"[media] Cloudflare FLUX generated {out_path.name} "
                f"({rgb.size[0]}x{rgb.size[1]}, steps={eff_steps})",
                flush=True,
            )
            return True
        except Exception as exc:
            if attempt == 0:
                time.sleep(1.5)
                continue
            print(f"[media] Cloudflare FLUX failed ({exc})", flush=True)
    return False


def _download_valid_image(url: str, out_path: Path, is_diagram: bool = False, timeout: int = 20) -> bool:
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
        resp.raise_for_status()
        if len(resp.content) < 8_000:
            return False
        im = Image.open(BytesIO(resp.content))
        im.load()
        w, h = im.size
        min_w = 500 if is_diagram else 640
        min_h = 300 if is_diagram else 360
        if w < min_w or h < min_h:
            return False
        if im.mode in {"RGBA", "LA", "P"}:
            rgba = im.convert("RGBA")
            bg_col = (247, 246, 242, 255) if is_diagram else (14, 16, 20, 255)
            base = Image.new("RGBA", rgba.size, bg_col)
            rgb = Image.alpha_composite(base, rgba).convert("RGB")
        else:
            rgb = im.convert("RGB")
        max_dim = 2200
        if max(w, h) > max_dim:
            rgb.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        if is_diagram:
            out_path = out_path.with_suffix(".png")
            rgb.save(out_path, format="PNG")
        else:
            rgb.save(out_path, format="JPEG", quality=93)
        return True
    except Exception:
        return False


def _stream_download_video(url: str, out_path: Path, timeout: int = 45) -> bool:
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = out_path.with_suffix(out_path.suffix + ".tmp")
        with requests.get(url, headers={"User-Agent": USER_AGENT}, stream=True, timeout=(10, timeout)) as resp:
            resp.raise_for_status()
            written = 0
            with tmp.open("wb") as f:
                for chunk in resp.iter_content(chunk_size=128 * 1024):
                    if not chunk:
                        continue
                    written += len(chunk)
                    if written > MAX_CLIP_BYTES:
                        tmp.unlink(missing_ok=True)
                        return False
                    f.write(chunk)
        if written < 50_000:
            tmp.unlink(missing_ok=True)
            return False
        tmp.replace(out_path)
        return True
    except Exception:
        return False


def _search_wikipedia_pageimage(
    title_query: str,
    out_path: Path,
    used_urls: set[str],
    is_diagram: bool = False,
    allow_reuse: bool = False,
) -> BeatMedia | None:
    if not title_query:
        return None
    try:
        resp = _http_get_json(
            "https://en.wikipedia.org/w/api.php",
            {
                "action": "query",
                "format": "json",
                "titles": title_query,
                "redirects": 1,
                "prop": "pageimages",
                "piprop": "thumbnail|original",
                "pithumbsize": 1920,
            },
        )
        for pg in (resp.get("query", {}) or {}).get("pages", {}).values():
            img = pg.get("thumbnail") or pg.get("original") or {}
            url = str(img.get("source", ""))
            if not url or (url in used_urls and not allow_reuse):
                continue
            low_url = url.lower()
            if (not is_diagram) and (".svg" in low_url or any(b in low_url for b in BAD_PHOTO_WORDS)):
                continue
            target = out_path.with_suffix(".png" if is_diagram else ".jpg")
            if _download_valid_image(url, target, is_diagram=is_diagram):
                used_urls.add(url)
                return BeatMedia(
                    kind="image",
                    path=target,
                    source="Wikipedia",
                    credit=str(pg.get("title", "")),
                    is_diagram=is_diagram,
                    bg_hex=sample_edge_bg_hex(target) if is_diagram else "",
                    crop_y_pct=0.26,
                )
    except Exception as exc:
        print(f"[media] Wikipedia pageimage error for '{title_query}': {exc}", flush=True)
    return None


def _wiki_result_is_relevant(title: str, shortdesc: str, q_tokens: list[str]) -> bool:
    """Require strict multi-token relevance and reject unrelated entertainment/food venues."""
    bad_desc = (
        "youtuber",
        "food hall",
        "restaurant",
        "singer",
        "actor",
        "actress",
        "rapper",
        "musician",
        "footballer",
        "basketball",
        "album",
        "song by",
        "film",
        "novel",
        "television series",
        "video game",
        "disambiguation",
    )
    desc_low = shortdesc.lower()
    if any(b in desc_low for b in bad_desc):
        return False
    if not q_tokens:
        return True
    haystack = f"{title} {shortdesc}".lower()
    hits = sum(1 for tok in q_tokens if tok in haystack)
    required = min(2, len(q_tokens))
    return hits >= required


def _search_wikipedia_images(
    query: str,
    out_path: Path,
    used_urls: set[str],
    is_diagram: bool = False,
) -> BeatMedia | None:
    if not query:
        return None
    q_tokens = [
        tok
        for tok in "".join(c if c.isalnum() else " " for c in query.lower()).split()
        if len(tok) >= 3 and tok not in TECH_STOP_WORDS and tok not in {"portrait", "night", "lights", "hall"}
    ]
    try:
        resp = _http_get_json(
            "https://en.wikipedia.org/w/api.php",
            {
                "action": "query",
                "format": "json",
                "generator": "search",
                "gsrsearch": query,
                "gsrlimit": 10,
                "prop": "pageimages|pageprops",
                "ppprop": "wikibase-shortdesc",
                "piprop": "thumbnail",
                "pithumbsize": 1920,
            },
        )
        pages = sorted((resp.get("query", {}) or {}).get("pages", {}).values(), key=lambda x: x.get("index", 99))
        for pg in pages:
            title = str(pg.get("title", ""))
            desc = str((pg.get("pageprops") or {}).get("wikibase-shortdesc", ""))
            if not _wiki_result_is_relevant(title, desc, q_tokens):
                continue
            img = pg.get("thumbnail") or {}
            url = str(img.get("source", ""))
            if not url or url in used_urls:
                continue
            low = url.lower()
            if (not is_diagram) and (".svg" in low or any(b in low for b in BAD_PHOTO_WORDS)):
                continue
            w = int(img.get("width", 0))
            h = int(img.get("height", 0))
            if w and h:
                ratio = w / float(max(1, h))
                if ratio < (0.45 if is_diagram else 0.55) or ratio > 2.8:
                    continue
            target = out_path.with_suffix(".png" if is_diagram else ".jpg")
            if _download_valid_image(url, target, is_diagram=is_diagram):
                used_urls.add(url)
                return BeatMedia(
                    kind="image",
                    path=target,
                    source="Wikipedia",
                    credit=title,
                    is_diagram=is_diagram,
                    bg_hex=sample_edge_bg_hex(target) if is_diagram else "",
                    crop_y_pct=0.28,
                )
    except Exception as exc:
        print(f"[media] Wikipedia search error for '{query}': {exc}", flush=True)
    return None


def _search_wikimedia_commons(
    query: str,
    out_path: Path,
    used_urls: set[str],
    is_diagram: bool = False,
    prefer_portrait: bool = False,
) -> BeatMedia | None:
    if not query:
        return None
    bad_words = BAD_DIAGRAM_WORDS if is_diagram else BAD_PHOTO_WORDS
    try:
        time.sleep(0.35)
        search = _http_get_json(
            "https://commons.wikimedia.org/w/api.php",
            {
                "action": "query",
                "format": "json",
                "list": "search",
                "srsearch": query,
                "srnamespace": 6,
                "srlimit": 18,
            },
        )
        q_tokens = [
            tok
            for tok in "".join(c if c.isalnum() else " " for c in query.lower()).split()
            if len(tok) >= 3 and tok not in TECH_STOP_WORDS and tok not in {"portrait", "photo", "image"}
        ]
        titles = [str(item.get("title", "")) for item in search.get("query", {}).get("search", [])]
        exts = (".jpg", ".jpeg", ".png", ".svg") if is_diagram else (".jpg", ".jpeg", ".png")
        titles = [t for t in titles if t and t.lower().endswith(exts)]
        titles = [t for t in titles if not any(b in t.lower() for b in bad_words)]
        if not is_diagram and q_tokens:
            titles = [t for t in titles if _wiki_result_is_relevant(t.replace("File:", ""), "", q_tokens)]
        if not titles:
            return None

        time.sleep(0.25)
        info = _http_get_json(
            "https://commons.wikimedia.org/w/api.php",
            {
                "action": "query",
                "format": "json",
                "titles": "|".join(titles[:12]),
                "prop": "imageinfo",
                "iiprop": "url|size|mime|extmetadata",
                "iiurlwidth": 1920,
            },
        )
        pages = list((info.get("query", {}) or {}).get("pages", {}).values())
        candidates = []
        for pg in pages:
            ii_list = pg.get("imageinfo") or []
            if not ii_list:
                continue
            ii = ii_list[0]
            mime = str(ii.get("mime", ""))
            allowed_mimes = {"image/jpeg", "image/png", "image/svg+xml"} if is_diagram else {"image/jpeg", "image/png"}
            w, h = int(ii.get("width", 0)), int(ii.get("height", 0))
            if mime not in allowed_mimes or (mime != "image/svg+xml" and (w < 640 or h < 360)):
                continue
            ratio = (w / float(max(1, h))) if h else 1.5
            if ratio < 0.45 or ratio > 2.8:
                continue
            img_url = str(ii.get("thumburl") or ii.get("url") or "")
            if not img_url or img_url in used_urls:
                continue
            # Prefer horizontal 16:9-friendly photos for widescreen documentary frames!
            if is_diagram:
                score = 2.0 if 1.1 <= ratio <= 2.1 else 1.0
            elif prefer_portrait:
                score = 2.4 if 1.2 <= ratio <= 1.9 else (1.5 if 0.85 <= ratio < 1.2 else 0.7)
            else:
                score = 2.8 if 1.35 <= ratio <= 1.95 else (1.6 if 1.0 <= ratio < 1.35 else 0.5)
            score += min(1.0, (w * h) / 2_500_000.0)
            lic = str((ii.get("extmetadata") or {}).get("LicenseShortName", {}).get("value", "CC"))
            candidates.append((score, img_url, str(ii.get("url") or ""), str(pg.get("title", "")), lic))

        candidates.sort(key=lambda x: x[0], reverse=True)
        target = out_path.with_suffix(".png" if is_diagram else ".jpg")
        for _score, img_url, orig_url, title, lic in candidates[:5]:
            if _download_valid_image(img_url, target, is_diagram=is_diagram):
                used_urls.add(img_url)
                return BeatMedia(
                    kind="image",
                    path=target,
                    source="Wikimedia Commons",
                    credit=f"{title.replace('File:', '')} ({lic})",
                    is_diagram=is_diagram,
                    bg_hex=sample_edge_bg_hex(target) if is_diagram else "",
                    crop_y_pct=0.28 if prefer_portrait else 0.40,
                )
            if (
                orig_url
                and orig_url != img_url
                and not orig_url.lower().endswith(".svg")
                and _download_valid_image(orig_url, target, is_diagram=is_diagram)
            ):
                used_urls.add(orig_url)
                return BeatMedia(
                    kind="image",
                    path=target,
                    source="Wikimedia Commons",
                    credit=f"{title.replace('File:', '')} ({lic})",
                    is_diagram=is_diagram,
                    bg_hex=sample_edge_bg_hex(target) if is_diagram else "",
                    crop_y_pct=0.28 if prefer_portrait else 0.40,
                )
    except Exception as exc:
        print(f"[media] Wikimedia lookup error for '{query}': {exc}", flush=True)
    return None


def _search_wikimedia_commons_video(query: str, out_path: Path, used_urls: set[str]) -> BeatMedia | None:
    """Search Wikimedia Commons for CC/public-domain conference, talk, or archival videos."""
    if not query:
        return None
    try:
        search = _http_get_json(
            "https://commons.wikimedia.org/w/api.php",
            {
                "action": "query",
                "format": "json",
                "list": "search",
                "srsearch": f"{query} filetype:video",
                "srnamespace": 6,
                "srlimit": 8,
            },
        )
        q_tokens = [
            tok
            for tok in "".join(c if c.isalnum() else " " for c in query.lower()).split()
            if len(tok) >= 3 and tok not in TECH_STOP_WORDS and tok not in {"night", "lights", "hall"}
        ]
        titles = [str(item.get("title", "")) for item in search.get("query", {}).get("search", [])]
        titles = [
            t
            for t in titles
            if t.lower().endswith((".webm", ".mp4", ".ogv"))
            and _wiki_result_is_relevant(t.replace("File:", ""), "", q_tokens)
        ]
        if not titles:
            return None
        info = _http_get_json(
            "https://commons.wikimedia.org/w/api.php",
            {
                "action": "query",
                "format": "json",
                "titles": "|".join(titles[:6]),
                "prop": "imageinfo",
                "iiprop": "url|size|mime|extmetadata",
            },
        )
        for pg in (info.get("query", {}) or {}).get("pages", {}).values():
            ii = (pg.get("imageinfo") or [{}])[0]
            url = str(ii.get("url", ""))
            size = int(ii.get("size", 0))
            if not url or url in used_urls or size <= 0 or size > MAX_CLIP_BYTES:
                continue
            ext = Path(url.split("?")[0]).suffix or ".webm"
            dest = out_path.with_suffix(ext)
            if _stream_download_video(url, dest):
                used_urls.add(url)
                lic = str((ii.get("extmetadata") or {}).get("LicenseShortName", {}).get("value", "CC"))
                title = str(pg.get("title", "")).replace("File:", "")
                return BeatMedia(
                    kind="video",
                    path=dest,
                    source="Wikimedia Commons",
                    credit=f"{title} ({lic})",
                    has_audio=_has_audio_stream(dest),
                )
    except Exception as exc:
        print(f"[media] Wikimedia video error for '{query}': {exc}", flush=True)
    return None


def _search_internet_archive_video(query: str, out_path: Path, used_urls: set[str]) -> BeatMedia | None:
    """Search Internet Archive (archive.org) for direct MP4 talks, demos, and archival footage."""
    if not query:
        return None
    try:
        search = _http_get_json(
            "https://archive.org/advancedsearch.php",
            {
                "q": f'({query}) AND mediatype:movies',
                "fl[]": ["identifier", "title"],
                "rows": 6,
                "output": "json",
            },
            timeout=16,
        )
        docs = (search.get("response") or {}).get("docs") or []
        for doc in docs:
            ident = str(doc.get("identifier", "")).strip()
            if not ident or ident in used_urls:
                continue
            meta = _http_get_json(f"https://archive.org/metadata/{ident}", timeout=16)
            files = meta.get("files") or []
            mp4s = [
                f
                for f in files
                if str(f.get("name", "")).lower().endswith(".mp4")
                and 100_000 < int(f.get("size") or 0) <= MAX_CLIP_BYTES
            ]
            if not mp4s:
                continue
            mp4s.sort(key=lambda f: int(f.get("size") or 0))
            chosen = mp4s[-1]
            url = f"https://archive.org/download/{ident}/{chosen['name']}"
            if url in used_urls:
                continue
            dest = out_path.with_suffix(".mp4")
            if _stream_download_video(url, dest):
                used_urls.add(ident)
                used_urls.add(url)
                return BeatMedia(
                    kind="video",
                    path=dest,
                    source="Internet Archive",
                    credit=str(doc.get("title", ident))[:80],
                    has_audio=_has_audio_stream(dest),
                )
    except Exception as exc:
        print(f"[media] Internet Archive lookup error for '{query}': {exc}", flush=True)
    return None


def _video_has_solid_border(video_path: Path) -> bool:
    try:
        res = subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-ss",
                "0.5",
                "-i",
                str(video_path),
                "-frames:v",
                "1",
                "-vf",
                "scale=64:36",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgb24",
                "-",
            ],
            check=True,
            capture_output=True,
            timeout=10,
        )
        if len(res.stdout) != 64 * 36 * 3:
            return False
        arr = np.frombuffer(res.stdout, dtype=np.uint8).reshape(36, 64, 3).astype(np.float32)
        luma = arr.mean(axis=2)
        for strip in (luma[:, :3], luma[:, -3:], luma[:2, :], luma[-2:, :]):
            if strip.std() < 6.0 and (strip.mean() > 235.0 or strip.mean() < 10.0):
                return True
        return False
    except Exception:
        return False


def _extract_frame_rgb(video_path: Path, ts: float, w: int = 320, h: int = 180) -> np.ndarray | None:
    vf = f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black"
    try:
        res = subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-ss",
                f"{max(0.0, ts):.2f}",
                "-i",
                str(video_path),
                "-frames:v",
                "1",
                "-vf",
                vf,
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgb24",
                "-",
            ],
            check=True,
            capture_output=True,
            timeout=10,
        )
        if len(res.stdout) != w * h * 3:
            return None
        return np.frombuffer(res.stdout, dtype=np.uint8).reshape(h, w, 3)
    except Exception:
        return None


def _build_contact_sheet(candidates: list[dict], out_jpg: Path) -> Path | None:
    tile_w, tile_h, hdr_h, pad = 320, 180, 26, 10
    sheet_w = pad + (tile_w + pad) * 2
    row_h = hdr_h + tile_h + pad
    sheet = Image.new("RGB", (sheet_w, pad + row_h * len(candidates)), (18, 20, 24))
    d = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.load_default(size=14)
    except TypeError:
        font = ImageFont.load_default()
    drawn = False
    for idx, c in enumerate(candidates):
        ry = pad + idx * row_h
        d.text(
            (pad + 2, ry + 4),
            f"#{idx} {c['w']}x{c['h']} {c['dur']}s | {c['tags'][:48]}",
            font=font,
            fill=(235, 225, 195),
        )
        for col, arr in enumerate(c["frames"][:2]):
            if arr is None:
                continue
            sheet.paste(Image.fromarray(arr, mode="RGB"), (pad + col * (tile_w + pad), ry + hdr_h))
            drawn = True
    if not drawn:
        return None
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_jpg, format="JPEG", quality=86)
    return out_jpg


def _pick_doc_clip_with_gemini(candidates: list[dict], sheet_path: Path, query: str, visual_goal: str) -> int | None:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or len(candidates) <= 1 or not sheet_path.exists():
        return None
    try:
        from google import genai

        image_b64 = base64.b64encode(sheet_path.read_bytes()).decode("utf-8")
        goal = visual_goal.strip() or query
        prompt = (
            "You are a documentary film editor selecting the single best horizontal 16:9 B-roll clip.\n"
            f'Query: "{query}"\nVisual goal: "{goal}"\n'
            "Each row (#0, #1, ...) shows 2 frames from the same clip.\n"
            "Pick the most grounded, authentic, cinematic, non-cheesy shot matching the documentary line.\n"
            "Reject neon cyber-slop, CGI holograms, watermarks, borders, and irrelevant footage.\n"
            'Reply with ONLY JSON: {"best_index": <int>, "reason": "<under 15 words>"}'
        )
        client = genai.Client(api_key=api_key, http_options={"timeout": 30_000})
        primary = os.getenv("CLIP_JUDGE_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
        for model in [primary, *(["gemini-4-hydrogen"] if primary != "gemini-4-hydrogen" else [])]:
            try:
                think_lvl = "low" if "gemini-4" in model else "minimal"
                inter = client.interactions.create(
                    model=model,
                    input=[
                        {"type": "text", "text": prompt},
                        {"type": "image", "data": image_b64, "mime_type": "image/jpeg"},
                    ],
                    generation_config={"thinking_level": think_lvl},
                )
                raw = (inter.output_text or "").strip()
                m = re.search(r"\{.*\}", raw, re.DOTALL)
                if m:
                    idx = int(json.loads(m.group(0))["best_index"])
                    if 0 <= idx < len(candidates):
                        return idx
            except Exception as exc:
                print(f"[media:judge] {model} skipped ({exc})", flush=True)
    except Exception:
        return None
    return None


def _search_pexels_video(query: str, out_path: Path, used_urls: set[str]) -> BeatMedia | None:
    api_key = os.getenv("PEXELS_API_KEY", "").strip()
    if not api_key or not query:
        return None
    try:
        resp = requests.get(
            "https://api.pexels.com/videos/search",
            headers={"Authorization": api_key, "User-Agent": USER_AGENT},
            params={"query": query, "orientation": "landscape", "per_page": 6},
            timeout=14,
        )
        resp.raise_for_status()
        for vid in resp.json().get("videos", []):
            page_url = str(vid.get("url", ""))
            if page_url in used_urls:
                continue
            files = sorted(
                (vf for vf in vid.get("video_files", []) if vf.get("file_type") == "video/mp4"),
                key=lambda x: abs(int(x.get("width", 0)) - 1920),
            )
            for vf in files:
                link = str(vf.get("link", ""))
                w, h = int(vf.get("width", 0)), int(vf.get("height", 0))
                if not link or link in used_urls or w < 1280 or w < h:
                    continue
                if _stream_download_video(link, out_path):
                    used_urls.add(page_url)
                    used_urls.add(link)
                    author = str((vid.get("user") or {}).get("name", "Pexels"))
                    return BeatMedia(kind="video", path=out_path, source="Pexels", credit=author)
    except Exception as exc:
        print(f"[media] Pexels video error for '{query}': {exc}", flush=True)
    return None


def _probe_pixabay_candidate(idx: int, cand: dict, probe_dir: Path) -> dict | None:
    probe_mp4 = probe_dir / f"p{idx}.mp4"
    if not _stream_download_video(cand["preview_url"], probe_mp4, timeout=20):
        return None
    if _video_has_solid_border(probe_mp4):
        return None
    dur = max(1.0, float(cand["dur"]))
    fa = _extract_frame_rgb(probe_mp4, min(0.5, dur * 0.2))
    fb = _extract_frame_rgb(probe_mp4, min(max(1.0, dur * 0.6), max(0.5, dur - 0.3)))
    if fa is None and fb is None:
        return None
    return {**cand, "frames": [fa, fb], "probe_mp4": probe_mp4}


def _search_pixabay_video_directed(
    queries: list[str],
    out_path: Path,
    used_urls: set[str],
    visual_goal: str = "",
    used_authors: set[str] | None = None,
) -> BeatMedia | None:
    api_key = os.getenv("PIXABAY_API_KEY", "").strip()
    if not api_key or not queries:
        return None
    authors = used_authors if used_authors is not None else set()
    seen_pages: set[str] = set()
    pooled: list[dict] = []
    for q_rank, query in enumerate(queries[:3]):
        if not query:
            continue
        q_tokens = [t for t in query.lower().split() if len(t) >= 3 and t not in TECH_STOP_WORDS]
        try:
            resp = requests.get(
                "https://pixabay.com/api/videos/",
                params={"key": api_key, "q": query[:100], "video_type": "film", "safesearch": "true", "per_page": 20},
                headers={"User-Agent": USER_AGENT},
                timeout=14,
            )
            resp.raise_for_status()
            hits = resp.json().get("hits", [])
        except Exception as exc:
            print(f"[media:pixabay] lookup error for '{query}': {exc}", flush=True)
            continue

        for hit in hits:
            page_url = str(hit.get("pageURL", ""))
            author = str(hit.get("user", "Pixabay")).strip()
            if not page_url or page_url in used_urls or page_url in seen_pages:
                continue
            if author and author.lower() in authors:
                continue
            dur = int(hit.get("duration", 0))
            if dur < 4 or dur > 90:
                continue
            videos = hit.get("videos") or {}
            best = None
            for key in ("large", "medium"):
                cand = videos.get(key) or {}
                cw, ch = int(cand.get("width", 0)), int(cand.get("height", 0))
                if cand.get("url") and cw >= 1280 and cw >= ch:
                    best = cand
                    break
            if not best:
                continue
            tags_low = str(hit.get("tags", "")).lower()
            score = sum(1.3 for tok in q_tokens if tok in tags_low) - q_rank * 0.2
            score += min(1.0, int(best.get("width", 0)) / 1920.0)
            preview = videos.get("tiny") or videos.get("small") or best
            seen_pages.add(page_url)
            pooled.append(
                {
                    "score": score,
                    "link": str(best["url"]),
                    "preview_url": str(preview.get("url") or best["url"]),
                    "page_url": page_url,
                    "author": author,
                    "w": int(best.get("width", 0)),
                    "h": int(best.get("height", 0)),
                    "dur": dur,
                    "tags": tags_low,
                    "query": query,
                }
            )

    if not pooled:
        return None
    pooled.sort(key=lambda x: x["score"], reverse=True)
    top = pooled[:5]
    probe_dir = out_path.parent / f"_probe_{out_path.stem}"
    try:
        probe_dir.mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(max_workers=min(5, len(top))) as pool:
            valid = [
                c
                for c in pool.map(lambda p: _probe_pixabay_candidate(p[0], p[1], probe_dir), enumerate(top))
                if c
            ]
        if not valid:
            return None
        chosen_idx = 0
        if len(valid) > 1 and os.getenv("GEMINI_API_KEY", "").strip():
            sheet = _build_contact_sheet(valid, probe_dir / "sheet.jpg")
            if sheet:
                picked = _pick_doc_clip_with_gemini(valid, sheet, queries[0], visual_goal)
                if picked is not None:
                    chosen_idx = picked
        pick = valid[chosen_idx]
        if _stream_download_video(pick["link"], out_path):
            used_urls.add(pick["page_url"])
            used_urls.add(pick["link"])
            if pick["author"]:
                authors.add(pick["author"].lower())
            return BeatMedia(kind="video", path=out_path, source="Pixabay", credit=pick["author"])
    finally:
        shutil.rmtree(probe_dir, ignore_errors=True)
    return None


def _search_pixabay_photo(query: str, out_path: Path, used_urls: set[str]) -> BeatMedia | None:
    api_key = os.getenv("PIXABAY_API_KEY", "").strip()
    if not api_key or not query:
        return None
    try:
        resp = requests.get(
            "https://pixabay.com/api/",
            params={
                "key": api_key,
                "q": query[:100],
                "image_type": "photo",
                "orientation": "horizontal",
                "safesearch": "true",
                "per_page": 8,
            },
            headers={"User-Agent": USER_AGENT},
            timeout=14,
        )
        resp.raise_for_status()
        for hit in resp.json().get("hits", []):
            url = str(hit.get("largeImageURL") or "")
            if not url or url in used_urls:
                continue
            if _download_valid_image(url, out_path):
                used_urls.add(url)
                return BeatMedia(kind="image", path=out_path, source="Pixabay", credit=str(hit.get("user", "Pixabay")))
    except Exception:
        return None
    return None


def _range_extract_remote_video(
    url: str,
    out_path: Path,
    start_s: float = 0.0,
    end_s: float | None = None,
    timeout: int = 45,
) -> bool:
    """Pull only a short [start_s, end_s] slice from a CC/PD remote video via FFmpeg HTTP range requests."""
    if end_s is None or end_s <= start_s or (end_s - start_s) > 45.0:
        return False
    dur = end_s - start_s
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(".range.mp4")
    cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-user_agent",
        USER_AGENT,
        "-ss",
        f"{start_s:.3f}",
        "-i",
        url,
        "-t",
        f"{dur:.3f}",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "20",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-ar",
        "48000",
        "-ac",
        "2",
        str(tmp),
    ]
    try:
        subprocess.run(cmd, check=True, timeout=timeout)
        if tmp.exists() and tmp.stat().st_size > 20_000:
            tmp.replace(out_path)
            return True
    except Exception as exc:
        print(f"[media] Remote range-seek clip skipped ({exc})", flush=True)
    tmp.unlink(missing_ok=True)
    return False


def _resolve_clip_source(clip: ClipSource | None, out_stem: Path, used_urls: set[str]) -> BeatMedia | None:
    if clip is None:
        return None
    if clip.local_path:
        lp = Path(clip.local_path)
        if lp.exists() and lp.is_file():
            return BeatMedia(
                kind="video",
                path=lp,
                source="Local Clip",
                credit=lp.name,
                has_audio=_has_audio_stream(lp),
                start_s=clip.start_s,
                end_s=clip.end_s,
            )
    if clip.direct_url:
        if clip.end_s is not None and clip.end_s > clip.start_s and (clip.end_s - clip.start_s) <= 45.0:
            dest = out_stem.with_suffix(".mp4")
            if _range_extract_remote_video(clip.direct_url, dest, start_s=clip.start_s, end_s=clip.end_s):
                used_urls.add(f"{clip.direct_url}@{clip.start_s:.1f}-{clip.end_s:.1f}")
                return BeatMedia(
                    kind="video",
                    path=dest,
                    source="Direct Range Clip",
                    credit=clip.direct_url[:64],
                    has_audio=_has_audio_stream(dest),
                    start_s=0.0,
                    end_s=clip.end_s - clip.start_s,
                    already_trimmed=True,
                )
        ext = Path(clip.direct_url.split("?")[0]).suffix or ".mp4"
        dest = out_stem.with_suffix(ext)
        if _stream_download_video(clip.direct_url, dest):
            used_urls.add(clip.direct_url)
            return BeatMedia(
                kind="video",
                path=dest,
                source="Direct Clip",
                credit=clip.direct_url[:64],
                has_audio=_has_audio_stream(dest),
                start_s=clip.start_s,
                end_s=clip.end_s,
            )
    if clip.archive_query:
        ia = _search_internet_archive_video(clip.archive_query, out_stem.with_suffix(".mp4"), used_urls)
        if ia is not None:
            ia.start_s = clip.start_s
            ia.end_s = clip.end_s
            return ia
        wm = _search_wikimedia_commons_video(clip.archive_query, out_stem.with_suffix(".webm"), used_urls)
        if wm is not None:
            wm.start_s = clip.start_s
            wm.end_s = clip.end_s
            return wm
    return None


def fetch_shot_media(
    shot,
    out_stem: Path,
    used_urls: set[str],
    used_authors: set[str] | None = None,
    url_cache: dict[str, Path] | None = None,
) -> BeatMedia | None:
    """Resolve the best authentic 16:9 asset for a single editorial Shot (zero random award-photo leaks)."""
    if shot.kind in {"text_document", "terminal_snippet", "editorial_stat", "motion_graphic"}:
        return BeatMedia(kind="artifact", path=out_stem, source="Editorial Artifact", credit=shot.attribution)

    is_diagram = shot.kind == "diagram"
    queries = [q for q in shot.media_queries if q.strip()]
    authors = used_authors if used_authors is not None else set()
    cache = url_cache if url_cache is not None else {}

    # 0) Bespoke theme-locked Cloudflare FLUX scene (100% watermark-free, never overridden by stock video)
    ai_prompt = getattr(shot, "ai_image_prompt", "") or ""
    if ai_prompt.strip():
        cache_key = f"cf_flux::{ai_prompt.strip()}"
        cached = cache.get(cache_key)
        if cached is not None and cached.exists():
            return BeatMedia(
                kind="image",
                path=cached,
                source="Cloudflare FLUX (Cached)",
                credit=shot.attribution or "AI Reconstruction (FLUX)",
                is_diagram=False,
                crop_x_pct=shot.crop_x_pct,
                crop_y_pct=shot.crop_y_pct,
            )
        target = out_stem.with_suffix(".jpg")
        if generate_cloudflare_flux_image(ai_prompt, target):
            cache[cache_key] = target
            return BeatMedia(
                kind="image",
                path=target,
                source="Cloudflare FLUX",
                credit=shot.attribution or "AI Reconstruction (FLUX)",
                is_diagram=False,
                crop_x_pct=shot.crop_x_pct,
                crop_y_pct=shot.crop_y_pct,
            )

    # 1) Real video clips for interview_clip and broll_video
    if shot.kind == "interview_clip":
        clip_media = _resolve_clip_source(shot.clip, out_stem, used_urls)
        if clip_media is not None:
            return clip_media

    if shot.kind == "broll_video":
        clip_media = _resolve_clip_source(shot.clip, out_stem, used_urls)
        if clip_media is not None:
            return clip_media
        for q in queries:
            pv = _search_pexels_video(q, out_stem.with_suffix(".mp4"), used_urls)
            if pv is not None:
                return pv
        px = _search_pixabay_video_directed(
            queries,
            out_stem.with_suffix(".mp4"),
            used_urls,
            shot.visual_goal,
            used_authors=authors,
        )
        if px is not None:
            return px
        if not shot.direct_image_url:
            for q in queries:
                wv = _search_wikimedia_commons_video(q, out_stem.with_suffix(".webm"), used_urls)
                if wv is not None:
                    return wv
        if not shot.direct_image_url and not shot.wiki_page:
            return None

    # 2) Direct verified image/diagram URL (supports intentional wide->tight reframes via url_cache)
    if shot.direct_image_url:
        cached = cache.get(shot.direct_image_url)
        if cached is not None and cached.exists():
            return BeatMedia(
                kind="image",
                path=cached,
                source="Direct Image (Reframe)",
                credit=shot.attribution,
                is_diagram=is_diagram,
                bg_hex=shot.diagram_bg or (sample_edge_bg_hex(cached) if is_diagram else ""),
                crop_x_pct=shot.crop_x_pct,
                crop_y_pct=shot.crop_y_pct,
            )
        target = out_stem.with_suffix(".png" if is_diagram else ".jpg")
        if _download_valid_image(shot.direct_image_url, target, is_diagram=is_diagram):
            used_urls.add(shot.direct_image_url)
            cache[shot.direct_image_url] = target
            return BeatMedia(
                kind="image",
                path=target,
                source="Direct Image",
                credit=shot.attribution or shot.direct_image_url[:60],
                is_diagram=is_diagram,
                bg_hex=shot.diagram_bg or (sample_edge_bg_hex(target) if is_diagram else ""),
                crop_x_pct=shot.crop_x_pct,
                crop_y_pct=shot.crop_y_pct,
            )

    # 3) Diagram search prefers Wikimedia Commons schematics & open figures
    if is_diagram:
        for q in queries:
            dm = _search_wikimedia_commons(q, out_stem, used_urls, is_diagram=True)
            if dm is not None:
                if shot.diagram_bg:
                    dm.bg_hex = shot.diagram_bg
                return dm
        if shot.wiki_page:
            wp = _search_wikipedia_pageimage(shot.wiki_page, out_stem, used_urls, is_diagram=True)
            if wp is not None:
                if shot.diagram_bg:
                    wp.bg_hex = shot.diagram_bg
                return wp

    # 4) Portraits & archival photos: Wikimedia Commons landscape + Wikipedia pageimage
    prefer_portrait = shot.kind in {"portrait", "interview_clip"}
    if shot.wiki_page and shot.kind in {"portrait", "interview_clip", "archival_photo"}:
        wp = _search_wikipedia_pageimage(shot.wiki_page, out_stem, used_urls, is_diagram=False)
        if wp is not None:
            return wp

    for q in queries:
        wm = _search_wikimedia_commons(q, out_stem, used_urls, is_diagram=False, prefer_portrait=prefer_portrait)
        if wm is not None:
            return wm

    for q in queries:
        wps = _search_wikipedia_images(q, out_stem, used_urls, is_diagram=False)
        if wps is not None:
            return wps

    if not prefer_portrait:
        for q in queries:
            pimg = _search_pixabay_photo(q, out_stem.with_suffix(".jpg"), used_urls)
            if pimg is not None:
                return pimg

    if shot.wiki_page:
        return _search_wikipedia_pageimage(shot.wiki_page, out_stem, used_urls, is_diagram=is_diagram, allow_reuse=True)
    return None


def fetch_beat_media(beat: Beat, out_stem: Path, used_urls: set[str]) -> BeatMedia | None:
    """Backward-compatible helper resolving the first shot of a Beat."""
    return fetch_shot_media(beat.resolved_shots()[0], out_stem, used_urls)
