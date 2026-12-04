"""Poll the private Drive inbox, render one stream, and connect publishers.

Media stays in the runner's temporary directory. Full-mode sources are only
queued for permanent deletion after every YouTube, Facebook, and Instagram post
is confirmed public. YouTube-only sources need all four YouTube videos confirmed
public; Facebook and Instagram are recorded as skipped. The owner-authorized
Apps Script performs the final delete because Drive editors cannot trash a
My Drive owner's file.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials as UserCredentials
from google.oauth2.service_account import Credentials as ServiceCredentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

ROOT = Path(__file__).resolve().parents[1]
TZ = ZoneInfo("Asia/Kolkata")
SHEET_SCOPE = "https://www.googleapis.com/auth/spreadsheets"
DRIVE_READ_SCOPE = "https://www.googleapis.com/auth/drive.readonly"
YT_READ_SCOPE = "https://www.googleapis.com/auth/youtube.readonly"
TAB = "Media Inbox"
HEADERS = ["Drive File ID", "File Name", "MIME Type", "Size Bytes", "Status", "First Seen (IST)", "Updated (IST)", "Published IDs JSON", "Error Stage", "Facebook Status", "Instagram Status"]
START_HOUR = (11, 30)
STOP_HOUR = (22, 0)
META_KEYS = [
    "META_PAGE_ID", "META_PAGE_ACCESS_TOKEN",
    "META_IG_ENGLISH_USER_ID", "META_IG_ENGLISH_ACCESS_TOKEN",
    "META_IG_TELUGU_USER_ID", "META_IG_TELUGU_ACCESS_TOKEN",
]


def inside_working_hours(now: datetime | None = None) -> bool:
    now = now or datetime.now(TZ)
    minute = now.hour * 60 + now.minute
    return START_HOUR[0] * 60 + START_HOUR[1] <= minute <= STOP_HOUR[0] * 60 + STOP_HOUR[1]


def youtube_env_ready() -> bool:
    names = ["GOOGLE_SERVICE_ACCOUNT_JSON", "GOOGLE_SHEET_ID", "GOOGLE_DRIVE_INBOX_FOLDER_ID", "GOOGLE_USER_OAUTH_JSON"]
    return all(os.environ.get(name, "").strip() for name in names)


def meta_ready() -> bool:
    return all(os.environ.get(name, "").strip() for name in META_KEYS)


def service_account():
    raw = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "")
    if not raw:
        raise RuntimeError("Missing service account configuration")
    credentials = ServiceCredentials.from_service_account_info(json.loads(raw), scopes=[SHEET_SCOPE, DRIVE_READ_SCOPE])
    return credentials


def sheets_service():
    return build("sheets", "v4", credentials=service_account(), cache_discovery=False)


def drive_service():
    return build("drive", "v3", credentials=service_account(), cache_discovery=False)


def sheet_id() -> str:
    value = os.environ.get("GOOGLE_SHEET_ID", "").strip()
    if "://" in value:
        import re
        from urllib.parse import urlparse
        parsed = urlparse(value)
        match = re.fullmatch(r"/spreadsheets/d/([A-Za-z0-9_-]+)(?:/.*)?", parsed.path)
        if parsed.scheme != "https" or parsed.netloc not in {"docs.google.com", "www.docs.google.com"} or not match:
            raise RuntimeError("Invalid dashboard Sheet reference")
        return match.group(1)
    if not value or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in value):
        raise RuntimeError("Invalid dashboard Sheet reference")
    return value


def ensure_tab(api) -> None:
    spreadsheet = sheet_id()
    book = api.spreadsheets().get(spreadsheetId=spreadsheet, fields="sheets.properties.title").execute()
    titles = {s.get("properties", {}).get("title", "") for s in book.get("sheets", [])}
    if TAB not in titles:
        api.spreadsheets().batchUpdate(spreadsheetId=spreadsheet, body={"requests": [{"addSheet": {"properties": {"title": TAB}}}]}).execute()
    current = api.spreadsheets().values().get(spreadsheetId=spreadsheet, range=f"'{TAB}'!A1:K1").execute().get("values", [])
    if not current or not current[0]:
        api.spreadsheets().values().update(spreadsheetId=spreadsheet, range=f"'{TAB}'!A1:K1", valueInputOption="RAW", body={"values": [HEADERS]}).execute()
        return
    header = current[0]
    if header[:9] != HEADERS[:9]:
        raise RuntimeError("Media Inbox tab schema mismatch")
    extras = header[9:11]
    if any(value and value not in HEADERS[9:] for value in extras):
        raise RuntimeError("Media Inbox tab schema mismatch")
    if header[:len(HEADERS)] != HEADERS:
        api.spreadsheets().values().update(spreadsheetId=spreadsheet, range=f"'{TAB}'!J1:K1", valueInputOption="RAW", body={"values": [HEADERS[9:]]}).execute()


def get_rows(api) -> list[list[str]]:
    return api.spreadsheets().values().get(spreadsheetId=sheet_id(), range=f"'{TAB}'!A2:K", valueRenderOption="FORMATTED_VALUE").execute().get("values", [])


def row_text(row: list[str], index: int) -> str:
    return str(row[index]).strip() if len(row) > index and row[index] is not None else ""


def row_can_start(row: list[str]) -> bool:
    try:
        state = json.loads(row_text(row, 7) or "{}")
    except json.JSONDecodeError:
        state = {}
    if not isinstance(state, dict):
        state = {}
    mode = state.get("publishing_mode")
    if mode == "full" or (mode not in {"youtube_only", "full"} and (state.get("facebook") or state.get("instagram_jobs"))):
        return meta_ready()
    return True


def write_row(api, number: int, row: list[str]) -> None:
    api.spreadsheets().values().update(spreadsheetId=sheet_id(), range=f"'{TAB}'!A{number}:K{number}", valueInputOption="RAW", body={"values": [row[:11]]}).execute()


def list_videos(drive):
    folder = os.environ.get("GOOGLE_DRIVE_INBOX_FOLDER_ID", "").strip()
    if not folder:
        raise RuntimeError("Missing Drive inbox folder setting")
    page_token = None
    while True:
        result = drive.files().list(
            q=f"'{folder}' in parents and trashed = false",
            pageSize=100,
            pageToken=page_token,
            orderBy="createdTime",
            fields="nextPageToken,files(id,name,mimeType,size,createdTime,parents)",
            supportsAllDrives=True,
            includeItemsFromAllDrives=True,
        ).execute()
        for item in result.get("files", []):
            if str(item.get("mimeType", "")).startswith("video/"):
                yield item
        page_token = result.get("nextPageToken")
        if not page_token:
            return


def append_row(api, item: dict, now: datetime) -> None:
    row = [item["id"], item.get("name", "video"), item.get("mimeType", "video/*"), str(item.get("size", "")), "QUEUED", now.strftime("%Y-%m-%d %H:%M:%S %Z"), now.strftime("%Y-%m-%d %H:%M:%S %Z"), "{}", "", "", ""]
    api.spreadsheets().values().append(spreadsheetId=sheet_id(), range=f"'{TAB}'!A:K", valueInputOption="RAW", insertDataOption="INSERT_ROWS", body={"values": [row]}).execute()


def publisher_credentials():
    raw = os.environ.get("GOOGLE_USER_OAUTH_JSON", "")
    if not raw:
        raise RuntimeError("Missing YouTube OAuth configuration")
    creds = UserCredentials.from_authorized_user_info(json.loads(raw), scopes=[YT_READ_SCOPE])
    if not creds.valid:
        if not creds.refresh_token:
            raise RuntimeError("YouTube OAuth credential has no refresh token")
        creds.refresh(Request())
    return creds


def media_is_public(item: dict) -> bool:
    """Return false on any unverifiable state; deletion must fail closed."""
    mode = str(item.get("publishing_mode", "full"))
    videos = item.get("youtube", [])
    if mode not in {"full", "youtube_only"} or len(videos) != 4:
        return False
    try:
        youtube = build("youtube", "v3", credentials=publisher_credentials(), cache_discovery=False)
        for video in videos:
            if not video.get("id"):
                return False
            response = youtube.videos().list(part="status", id=video["id"]).execute()
            entries = response.get("items", [])
            if not entries or entries[0].get("status", {}).get("privacyStatus") != "public":
                return False
    except Exception:
        return False
    if mode == "youtube_only":
        return True
    try:
        version = os.environ.get("META_GRAPH_VERSION", "v27.0")
        base = f"https://graph.facebook.com/{version}"
        facebook = item.get("facebook", [])
        instagram_jobs = item.get("instagram_jobs", [])
        if len(facebook) != 2 or len(instagram_jobs) != 2:
            return False
        for video in facebook:
            token = os.environ["META_PAGE_ACCESS_TOKEN"]
            published = False
            if video.get("post_id"):
                response = requests.get(f"{base}/{video['post_id']}", params={"fields": "is_published", "access_token": token}, timeout=30)
                published = response.ok and response.json().get("is_published") is True
            if not published and video.get("video_id"):
                response = requests.get(f"{base}/{video['video_id']}", params={"fields": "video_state", "access_token": token}, timeout=30)
                published = response.ok and response.json().get("video_state") == "PUBLISHED"
            if not published:
                return False
        for job in instagram_jobs:
            for account in ("english", "telugu"):
                media_id = job.get("ids", {}).get(account, "")
                if not media_id:
                    return False
                token = os.environ.get(f"META_IG_{account.upper()}_ACCESS_TOKEN", "")
                response = requests.get(f"{base}/{media_id}", params={"fields": "id,media_type,timestamp,permalink", "access_token": token}, timeout=30)
                data = response.json() if response.ok else {}
                if not data.get("id") or not data.get("timestamp"):
                    return False
    except Exception:
        return False
    return True

def reconcile(api, rows: list[list[str]]) -> int:
    changed = 0
    for number, row in enumerate(rows, start=2):
        if row_text(row, 4) != "POSTED_WAITING_FOR_CONFIRMATION":
            continue
        try:
            ids = json.loads(row_text(row, 7) or "{}")
        except json.JSONDecodeError:
            continue
        if media_is_public(ids):
            updated = [row_text(row, i) for i in range(11)]
            updated[4] = "DELETE_REQUESTED"
            updated[6] = datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S %Z")
            if ids.get("publishing_mode", "full") == "youtube_only":
                ids["facebook_status"] = updated[9] = "SKIPPED"
                ids["instagram_status"] = updated[10] = "SKIPPED"
            else:
                ids["facebook_status"] = updated[9] = "PUBLISHED"
                ids["instagram_status"] = updated[10] = "PUBLISHED"
            updated[7] = json.dumps(ids, separators=(",", ":"))
            write_row(api, number, updated)
            changed += 1
    return changed


def poll() -> tuple[int, int, int]:
    if not inside_working_hours():
        return 0, 0, 0
    api = sheets_service()
    drive = drive_service()
    ensure_tab(api)
    rows = get_rows(api)
    now = datetime.now(TZ)
    today = now.strftime("%Y-%m-%d")
    for number, row in enumerate(rows, start=2):
        if row_text(row, 4) == "PROCESSING" and row_text(row, 6)[:10] < today:
            recovered = [row_text(row, i) for i in range(11)]
            recovered[4] = "RETRY_QUEUED"
            recovered[8] = "INTERRUPTED_RUN"
            write_row(api, number, recovered)
    rows = get_rows(api)
    deleted_queued = reconcile(api, rows)
    existing = {row_text(row, 0) for row in rows if row_text(row, 0)}
    added = 0
    for item in list_videos(drive):
        if item.get("id") not in existing:
            append_row(api, item, now)
            existing.add(item.get("id", ""))
            added += 1
    rows = get_rows(api)
    pending_rows = [
        row for row in rows
        if row_text(row, 4) == "QUEUED"
        or (row_text(row, 4) == "RETRY_QUEUED" and row_text(row, 6)[:10] < today)
    ]
    pending = len(pending_rows)
    # One source stream per IST day prevents duplicate daily schedules.
    already_processed_today = any(
        row_text(row, 4) in {"PROCESSING", "POSTED_WAITING_FOR_CONFIRMATION", "DELETE_REQUESTED", "SOURCE_DELETED", "RETRY_REVIEW_REQUIRED"}
        and row_text(row, 6).startswith(today)
        for row in rows
    )
    has_social = False
    for row in rows:
        if row_text(row, 4) != "POSTED_WAITING_FOR_CONFIRMATION":
            continue
        try:
            details = json.loads(row_text(row, 7) or "{}")
            if not meta_ready() or details.get("publishing_mode", "full") == "youtube_only":
                continue
            for job in details.get("instagram_jobs", []):
                due = datetime.fromisoformat(job.get("publish_at", "")).astimezone(TZ)
                if due <= now and any(
                    not job.get("ids", {}).get(account)
                    and job.get("attempted", {}).get(account, "") != today
                    for account in ("english", "telugu")
                ):
                    has_social = True
        except (ValueError, TypeError):
            continue
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as stream:
            stream.write(f"has_pending={'true' if pending and not already_processed_today else 'false'}\n")
            stream.write(f"youtube_ready={'true' if youtube_env_ready() else 'false'}\n")
            stream.write(f"meta_ready={'true' if meta_ready() else 'false'}\n")
            stream.write(f"has_social={'true' if has_social else 'false'}\n")
    return added, pending, deleted_queued


def download_file(drive, file_id: str, destination: Path) -> None:
    request = drive.files().get_media(fileId=file_id, acknowledgeAbuse=False)
    with destination.open("wb") as output:
        downloader = MediaIoBaseDownload(output, request, chunksize=8 * 1024 * 1024)
        done = False
        while not done:
            _, done = downloader.next_chunk(num_retries=3)


def probe_duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        check=True, capture_output=True, text=True, timeout=60,
    )
    return float(json.loads(result.stdout)["format"]["duration"])


def score_window(transcript: list[dict], start: float, end: float, scenes: list[dict]) -> float:
    words = 0
    emphatic = 0
    for seg in transcript:
        if float(seg.get("start_seconds", 0)) < end and float(seg.get("end_seconds", 0)) > start:
            text = str(seg.get("text", ""))
            words += len(text.split())
            emphatic += text.count("!") + text.count("?")
    cuts = sum(1 for scene in scenes if start < float(scene.get("start_seconds", 0)) < end)
    return words + 5 * emphatic + 0.3 * cuts


def choose_shorts(duration: float, transcript: list[dict], scenes: list[dict]) -> list[dict]:
    length = min(40.0, max(15.0, duration / 20))
    candidates = []
    for scene in scenes:
        scene_start = float(scene.get("start_seconds", 0))
        scene_end = float(scene.get("end_seconds", 0))
        if scene_end - scene_start >= 15:
            start = max(scene_start, min(scene_end - length, scene_start + (scene_end - scene_start - length) / 2))
            candidates.append((score_window(transcript, start, start + length, scenes), start))
    if not candidates:
        step = max(length + 1, duration / 4)
        candidates = [(score_window(transcript, start, start + length, scenes), start) for start in (step * .5, step * 1.5, step * 2.5) if start + length <= duration]
    chosen = []
    for score, start in sorted(candidates, reverse=True):
        if all(abs(start - old) >= 75 for old in chosen):
            chosen.append(start)
        if len(chosen) == 3:
            break
    if len(chosen) < 3:
        for start in [max(0.0, duration * p - length / 2) for p in (.2, .5, .8)]:
            if start + length <= duration and all(abs(start - old) >= 60 for old in chosen):
                chosen.append(start)
            if len(chosen) == 3:
                break
    return [{"id": f"short-{i+1:02}", "start_seconds": round(start, 3), "end_seconds": round(start + length, 3), "hook": f"Gameplay highlight {i+1}"} for i, start in enumerate(sorted(chosen[:3]))]


def choose_longform(duration: float, transcript: list[dict], scenes: list[dict]) -> list[dict]:
    # Four non-overlapping two-minute highlights create an 8-minute long video.
    if duration < 8 * 60:
        raise RuntimeError("source is shorter than the eight-minute long-form minimum")
    windows = []
    for start in range(0, int(duration - 120) + 1, 120):
        windows.append((score_window(transcript, float(start), float(start + 120), scenes), float(start)))
    selected = []
    for score, start in sorted(windows, reverse=True):
        if all(start + 120 <= old or start >= old + 120 for old in selected):
            selected.append(start)
        if len(selected) == 4:
            break
    if len(selected) < 4:
        selected = [float(i * 120) for i in range(4)]
    return [{"start_seconds": start, "end_seconds": start + 120, "title": f"Highlight {i+1}"} for i, start in enumerate(sorted(selected))]


def next_schedule() -> dict[str, str]:
    tomorrow = datetime.now(TZ).date() + timedelta(days=1)
    return {label: datetime(tomorrow.year, tomorrow.month, tomorrow.day, hour, minute, tzinfo=TZ).isoformat() for label, hour, minute in [
        ("short1", 13, 0), ("long", 18, 0), ("short2", 19, 0), ("short3", 21, 30), ("facebook1", 13, 0), ("facebook2", 20, 0), ("instagram1", 14, 0), ("instagram2", 20, 0),
    ]}


def run_module(args: list[str]) -> None:
    result = subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True, timeout=4 * 60 * 60)
    if result.returncode:
        raise RuntimeError("publisher or editor returned an error")


def manifest_ids(path: Path) -> dict:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    return {
        "youtube": [{"id": item.get("video_id", ""), "publish_at": item.get("publish_at", "")} for item in manifest.get("videos", []) if item.get("video_id")],
        "facebook": [{"id": item.get("meta_post_id") or item.get("meta_video_id", ""), "post_id": item.get("meta_post_id", ""), "video_id": item.get("meta_video_id", ""), "publish_at": item.get("publish_at", "")} for item in manifest.get("facebook_reels", []) if item.get("meta_post_id") or item.get("meta_video_id")],
        "instagram_jobs": [],
    }


def process_one() -> str:
    now = datetime.now(TZ)
    if not inside_working_hours(now):
        return "outside working hours"
    if not youtube_env_ready():
        return "queued; add the Drive and YouTube settings before processing"
    api = sheets_service()
    drive = drive_service()
    ensure_tab(api)
    rows = get_rows(api)
    today = now.strftime("%Y-%m-%d")
    if any(row_text(row, 4) in {"PROCESSING", "POSTED_WAITING_FOR_CONFIRMATION", "DELETE_REQUESTED", "SOURCE_DELETED", "RETRY_REVIEW_REQUIRED"} and row_text(row, 6).startswith(today) for row in rows):
        return "daily processing limit reached; remaining videos stay queued"
    entry = next(((n, row) for n, row in enumerate(rows, start=2) if row_text(row, 4) == "RETRY_QUEUED" and row_text(row, 6)[:10] < today and row_can_start(row)), None)
    if entry is None:
        entry = next(((n, row) for n, row in enumerate(rows, start=2) if row_text(row, 4) == "QUEUED" and row_can_start(row)), None)
    if not entry:
        return "no queued videos"
    row_number, row = entry
    file_id = row_text(row, 0)
    if not file_id:
        raise RuntimeError("queued row is missing its Drive reference")
    try:
        source_size = int(row_text(row, 3) or "0")
    except ValueError:
        source_size = 0
    if source_size > 4 * 1024**3:
        held = [row_text(row, i) for i in range(11)]
        held[4] = "HELD_SOURCE_TOO_LARGE"
        held[6] = now.strftime("%Y-%m-%d %H:%M:%S %Z")
        held[8] = "SOURCE_OVER_4_GIB"
        write_row(api, row_number, held)
        return "source exceeds the free runner's 4 GiB download limit; split it into smaller files"
    record = [row_text(row, i) for i in range(11)]
    try:
        previous_ids = json.loads(record[7] or "{}")
    except json.JSONDecodeError:
        previous_ids = {}
    if not isinstance(previous_ids, dict):
        previous_ids = {}
    prior_social_work = bool(previous_ids.get("facebook") or previous_ids.get("instagram_jobs"))
    publishing_mode = previous_ids.get("publishing_mode")
    if publishing_mode not in {"full", "youtube_only"}:
        publishing_mode = "full" if meta_ready() or prior_social_work else "youtube_only"
    if publishing_mode == "full" and not meta_ready():
        return "queued; this item is in full-platform mode and is waiting for all six Meta secrets"
    attempts = int(previous_ids.get("attempts", 0)) + 1
    facebook_status = "SKIPPED" if publishing_mode == "youtube_only" else previous_ids.get("facebook_status", "PENDING")
    instagram_status = "SKIPPED" if publishing_mode == "youtube_only" else previous_ids.get("instagram_status", "PENDING")
    published_ids = {
        "youtube": previous_ids.get("youtube", []),
        "facebook": previous_ids.get("facebook", []),
        "instagram_jobs": previous_ids.get("instagram_jobs", []),
        "attempts": attempts,
        "publishing_mode": publishing_mode,
        "facebook_status": facebook_status,
        "instagram_status": instagram_status,
    }
    record[9] = facebook_status
    record[10] = instagram_status
    record[4] = "PROCESSING"
    record[6] = now.strftime("%Y-%m-%d %H:%M:%S %Z")
    record[8] = ""
    record[7] = json.dumps(published_ids, separators=(",", ":"))
    write_row(api, row_number, record)
    try:
        with tempfile.TemporaryDirectory(prefix="playmania-") as temp_name:
            work = Path(temp_name)
            source = work / "source.mp4"
            download_file(drive, file_id, source)
            duration = probe_duration(source)
            if duration < 8 * 60 or duration > 5 * 60 * 60:
                record[4] = "HELD_SOURCE_OUTSIDE_DURATION_LIMIT"
                record[6] = datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S %Z")
                record[8] = "SOURCE_DURATION_LIMIT"
                write_row(api, row_number, record)
                return "source duration is outside the 8-minute to 5-hour processing range; split or replace it"
            analysis = work / "analysis"
            run_module(["automation/media_scan.py", "--input", str(source), "--output-dir", str(analysis), "--model", "tiny", "--max-hours", "5"])
            import json as _json
            scenes = _json.loads((analysis / "scenes.json").read_text(encoding="utf-8"))
            transcript = _json.loads((analysis / "transcript.json").read_text(encoding="utf-8"))
            short_clips = choose_shorts(duration, transcript, scenes)
            short_manifest = work / "shorts.json"
            short_manifest.write_text(_json.dumps({"clips": short_clips}, indent=2), encoding="utf-8")
            short_dir = work / "shorts"
            run_module(["automation/render_shorts.py", "--input", str(source), "--clips", str(short_manifest), "--transcript", str(analysis / "transcript.json"), "--output-dir", str(short_dir), "--captions"])
            long_manifest = work / "long.json"
            long_manifest.write_text(_json.dumps({"clips": choose_longform(duration, transcript, scenes)}, indent=2), encoding="utf-8")
            long_path = work / "long-form.mp4"
            run_module(["automation/render_longform.py", "--input", str(source), "--clips", str(long_manifest), "--output", str(long_path)])
            plans = next_schedule()
            short_files = [short_dir / f"short-{i:02}.mp4" for i in range(1, 4)]
            for path in [*short_files, long_path]:
                if not path.is_file() or path.stat().st_size == 0:
                    raise RuntimeError("editor did not produce all expected media")
            public_title = "PlayStation Gameplay Highlights | PlayStation Mania"
            manifest = {
                "publishing_mode": publishing_mode,
                "videos": [
                    {"file": str(short_files[0]), "title": f"{public_title} #1", "description": "A PlayStation Mania gameplay highlight. Subscribe for more original gaming content.", "tags": ["PlayStation", "gaming", "gameplay", "shorts"], "language": "en", "publish_at": plans["short1"]},
                    {"file": str(long_path), "title": f"{public_title} | Full Highlights", "description": "Eight minutes of original PlayStation gameplay highlights from PlayStation Mania.", "tags": ["PlayStation", "gaming", "gameplay", "highlights"], "language": "en", "publish_at": plans["long"]},
                    {"file": str(short_files[1]), "title": f"{public_title} #2", "description": "A PlayStation Mania gameplay highlight. Subscribe for more original gaming content.", "tags": ["PlayStation", "gaming", "gameplay", "shorts"], "language": "en", "publish_at": plans["short2"]},
                    {"file": str(short_files[2]), "title": f"{public_title} #3", "description": "A PlayStation Mania gameplay highlight. Subscribe for more original gaming content.", "tags": ["PlayStation", "gaming", "gameplay", "shorts"], "language": "en", "publish_at": plans["short3"]},
                ],
                "facebook_reels": ([
                    {"file": str(short_files[0]), "title": f"{public_title} #1", "description": "Original PlayStation gameplay from PlayStation Mania.", "publish_at": plans["facebook1"]},
                    {"file": str(short_files[1]), "title": f"{public_title} #2", "description": "Original PlayStation gameplay from PlayStation Mania.", "publish_at": plans["facebook2"]},
                ] if publishing_mode == "full" else []),
                "instagram_reels": [],
            }
            for index, item in enumerate(published_ids.get("youtube", [])):
                if index < len(manifest["videos"]):
                    manifest["videos"][index]["video_id"] = item.get("id", "")
            for index, item in enumerate(published_ids.get("facebook", [])):
                if index < len(manifest["facebook_reels"]):
                    manifest["facebook_reels"][index]["meta_post_id"] = item.get("id", "")
                    manifest["facebook_reels"][index]["meta_video_id"] = item.get("video_id", item.get("id", ""))
            saved_instagram_jobs = published_ids.get("instagram_jobs", [])
            manifest_path = work / "publish.json"
            manifest_path.write_text(_json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            for index in range(len(published_ids["youtube"]), 4):
                run_module(["automation/youtube_publish.py", "--manifest", str(manifest_path), "--index", str(index)])
                published_ids = manifest_ids(manifest_path)
                published_ids.update({
                    "attempts": attempts,
                    "instagram_jobs": saved_instagram_jobs,
                    "publishing_mode": publishing_mode,
                    "facebook_status": facebook_status,
                    "instagram_status": instagram_status,
                })
                record[7] = json.dumps(published_ids, separators=(",", ":"))
                record[9] = facebook_status
                record[10] = instagram_status
                write_row(api, row_number, record)
            if publishing_mode == "full":
                for index in range(len(published_ids["facebook"]), 2):
                    run_module(["automation/facebook_reel_publish.py", "--manifest", str(manifest_path), "--index", str(index)])
                    published_ids = manifest_ids(manifest_path)
                    facebook_status = "SCHEDULED" if len(published_ids["facebook"]) >= 2 else "PARTIAL"
                    published_ids.update({
                        "attempts": attempts,
                        "instagram_jobs": saved_instagram_jobs,
                        "publishing_mode": publishing_mode,
                        "facebook_status": facebook_status,
                        "instagram_status": instagram_status,
                    })
                    record[7] = json.dumps(published_ids, separators=(",", ":"))
                    record[9] = facebook_status
                    record[10] = instagram_status
                    write_row(api, row_number, record)
                published_ids = manifest_ids(manifest_path)
                published_ids.update({
                    "attempts": attempts,
                    "publishing_mode": publishing_mode,
                    "facebook_status": "SCHEDULED",
                    "instagram_status": "SCHEDULED",
                    "instagram_jobs": saved_instagram_jobs,
                })
                if not published_ids.get("instagram_jobs"):
                    published_ids["instagram_jobs"] = [
                        {
                            "clip": index,
                            "start_seconds": short_clips[index]["start_seconds"],
                            "end_seconds": short_clips[index]["end_seconds"],
                            "publish_at": plans[f"instagram{index+1}"],
                            "captions": [
                                segment for segment in transcript
                                if float(segment.get("start_seconds", 0)) < short_clips[index]["end_seconds"]
                                and float(segment.get("end_seconds", 0)) > short_clips[index]["start_seconds"]
                            ],
                            "ids": {},
                        }
                        for index in range(2)
                    ]
                facebook_status = "SCHEDULED"
                instagram_status = "SCHEDULED"
            else:
                published_ids = manifest_ids(manifest_path)
                published_ids.update({
                    "attempts": attempts,
                    "publishing_mode": publishing_mode,
                    "facebook_status": "SKIPPED",
                    "instagram_status": "SKIPPED",
                    "facebook": [],
                    "instagram_jobs": [],
                })
                facebook_status = "SKIPPED"
                instagram_status = "SKIPPED"
            record[9] = facebook_status
            record[10] = instagram_status
            record[7] = json.dumps(published_ids, separators=(",", ":"))
            write_row(api, row_number, record)
        record[4] = "POSTED_WAITING_FOR_CONFIRMATION"
        record[6] = datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S %Z")
        record[7] = json.dumps(published_ids, separators=(",", ":"))
        write_row(api, row_number, record)
        return ("rendered; scheduled 4 YouTube videos; Facebook and Instagram marked SKIPPED; source retained until all 4 YouTube videos are confirmed public" if publishing_mode == "youtube_only" else "rendered; scheduled 4 YouTube videos and 2 Facebook Reels; queued 4 Instagram Reels for tomorrow; source retained until all public posts are confirmed")
    except Exception as exc:
        record[4] = "RETRY_QUEUED" if attempts < 3 else "RETRY_REVIEW_REQUIRED"
        record[6] = datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S %Z")
        published_ids["attempts"] = attempts
        record[7] = json.dumps(published_ids, separators=(",", ":"))
        record[8] = type(exc).__name__
        write_row(api, row_number, record)
        raise RuntimeError("processing stopped safely; source retained and the private ledger records any completed uploads") from None


def publish_social_due() -> str:
    now = datetime.now(TZ)
    if not inside_working_hours(now):
        return "outside working hours"
    if not meta_ready():
        return "scheduled Instagram posts are waiting for all six Meta secrets"
    api = sheets_service()
    drive = drive_service()
    ensure_tab(api)
    count = 0
    for row_number, row in enumerate(get_rows(api), start=2):
        if row_text(row, 4) != "POSTED_WAITING_FOR_CONFIRMATION":
            continue
        try:
            details = json.loads(row_text(row, 7) or "{}")
            if details.get("publishing_mode", "full") == "youtube_only":
                continue
            due_jobs = []
            for job in details.get("instagram_jobs", []):
                due = datetime.fromisoformat(job["publish_at"]).astimezone(TZ)
                if due <= now and any(not job.get("ids", {}).get(account) for account in ("english", "telugu")):
                    due_jobs.append(job)
            if not due_jobs:
                continue
            with tempfile.TemporaryDirectory(prefix="playmania-social-") as temp_name:
                work = Path(temp_name)
                source = work / "source.mp4"
                download_file(drive, row_text(row, 0), source)
                for job in due_jobs:
                    clips_path = work / "clip.json"
                    clips_path.write_text(json.dumps({"clips": [{"id": "scheduled-reel", "start_seconds": job["start_seconds"], "end_seconds": job["end_seconds"], "hook": "PlayStation gameplay highlight"}]}), encoding="utf-8")
                    transcript_path = work / "transcript.json"
                    transcript_path.write_text(json.dumps(job.get("captions", []), ensure_ascii=False), encoding="utf-8")
                    for account in ("english", "telugu"):
                        if job.get("ids", {}).get(account):
                            continue
                        attempted = job.setdefault("attempted", {})
                        attempt_date = now.strftime("%Y-%m-%d")
                        if attempted.get(account) == attempt_date:
                            continue
                        attempted[account] = attempt_date
                        before_upload = [row_text(row, i) for i in range(11)]
                        before_upload[7] = json.dumps(details, separators=(",", ":"), ensure_ascii=False)
                        before_upload[6] = datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S %Z")
                        write_row(api, row_number, before_upload)
                        output_dir = work / f"rendered-{account}"
                        render_args = ["automation/render_shorts.py", "--input", str(source), "--clips", str(clips_path), "--output-dir", str(output_dir)]
                        if account == "english" and job.get("captions"):
                            render_args.extend(["--transcript", str(transcript_path), "--captions"])
                        run_module(render_args)
                        reel_path = output_dir / "scheduled-reel.mp4"
                        caption = "PlayStation gameplay highlight 🎮 Follow PlayStation Mania for more." if account == "english" else "ప్లేస్టేషన్ గేమ్‌ప్లే హైలైట్ 🎮 మరిన్ని వీడియోల కోసం PlayStation Mania ను అనుసరించండి."
                        manifest_path = work / f"instagram-{account}.json"
                        manifest_path.write_text(json.dumps({"instagram_reels": [{"file": str(reel_path), "caption": caption}], "videos": [], "facebook_reels": []}, ensure_ascii=False), encoding="utf-8")
                        run_module(["automation/instagram_reel_publish.py", "--manifest", str(manifest_path), "--index", "0", "--account", account])
                        result = json.loads(manifest_path.read_text(encoding="utf-8"))
                        media_id = result.get("instagram_reels", [{}])[0].get("published", {}).get(account, {}).get("media_id", "")
                        if not media_id:
                            raise RuntimeError("Instagram did not return a published media reference")
                        job.setdefault("ids", {})[account] = media_id
                        updated = [row_text(row, i) for i in range(11)]
                        updated[6] = datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S %Z")
                        all_instagram_published = all(
                            all(job.get("ids", {}).get(account) for account in ("english", "telugu"))
                            for job in details.get("instagram_jobs", [])
                        )
                        details["instagram_status"] = "PUBLISHED" if all_instagram_published else "SCHEDULED"
                        updated[10] = details["instagram_status"]
                        updated[7] = json.dumps(details, separators=(",", ":"), ensure_ascii=False)
                        write_row(api, row_number, updated)
                        count += 1
        except Exception:
            # Any failed account remains without an ID and is retried next run.
            continue
    return f"Instagram publishing calls confirmed: {count}; other due posts remain queued"


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--poll", action="store_true", help="Discover files and reconcile already-posted items")
    parser.add_argument("--process-one", action="store_true", help="Process one queued stream")
    parser.add_argument("--publish-social-due", action="store_true", help="Publish scheduled Instagram Reels")
    args = parser.parse_args()
    if not inside_working_hours():
        print("Outside working hours; Drive was not accessed.")
        return 0
    try:
        if args.poll:
            added, pending, queued = poll()
            print(f"Drive inbox checked; new videos queued: {added}; pending videos: {pending}; delete requests queued: {queued}.")
            return 0
        if args.process_one:
            print(process_one())
            return 0
        if args.publish_social_due:
            print(publish_social_due())
            return 0
        parser.error("choose --poll or --process-one")
    except Exception as exc:
        print(f"Drive media workflow failed ({type(exc).__name__}); details and private values omitted.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

