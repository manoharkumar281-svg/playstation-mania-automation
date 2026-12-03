# Stream-source handoff decision

## Current route

The intended source is a PS5 broadcast directly to YouTube. PlayStation's
documented PS5 broadcast flow links a streaming account such as YouTube or
Twitch and starts the broadcast from the console.

## Why the current source cannot feed the editor automatically

The YouTube Data API can list broadcasts and their metadata, but its documented
video methods do not provide a method to retrieve the uploaded video file.
YouTube's terms restrict automated access and downloading except through routes
YouTube authorizes. This project therefore will not use a web scraper or an
unofficial video downloader to fetch YouTube archives.

## Authorized export options checked

YouTube Studio allows an owner to download an uploaded video manually. Google
Takeout can place YouTube video exports in Drive, but scheduled Takeout exports
run every two months for one year; that is too slow for the requested two-hour
stream processing window. The manual Studio path conflicts with the no-manual-
download requirement, and Takeout does not provide a near-real-time handoff.

The documented Twitch VOD API returns archive metadata. Twitch documents a
separate download API for clips, but its VOD documentation does not provide a
full archive download operation. Switching the PS5 broadcast to Twitch would
also move live viewing away from YouTube, so it would not meet the goal of
building YouTube live watch hours.

## Research result

I found no officially documented, no-card route that satisfies both the
PS5-without-a-laptop requirement and automated retrieval of full stream
recordings while keeping the live stream on YouTube. This is a research result
based on the documented routes above, not a claim that no future service could
offer one.

The currently documented Twitch alternative can provide downloadable clips,
which might support some Shorts, but not the full source stream needed for
long-form edits. Moving the live broadcast to Twitch would also sacrifice
YouTube live viewing and the corresponding YouTube watch-hour objective. That
is not a suitable replacement for this project.

## What is needed to resume end-to-end editing

An officially supported, no-card recording destination must provide both:

1. A way for the PS5 broadcast to be recorded without a laptop staying on.
2. An authorized method for GitHub Actions to retrieve the recording file.

No route matching both conditions has been configured or verified. Until one
exists, the editing and publishing helpers remain offline and the scheduler
must not claim that a stream was processed. Do not enable an unofficial
downloader as a workaround.

## Official references

- [PlayStation: broadcast gameplay from PS5](https://www.playstation.com/en-ca/support/games/ps5-stream-gameplay-broadcast/)
- [YouTube Terms of Service](https://www.youtube.com/t/terms)
- [YouTube Data API reference](https://developers.google.com/youtube/data/reference/rest)
- [YouTube Help: download videos you uploaded](https://support.google.com/youtube/answer/56100)
- [Google Takeout: export frequency and destination](https://support.google.com/accounts/answer/3024190)
- [Twitch Videos API](https://dev.twitch.tv/docs/api/reference/videos)
- [Twitch Clips API](https://dev.twitch.tv/docs/api/reference/clips)

