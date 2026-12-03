"""Build/send the daily report once per IST date, with a durable send marker."""
from __future__ import annotations
import base64, json, os
from datetime import datetime, time
from email.mime.text import MIMEText
from zoneinfo import ZoneInfo
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google.oauth2.service_account import Credentials as SACredentials
from googleapiclient.discovery import build

TZ=ZoneInfo("Asia/Kolkata")
SHEET_SCOPE="https://www.googleapis.com/auth/spreadsheets"
GMAIL_SCOPE="https://www.googleapis.com/auth/gmail.send"
REPORT_TAB="Daily Report Log"
REPORT_HEADERS=["Date (IST)","Status","Started At (IST)","Sent At (IST)","Gmail Message ID","Note"]

def sheets_service():
    info=json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"])
    creds=SACredentials.from_service_account_info(info,scopes=[SHEET_SCOPE])
    return build("sheets","v4",credentials=creds,cache_discovery=False)

def gmail_service():
    info=json.loads(os.environ["GOOGLE_USER_OAUTH_JSON"])
    creds=Credentials.from_authorized_user_info(info,scopes=[GMAIL_SCOPE])
    if not creds.valid:
        if not creds.refresh_token: raise RuntimeError("Gmail credential has no refresh token")
        creds.refresh(Request())
    return build("gmail","v1",credentials=creds,cache_discovery=False)

def values(api,sheet_id,range_name):
    return api.spreadsheets().values().get(spreadsheetId=sheet_id,range=range_name).execute().get("values",[])

def ensure_log(api,sheet_id):
    book=api.spreadsheets().get(spreadsheetId=sheet_id,fields="sheets.properties.title").execute()
    names={x.get("properties",{}).get("title","") for x in book.get("sheets",[])}
    if REPORT_TAB not in names:
        api.spreadsheets().batchUpdate(spreadsheetId=sheet_id,body={"requests":[{"addSheet":{"properties":{"title":REPORT_TAB}}}]}).execute()
    head=values(api,sheet_id,f"'{REPORT_TAB}'!A1:F1")
    if not head or not head[0]:
        api.spreadsheets().values().update(spreadsheetId=sheet_id,range=f"'{REPORT_TAB}'!A1:F1",valueInputOption="RAW",body={"values":[REPORT_HEADERS]}).execute()
    elif head[0][:6]!=REPORT_HEADERS:
        raise RuntimeError("Daily Report Log header mismatch")

