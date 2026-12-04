"""CEO task routing and progress for the PlayStation Mania dashboard.

The eight roles are coordinated by one scheduled workflow. This module creates
reviewable text drafts and plans; it does not perform arbitrary account actions.
"""
from __future__ import annotations

import re
from datetime import datetime
from zoneinfo import ZoneInfo

from gemini_drafts import GeminiRequestError, generate_draft

TZ = ZoneInfo("Asia/Kolkata")
MAX_INPUT_CHARS = 2000
INSTRUCTIONS = "'Instructions'!"
AGENT_RANGE = "'Agent Status'!"
ACTIVITY_RANGE = "'Activity Log'!"

AGENTS = [
    ("Director", "Routes CEO instructions and reports progress"),
    ("Stream Scout", "Plans source intake and checks supplied stream details"),
    ("Shorts Producer", "Drafts vertical short scripts, hooks, and captions"),
    ("Long-form Editor", "Plans long-form structure and drafts narration"),
    ("Creative & Voice Producer", "Drafts thumbnail concepts and voice-over scripts"),
    ("Content Strategist & SEO Lead", "Drafts content strategy, titles, and descriptions"),
    ("Publishing & Community Manager", "Drafts publishing copy and community response options"),
    ("Analytics & Quality Lead", "Reviews supplied metrics and creates quality checklists"),
]
ROLES = {name.upper(): name for name, _ in AGENTS[1:]}
ALIASES = {
    "AI_DRAFT": "Content Strategist & SEO Lead",
    "SEO": "Content Strategist & SEO Lead",
    "STRATEGY": "Content Strategist & SEO Lead",
    "CREATIVE": "Creative & Voice Producer",
    "VOICE": "Creative & Voice Producer",
    "EDITOR": "Long-form Editor",
    "SHORTS": "Shorts Producer",
    "ANALYTICS": "Analytics & Quality Lead",
    "PUBLISHING": "Publishing & Community Manager",
    "SCOUT": "Stream Scout",
}
HEADERS = [
    "Instruction ID", "Created At (IST)", "Instruction", "Target", "Status",
    "Acknowledged At (IST)", "Completed At (IST)", "Result", "Assigned Agent", "Progress",
]
AGENT_HEADERS = ["Agent", "Status", "Current Task", "KPI", "Score", "Lesson"]
ACTIVITY_HEADERS = ["Time (IST)", "Module", "Action", "Status", "Reference", "Details"]

ROLE_PROMPTS = {
    "Stream Scout": "Make a source-intake checklist or stream research plan. Use only details the CEO supplied; do not claim to access Drive or discover files.",
    "Shorts Producer": "Create a reviewable YouTube Shorts concept/script. Include a hook, concise voice-over, on-screen captions, and a title. Do not claim a video was edited.",
    "Long-form Editor": "Create a reviewable long-form video outline and narration/editing plan. Do not claim a video was rendered.",
    "Creative & Voice Producer": "Create thumbnail concepts and/or a voice-over script, as requested. This is text only; do not claim an image or audio file was generated.",
    "Content Strategist & SEO Lead": "Create gaming-media strategy, title, description, or idea drafts as requested. Do not invent facts or metrics.",
    "Publishing & Community Manager": "Draft publishing metadata or optional reply suggestions. Do not post, send, or claim that a reply was published.",
    "Analytics & Quality Lead": "Analyze only metrics the CEO supplied, or provide a release/compliance checklist. Never invent analytics.",
}
ROUTE_RULES = [
    ("Stream Scout", ("stream", "source", "drive", "inbox", "intake", "gameplay")),
    ("Shorts Producer", ("short", "shorts", "reel", "vertical", "caption")),
    ("Long-form Editor", ("long video", "long-form", "long form", "highlight", "edit", "narration")),
    ("Creative & Voice Producer", ("thumbnail", "voice-over", "voice over", "voiceover", "visual concept")),
    ("Publishing & Community Manager", ("publish", "publishing", "community", "reply", "facebook", "instagram", "youtube post")),
    ("Analytics & Quality Lead", ("analytics", "metric", "views", "subscriber", "quality", "compliance", "report")),
]

def stamp():
    return datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S %Z")

def cell(row, index):
    return str(row[index]).strip() if len(row) > index and row[index] is not None else ""

def ensure_tab(api, spreadsheet_id, title):
    book = api.spreadsheets().get(
        spreadsheetId=spreadsheet_id, fields="sheets.properties.title"
    ).execute()
    names = {item.get("properties", {}).get("title", "") for item in book.get("sheets", [])}
    if title not in names:
        api.spreadsheets().batchUpdate(
            spreadsheetId=spreadsheet_id,
            body={"requests": [{"addSheet": {"properties": {"title": title}}}]},
        ).execute()

