# Alsafa.preload

One repository for the whole CapCut clip pipeline: preprocess a YouTube
stream/VOD (download → transcript/chat analysis → clip plan → physical cuts →
CapCut draft) and finish the edit through the bundled **CapCut MCP server**.

The OpenCode **`preprocess`** skill drives the analysis half; `server.py` exposes
the editing half (projects, timeline, clips, captions/titles, keyframes,
effects, preview and export). Both use the same `capcutlib.py`, so a draft built
by the skill and a draft built by the MCP are identical.

This repository contains **code only**. Downloaded streams, captions, chat logs,
transcripts, clip plans and CapCut drafts are generated locally and are
intentionally gitignored.

## Contents

- `SKILL.md` — the OpenCode skill definition (portable paths via environment variables).
- `commands/` — the two OpenCode slash commands: `preload.md` and `precut.md`.
- `scripts/` — yt-dlp/ffmpeg-adjacent Python tools invoked by the skill.
  `clip_manifest.py` writes the machine-readable `clips_manifest.json` an
  external uploader keys off (see below).
- `capcutlib.py` + `subs.py` — the CapCut draft library and its local dependency.
- `server.py` + `editor.py` + `render.py` + `catalogue.py/json` — the bundled
  CapCut MCP server (formerly the separate `capcut-mcp` project).
- `CAPCUT_MCP.md` — full tool reference, safety rules and limits for the MCP.
- `install-skill.ps1` — copies `SKILL.md` into the OpenCode skills folder and
  `commands\*.md` into the commands folder.
- `tests/` — offline unit tests with generated fixtures; no network access required.
- `selftest.py` / `selftest_editor.py` — end-to-end checks for the draft builder
  and editor (need `ffmpeg`, and the editor self-test needs a real CapCut draft).
- `smoketest_client.py` / `smoketest_editor_client.py` — spawn the real MCP
  server over stdio and exercise the tool surface.

## Prerequisites

- Python 3.10+ and `pip`.
- `yt-dlp` (`pip install -r requirements.txt`).
- `ffmpeg` / `ffprobe` on `PATH`.
- CapCut desktop, fully closed, with:
  - a draft named `template` (one video clip; optional text clip), and
  - one multi-clip project CapCut itself created (two or more clips with audio)
    — the schema donor used by `make_multi_clip_draft`.

## Install / refresh

```powershell
git clone https://github.com/dalhan2/Alsafa.preload.git
cd Alsafa.preload
python -m pip install -r requirements.txt
```

Set two user environment variables (persisted for future sessions):

```powershell
[Environment]::SetEnvironmentVariable('PREPROCESS_ROOT', 'J:\Faygo', 'User')
[Environment]::SetEnvironmentVariable('PREPROCESS_REPO', (Get-Location).Path, 'User')
```

`PREPROCESS_ROOT` is where `streams\` and `capcut\` live. `PREPROCESS_REPO` is
this checkout. Open a new terminal after setting them.

Install or refresh the skill (copy-on-install):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install-skill.ps1 -SetEnv
```

`-SetEnv` persists `PREPROCESS_REPO` (this checkout) and `PREPROCESS_ROOT` (its
parent folder), so you can skip the manual `SetEnvironmentVariable` step above.
On machines where script execution is allowed, `.\install-skill.ps1 -SetEnv`
works directly. The `-ExecutionPolicy Bypass` form is needed on Windows machines
that block unsigned scripts, like the original development machine.

The installer copies `SKILL.md` to
`$env:USERPROFILE\.config\opencode\skills\preprocess\SKILL.md`. The local copy is
a generated artifact — edit the repo copy, then re-run the installer to sync.
Use `-SkillDir` to install somewhere else.

### Who needs the installer?

| Person | Needs the installer? |
| --- | --- |
| Using the repo through OpenCode | **Yes** — this is how OpenCode finds the skill |
| Updating `SKILL.md` in the repo | **Yes** — re-run to refresh the local copy |
| Just running the Python scripts directly | No — call `python scripts/...` yourself |

