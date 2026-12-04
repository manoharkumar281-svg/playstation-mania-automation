"""Scheduler heartbeat, instructions, AI drafts, analytics, and nightly email."""
from __future__ import annotations
import os, sys, re
from urllib.parse import urlparse
from datetime import datetime, time
from zoneinfo import ZoneInfo
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
TZ=ZoneInfo("Asia/Kolkata"); START=time(11,30); STOP=time(22,0); ANALYTICS_START=time(20,30)
SHEET_SCOPE="https://www.googleapis.com/auth/spreadsheets"; TAB="Instructions"
HEADERS=["Instruction ID","Created At (IST)","Instruction","Target","Status","Acknowledged At (IST)","Completed At (IST)","Result","Assigned Agent","Progress"]
def normalize_spreadsheet_id(value):
    """Accept a raw Google Sheets ID or a standard Sheets URL."""
    value=value.strip()
    if "://" in value:
        parsed=urlparse(value)
        if parsed.scheme!="https" or parsed.netloc not in {"docs.google.com","www.docs.google.com"}:
            raise ValueError("unsupported spreadsheet URL")
        match=re.fullmatch(r"/spreadsheets/d/([A-Za-z0-9_-]+)(?:/.*)?",parsed.path)
        if not match: raise ValueError("unsupported spreadsheet URL")
        value=match.group(1)
    if not re.fullmatch(r"[A-Za-z0-9_-]+",value): raise ValueError("unsupported spreadsheet ID")
    return value
def sheets_service():
    import json
    raw=os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON","")
    if not raw.strip(): raise RuntimeError("Missing GOOGLE_SERVICE_ACCOUNT_JSON")
    creds=Credentials.from_service_account_info(json.loads(raw),scopes=[SHEET_SCOPE])
    return build("sheets","v4",credentials=creds,cache_discovery=False)
def row_value(row,index): return str(row[index]).strip() if len(row)>index and row[index] is not None else ""
def process_inbox(api,sheet_id,now):
    book=api.spreadsheets().get(spreadsheetId=sheet_id,fields="sheets.properties.title").execute()
    names={x.get("properties",{}).get("title","") for x in book.get("sheets",[])}
    if TAB not in names:
        api.spreadsheets().batchUpdate(spreadsheetId=sheet_id,body={"requests":[{"addSheet":{"properties":{"title":TAB}}}]}).execute()
    headers=api.spreadsheets().values().get(spreadsheetId=sheet_id,range="Instructions!A1:J1").execute().get("values",[])
    old_headers=HEADERS[:8]
    if not headers or not headers[0]:
        api.spreadsheets().values().update(spreadsheetId=sheet_id,range="Instructions!A1:J1",valueInputOption="RAW",body={"values":[HEADERS]}).execute()
    else:
        current=headers[0]
        if current[:8]!=old_headers:
            raise RuntimeError("Instructions tab schema mismatch")
        extras=current[8:10]
        if any(value and value not in HEADERS[8:] for value in extras):
            raise RuntimeError("Instructions tab schema mismatch")
        if current[:10]!=HEADERS:
            api.spreadsheets().values().update(spreadsheetId=sheet_id,range="Instructions!I1:J1",valueInputOption="RAW",body={"values":[HEADERS[8:]]}).execute()
    rows=api.spreadsheets().values().get(spreadsheetId=sheet_id,range="Instructions!A2:J",valueRenderOption="FORMATTED_VALUE").execute().get("values",[])
    import uuid
    supported={"DIRECTOR","AUTO","AI_DRAFT","STREAM SCOUT","SHORTS PRODUCER","LONG-FORM EDITOR","CREATIVE & VOICE PRODUCER","CONTENT STRATEGIST & SEO LEAD","PUBLISHING & COMMUNITY MANAGER","ANALYTICS & QUALITY LEAD"}
    stamp=now.strftime("%Y-%m-%d %H:%M:%S %Z")
    updates=[]
    for n,row in enumerate(rows,start=2):
        v=[row_value(row,i) for i in range(10)]
        instruction=v[2]
        target=v[3].strip().upper()
        status=v[4].upper()
        if not instruction:
            continue
        if not target and status in ("","NEW"):
            target="DIRECTOR"
            v[3]=target
        if status=="ACKNOWLEDGED" and target not in supported:
            v[4]="BLOCKED"; v[6]=stamp; v[7]="No action taken: choose Director or one of the seven active specialists."; v[9]="BLOCKED: unsupported target"
            updates.append({"range":f"Instructions!A{n}:J{n}","values":[v]})
            continue
        if status not in ("","NEW"):
            continue
        v[0]=v[0] or f"PMI-{uuid.uuid4().hex[:12].upper()}"
        v[1]=v[1] or stamp
        v[5]=stamp
        v[6]=""
        v[8]=""
        if target not in supported:
            v[4]="BLOCKED"
            v[7]="No action taken: choose Director or one of the seven active specialists."
            v[9]="BLOCKED: unsupported target"
        else:
            v[4]="ACKNOWLEDGED"
            v[7]="Received by Director; queued for agent assignment."
            v[9]="QUEUED"
        updates.append({"range":f"Instructions!A{n}:J{n}","values":[v]})
    if updates:
        api.spreadsheets().values().batchUpdate(spreadsheetId=sheet_id,body={"valueInputOption":"RAW","data":updates}).execute()
    return len(updates)
