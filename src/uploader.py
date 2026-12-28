from __future__ import annotations

import os
import random
import time
from pathlib import Path
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

from src.schema import Episode

TOKEN_URI = "https://oauth2.googleapis.com/token"
UPLOAD_SCOPE = ["https://www.googleapis.com/auth/youtube.upload"]
RETRIABLE_STATUS_CODES = {500, 502, 503, 504}


def build_video_metadata(
    episode: Episode,
    chapters_text: str = "",
    privacy_status: str = "private",
    contains_synthetic_media: bool | None = None,
) -> dict[str, Any]:
    """Build YouTube Data API v3 videos.insert body with auto chapters and sources (no Shorts tags)."""
    privacy = privacy_status.strip().lower()
    if privacy not in {"private", "unlisted", "public"}:
        raise ValueError(f"Invalid privacy_status '{privacy_status}'; use private, unlisted, or public.")

    title = episode.title.replace("<", "").replace(">", "").strip()
    if len(title) > 100:
        title = title[:97].rstrip() + "..."

    sections: list[str] = [episode.description.replace("<", "").replace(">", "").strip()]
    if chapters_text.strip():
        sections.append("Chapters\n" + chapters_text.strip())
    if episode.sources:
        src_lines = "\n".join(f"- {s.name}: {s.url}" for s in episode.sources)
        sections.append("Sources & References\n" + src_lines)
    sections.append(
        'Music\n"Crypto", "Rising Tide", "Black Vortex", "Clean Soul" — Kevin MacLeod (incompetech.com)\n'
        "Licensed under Creative Commons: By Attribution 4.0 (https://creativecommons.org/licenses/by/4.0/)"
    )
    description = "\n\n".join(sections).strip()[:4900]

    tags: list[str] = []
    running = 0
    for raw_tag in episode.tags:
        clean = raw_tag.replace("<", "").replace(">", "").strip()
        if not clean or clean.lower() in {t.lower() for t in tags}:
            continue
        cost = len(clean) + (1 if tags else 0)
        if running + cost > 480:
            break
        tags.append(clean)
        running += cost

    synthetic = episode.contains_synthetic_media if contains_synthetic_media is None else contains_synthetic_media

    return {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags,
            "categoryId": episode.category_id,
            "defaultLanguage": "en-US",
            "defaultAudioLanguage": "en-US",
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": bool(synthetic),
        },
    }


def _credentials_from_env() -> Credentials:
    client_id = os.getenv("YOUTUBE_CLIENT_ID", "").strip()
    client_secret = os.getenv("YOUTUBE_CLIENT_SECRET", "").strip()
    refresh_token = os.getenv("YOUTUBE_REFRESH_TOKEN", "").strip()
    missing = [
        name
        for name, val in (
            ("YOUTUBE_CLIENT_ID", client_id),
            ("YOUTUBE_CLIENT_SECRET", client_secret),
            ("YOUTUBE_REFRESH_TOKEN", refresh_token),
        )
        if not val
    ]
    if missing:
        raise RuntimeError(f"Missing required YouTube OAuth env vars: {', '.join(missing)}")

    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri=TOKEN_URI,
        client_id=client_id,
        client_secret=client_secret,
        scopes=UPLOAD_SCOPE,
    )
    creds.refresh(Request())
    return creds


def upload_thumbnail(youtube: Any, video_id: str, thumbnail_path: Path) -> bool:
    """Upload a 1280x720 JPEG/PNG thumbnail (<2MB). Logs warning instead of aborting if forbidden."""
    if not thumbnail_path.exists():
        print(f"[uploader] Thumbnail not found at {thumbnail_path}; skipping.", flush=True)
        return False
    size_bytes = thumbnail_path.stat().st_size
    if size_bytes > 2 * 1024 * 1024:
        print(f"[uploader] Thumbnail exceeds 2MB ({size_bytes} bytes); skipping.", flush=True)
        return False
    try:
        media = MediaFileUpload(str(thumbnail_path), mimetype="image/jpeg", resumable=False)
        youtube.thumbnails().set(videoId=video_id, media_body=media).execute()
        print(f"[uploader] Custom thumbnail uploaded for {video_id}.", flush=True)
        return True
    except HttpError as err:
        # Unverified channels return 403 forbidden on custom thumbnails; video upload itself still succeeded.
        print(f"[uploader] Thumbnail upload skipped ({err.resp.status}: verify channel phone in Studio).", flush=True)
        return False


def upload_episode(
    video_path: Path,
    episode: Episode,
    chapters_text: str = "",
    thumbnail_path: Path | None = None,
    privacy_status: str = "private",
    contains_synthetic_media: bool | None = None,
    max_retries: int = 4,
) -> dict[str, Any]:
    """Resumable YouTube Data API v3 upload + optional custom thumbnail."""
    if not video_path.exists():
        raise FileNotFoundError(f"Video file not found: {video_path}")

    creds = _credentials_from_env()
    youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)
    body = build_video_metadata(
        episode=episode,
        chapters_text=chapters_text,
        privacy_status=privacy_status,
        contains_synthetic_media=contains_synthetic_media,
    )
    media = MediaFileUpload(str(video_path), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    attempt = 0
    while response is None:
        try:
            _, response = request.next_chunk()
        except HttpError as err:
            if err.resp.status in RETRIABLE_STATUS_CODES and attempt < max_retries:
                attempt += 1
                time.sleep((2**attempt) + random.uniform(0.2, 1.0))
                continue
            raise

    result = dict(response)
    video_id = str(result.get("id", ""))
    if video_id and thumbnail_path is not None:
        result["thumbnail_uploaded"] = upload_thumbnail(youtube, video_id, thumbnail_path)
    return result