You can skip this step entirely if you only want to run the scripts manually.

## Linux / macOS

Every script is plain Python 3.10+ and behaves the same on Linux; only the docs
above use PowerShell. There is no Linux installer — set the environment
variables and copy the skill yourself:

```bash
export PREPROCESS_ROOT="$HOME/Faygo"
export PREPROCESS_REPO="$(pwd)"
python3 -m pip install -r requirements.txt
mkdir -p ~/.config/opencode/skills/preprocess ~/.config/opencode/commands
cp SKILL.md ~/.config/opencode/skills/preprocess/
cp commands/*.md ~/.config/opencode/commands/
```

Script entry points (the same arguments as the `SKILL.md` examples):

```bash
python3 scripts/parse_timestamped_comments.py <info.json> <digest.txt>
python3 scripts/build_transcript2.py <json3> <transcript.txt> <cutpoints.txt> <breaks.txt> en
python3 scripts/analyze_live_chat.py <live_chat.json> <digest.txt>
python3 scripts/vod_highlight_validator.py <live_chat.json> <duration_s> <out.txt>
python3 scripts/plan_clips_v2.py <stream_dir>
python3 scripts/clip_manifest.py <stream_dir>
python3 scripts/make_multi_clip_draft.py <stream_dir> --name "<draft name>"
python3 server.py   # CapCut MCP server, stdio
```

`install-skill.ps1` is Windows-only and unchanged.

## Register the CapCut MCP server

Add this server to `%USERPROFILE%\.config\opencode\opencode.json` (or the
project config). Use the Python environment where `requirements.txt` is
installed; the example assumes a `.venv` in this checkout.

```jsonc
{
  "mcp": {
    "servers": {
      "capcut": {
        "type": "local",
        "command": [
          "J:\\Faygo\\Alsafa.preload\\.venv\\Scripts\\python.exe",
          "J:\\Faygo\\Alsafa.preload\\server.py"
        ],
        "cwd": "J:\\Faygo\\Alsafa.preload"
      }
    }
  }
}
```

Config auto-reloads; tools appear as `capcut_<name>`. Restart OpenCode after
changing `server.py`. See `CAPCUT_MCP.md` for every tool. On Linux, use
`"command": ["python3", "/abs/path/Alsafa.preload/server.py"]` instead.

## Usage: the two commands

Everyday use is two slash commands in OpenCode. `PRELOAD` takes a link and stops
at a validated transcript; `PRECUT` turns that transcript into a CapCut draft.

### `PRELOAD <youtube link>`

```text
PRELOAD https://www.youtube.com/live/Zh2yEPTjx1Y
```

Downloads the stream and builds its timestamps:

1. picks the 1080p60 H.264 master and merges it to MKV,
2. fetches auto-subs (`json3`), the live-chat replay and VOD comments,
3. runs the chat-peak analysis and the VOD Highlight Analyzer, and
4. verifies every timestamp against the transcript and writes
   **`transcript v2.md`**.

