# PlayStation Mania automation

This is the deployable package for the personal PlayStation Mania automation project. The public GitHub repo contains the operating docs, roadmap, playbook, dependency lists, credential/media `.gitignore`, and a guarded scheduler workflow. The Python automation source in this package has not yet been uploaded there.

No GitHub Secrets, third-party OAuth grants, dashboard, or scheduled run have been configured or verified. The committed workflow skips before checkout and installation while its required Google setup secrets are missing. Upload the reviewed `automation/` source from this package before attempting deployment.

Start with [ONE_TIME_SETUP.md](ONE_TIME_SETUP.md). See [ROADMAP.md](ROADMAP.md) for growth stages, [PLAYBOOK.md](PLAYBOOK.md) for channel standards, and [LOOKER_STUDIO_SETUP.md](LOOKER_STUDIO_SETUP.md) for the private report setup.

## What remains before any scheduled run

1. Add the reviewed `automation/` code while preserving paths; the guarded workflow is already committed.
2. Add personal-account credentials only to encrypted GitHub Actions Secrets. The repo is public, so never commit secrets, OAuth files, personal contact details, or media.
3. Complete the one-time Google and Meta setup steps in [ONE_TIME_SETUP.md](ONE_TIME_SETUP.md), then verify the actual scopes and refresh behavior.
4. Choose a permitted automated handoff for PS5 stream archives. YouTube Data API does not provide a source-video download operation, and this project must not use a paid service or card to work around that.
5. Connect media processing and publishing to a durable queue, test with private/draft outputs, then enable scheduled work only after all required secrets and safeguards are in place.

The current local source includes media-analysis and render helpers, eSpeak NG voice-over, platform publishing commands, dashboard helpers, and a short scheduler workflow. These are not deployed or wired end-to-end. No content is being published or processed in the cloud at this time.

## Cost and safety boundaries

The design uses no cloud VM or billing account. If a required free tier, quota, or repository minute limit is unavailable, queue the work or stop. Never switch to a paid service or ask for card details. A strict zero-cost guarantee cannot be verified until the actual API accounts and limits are configured.

Keep credentials in GitHub Actions Secrets. Review queued media, titles, and destinations before enabling automatic public posting. Use original or properly licensed audio and gameplay.
