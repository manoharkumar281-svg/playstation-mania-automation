# PlayStation Mania automation

The public repository now contains the operating docs, guarded GitHub Actions scheduler, and 16 Python automation scripts. Secret scanning and push protection are enabled. The repository is public, so its source is visible to everyone.

The private dashboard tabs were initialized successfully by GitHub Actions on December 4, 2026 ([workflow run](https://github.com/manoharkumar281-svg/playstation-mania-automation/actions/runs/47344025835)). The project owner reports that the core Google Actions secrets are configured and the user OAuth credential has since been rotated; secret values are never stored in this repository. A scheduler run after that OAuth rotation has not yet been verified.

Start with [ONE_TIME_SETUP.md](ONE_TIME_SETUP.md) for the single account-setup session. See [ROADMAP.md](ROADMAP.md) for project stages, [PLAYBOOK.md](PLAYBOOK.md) for channel standards, and [LOOKER_STUDIO_SETUP.md](LOOKER_STUDIO_SETUP.md) for the private report.

## Remaining before full media automation

1. Run **PlayStation Mania scheduler** once to verify the replacement Google OAuth credential with the YouTube and Gmail APIs. Confirm the OAuth app status and free quota; keep billing unlinked.
2. Create the private Looker Studio report after the Sheet is initialized, following [LOOKER_STUDIO_SETUP.md](LOOKER_STUDIO_SETUP.md).
3. Resolve the stream source described in [SOURCE_HANDOFF.md](SOURCE_HANDOFF.md). The current PS5-to-YouTube route has no verified, authorized automated raw-video handoff, so the system cannot ingest streams automatically.
4. The only command accepted by the current Sheet queue is `AI_DRAFT`. Media intake, rendering, review, and publishing are not connected to that queue. Meta publishing credentials and app authorization have not been confirmed. No content is being processed or published in the cloud.

The current source contains media-analysis and rendering helpers, eSpeak NG voice-over, platform publishing modules, dashboard helpers, and a guarded scheduler. The scheduler handles AI drafts, YouTube analytics, and the daily report after configuration; the media and publishing modules remain standalone helpers. No content is being processed or published in the cloud.

## Cost and safety boundaries

The design uses no cloud VM or billing account. If a free tier, quota, or repository minute limit is unavailable, queue the work or stop. Never switch to a paid service or add a card. A strict zero-cost guarantee cannot be verified until the actual accounts and limits are configured.

Keep credentials in GitHub Actions Secrets. Review queued media, titles, and destinations before enabling automatic public posting. Use original or properly licensed audio and gameplay.
