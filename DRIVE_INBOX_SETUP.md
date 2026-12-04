# Playmania Drive inbox: one-time setup

Use only your personal Gmail, personal GitHub account, and personal Meta accounts. Do not link a billing account or add a card. The scheduled workflow polls every 30 minutes from 11:30 AM through 10:00 PM IST. GitHub can delay scheduled jobs; late runs wait until the next working-hours poll.

## 1. Create and share the inbox

1. In Google Drive, signed in as the personal Gmail that owns the channel and dashboard, create a folder named **Playmania Inbox**.
2. Share the folder as **Editor** with the existing Playmania service-account email shown in Google Cloud **IAM & Admin → Service Accounts**. This lets the scheduler list and download video files.
3. Open the folder. Copy the ID after `/folders/` in the browser address bar. Add it to the public GitHub repository as the Actions secret `GOOGLE_DRIVE_INBOX_FOLDER_ID`. Do not paste it into a source file or chat.
4. Confirm Google Drive API is enabled in the `playmania` project. No billing account is needed.
5. Put only finished video files in this folder. Keep the original video there until the system marks it for deletion.

## 2. Install owner-side deletion (one time)

The service account can read the folder but cannot permanently delete a video owned by your personal Gmail. This private Apps Script runs as you, watches the private `Media Inbox` Sheet tab every 15 minutes, and permanently deletes only a video whose row is `DELETE_REQUESTED`, whose owner is your signed-in Gmail, and whose parent is the configured inbox folder. The scheduler sets that status only after all planned YouTube, Facebook, and Instagram posts are confirmed public. The script does not receive or store GitHub tokens.

1. While signed in to the same personal Gmail that owns both the Sheet and the inbox videos, open [script.google.com](https://script.google.com) and create a new standalone project named `Playmania Drive Cleanup`.
2. In **Project Settings**, enable **Show `appsscript.json` manifest file in editor**. Replace the manifest contents with `apps_script/appsscript.json` from the repository.
3. In the editor's **Services** panel, click **+**, add **Drive API**, and select version **v3**. If Google asks you to enable the Drive API for this script's Cloud project, enable it without linking billing.
4. Replace the default `Code.gs` contents with `apps_script/delete_confirmed_sources.gs` from the repository. Save.
5. Open **Project Settings → Script Properties → Add script property** and add:
   - `SPREADSHEET_ID` = the raw ID of your private Playmania Dashboard Sheet.
   - `INBOX_FOLDER_ID` = the raw ID of **Playmania Inbox**.
6. Select `installTrigger` in the function menu and click **Run** once. Sign in as the same personal Gmail and grant the script access to the Sheet, Drive, and its time trigger. This is the one-time owner authorization. The trigger then checks the private ledger every 15 minutes; no browser or laptop is needed afterward.
7. In the private Sheet, confirm the script's first run created the `Media Inbox` tab. Do not add `DELETE_REQUESTED` yourself.

The Drive permission is required because only the file owner can permanently remove these My Drive source videos. The script validates owner, video type, and exact folder before each deletion. A failed check leaves the file in Drive and records `DELETE_FAILED`.

## 3. Confirm publishing credentials

The scheduler requires these existing Google Actions secrets: `GOOGLE_SERVICE_ACCOUNT_JSON`, `GOOGLE_SHEET_ID`, `GOOGLE_USER_OAUTH_JSON`, and `CEO_EMAIL`. Your current `GOOGLE_USER_OAUTH_JSON` keeps its YouTube read/upload and Gmail send scopes; it does **not** need a new Drive scope because deletion runs in the owner-authorized Apps Script.

For the planned publishing mix, also add these repository Actions secrets if they are not already present:

- `META_PAGE_ID`
- `META_PAGE_ACCESS_TOKEN`
- `META_IG_ENGLISH_USER_ID`
- `META_IG_ENGLISH_ACCESS_TOKEN`
- `META_IG_TELUGU_USER_ID`
- `META_IG_TELUGU_ACCESS_TOKEN`

The two Instagram accounts must be eligible professional accounts, and the personal Meta app must have publishing access. Add `META_GRAPH_VERSION` as a repository variable only if you need to override the version configured in the code. Tokens belong only in GitHub Secrets. No paid Meta service is used; if Meta access expires or an app review is required, the item remains queued and no paid fallback is used.

## 4. Start the first inbox run

1. In the repository, open **Actions → PlayStation Mania scheduler**.
2. Click **Run workflow**, select branch `main`, and click the confirmation button.
3. Open the new run. The `media-inbox` job reports only counts and safe status messages. It does not print file names, account emails, IDs, tokens, or API response bodies.
4. The first poll creates the private `Media Inbox` tab and records any videos already in the folder as `QUEUED`. To begin processing, all publishing secrets above and the cleanup trigger must be set up.

## 5. What happens automatically

- One queued source per IST day is downloaded to a temporary GitHub Actions runner. The source is limited to 4 GiB and five hours, and the long edit needs at least eight minutes of source footage. Larger or longer files, short streams, or free-quota limits stay queued or held; split a long source into smaller parts before adding it.
- FFmpeg, PySceneDetect, and open-source Whisper create three captioned vertical Shorts and one 8-minute landscape highlights video. No media is stored as a public Actions artifact. Temporary runner files are removed when the job ends.
- Four YouTube uploads and two Facebook Reels are scheduled for the next day. Two Instagram Reels are published to each account at approximately 2:00 PM and 8:00 PM IST the next day. Instagram's publishing API has no delayed publish step in this integration, so the Actions scheduler performs those uploads at their due times.
- Original gameplay audio is retained. Telugu Instagram posts use Telugu captions; generated voice-over is omitted unless a language-specific narration step is configured.
- After YouTube reports all four videos as `public`, Facebook reports both Reels published, and the Instagram API returns all four published media records, the private Sheet row becomes `DELETE_REQUESTED`. The Apps Script then permanently deletes the original source from Drive and marks the row `SOURCE_DELETED`.
- If an API cannot confirm a post, the source stays in Drive. The system never deletes based only on a successful upload response or a scheduled post ID.
- A failed upload is retried on a later IST day, reusing saved platform IDs to avoid repeating completed uploads. After three failed media attempts, the row becomes `RETRY_REVIEW_REQUIRED` and the source remains untouched. An Instagram publish failure waits until the following day before retrying that account.

The code uses no paid service and has no billing fallback. Free quotas, GitHub runner availability, Google/Meta token validity, and platform review decisions are controlled by those providers; when a limit or permission blocks a run, the queue waits. This setup cannot promise uninterrupted free service forever.

