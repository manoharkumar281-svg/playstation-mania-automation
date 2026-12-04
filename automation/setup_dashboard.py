"""Create the dashboard and operational tabs in the private Google Sheet."""
from __future__ import annotations
import json, os, re
from urllib.parse import urlparse

CURRENT_STAGE = "starting"

from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build

SCOPE = "https://www.googleapis.com/auth/spreadsheets"
TABS = {
    "Dashboard": ["Metric", "Value", "Notes"],
    "Instructions": ["Instruction ID", "Created At (IST)", "Instruction", "Target", "Status", "Acknowledged At (IST)", "Completed At (IST)", "Result"],
    "Today Schedule": ["Time (IST)", "Platform", "Content", "Status", "Post URL", "Notes"],
    "Agent Status": ["Agent", "Status", "Current Task", "KPI", "Score", "Lesson"],
    "Pipeline": ["Asset ID", "Game", "Source Stream", "Stage", "Clip Score", "Output File", "Post URL", "Updated At (IST)"],
    "Activity Log": ["Time (IST)", "Module", "Action", "Status", "Reference", "Details"],
    "Playbook": ["Date (IST)", "Agent", "Type", "Lesson or hypothesis", "Evidence", "Next experiment"],
    "Instagram Daily": ["Date (IST)", "Account", "Followers", "Reach", "Plays", "Watch time (seconds)", "Shares", "Saves", "Source / note"],
    "Facebook Daily": ["Date (IST)", "Page", "Followers", "Reach", "Video views", "Watch time (seconds)", "Shares", "Source / note"],
}
AGENTS = [
    ["Director", "WAITING FOR DEPLOYMENT", "", "subscriber and eligible-hour progress; policy incidents", "", ""],
    ["Stream Scout", "WAITING FOR SOURCE HANDOFF", "", "streams processed within 2 hours in working window", "", ""],
    ["Shorts Producer", "WAITING FOR SOURCE HANDOFF", "", "retention; swipe-away; subscribers gained", "", ""],
    ["Long-form Editor", "WAITING FOR SOURCE HANDOFF", "", "average view duration; eligible watch hours", "", ""],
    ["Thumbnail & Design Lead", "WAITING FOR ASSETS", "", "CTR; winning thumbnail rate", "", ""],
    ["Voice-over Artist", "WAITING FOR SOURCE HANDOFF", "", "voiced vs non-voiced retention", "", ""],
    ["Content Strategist & SEO Lead", "DRAFT-ONLY MODULE", "", "impressions; search traffic; CTR", "", ""],
    ["Social Media Manager", "WAITING FOR ACCOUNT GRANTS", "", "on-time publishing; followers; reach", "", ""],
    ["Community Manager", "NOT CONNECTED", "", "reply rate; returning viewers; collaborations", "", ""],
    ["Analytics Lead", "PARTIAL MODULE", "YouTube API snapshot only", "data coverage and report delivery", "", ""],
    ["Quality & Compliance Checker", "MANUAL GATE REQUIRED", "", "policy issues; documented checks", "", ""],
]
SCHEDULE = [
    ["12:30", "Community", "Reply window", "PENDING", "", ""],
    ["13:00", "YouTube/Facebook", "Short #1 / post #1", "PENDING", "", ""],
    ["14:00", "Instagram", "Reel #1 on both pages", "PENDING", "", ""],
    ["16:00", "Community", "Reply window", "PENDING", "", ""],
    ["18:00", "YouTube", "Long-form video", "PENDING", "", ""],
    ["19:00", "YouTube", "Short #2", "PENDING", "", ""],
    ["19:30", "Community", "Reply window", "PENDING", "", ""],
    ["20:00", "Instagram/Facebook", "Reel #2 / post #2", "PENDING", "", ""],
    ["20:30", "Analytics", "Daily metrics sync", "PENDING", "", ""],
    ["21:00", "Email", "Daily report", "PENDING", "", ""],
    ["21:30", "YouTube", "Short #3", "PENDING", "", ""],
    ["21:45", "Community", "Reply window", "PENDING", "", ""],
]
DASHBOARD = [
    ["Captured at (IST)", "=IFERROR('YouTube Snapshot'!A2,\"Connect YouTube\")", "YouTube API update time"],
    ["Channel", "=IFERROR('YouTube Snapshot'!C2,\"Connect YouTube\")", "Verify this is Playmania281"],
    ["Subscribers (API rounded)", "=IFERROR('YouTube Snapshot'!D2,\"\")", "Exact count is in YouTube Studio"],
    ["Lifetime views", "=IFERROR('YouTube Snapshot'!E2,\"\")", "YouTube Data API"],
    ["Public video count", "=IFERROR('YouTube Snapshot'!F2,\"\")", "YouTube Data API"],
    ["Estimated watch hours (all content)", "=IFERROR('YouTube Snapshot'!I2,\"\")", "Not the Earn eligible public watch-hours total"],
    ["Expanded YPP eligible watch-hour target", 3000, "Where offered; confirm current India eligibility in YouTube Studio"],
    ["Full YPP subscriber target", 1000, "Verify current eligibility in YouTube Studio Earn"],
    ["Full YPP eligible hours target", 4000, "Verify current eligibility in YouTube Studio Earn"],
    ["Last synced analytics range", "=IFERROR('YouTube Snapshot'!G2&\" to \"&'YouTube Snapshot'!H2,\"\")", "Daily report may be delayed"],
]


