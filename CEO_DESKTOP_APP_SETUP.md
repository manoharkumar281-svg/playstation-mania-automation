# PlayStation Mania CEO desktop app

This is an installable desktop-style dashboard backed by the private **Playmania Dashboard** Google Sheet. Its Apps Script bridge runs on Google's free Apps Script service, reads and updates only that Sheet, and contains no account credentials. The GitHub Actions scheduler continues working in the cloud when the laptop is off; the desktop app is for viewing status and submitting instructions.

## One-time setup on Windows

1. Sign in to the personal Gmail account that owns the private **Playmania Dashboard** Sheet.
2. In that Sheet, open **Extensions → Apps Script**. Create a separate bound script project for this CEO app; do not add these files to the existing Drive deletion script.
3. In the Apps Script editor, replace Code.gs with the contents of [Code.gs](apps_script/ceo_dashboard_app/Code.gs). Add an HTML file named CEO_Dashboard and paste [CEO_Dashboard.html](apps_script/ceo_dashboard_app/CEO_Dashboard.html).
4. Open **Project Settings → Show "appsscript.json" manifest file**, then replace its contents with [appsscript.json](apps_script/ceo_dashboard_app/appsscript.json).
5. In the function list, choose installDashboard and click **Run**. Approve the one-time Google Sheets access for this Apps Script project with the same personal Gmail account. This saves the Sheet ID in that private script's properties, seeds the eight-role roster, and preserves existing task rows.
6. Choose **Deploy → New deployment → Web app**. Set **Execute as** to **User accessing the web app**, and limit access to **Only myself**. Deploy and copy the web app URL.
7. Open the URL in Chrome or Edge while signed in to that same Gmail account. In Chrome, use **⋮ → Save and share → Create shortcut… → Open as window**. In Edge, use **… → Apps → Install this site as an app**. Pin it to Start or the taskbar.

The dashboard reads **Agent Status**, **Instructions**, **Activity Log**, **Pipeline**, **Today Schedule**, and channel metrics from the private Sheet. The instruction box writes a NEW row; the GitHub scheduler assigns it on a successful run. Results stay in the Sheet and appear in the app after refresh.

## What the app shows

- CEO overview: team size, currently working roles, open/completed/blocked tasks, pipeline count, and channel snapshot.
- Team: each of the eight roles, status, current task, KPI, score, and lesson.
- Instructions: request, assigned role, status, timestamps, progress, and result.
- Pipeline and schedule: media stages and planned content.
- Activity log: recent high-level events.
- A private instruction form for the Director or a named specialist.

The roles run as a scheduled coordinator, not eight separate always-on workers. Their instruction handler creates reviewable gaming-media drafts and plans; it does not execute arbitrary computer tasks, post community replies, generate image/audio files, or change account permissions. The separate media workflow may publish eligible media when its own configuration and schedule permit.

The app does not need GEMINI_API_KEY to display the dashboard. That secret is needed only for generated instruction results. If it is absent or the free quota is exhausted, tasks remain queued for a later scheduler run.

No card, VM, paid API, local credential file, or token pasted into chat is used by this app. The first Apps Script authorization and deployment must be completed by the owner in Google; the workspace cannot deploy to the personal account.