def report_text(api,sheet_id,now):
    snapshot=values(api,sheet_id,"'YouTube Snapshot'!A1:J2")
    schedule=values(api,sheet_id,"'Today Schedule'!A1:F100")
    pipeline=values(api,sheet_id,"'Pipeline'!A1:H100")
    agents=values(api,sheet_id,"'Agent Status'!A1:F100")
    activity=values(api,sheet_id,"'Activity Log'!A1:F500")
    playbook=values(api,sheet_id,"'Playbook'!A1:F500")
    today_key=now.date().isoformat()
    lines=["PlayStation Mania — Daily Report",f"Date: {now:%d %b %Y} (IST)",""]
    if len(snapshot)>1:
        data=dict(zip(snapshot[0],snapshot[1]))
        lines += ["YOUTUBE SNAPSHOT (API figures)",f"Channel: {data.get('Channel Title','Not connected')}",f"Subscribers (API rounded): {data.get('Subscribers (API rounded)','—')}",f"Lifetime views: {data.get('Lifetime Views','—')}",f"Estimated watch hours, all content: {data.get('Estimated Watch Hours (all content)','—')}","Earn eligible public watch hours must be checked in YouTube Studio.",""]
    else: lines += ["YouTube metrics have not synced yet.",""]
    lines.append("TODAY'S SCHEDULE")
    for row in schedule[1:]:
        row=(row+[""]*6)[:6]
        lines.append(f"{row[0]} — {row[1]} — {row[2]} — {row[3]}"+(f" — {row[4]}" if row[4] else ""))
    lines += ["","PIPELINE",f"Tracked assets: {max(0,len(pipeline)-1)}"]
    for row in pipeline[1:]:
        row=(row+[""]*8)[:8]
        lines.append(f"{row[0]} — {row[1]} — {row[3]}"+(f" — {row[6]}" if row[6] else ""))
    lines += ["","AGENT STATUS"]
    if len(agents)>1:
        for row in agents[1:]:
            row=(row+[""]*6)[:6]
            lines.append(f"{row[0]} — {row[1]} — {row[2]} — KPI: {row[3]} / score {row[4]}")
    else: lines.append("Agent KPI rows are not populated yet.")
    lines += ["","TODAY'S RECORDED ACTIVITY"]
    today_activity=[row for row in activity[1:] if row and str(row[0]).startswith(today_key)]
    if today_activity:
        for row in today_activity:
            row=(row+[""]*6)[:6]
            lines.append(f"{row[0]} — {row[1]} — {row[2]} — {row[3]}"+(f" — {row[4]}" if row[4] else "")+(f" — {row[5]}" if row[5] else ""))
    else: lines.append("No dated activity entries were recorded today.")
    lines += ["","TODAY'S PLAYBOOK LESSONS"]
    today_lessons=[row for row in playbook[1:] if row and str(row[0]).startswith(today_key)]
    if today_lessons:
        for row in today_lessons:
            row=(row+[""]*6)[:6]
            lines.append(f"{row[1] or 'Team'} — {row[3]}"+(f" Evidence: {row[4]}" if row[4] else "")+(f" Next experiment: {row[5]}" if row[5] else ""))
    else: lines.append("No dated lessons were recorded today.")
    lines += ["","TOMORROW'S PLAN","A confirmed next-day plan is not stored by the current scheduler. Add it to the private Sheet after the scheduling module is connected.","","WINS, PROBLEMS, AND FIXES","Use the dated Activity Log and Playbook entries above. Missing entries mean this report cannot infer a win, incident, or fix.","","This report contains only data recorded in the private Sheet.","PlayStation Mania automation"]
    return "\n".join(lines)

def send_if_due(now=None):
    now=now or datetime.now(TZ)
    if now.time()<time(21,0) or now.time()>time(21,59): return "Daily report not due."
    sheet_id=os.environ.get("GOOGLE_SHEET_ID","").strip()
    recipient=os.environ.get("CEO_EMAIL","").strip()
    if not sheet_id or not recipient: raise RuntimeError("Missing report recipient or sheet ID")
    api=sheets_service(); ensure_log(api,sheet_id)
    rows=values(api,sheet_id,f"'{REPORT_TAB}'!A2:F")
    date_key=now.date().isoformat()
    for row_num,row in enumerate(rows,start=2):
        if row and str(row[0])==date_key:
            status=str(row[1]) if len(row)>1 else ""
            if status in {"SENDING","SENT"}:
                return f"Daily report already {status.lower()} for {date_key}; skipped to prevent duplicates."
            target_row=row_num
            break
    else:
        target_row=len(rows)+2
    stamp=now.strftime("%Y-%m-%d %H:%M:%S %Z")
    # Persist SENDING before the network call. If the run is interrupted, leave
    # the marker for manual reconciliation rather than risk sending duplicates.
    api.spreadsheets().values().update(spreadsheetId=sheet_id,range=f"'{REPORT_TAB}'!A{target_row}:F{target_row}",valueInputOption="RAW",body={"values":[[date_key,"SENDING",stamp,"","","Awaiting Gmail API response"]]}).execute()
    message=MIMEText(report_text(api,sheet_id,now),"plain","utf-8")
    message["to"]=recipient
    message["subject"]=f"PlayStation Mania daily report — {date_key} IST"
    raw=base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
    sent=gmail_service().users().messages().send(userId="me",body={"raw":raw}).execute()
    api.spreadsheets().values().update(spreadsheetId=sheet_id,range=f"'{REPORT_TAB}'!B{target_row}:F{target_row}",valueInputOption="RAW",body={"values":[["SENT",stamp,stamp,sent.get("id",""),"Sent via Gmail API"]]}).execute()
    return f"Daily report sent for {date_key}."

if __name__=="__main__":
    print(send_if_due())