def normalize_spreadsheet_id(value: str) -> str:
    """Accept a raw Sheets ID or its standard docs.google.com link."""
    value = value.strip()
    if "://" in value:
        parsed = urlparse(value)
        if parsed.scheme != "https" or parsed.netloc not in {"docs.google.com", "www.docs.google.com"}:
            raise ValueError("unsupported spreadsheet URL")
        match = re.fullmatch(r"/spreadsheets/d/([A-Za-z0-9_-]+)(?:/.*)?", parsed.path)
        if not match:
            raise ValueError("unsupported spreadsheet URL")
        value = match.group(1)
    if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError("unsupported spreadsheet ID")
    return value


def main():
    global CURRENT_STAGE
    CURRENT_STAGE = "validating configuration"
    raw = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "")
    sheet_value = os.environ.get("GOOGLE_SHEET_ID", "").strip()
    if not raw.strip() or not sheet_value:
        raise SystemExit("Set GOOGLE_SERVICE_ACCOUNT_JSON and GOOGLE_SHEET_ID in the environment")
    try:
        spreadsheet_id = normalize_spreadsheet_id(sheet_value)
    except ValueError:
        raise SystemExit("GOOGLE_SHEET_ID must be a raw Sheet ID or a standard Google Sheets link; value omitted")
    CURRENT_STAGE = "loading service-account credentials"
    creds = Credentials.from_service_account_info(json.loads(raw), scopes=[SCOPE])
    CURRENT_STAGE = "connecting to the Sheets API"
    api = build("sheets", "v4", credentials=creds, cache_discovery=False)
    CURRENT_STAGE = "reading spreadsheet metadata"
    book = api.spreadsheets().get(spreadsheetId=spreadsheet_id, fields="sheets.properties").execute()
    properties = book.get("sheets", [])
    existing = {s["properties"]["title"]: s["properties"]["sheetId"] for s in properties}
    add_requests = [{"addSheet": {"properties": {"title": title}}} for title in TABS if title not in existing]
    if add_requests:
        CURRENT_STAGE = "creating missing tabs"
        api.spreadsheets().batchUpdate(spreadsheetId=spreadsheet_id, body={"requests": add_requests}).execute()
        CURRENT_STAGE = "rereading spreadsheet metadata"
        book = api.spreadsheets().get(spreadsheetId=spreadsheet_id, fields="sheets.properties").execute()
        existing = {s["properties"]["title"]: s["properties"]["sheetId"] for s in book.get("sheets", [])}

    CURRENT_STAGE = "checking and initializing dashboard tabs"
    for title, headers in TABS.items():
        current = api.spreadsheets().values().get(spreadsheetId=spreadsheet_id, range=f"'{title}'!A1:Z1").execute().get("values", [])
        if not current or not current[0]:
            api.spreadsheets().values().update(
                spreadsheetId=spreadsheet_id, range=f"'{title}'!A1:{chr(64+len(headers))}1",
                valueInputOption="RAW", body={"values": [headers]},
            ).execute()

    dashboard_existing = api.spreadsheets().values().get(spreadsheetId=spreadsheet_id, range="'Dashboard'!A2:C10").execute().get("values", [])
    if not dashboard_existing:
        api.spreadsheets().values().update(spreadsheetId=spreadsheet_id, range="'Dashboard'!A2", valueInputOption="USER_ENTERED", body={"values": DASHBOARD}).execute()
    schedule_existing = api.spreadsheets().values().get(spreadsheetId=spreadsheet_id, range="'Today Schedule'!A2:F2").execute().get("values", [])
    if not schedule_existing:
        api.spreadsheets().values().update(spreadsheetId=spreadsheet_id, range="'Today Schedule'!A2:F13", valueInputOption="RAW", body={"values": SCHEDULE}).execute()
    agents_existing = api.spreadsheets().values().get(spreadsheetId=spreadsheet_id, range="'Agent Status'!A2:F2").execute().get("values", [])
    if not agents_existing:
        api.spreadsheets().values().update(spreadsheetId=spreadsheet_id, range="'Agent Status'!A2:F12", valueInputOption="RAW", body={"values": AGENTS}).execute()

    CURRENT_STAGE = "applying dashboard formatting"
    fmt = []
    for title, sheet_id in existing.items():
        if title not in TABS:
            continue
        fmt.append({"updateSheetProperties": {"properties": {"sheetId": sheet_id, "gridProperties": {"frozenRowCount": 1}}, "fields": "gridProperties.frozenRowCount"}})
        fmt.append({"repeatCell": {"range": {"sheetId": sheet_id, "startRowIndex": 0, "endRowIndex": 1}, "cell": {"userEnteredFormat": {"backgroundColor": {"red": 0.10, "green": 0.16, "blue": 0.27}, "textFormat": {"foregroundColor": {"red": 1, "green": 1, "blue": 1}, "bold": True}}}, "fields": "userEnteredFormat(backgroundColor,textFormat)"}})
    api.spreadsheets().batchUpdate(spreadsheetId=spreadsheet_id, body={"requests": fmt}).execute()
    print("Dashboard tabs created/checked. Existing user rows were preserved.")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # This repository is public; keep API error bodies and exception details
        # out of Actions logs, which may contain IDs or account information.
        from googleapiclient.errors import HttpError
        if isinstance(exc, HttpError):
            status = getattr(getattr(exc, "resp", None), "status", "unknown")
            if status == 404:
                print(
                    f"Dashboard setup failed (Google API HTTP 404 while {CURRENT_STAGE}). "
                    "This workflow uses GOOGLE_SERVICE_ACCOUNT_JSON, not GOOGLE_USER_OAUTH_JSON. "
                    "Check that GOOGLE_SHEET_ID identifies the intended Sheet and that the service-account "
                    "credential in that secret is the same identity shared with Editor access. "
                    "IDs, account details, credentials, and the response body were omitted."
                )
            else:
                print(f"Dashboard setup failed (Google API HTTP {status} while {CURRENT_STAGE}); response details omitted.")
        else:
            print(f"Dashboard setup failed ({type(exc).__name__}); details omitted.")
        raise SystemExit(1)

