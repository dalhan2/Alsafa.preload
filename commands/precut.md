---
description: PRECUT — cut the planned clips and build the CapCut draft from transcript v2
---

# PRECUT

Build the CapCut draft for `$ARGUMENTS`.

`$ARGUMENTS` is the stream folder name (for example `reine_Zh2yEPTjx1Y`) or an
absolute path to it. Resolve it under `$env:PREPROCESS_ROOT\streams\` when it is
just a name. It must already contain `transcript v2.md` from `PRELOAD` (or an
equivalent validated transcript).

Do **steps 3–4** of `$env:PREPROCESS_REPO\SKILL.md`.

## 1. Plan

```powershell
$py = "$env:PREPROCESS_REPO\.venv\Scripts\python.exe"
& $py "$env:PREPROCESS_REPO\scripts\plan_clips_v2.py" $StreamDir
```

This writes `clips_plan.json`. Check the clip count, total duration and each
row's `start`/`end`/`labels` before building anything; a bad verdict table
shows up here as a clip with a wrong range.

Then write the manifest your upload pipeline reads:

```powershell
& $py "$env:PREPROCESS_REPO\scripts\clip_manifest.py" $StreamDir
```

`clips_manifest.json` holds one entry per clip and the deliverable name
`<talent>__<YYYY-MM-DD>__<short|long>__<NN>__<slug>.mp4`; see `SKILL.md` step 3
for the fields and the `--date` / `--short-max` overrides. It is deterministic,
so rerunning it never produces a new manifest.

## 2. Make sure CapCut is closed

CapCut autosaves over agent-written drafts. Confirm no `CapCut` process is
running; if one is, stop and ask the user to close it (do not kill it yourself).

## 3. Cut + build in one call

Prefer the bundled CapCut MCP server (tools appear as `capcut_*`):

```python
capcut_make_stream_draft(name="<streamer>_gta6_<n>_clips", stream_dir=r"<StreamDir>")
```

It stream-copies every plan entry into `$Root\capcut\<stream folder>\` (one
`.mkv` per clip, named `<idx>_<slug>_<videoId>.mkv`) and builds the draft with
one material per file. Pass `canvas="9:16"` for vertical output, `overwrite=True`
only when the plan actually changed, and `out_dir=` to place the clips
elsewhere.

Fallbacks, same logic in the repo:

```powershell
# cut only
& $py -c "import capcutlib as cc; cc.cut_plan_clips(r'<StreamDir>', r'<out dir>')"
# build from clips that already exist
& $py "$env:PREPROCESS_REPO\scripts\make_multi_clip_draft.py" $StreamDir --name "<draft name>" --clip-dir "<out dir>"
```

Never re-download source material for this step.

## 4. Report

Give the draft name and folder (under
`%LOCALAPPDATA%\CapCut\User Data\Projects\com.lveditor.draft\`), clip count,
timeline duration, canvas, donor project, and whether every media path resolved.
Mention that opening CapCut closes the loop, and that captions/titles/zooms can
be added afterwards with `capcut_*` tools while CapCut stays closed.