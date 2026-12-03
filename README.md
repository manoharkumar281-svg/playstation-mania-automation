# PlayStation Mania automation

This folder is a repository-ready starter for the personal, no-card automation project. The personal GitHub account is signed in, but the public repository is still awaiting the user's action-time confirmation; no secrets or workflow run have been created or verified.

Start with [ONE_TIME_SETUP.md](ONE_TIME_SETUP.md). See [ROADMAP.md](ROADMAP.md) for measurable growth stages, [PLAYBOOK.md](PLAYBOOK.md) for the initial channel operating guide, and [LOOKER_STUDIO_SETUP.md](LOOKER_STUDIO_SETUP.md) to build the private phone-friendly report after the Sheet exists.

## What the scheduled workflow actually runs

`.github/workflows/scheduler.yml` runs a short Python job on a best-effort 30-minute GitHub schedule from 11:30 AM through 10:00 PM IST. When configured, it:

- reads the private Google Sheet's `Instructions` tab and marks new rows acknowledged;
- handles at most one supported `AI_DRAFT` task per run;
- syncs the available YouTube channel/video metrics after 8:30 PM IST;
- attempts one daily Gmail report during the 9 PM IST hour, logging its send status.

It does not currently publish content, render videos, run Whisper, respond to comments, or conduct agent training. GitHub scheduled jobs can be delayed or skipped, so this cannot guarantee exact-minute publishing or zero missed slots.

## Included commands, not yet connected to the scheduler

- YouTube metrics collection and scheduled upload of an already-rendered file.
- FFmpeg render helpers for short and long videos.
- Whisper/PySceneDetect media analysis and eSpeak NG voice-over.
- Facebook Page Reel and Instagram Reel publishing commands.
- Google Sheet dashboard/bootstrap helpers.

These components still require an orchestrator, durable queue, platform credentials, account eligibility/review where required, and a video file present in the runner. A PS5 stream archive is not downloadable through the YouTube Data API. The brief says you will not manually download/upload files, so the system needs a permitted automated source handoff before it can edit your streams. Do not use a paid service or add a card to work around this.

## Deployment blockers

1. Create the personal public GitHub repository and add the project files/secrets using [ONE_TIME_SETUP.md](ONE_TIME_SETUP.md). Public source visibility is a tradeoff of the requested public-repository plan; never commit tokens, OAuth JSON, or media.
2. Complete personal Google OAuth/API setup and Meta publishing grants. Refresh tokens and app-review status must be confirmed for the actual accounts; persistent unattended permissions cannot be granted from this local code package.
3. Decide on an automated, permitted handoff for archived PS5 streams. The Data API has no source-video download operation.
4. Connect the included media and publisher commands to a durable queue, add idempotency and moderation gates, and verify the full path with real accounts before enabling automatic publication.
5. Run `python automation/setup_dashboard.py` once after adding the Google Sheet secrets, then create the private Looker Studio view using [LOOKER_STUDIO_SETUP.md](LOOKER_STUDIO_SETUP.md). Fill dated activity, Playbook, and tomorrow-plan entries; the report does not invent missing work.

## Cost and safety boundaries

The design uses no cloud VM and no billing account. If a required free tier, quota, or repository minute limit is unavailable, the job should queue work or stop. It must not switch to a paid service or ask for card details. The API routes and refresh behavior still need account-level verification before claiming a strict zero-cost guarantee.

Keep all credentials in GitHub Actions Secrets. Review every queued title, media file, and destination before turning on automatic public posting. Copyright checks cannot guarantee that a platform will not issue a claim; use original or properly licensed audio and gameplay.

## Local files

- `requirements.txt` — lightweight API dependencies for the scheduler.
- `requirements-media.txt` — optional, heavier Whisper/PySceneDetect dependencies.
- `automation/authorize_google.py` — combined local OAuth grant helper.
- `.gitignore` — excludes local credentials, work files, and media.