Output lives in `$env:PREPROCESS_ROOT\streams\<streamer>_<videoId>\`. Nothing is
cut yet. Age-restricted videos are handled automatically by exporting cookies
from Firefox and pruning them (see `SKILL.md`); the cookie file is deleted
afterwards.

### `PRECUT <stream folder>`

```text
PRECUT reine_Zh2yEPTjx1Y
```

Turns a preloaded stream into a draft:

1. `plan_clips_v2.py` reads `transcript v2.md` and writes `clips_plan.json`,
2. every plan entry is stream-copied into
   `$env:PREPROCESS_ROOT\capcut\<stream folder>\` (no re-encode), and
3. `capcut_make_stream_draft` builds one CapCut draft with a material per file.

CapCut must be fully closed; the command refuses to run otherwise. Open CapCut
afterwards to polish and export, or keep it closed and finish with the
`capcut_*` tools (captions, titles, zooms, preview, export).

| Command | Takes | Produces |
| --- | --- | --- |
| `PRELOAD` | YouTube link | MKV + subs + chat + comments + `transcript v2.md` |
| `PRECUT` | stream folder name | `clips_plan.json`, cut clips, CapCut draft |

Both commands read the same `SKILL.md` steps, so running the scripts by hand
produces identical output.

## Workflow (details)

Give OpenCode a YouTube link and ask it to **preprocess** the stream. The skill runs:

1. `yt-dlp` → best H.264 1080p60 video + best audio, merged to MKV, plus
   auto-subs (`json3`), live chat and VOD comments, into
   `$env:PREPROCESS_ROOT\streams\<streamer>_<id>\`.
2. `build_transcript2.py`, `analyze_live_chat.py`, `vod_highlight_validator.py`
   and `parse_timestamped_comments.py` → analysis digests. You then write
   `transcript v2.md` in the stream folder.
3. `plan_clips_v2.py` → `clips_plan.json`; `clip_manifest.py` →
   `clips_manifest.json` (see below); cut the physical clips with
   `ffmpeg -c copy` into a new folder; `make_multi_clip_draft.py` builds a
   CapCut draft from the plan (same builder as the MCP). One MCP call covers the
   whole step: `capcut_make_stream_draft` cuts every plan entry and builds the
   draft (`capcut_cut_plan_clips` cuts only).
4. Finish the draft through the `capcut_*` MCP tools: `project_open` /
   `timeline_read`, `captions_add`, `title_add`, `clip_update`,
   `preview_frame`, then `export_start` — or open CapCut and polish by hand.

See `SKILL.md` for exact commands and the required shape of `transcript v2.md`.

### Clip manifest (for external pipelines)

`scripts/clip_manifest.py <stream_dir>` reads `clips_plan.json` and writes one
JSON array per VOD to `<stream_dir>/clips_manifest.json`. Downstream jobs
(Nextcloud Deck cards, Drive upload, YouTube upload) read this file instead of
parsing the plan; the same input always produces byte-identical output.

```json
[
 {
  "talent": "reine",
  "youtube_id": "Zh2yEPTjx1Y",
  "stream_date": "2026-11-18",
  "kind": "short",
  "clip_index": 1,
  "start_s": 12.5,
  "end_s": 42.5,
  "duration_s": 30.0,
  "slug": "funny_fail",
  "filename": "reine__2026-11-18__short__01__funny_fail.mp4",
  "thumb_required": false
 }
]
```

- `talent` / `youtube_id` come from the stream folder `<talent>_<videoId>`.
- `stream_date` is `--date YYYY-MM-DD`, else the yt-dlp `upload_date` in
  `<stream>/*.info.json`.
- `kind` is `short` when `duration_s <= --short-max` (default 60 s), else `long`;
  `thumb_required` is true only for `long`.
- `filename` is the deliverable name,
  `<talent>__<YYYY-MM-DD>__<short|long>__<NN>__<slug>.mp4`; `NN` is the
  zero-padded clip index. One name per clip, stable across reruns.

## Tests

Offline workflow tests:

```powershell
python -m unittest discover -s tests -v
```

CapCut builder/editor checks (synthetic drafts; editor self-test needs a real
CapCut draft as schema donor and a 3-second test video made by `ffmpeg`):

```powershell
python selftest.py
python selftest_editor.py
python smoketest_client.py
python smoketest_editor_client.py
```

## Keeping the skill in sync

After changing `SKILL.md` or any script:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install-skill.ps1
git add . && git commit -m "update preprocess tooling"
git push
```

## License

MIT — see `LICENSE`. The toolchain is provided as-is; you are responsible for
complying with YouTube's terms and for the copyright/privacy status of any
content you download or analyse.