def should_sync(api,sheet_id,now):
    if os.environ.get("GITHUB_EVENT_NAME")=="workflow_dispatch": return True
    if now.time()<ANALYTICS_START: return False
    book=api.spreadsheets().get(spreadsheetId=sheet_id,fields="sheets.properties.title").execute()
    names={x.get("properties",{}).get("title","") for x in book.get("sheets",[])}
    if "YouTube Snapshot" not in names: return True
    vals=api.spreadsheets().values().get(spreadsheetId=sheet_id,range="'YouTube Snapshot'!A2:A2").execute().get("values",[])
    return not(vals and str(vals[0][0])[:10]==now.date().isoformat())
def main():
    global CURRENT_STAGE
    CURRENT_STAGE="validating configuration"
    now=datetime.now(TZ)
    if not START<=now.time()<=STOP:
        print(f"Outside working window ({now:%H:%M %Z}); no account access."); return 0
    sheet_value=os.environ.get("GOOGLE_SHEET_ID","").strip()
    if not sheet_value: print("Missing Google Sheet ID secret."); return 1
    try:
        sheet_id=normalize_spreadsheet_id(sheet_value)
    except ValueError:
        print("GOOGLE_SHEET_ID must be a raw Sheet ID or a standard Google Sheets URL; value omitted."); return 1
    # Downstream modules read this secret themselves; pass the validated ID to them too.
    os.environ["GOOGLE_SHEET_ID"]=sheet_id
    try:
        CURRENT_STAGE="reading instruction queue"
        from agent_director import GeminiRequestError, ensure_agent_dashboard, process_one
        api=sheets_service()
        ensure_agent_dashboard(api,sheet_id)
        ack=process_inbox(api,sheet_id,now)
        CURRENT_STAGE="processing the CEO instruction queue"
        try:
            ai_note=process_one(api,sheet_id)
        except GeminiRequestError as exc:
            # A missing key, exhausted free quota, or transient API failure must
            # not stop analytics or the daily report. The row remains pending.
            ai_note=f"CEO task pending ({exc}); other scheduled tasks will continue."
        CURRENT_STAGE="checking analytics schedule"
        analytics_note="not due/already synced"
        if should_sync(api,sheet_id,now):
            CURRENT_STAGE="syncing YouTube metrics"
            from youtube_metrics import sync_youtube
            n,start,end=sync_youtube(); analytics_note=f"synced {n} rows ({start} to {end})"
        report_note="not due"
        if time(21,0)<=now.time()<=time(21,59):
            CURRENT_STAGE="sending the daily report"
            from daily_report import send_if_due
            report_note=send_if_due(now)
    except HttpError as exc:
        status=getattr(getattr(exc,"resp",None),"status","unknown"); print(f"Scheduled run failed while {CURRENT_STAGE} (HTTP {status}); response body omitted."); return 1
    except Exception as exc:
        print(f"Scheduled run failed while {CURRENT_STAGE} ({type(exc).__name__}); details omitted."); return 1
    summary=f"## PlayStation Mania scheduler\n- IST time: `{now:%Y-%m-%d %H:%M %Z}`\n- New instructions acknowledged: {ack}\n- CEO task progress: {ai_note}\n- YouTube: {analytics_note}\n- Daily email: {report_note}"
    print(summary)
    p=os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p,"a",encoding="utf-8") as f:f.write(summary+"\n")
    return 0
if __name__=="__main__":sys.exit(main())
