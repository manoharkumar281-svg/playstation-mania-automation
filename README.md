# PlayStation Mania automation

The public repository now contains the operating docs, guarded GitHub Actions scheduler, and 16 Python automation scripts. Secret scanning and push protection are enabled. The repository is public, so its source is visible to everyone.

No GitHub Actions secrets, Google or Meta OAuth grants, private dashboard, or successful scheduled run have been configured or verified. The scheduled workflow skips before checkout and dependency installation until the Google service account, spreadsheet ID, user OAuth grant, and report recipient are all set as GitHub Secrets.

Start with [ONE_TIME_SETUP.md](ONE_TIME_SETUP.md) for the single account-setup session. See [ROADMAP.md](ROADMAP.md) for project stages, [PLAYBOOK.md](PLAYBOOK.md) for channel standards, and [LOOKER_STUDIO_SETUP.md](LOOKER_STUDIO_SETUP.md) for the private report.

## Remaining before scheduled processing

1. Complete Google and Meta setup using personal accounts only, with no billing account or card. Store credentials only in GitHub Actions Secrets.
2. Create and privately share the dashboard Sheet, then create the private Looker Studio report.
3. Resolve the stream source described in [SOURCE_HANDOFF.md](SOURCE_HANDOFF.md). The current PS5-to-YouTube route has no verified, authorized automated raw-video handoff, so the system still cannot ingest streams automatically.
4. Wire intake, media processing, review, and publishing through a durable queue. Test with private or draft outputs before enabling public posting.

The current source contains media-analysis and rendering helpers, eSpeak NG voice-over, platform publishing modules, dashboard helpers, and a guarded scheduler. These modules are not yet wired end-to-end. No content is being processed or published in the cloud.

## Cost and safety boundaries

The design uses no cloud VM or billing account. If a free tier, quota, or repository minute limit is unavailable, queue the work or stop. Never switch to a paid service or add a card. A strict zero-cost guarantee cannot be verified until the actual accounts and limits are configured.

Keep credentials in GitHub Actions Secrets. Review queued media, titles, and destinations before enabling automatic public posting. Use original or properly licensed audio and gameplay.
