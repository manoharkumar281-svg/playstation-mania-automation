# CEO task dashboard

The private **Playmania Dashboard** Google Sheet is the place to give instructions and follow the eight-role team.

## Give the Director a task

1. Open the private Google Sheet named **Playmania Dashboard** in your personal Google account.
2. Open the **Instructions** tab and add a row.
3. Enter your request in **Instruction**. Keep it under 2,000 characters and do not include credentials, email addresses, phone numbers, or other private contact details.
4. In **Target**, enter `DIRECTOR` or leave it blank for automatic assignment. You can instead name one of the seven specialists: `Stream Scout`, `Shorts Producer`, `Long-form Editor`, `Creative & Voice Producer`, `Content Strategist & SEO Lead`, `Publishing & Community Manager`, or `Analytics & Quality Lead`.
5. Set **Status** to `NEW`. The scheduler fills in the instruction ID, assignment, timestamps, and progress.

## Follow the work

- **Dashboard** shows counts for open, completed, and blocked tasks, plus the latest progress note.
- **Instructions** shows each request, assigned role, status, progress, and the result. Read the **Result** cell when the status becomes `DONE`.
- **Agent Status** shows the Director and seven specialist roles, and which role is working on the current task.
- **Activity Log** shows high-level task events. It deliberately omits the full instruction text.

The scheduled workflow checks every 30 minutes during 11:30 AM–10:00 PM IST. GitHub may delay or skip scheduled runs. It processes at most one CEO instruction per run. This is one scheduled coordinator using role-specific prompts; the eight rows are not eight independent always-on services.

## Start a safe manual dashboard run

In the repository, open **Actions → PlayStation Mania scheduler → Run workflow** and leave **mode** set to `dashboard_only`. Start it during 11:30 AM–10:00 PM IST; the scheduler exits outside that window. This runs the instruction queue and dashboard update without starting the Drive media job. Scheduled runs continue to run both jobs.

Choose `full` only when you intentionally want the Drive inbox job to process or publish eligible media. That job may render and publish content and can delete a Drive source after publication is confirmed.

## What these roles can do

The CEO instruction box produces reviewable gaming-media text: ideas, scripts, outlines, metadata, plans, checklists, and analysis of metrics you provide. It does not execute arbitrary computer tasks, post community replies, generate image/audio files, or perform account/permission changes. Existing media publishing remains a separate pipeline with its own setup and publishing rules.

A repository secret named `GEMINI_API_KEY` is required to generate task results. If it is absent or the free quota is temporarily unavailable, the task stays queued for a later run; there is no paid fallback. No new secret is required for this dashboard feature.