def write_values(api, spreadsheet_id, range_name, rows):
    api.spreadsheets().values().update(
        spreadsheetId=spreadsheet_id,
        range=range_name,
        valueInputOption="RAW",
        body={"values": rows},
    ).execute()

def ensure_agent_dashboard(api, spreadsheet_id):
    """Ensure the task/progress tabs use the eight-role roster."""
    for tab in ("Dashboard", "Instructions", "Agent Status", "Activity Log"):
        ensure_tab(api, spreadsheet_id, tab)

    write_values(api, spreadsheet_id, INSTRUCTIONS + "A1:J1", [HEADERS])
    current = api.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id, range=AGENT_RANGE + "A1:F20"
    ).execute().get("values", [])
    write_values(api, spreadsheet_id, AGENT_RANGE + "A1:F9", [AGENT_HEADERS] + [
        [name, "READY", "Waiting for CEO instructions" if name == "Director" else "Waiting for assigned task",
         description, "", ""]
        for name, description in AGENTS
    ])
    # Remove only surplus rows from the old seeded roster (not user-entered history).
    if len(current) > 9:
        api.spreadsheets().values().clear(
            spreadsheetId=spreadsheet_id, range=AGENT_RANGE + "A10:F12", body={}
        ).execute()

    api.spreadsheets().values().update(
        spreadsheetId=spreadsheet_id,
        range="'Dashboard'!A13:C17",
        valueInputOption="USER_ENTERED",
        body={"values": [
            ["Open CEO tasks", '=COUNTIF(Instructions!E:E,"NEW")+COUNTIF(Instructions!E:E,"ACKNOWLEDGED")+COUNTIF(Instructions!E:E,"IN_PROGRESS")', "Check Instructions for assigned agent and progress"],
            ["Completed CEO tasks", '=COUNTIF(Instructions!E:E,"DONE")', "Review each result in Instructions"],
            ["Blocked CEO tasks", '=COUNTIF(Instructions!E:E,"BLOCKED")', "Read the row result and correct the request"],
            ["Active roles", 8, "Director plus seven specialists; one scheduled coordinator"],
            ["Latest task progress", '=IFERROR(LOOKUP(2,1/(Instructions!A:A<>""),Instructions!J:J),"No task yet")', "Latest status note from Instructions"],
        ]},
    ).execute()

    activity = api.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id, range=ACTIVITY_RANGE + "A1:F1"
    ).execute().get("values", [])
    if not activity or activity[0][:6] != ACTIVITY_HEADERS:
        write_values(api, spreadsheet_id, ACTIVITY_RANGE + "A1:F1", [ACTIVITY_HEADERS])

def log_event(api, spreadsheet_id, action, status, instruction_id, details):
    api.spreadsheets().values().append(
        spreadsheetId=spreadsheet_id,
        range=ACTIVITY_RANGE + "A:F",
        valueInputOption="RAW",
        insertDataOption="INSERT_ROWS",
        body={"values": [[stamp(), "Director", action, status, instruction_id, details]]},
    ).execute()

def update_agent(api, spreadsheet_id, name, status, task):
    rows = api.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id, range=AGENT_RANGE + "A2:F9"
    ).execute().get("values", [])
    for sheet_row, row in enumerate(rows, start=2):
        if cell(row, 0) == name:
            values = [cell(row, i) for i in range(6)]
            values[1] = status
            values[2] = task
            write_values(api, spreadsheet_id, AGENT_RANGE + f"A{sheet_row}:F{sheet_row}", [values])
            return

def instruction_rows(api, spreadsheet_id):
    return api.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id,
        range=INSTRUCTIONS + "A2:J",
        valueRenderOption="FORMATTED_VALUE",
    ).execute().get("values", [])

def save_instruction(api, spreadsheet_id, sheet_row, values):
    write_values(api, spreadsheet_id, INSTRUCTIONS + f"A{sheet_row}:J{sheet_row}", [values])

def contains_sensitive_data(text):
    patterns = (
        r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
        r"(?i)\b(?:api[_ -]?key|access[_ -]?token|refresh[_ -]?token|password|secret|bearer)\b",
        r"\b(?:\+?\d[\d ()-]{8,}\d)\b",
    )
    return any(re.search(pattern, text) for pattern in patterns)

def route(target, instruction):
    normalized = target.strip().upper()
    if normalized in ("", "DIRECTOR", "AUTO"):
        lower = instruction.lower()
        for agent, terms in ROUTE_RULES:
            if any(term in lower for term in terms):
                return agent
        return "Content Strategist & SEO Lead"
    if normalized in ROLES:
        return ROLES[normalized]
    alias = ALIASES.get(normalized)
    return alias

def create_prompt(agent, instruction):
    role = ROLE_PROMPTS[agent]
    return (
        "CEO instruction for PlayStation Mania:\n" + instruction
        + "\n\nPrepare a concise, reviewable work product. "
        + "Do not perform external actions. " + role
    )

