---
name: video-transcript
description: ALWAYS invoke when the user shares a YouTube or other video URL to summarize, analyze, quote, or extract its transcript — do not attempt WebFetch on video pages.
---

# video-transcript — Video Metadata and Captions

## Overview

Fetch video metadata and clean caption text with `yt-dlp`, without downloading the video. Manual subtitles are preferred over automatic captions.

## Usage

```bash
<skill-dir>/fetch-transcript.py <url-or-video-id> [options]
```

`<skill-dir>` is the base directory shown when this skill loads (the skill is symlinked, so the path differs by machine).

| Option | Meaning |
|---|---|
| `--lang LANGS` | Pass a yt-dlp subtitle language expression verbatim. Default: `en.*,en`. |
| `--timestamps` | Prefix each transcript paragraph with its starting timestamp. |
| `--meta-only` | Print metadata and chapters without fetching captions. |
| `--cookies-from-browser BROWSER` | Let yt-dlp read cookies from a browser, such as `chrome` or `firefox`. |

## Examples

```bash
# Fetch metadata and an English transcript
<skill-dir>/fetch-transcript.py "https://www.youtube.com/watch?v=jNQXAC9IVRw"

# Include paragraph timestamps
<skill-dir>/fetch-transcript.py "https://youtu.be/jNQXAC9IVRw" --timestamps

# Request Spanish caption variants
<skill-dir>/fetch-transcript.py jNQXAC9IVRw --lang "es.*,es"

# Use signed-in browser cookies for an age-restricted video
<skill-dir>/fetch-transcript.py "<url>" --cookies-from-browser chrome
```

## Output

The script prints title, channel, upload date, duration, canonical URL, and chapters when present, followed by readable transcript paragraphs. It collapses whitespace and removes bracketed caption noise such as `[Music]` and `[Applause]`.

## Analyzing

A long transcript can go to a scratch file to read in parts; a typical one fits in context. Run with `--timestamps` when you will cite moments in the video, and quote them.

## When captions are refused

The script exits 3 when YouTube answers the caption download with HTTP 429. YouTube rate-limits machine-translated tracks this way, so the script picks the spoken-language automatic track (`en-orig` rather than `en` on a video whose `en` is a translation). A 429 that remains means no untranslated track matched `--lang`, or YouTube is refusing that one too. Another player client, cookies, and a datacenter address do not get past it; go to the browser.

With a browser tool that drives the user's Chrome (Claude in Chrome here):

1. Open the watch URL in a new tab and pause the video.
2. Click `#expand` under the title, then the "Show transcript" button (`ytd-video-description-transcript-section-renderer button`).
3. Wait for segments, then collect each one's timestamp and text. The element is `transcript-segment-view-model`; older pages use `ytd-transcript-segment-renderer` with `.segment-timestamp` and `.segment-text`.
4. Script results are cut at about a thousand characters. To read the whole transcript in one call, replace the page body with an `<article>` of `<p>` elements built with `textContent` (the page blocks `innerHTML`), then use the tool's page-text reader.
5. Close the tab.

`--cookies-from-browser` does not help here. On macOS it also raises a keychain prompt for the browser's storage key, so ask the user before using it for any reason.

## First-Run Behavior

If `yt-dlp` is missing, the script installs it with `pip3 install --user yt-dlp`, retries with `--break-system-packages` only when required, and can run it as `python3 -m yt_dlp`. Prefer `brew install yt-dlp` for easier maintenance.

## Limitations

- Videos with no captions cannot be transcribed by this script. Manual fallback: run `yt-dlp -x --audio-format mp3 <url>`, then transcribe the MP3 with faster-whisper or whisper.cpp. This fallback is documented only and is not implemented here.
- Region-locked videos require a VPN in an allowed region.
- Other anti-bot changes can cause odd failures. Update `yt-dlp` first when that happens (`pip3 install -U "yt-dlp[default]"`).
