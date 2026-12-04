# One-time setup checklist

Complete these account permissions together in one session using personal Gmail,
personal Facebook/Instagram accounts, and a personal GitHub account only. Do not
link a billing account or add a card. Save tokens only in GitHub Actions Secrets.

## A. Personal GitHub repository

1. The public repository already exists. Its source is visible to everyone,
   and secret scanning plus push protection are enabled.
2. The docs, guarded scheduler, and automation scripts are committed. Scan changed
   files for personal details, credentials, and media before each public commit.
3. In **Settings → Actions → General**, permit the minimum workflow permissions.
   Keep repository contents read-only for the workflow unless a later module
   needs write access. Do not accept workflow changes from untrusted PRs.

## B. Google project (no billing)

1. Create one Google Cloud project under your personal Gmail. Leave billing
   unlinked. Enable Google Sheets API, YouTube Data API v3, YouTube Analytics API,
   and Gmail API.
2. Create a Google service account for Sheets access. Share the private Sheet with
   that service account's email as Editor. Save its JSON key temporarily, then add
   its contents as GitHub Secret `GOOGLE_SERVICE_ACCOUNT_JSON` and remove the local
   key file. Add the spreadsheet ID as `GOOGLE_SHEET_ID`.
3. Configure the OAuth consent screen as an external personal-use app and add your
   Gmail as a test user if required. Create a Desktop OAuth client and download its
   JSON as `client_secret.json` in this folder.
4. Run `python -m pip install -r requirements.txt`, then
   `python automation/authorize_google.py`. In the browser, grant the combined
   read-only YouTube, YouTube upload, and Gmail send scopes once. Copy the emitted
   JSON into the single GitHub Secret `GOOGLE_USER_OAUTH_JSON`. Remove local token
   and client files after saving the secret.
5. If the OAuth app stays in Testing, Google can expire refresh tokens after
   seven days. Move to a supported non-testing status before relying on
   unattended runs; Google may require verification. The code refreshes access
   tokens from the saved refresh token, but cannot recover if Google revokes or
   expires that refresh token. Do not connect billing or add a card to work
   around an approval or quota limit.

6. YouTube's current Data API guide says `videos.insert` uploads from unverified
   projects are no longer forced to private, and a compliance audit is not
   required for public/unlisted uploads within default quota. The old restriction
   was reversed effective November 2, 2026. Use the free default quota and check
   the channel's privacy defaults. Request an audit only if YouTube requires it
   or you need extra quota. Do not add billing. See the official [upload guide](https://developers.google.com/youtube/data/guides/uploading_a_video) and [quota/compliance audit guide](https://developers.google.com/youtube/data/guides/quota_and_compliance_audits).

## C. Gemini free tier (optional)

1. Create a Gemini API key in Google AI Studio only if the project is offered an
   explicit free tier with no billing account or card.
2. Save it as `GEMINI_API_KEY`. If the free tier is unavailable, leave the secret
   unset; AI draft rows remain queued. Do not enable a paid tier.

## D. Meta (Facebook Page + both Instagram accounts)

1. Ensure the Page and both Instagram accounts are personally owned, and each IG
   account is an eligible professional account. Use a personal Meta developer app.
2. In one login/permissions session, grant the minimum Page/Instagram publishing
   permissions to that app for the Page and both accounts. Any app review or
   publishing authorization required by Meta must complete before automation can
   publish.
3. Store Page ID/token as `META_PAGE_ID` and `META_PAGE_ACCESS_TOKEN`.
   Store the two Instagram IDs/tokens as `META_IG_ENGLISH_USER_ID`,
   `META_IG_ENGLISH_ACCESS_TOKEN`, `META_IG_TELUGU_USER_ID`, and
   `META_IG_TELUGU_ACCESS_TOKEN`. Add optional `META_GRAPH_VERSION` as a variable.
   Never add tokens to source code or manifests.
4. Meta token validity, publishing eligibility, app review, and refresh behavior
   depend on Meta's live account state. No included job can guarantee that a
   revoked/expired token will be renewed without another account grant. Keep the
   workflow paused if a token needs attention; do not broaden permissions or
   enable paid access to fix it.

## E. Dashboard and Looker Studio

1. Create a blank Google Sheet in your personal Gmail, share it as Editor with
   the service account from Section B, then store its ID and service account JSON
   in GitHub Secrets. Do not put the key file in the repository.
2. In the repository's **Actions** tab, run **Initialize private dashboard tabs**
   once. It creates the schedule, agent, pipeline, activity, Playbook, platform
   metrics, and dashboard tabs while preserving existing rows. Logs omit Google
   API response bodies and account details.
3. Follow [LOOKER_STUDIO_SETUP.md](LOOKER_STUDIO_SETUP.md) to create a private
   Looker Studio report. Restrict sharing to your personal Google account.
4. Follow [DRIVE_INBOX_SETUP.md](DRIVE_INBOX_SETUP.md) for the new `Playmania
   Inbox` folder, the `GOOGLE_DRIVE_INBOX_FOLDER_ID` secret, and the owner-side
   cleanup trigger. That guide includes the first manual scheduler run.
5. In the Sheet's `Instructions` tab, new rows start with status `NEW`. Only the
   `AI_DRAFT` target is accepted by the instruction queue; media processing is
   tracked separately in `Media Inbox`.

## F. Secrets checklist

| Secret/variable | Purpose |
|---|---|
| `GOOGLE_SERVICE_ACCOUNT_JSON` | Sheet read/write service identity |
| `GOOGLE_SHEET_ID` | Private dashboard/instruction workbook |
| `GOOGLE_USER_OAUTH_JSON` | Combined YouTube read/upload + Gmail send grant |
| `GOOGLE_DRIVE_INBOX_FOLDER_ID` | Private Drive source folder, read by the service account |
| `CEO_EMAIL` | Personal Gmail recipient for the daily report |
| `GEMINI_API_KEY` | Optional free-only text drafting |
| `META_PAGE_ID`, `META_PAGE_ACCESS_TOKEN` | Facebook Page publishing |
| `META_IG_ENGLISH_USER_ID`, `META_IG_ENGLISH_ACCESS_TOKEN` | English Instagram publishing |
| `META_IG_TELUGU_USER_ID`, `META_IG_TELUGU_ACCESS_TOKEN` | Telugu Instagram publishing |
| `GEMINI_MODEL`, `META_GRAPH_VERSION` (variables) | Optional model/API version configuration |

The source handoff is the manual YouTube Studio download you selected. The
scheduler does not access a live stream; it polls `Playmania Inbox` for videos
you put there. Apps Script performs owner-authorized permanent deletion only
after platform status checks confirm all planned posts are public.