def process_one(api, spreadsheet_id):
    """Process at most one CEO instruction; leave quota failures queued for retry."""
    rows = instruction_rows(api, spreadsheet_id)
    for sheet_row, row in enumerate(rows, start=2):
        values = [cell(row, i) for i in range(10)]
        instruction, target, status = values[2], values[3], values[4].upper()
        if not instruction or status != "ACKNOWLEDGED":
            continue

        instruction_id = values[0] or f"sheet-row-{sheet_row}"
        if len(instruction) > MAX_INPUT_CHARS:
            values[4] = "BLOCKED"
            values[6] = stamp()
            values[7] = "No action taken: shorten this instruction to 3000 characters."
            values[8] = ""
            values[9] = "BLOCKED: instruction too long"
            save_instruction(api, spreadsheet_id, sheet_row, values)
            log_event(api, spreadsheet_id, "Instruction blocked", "BLOCKED", instruction_id, "Instruction exceeded the text limit.")
            return "Blocked one oversized instruction; shorten it and resubmit."

        if contains_sensitive_data(instruction):
            values[4] = "BLOCKED"
            values[6] = stamp()
            values[7] = "No action taken: remove contact details or credentials, then resubmit."
            values[8] = ""
            values[9] = "BLOCKED: sensitive text detected"
            save_instruction(api, spreadsheet_id, sheet_row, values)
            log_event(api, spreadsheet_id, "Instruction blocked", "BLOCKED", instruction_id, "Sensitive-looking text detected; task content omitted.")
            return "Blocked one instruction containing contact details or credential-like text."

        agent = route(target, instruction)
        if not agent:
            values[4] = "BLOCKED"
            values[6] = stamp()
            values[7] = "No action taken: choose Director or one of the seven listed specialists."
            values[9] = "BLOCKED: unsupported target"
            save_instruction(api, spreadsheet_id, sheet_row, values)
            log_event(api, spreadsheet_id, "Instruction blocked", "BLOCKED", instruction_id, "Unsupported agent target.")
            return "Blocked one instruction with an unsupported target."

        values[4] = "IN_PROGRESS"
        values[8] = agent
        values[9] = "Assigned; preparing a reviewable draft or plan."
        save_instruction(api, spreadsheet_id, sheet_row, values)
        update_agent(api, spreadsheet_id, "Director", "WORKING", "Routing CEO instruction " + instruction_id)
        update_agent(api, spreadsheet_id, agent, "WORKING", "Preparing CEO instruction " + instruction_id)
        log_event(api, spreadsheet_id, "Instruction assigned", "IN_PROGRESS", instruction_id, "Assigned to " + agent + "; task text omitted.")

        try:
            draft = generate_draft(create_prompt(agent, instruction))
        except GeminiRequestError:
            values[4] = "ACKNOWLEDGED"
            values[8] = agent
            values[9] = "Waiting for Gemini free quota or configuration; will retry."
            save_instruction(api, spreadsheet_id, sheet_row, values)
            update_agent(api, spreadsheet_id, agent, "READY", "Queued for retry")
            update_agent(api, spreadsheet_id, "Director", "READY", "Waiting for CEO instructions")
            log_event(api, spreadsheet_id, "Instruction deferred", "QUEUED", instruction_id, "Free AI request unavailable; no paid fallback.")
            raise

        if contains_sensitive_data(draft):
            values[4] = "BLOCKED"
            values[6] = stamp()
            values[7] = "No draft saved: generated text was withheld by the privacy filter."
            values[9] = "BLOCKED: privacy filter"
            save_instruction(api, spreadsheet_id, sheet_row, values)
            update_agent(api, spreadsheet_id, agent, "READY", "Draft withheld by privacy filter")
            update_agent(api, spreadsheet_id, "Director", "READY", "Waiting for CEO instructions")
            log_event(api, spreadsheet_id, "Draft withheld", "BLOCKED", instruction_id, "Privacy filter withheld output.")
            return "Withheld one generated draft because it matched the privacy filter."

        values[4] = "DONE"
        values[6] = stamp()
        values[7] = draft[:8000]
        values[8] = agent
        values[9] = "Completed; review Result in this row."
        save_instruction(api, spreadsheet_id, sheet_row, values)
        update_agent(api, spreadsheet_id, agent, "READY", "Completed instruction " + instruction_id)
        update_agent(api, spreadsheet_id, "Director", "READY", "Waiting for CEO instructions")
        log_event(api, spreadsheet_id, "Draft or plan completed", "DONE", instruction_id, "Saved to Instructions.Result for CEO review.")
        return "Completed one instruction for " + agent + "; result saved in the Sheet for review."

    update_agent(api, spreadsheet_id, "Director", "READY", "Waiting for CEO instructions")
    return "No acknowledged CEO instruction is waiting."
