---
description: PRELOAD — download a YouTube stream and build its transcript v2 (download + chat/comment analysis)
---

# PRELOAD

Preload the YouTube stream or VOD at `$ARGUMENTS` using the preprocess toolchain
in `$env:PREPROCESS_REPO` (if that is unset, use `J:\Faygo\Alsafa.preload`).
Working root is `$env:PREPROCESS_ROOT` (if unset, `J:\Faygo`).

Do **steps 0–2** of `$env:PREPROCESS_REPO\SKILL.md` and stop before cutting clips.
That file is authoritative; follow it exactly. In short:

## 1. Setup

Extract the 11-character video ID and create
`$Root\streams\<streamer>_<videoId>\`. `<streamer>` is a short lowercase name
(`reine`, `zeta`, `saba`, `kiara`, `niji`, ...). Never re-download to make
segments.

## 2. Download

Use the repo venv's yt-dlp and always pass the local Deno runtime, or YouTube
challenge solving fails:

```powershell
$py = "$env:PREPROCESS_REPO\.venv\Scripts\python.exe"
$js = "deno:$env:PREPROCESS_ROOT\tools\deno\deno.exe"
& $py -m yt_dlp --js-runtimes $js -f "(299/bv*[height=1080][fps>=55][vcodec^=avc1])+(140/ba)" `
  --merge-output-format mkv -o "$StreamDir\%(title)s [%(id)s].%(ext)s" "<URL>"
```

Then the analysis inputs into the same folder (same `--js-runtimes`):
auto-subs `--write-auto-subs --sub-format json3 --skip-download`, live chat
`--write-subs --sub-langs live_chat --skip-download`, and comments
`--write-comments --dump-single-json --skip-download`. Save the comment dump
stdout as UTF-8 `cjson_<id>.info.json` (PowerShell redirection writes UTF-16 —
convert it before parsing).

If the video is age-restricted ("Sign in to confirm your age", see
`age_limit: 18`): export YouTube cookies from Firefox to a Netscape
`cookies.txt` in a temp location, **dropping every `ST-*` cookie and any value
longer than 500 characters** (that junk makes YouTube answer HTTP 413), then
download with `--cookies <file>`. Delete the cookie file when done.

Verify the master with `ffprobe`: H.264, 1920x1080, ~60 fps, plus audio.

## 3. Analyse

```powershell
& $py "$env:PREPROCESS_REPO\scripts\parse_timestamped_comments.py" "$StreamDir\cjson_<id>.info.json" "$StreamDir\timestamped_comments_<id>.txt"
& $py "$env:PREPROCESS_REPO\scripts\build_transcript2.py" "$StreamDir\<id>.en.json3" "$StreamDir\transcript_<id>_en.txt" "$StreamDir\cutpoints_<id>_en.txt" "$StreamDir\major_breaks_<id>_en.txt" en
& $py "$env:PREPROCESS_REPO\scripts\analyze_live_chat.py" "$StreamDir\<id>.live_chat.json" "$StreamDir\chat_peaks_digest.txt"
& $py "$env:PREPROCESS_REPO\scripts\vod_highlight_validator.py" "$StreamDir\<id>.live_chat.json" <duration> "$StreamDir\vod_analyzer_validation.txt"
```

Resolve the real file names first (auto-subs may be `cc_<id>.en.json3`, chat may
be `<id>.live_chat.live_chat.json`). If the VOD has no captions at all, fall
back to the ASR path documented in the project memory instead of
`build_transcript2.py`.

## 4. Write the transcript

Verify every timestamp against `transcript_<id>_en.txt` line by line and write
**`transcript v2.md`** (exact name, with the space) in the stream folder, using
the required shape from `SKILL.md`: header, `## Early stream` / `## Mid stream`
/ `## Late stream` tables, `## Chat-rate analysis` with the top-peaks table,
`### Verdict — where to cut` (tier `—` marks rejected moments), optional
`### Script-only finds`, and a short bottom line.

Report back: the MKV path and size, the stream folder, the number of transcript
lines, the top chat peaks, and the `transcript v2.md` path. Do **not** cut clips
or build a draft — that is `PRECUT`.