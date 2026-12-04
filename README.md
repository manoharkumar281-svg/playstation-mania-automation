# PlayStation Mania automation

The public repository contains the operating docs, GitHub Actions workflows, and automation modules. Secret scanning and push protection are enabled. Source code is public; credentials and media must remain private.

The owner reports that the Google Actions secrets are configured and the private dashboard tabs were initialized. Secret values have not been inspected. Meta publishing credentials, the Drive inbox folder, the owner-side cleanup trigger, and an end-to-end media run still need setup or confirmation.

Start with [ONE_TIME_SETUP.md](ONE_TIME_SETUP.md) for the single account-setup session. See [ROADMAP.md](ROADMAP.md) for project stages, [PLAYBOOK.md](PLAYBOOK.md) for channel standards, and [LOOKER_STUDIO_SETUP.md](LOOKER_STUDIO_SETUP.md) for the private report.

For the CEO instruction box and eight-role progress view, see [CEO_DASHBOARD.md](CEO_DASHBOARD.md). For the installable Windows CEO app, see [CEO_DESKTOP_APP_SETUP.md](CEO_DESKTOP_APP_SETUP.md). The private Google Sheet is the operational dashboard; the Looker Studio report is for analytics, not task assignment.

## Drive inbox automation

The scheduler now polls a private Google Drive folder, records new videos in the private Sheet, and connects the media scan, Shorts/long-form renderers, and YouTube/Facebook/Instagram publishing modules. It processes at most one source per IST day, schedules YouTube and Facebook for the next day, and publishes Instagram Reels at their due times. The source remains in Drive until every platform confirms its posts are public.

Complete [DRIVE_INBOX_SETUP.md](DRIVE_INBOX_SETUP.md) before adding source videos. It covers the folder sharing, one new folder-ID secret, owner-side Apps Script deletion trigger, Meta secrets, and the first manual workflow run. A laptop is not needed once setup is complete.

The actual project still depends on account-side configuration: the Drive folder ID and Meta credentials have not been confirmed here, and the Looker Studio report must be created in your personal account. Until those steps are complete, the workflow queues media and does not publish or delete it.

## Cost and safety boundaries

The design uses no cloud VM or billing account. If a free tier, quota, or repository minute limit is unavailable, queue the work or stop. Never switch to a paid service or add a card. A strict zero-cost guarantee cannot be verified until the actual accounts and limits are configured.

Keep credentials in GitHub Actions Secrets. The workflow uses generic gaming titles and original gameplay audio; only put gameplay you own or are authorized to publish in the inbox. Never upload personal recordings or private conversations.

