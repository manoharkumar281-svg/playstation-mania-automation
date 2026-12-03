"""Read-only YouTube channel and Analytics API sync to private Google Sheets."""
from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google.oauth2.service_account import Credentials as ServiceAccountCredentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

TZ = ZoneInfo("Asia/Kolkata")
SHEET_SCOPE = "https://www.googleapis.com/auth/spreadsheets"
YOUTUBE_SCOPE = "https://www.googleapis.com/auth/youtube.readonly"
SNAPSHOT_TAB = "YouTube Snapshot"
DAILY_TAB = "YouTube Daily"
SNAPSHOT_HEADERS = [
    "Captured At (IST)", "Channel ID", "Channel Title", "Subscribers (API rounded)",
    "Lifetime Views", "Public Video Count", "Analytics Start", "Analytics End",
    "Estimated Watch Hours (all content)", "Data note",
]
DAILY_HEADERS = [
    "Date", "Content Type", "Views", "Estimated Minutes Watched",
    "Subscribers Gained", "Subscribers Lost", "Average View Duration (seconds)",
]
SCOPES = [YOUTUBE_SCOPE]


def youtube_service():
    raw = os.environ.get("GOOGLE_USER_OAUTH_JSON", "")
    if not raw.strip():
        raise RuntimeError("Missing GOOGLE_USER_OAUTH_JSON secret")
    try:
        credentials = Credentials.from_authorized_user_info(json.loads(raw), scopes=SCOPES)
    except (json.JSONDecodeError, ValueError, KeyError, TypeError) as exc:
        raise RuntimeError("GOOGLE_USER_OAUTH_JSON is not valid authorized-user JSON") from exc
    if not credentials.valid:
        if not credentials.refresh_token:
            raise RuntimeError("YouTube OAuth credential has no refresh token")
        credentials.refresh(Request())
    return build("youtube", "v3", credentials=credentials, cache_discovery=False), build(
        "youtubeAnalytics", "v2", credentials=credentials, cache_discovery=False
    )


def sheets_service():
    raw = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "")
    if not raw.strip():
        raise RuntimeError("Missing GOOGLE_SERVICE_ACCOUNT_JSON secret")
    try:
        credentials = ServiceAccountCredentials.from_service_account_info(
            json.loads(raw), scopes=[SHEET_SCOPE]
        )
    except (json.JSONDecodeError, ValueError, KeyError, TypeError) as exc:
        raise RuntimeError("GOOGLE_SERVICE_ACCOUNT_JSON is not valid service-account JSON") from exc
    return build("sheets", "v4", credentials=credentials, cache_discovery=False)


def ensure_tab(sheets, spreadsheet_id: str, tab: str, headers: list[str]) -> None:
    book = sheets.spreadsheets().get(
        spreadsheetId=spreadsheet_id, fields="sheets.properties.title"
    ).execute()
    titles = {item.get("properties", {}).get("title", "") for item in book.get("sheets", [])}
    if tab not in titles:
        sheets.spreadsheets().batchUpdate(
            spreadsheetId=spreadsheet_id,
            body={"requests": [{"addSheet": {"properties": {"title": tab}}}]},
        ).execute()
    current = sheets.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id, range=f"'{tab}'!A1:{chr(64 + len(headers))}1"
    ).execute().get("values", [])
    if not current or not current[0]:
        sheets.spreadsheets().values().update(
            spreadsheetId=spreadsheet_id,
            range=f"'{tab}'!A1:{chr(64 + len(headers))}1",
            valueInputOption="RAW", body={"values": [headers]},
        ).execute()
    elif current[0][:len(headers)] != headers:
        raise RuntimeError(f"Sheet tab schema mismatch: {tab}")


def write_rows(sheets, spreadsheet_id: str, tab: str, rows: list[list[object]]) -> None:
    # Replace the daily snapshot so repeated runs do not create duplicate dates.
    sheets.spreadsheets().values().clear(
        spreadsheetId=spreadsheet_id, range=f"'{tab}'!A2:Z"
    ).execute()
    if rows:
        sheets.spreadsheets().values().update(
            spreadsheetId=spreadsheet_id,
            range=f"'{tab}'!A2",
            valueInputOption="RAW",
            body={"values": rows},
        ).execute()


def sync_youtube() -> tuple[int, date, date]:
    spreadsheet_id = os.environ.get("GOOGLE_SHEET_ID", "").strip()
    if not spreadsheet_id:
        raise RuntimeError("Missing GOOGLE_SHEET_ID secret")

    youtube, analytics = youtube_service()
    sheets = sheets_service()
    channels = youtube.channels().list(part="snippet,statistics", mine=True).execute()
    items = channels.get("items", [])
    if not items:
        raise RuntimeError("No YouTube channel was returned for the authorized account")
    channel = items[0]
    stats = channel.get("statistics", {})
    snippet = channel.get("snippet", {})

    today = datetime.now(TZ).date()
    end_date = today - timedelta(days=1)
    start_date = end_date - timedelta(days=364)
    report = analytics.reports().query(
        ids="channel==MINE",
        startDate=start_date.isoformat(),
        endDate=end_date.isoformat(),
        metrics="views,estimatedMinutesWatched,subscribersGained,subscribersLost,averageViewDuration",
        dimensions="day,creatorContentType",
        sort="day,creatorContentType",
    ).execute()

    headers = [item.get("name") for item in report.get("columnHeaders", [])]
    data_rows = report.get("rows", [])
    index = {name: position for position, name in enumerate(headers)}

    def get(row, key, fallback=""):
        pos = index.get(key)
        return row[pos] if pos is not None and pos < len(row) else fallback

    daily_rows = []
    watched_minutes = 0.0
    for row in data_rows:
        minutes = float(get(row, "estimatedMinutesWatched", 0) or 0)
        watched_minutes += minutes
        daily_rows.append([
            get(row, "day"), get(row, "creatorContentType"),
            get(row, "views", 0), minutes,
            get(row, "subscribersGained", 0), get(row, "subscribersLost", 0),
            get(row, "averageViewDuration", 0),
        ])

    ensure_tab(sheets, spreadsheet_id, SNAPSHOT_TAB, SNAPSHOT_HEADERS)
    ensure_tab(sheets, spreadsheet_id, DAILY_TAB, DAILY_HEADERS)
    snapshot = [[
        datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S %Z"),
        channel.get("id", ""), snippet.get("title", ""),
        stats.get("subscriberCount", ""), stats.get("viewCount", ""),
        stats.get("videoCount", ""), start_date.isoformat(), end_date.isoformat(),
        round(watched_minutes / 60, 2),
        "Watch hours are API estimates across content types, not the Earn-tab eligible-hours total. Subscriber count is rounded by YouTube API.",
    ]]
    sheets.spreadsheets().values().update(
        spreadsheetId=spreadsheet_id,
        range=f"'{SNAPSHOT_TAB}'!A2:J2",
        valueInputOption="RAW", body={"values": snapshot},
    ).execute()
    write_rows(sheets, spreadsheet_id, DAILY_TAB, daily_rows)
    return len(daily_rows), start_date, end_date


def main() -> int:
    try:
        count, start_date, end_date = sync_youtube()
    except HttpError as exc:
        status = getattr(getattr(exc, "resp", None), "status", "unknown")
        print(f"YouTube/Sheets sync failed (HTTP {status}); response body omitted.")
        return 1
    except Exception as exc:
        print(f"YouTube/Sheets sync failed ({type(exc).__name__}); details omitted.")
        return 1
    print(f"YouTube metrics synced: {count} daily rows from {start_date} through {end_date}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

