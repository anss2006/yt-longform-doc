#!/usr/bin/env python3
"""One-time helper to generate YOUTUBE_REFRESH_TOKEN for this channel's OWN Google Cloud project.

Use --manual in Google Cloud Shell or on a phone browser (copy-paste localhost redirect URL).
"""

from __future__ import annotations

import argparse
import os
import secrets
from urllib.parse import parse_qs, urlencode, urlparse

import requests

AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
SCOPE = "https://www.googleapis.com/auth/youtube.upload"
MANUAL_REDIRECT_URI = "http://localhost:8080/"


def _manual_flow(client_id: str, client_secret: str) -> str:
    state = secrets.token_urlsafe(16)
    params = {
        "client_id": client_id,
        "redirect_uri": MANUAL_REDIRECT_URI,
        "response_type": "code",
        "scope": SCOPE,
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    }
    url = f"{AUTH_ENDPOINT}?{urlencode(params)}"
    print("\n1) Open this URL in your browser (sign in with Channel #2's Gmail):\n")
    print(url)
    print("\n2) Click Allow (if you see 'Unverified app', tap Advanced -> Go to app).")
    print("3) Copy the FULL redirected URL (http://localhost:8080/?code=...) even if the page fails to load.")
    redirected = input("\nPaste redirected URL: ").strip()

    qs = parse_qs(urlparse(redirected).query)
    if qs.get("state", [""])[0] != state:
        raise RuntimeError("OAuth state mismatch — please rerun.")
    code = qs.get("code", [""])[0]
    if not code:
        raise RuntimeError("No 'code' parameter found in pasted URL.")

    resp = requests.post(
        TOKEN_ENDPOINT,
        data={
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": MANUAL_REDIRECT_URI,
            "grant_type": "authorization_code",
        },
        timeout=20,
    )
    resp.raise_for_status()
    refresh_token = str(resp.json().get("refresh_token", ""))
    if not refresh_token:
        raise RuntimeError(
            "No refresh_token returned. Revoke prior access at https://myaccount.google.com/permissions and retry."
        )
    return refresh_token


def _local_server_flow(client_id: str, client_secret: str) -> str:
    from google_auth_oauthlib.flow import InstalledAppFlow

    client_config = {
        "installed": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": AUTH_ENDPOINT,
            "token_uri": TOKEN_ENDPOINT,
            "redirect_uris": ["http://localhost"],
        }
    }
    flow = InstalledAppFlow.from_client_config(client_config, scopes=[SCOPE])
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    if not creds.refresh_token:
        raise RuntimeError("No refresh_token returned; revoke prior access and retry.")
    return str(creds.refresh_token)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate YouTube OAuth refresh token for Channel #2.")
    parser.add_argument("--manual", action="store_true", help="Phone / Cloud Shell friendly copy-paste flow.")
    args = parser.parse_args()

    client_id = os.getenv("YOUTUBE_CLIENT_ID") or input("Enter YOUTUBE_CLIENT_ID: ").strip()
    client_secret = os.getenv("YOUTUBE_CLIENT_SECRET") or input("Enter YOUTUBE_CLIENT_SECRET: ").strip()

    token = _manual_flow(client_id, client_secret) if args.manual else _local_server_flow(client_id, client_secret)
    print("\nSuccess! Save this as the GitHub repository secret YOUTUBE_REFRESH_TOKEN (keep it private):\n")
    print(token)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
