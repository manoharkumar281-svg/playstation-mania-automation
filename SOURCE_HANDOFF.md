# Stream-source handoff decision

The channel stays on YouTube. For each finished livestream, the owner downloads
the recording from **YouTube Studio → Content → Live → Download** and places it
in the personal Google Drive folder **Playmania Inbox**. This is the chosen,
YouTube-supported handoff; there is no scraper or unofficial YouTube downloader.

During 11:30 AM–10:00 PM IST, the GitHub Actions scheduler lists the shared
folder through the Drive API, writes new video IDs to the private `Media Inbox`
Sheet tab, and processes up to one eligible video per day. Raw media stays in
the runner's temporary directory. See [DRIVE_INBOX_SETUP.md](DRIVE_INBOX_SETUP.md)
for the required folder share, secret, Apps Script owner cleanup, and workflow
setup.

The service account can read and download a video shared with it, but cannot
permanently delete the owner's My Drive source. A private Apps Script, authorized
once by the owner, performs that deletion only after the code verifies four
YouTube uploads are public, two Facebook Reels are published, and four
Instagram Reels have published media records. If any destination is missing,
delayed, or unverifiable, the source remains in Drive.

## Official references

- [YouTube Help: download videos you uploaded](https://support.google.com/youtube/answer/56100)
- [Google Drive API: search for files and folders](https://developers.google.com/workspace/drive/api/guides/search-files)
- [Google Drive API: trash or delete files](https://developers.google.com/workspace/drive/api/guides/delete)
- [Google Drive API scopes](https://developers.google.com/workspace/drive/api/guides/api-specific-auth)

