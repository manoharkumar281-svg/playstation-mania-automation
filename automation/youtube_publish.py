"""Upload one prebuilt YouTube video and schedule it to publish in the future."""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

SCOPE = "https://www.googleapis.com/auth/youtube.upload"
SUBSCRIBE_URL = "https://www.youtube.com/@Playmania281?sub_confirmation=1"


def youtube_service():
    raw = os.environ.get("GOOGLE_USER_OAUTH_JSON", "")
    if not raw.strip():
        raise RuntimeError("Missing GOOGLE_USER_OAUTH_JSON secret")
    credentials = Credentials.from_authorized_user_info(json.loads(raw), scopes=[SCOPE])
    if not credentials.valid:
        if not credentials.refresh_token:
            raise RuntimeError("Publisher credential has no refresh token")
        credentials.refresh(Request())
    return build("youtube", "v3", credentials=credentials, cache_discovery=False)


def parse_publish_time(value: str) -> datetime:
    moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("publish_at must include timezone, e.g. +05:30 or Z")
    moment = moment.astimezone(timezone.utc)
    if moment <= datetime.now(timezone.utc):
        raise ValueError("publish_at must be in the future; immediate publishing is disabled")
    return moment


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, help="JSON upload manifest")
    parser.add_argument("--index", type=int, default=0, help="Zero-based video item to upload")
    args = parser.parse_args()
    manifest_path = Path(args.manifest).resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    videos = manifest.get("videos", [])
    if not 0 <= args.index < len(videos):
        parser.error("manifest index is out of range")
    item = videos[args.index]
    media = Path(item["file"]).resolve()
    if not media.is_file():
        parser.error(f"video file not found: {media}")
    title = str(item.get("title", "")).strip()
    if not title or len(title) > 100 or "<" in title or ">" in title:
        parser.error("title must be 1–100 characters and cannot contain < or >")
    publish_at = parse_publish_time(str(item["publish_at"]))
    description = str(item.get("description", "")).strip()
    if SUBSCRIBE_URL not in description:
        description = f"{description}\n\nSubscribe: {SUBSCRIBE_URL}".strip()
    tags = [str(tag)[:100] for tag in item.get("tags", [])[:30]]
    language = str(item.get("language", "en"))[:10]

    body = {
        "snippet": {
            "title": title,
            "description": description[:5000],
            "tags": tags,
            "categoryId": "20",
            "defaultLanguage": language,
        },
        "status": {
            "privacyStatus": "private",
            "publishAt": publish_at.isoformat().replace("+00:00", "Z"),
        },
    }
    try:
        service = youtube_service()
        request = service.videos().insert(
            part="snippet,status",
            body=body,
            media_body=MediaFileUpload(str(media), chunksize=8 * 1024 * 1024, resumable=True),
            notifySubscribers=True,
        )
        response = None
        while response is None:
            _, response = request.next_chunk()
        video_id = response.get("id")
        if not video_id:
            raise RuntimeError("YouTube did not return a video ID")
    except HttpError as exc:
        status = getattr(getattr(exc, "resp", None), "status", "unknown")
        print(f"YouTube upload failed (HTTP {status}); response body omitted.")
        return 1
    except Exception as exc:
        print(f"YouTube upload failed ({type(exc).__name__}); details omitted.")
        return 1

    item["video_id"] = video_id
    item["scheduled_url"] = f"https://www.youtube.com/watch?v={video_id}"
    item["uploaded_at_utc"] = datetime.now(timezone.utc).isoformat()
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Upload scheduled: {item['scheduled_url']} at {publish_at.isoformat()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

