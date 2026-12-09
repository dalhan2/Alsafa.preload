#!/usr/bin/env python3
"""Write clips_manifest.json: one machine-readable entry per planned clip.

Downstream uploaders (Deck, Drive, YouTube) key off the deliverable file name,
so they read this instead of parsing clips_plan.json. Same input always gives
byte-identical output (no timestamps or paths in the file).

Naming: <talent>__<YYYY-MM-DD>__<short|long>__<NN>__<slug>.mp4
  talent, youtube_id   from the stream folder <talent>_<video_id>
  stream_date          --date, else yt-dlp upload_date in <stream>/*.info.json
  kind                 short when duration_s <= --short-max (default 60)
  NN                   clip index, zero-padded

Usage: clip_manifest.py <stream_dir> [--out path] [--date YYYY-MM-DD]
                         [--short-max 60]
"""

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan_clips_v2 import slug  # same slug rule as clips_plan.json

YT_ID = r"[A-Za-z0-9_-]{11}"


def stream_ids(sd):
    m = re.fullmatch(rf"(.+)_({YT_ID})", sd.name)
    if m:
        return m.group(1), m.group(2)
    for p in sorted(sd.iterdir()):
        if p.suffix.lower() in (".mkv", ".mp4"):
            m = re.search(rf"\[({YT_ID})\]", p.name)
            if m:
                return sd.name, m.group(1)
    sys.exit(f"cannot derive <talent>_<youtube_id> from {sd.name!r}; "
             "name the stream folder <talent>_<videoId>")


def stream_date(sd, yt_id, override):
    if override:
        datetime.strptime(override, "%Y-%m-%d")  # crash loudly on bad input
        return override
    for p in sorted(sd.glob("*.info.json")):
        if yt_id not in p.name:
            continue
        info = json.loads(p.read_text(encoding="utf-8"))
        raw = str(info.get("upload_date") or info.get("release_date") or "")
        if len(raw) == 8 and raw.isdigit():
            return f"{raw[:4]}-{raw[4:6]}-{raw[6:]}"
    sys.exit(f"no upload_date in {sd}/*.info.json; pass --date YYYY-MM-DD")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("stream", type=Path)
    ap.add_argument("--out", default=None)
    ap.add_argument("--date", default=None,
                    help="stream date YYYY-MM-DD (default: info.json upload_date)")
    ap.add_argument("--short-max", type=float, default=60.0,
                    help="clips up to this many seconds are shorts (default 60)")
    a = ap.parse_args()

    sd = a.stream.resolve()
    plan_path = sd / "clips_plan.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if not isinstance(plan, list) or not plan:
        sys.exit(f"{plan_path} must be a non-empty JSON list")
    talent, yt_id = stream_ids(sd)
    date = stream_date(sd, yt_id, a.date)

    entries, seen = [], set()
    for i, clip in enumerate(plan, 1):
        idx = int(clip.get("idx") or i)
        if idx in seen:
            sys.exit(f"duplicate clip idx {idx} in {plan_path}")
        seen.add(idx)
        start, end = float(clip["start"]), float(clip["end"])
        dur = round(end - start, 3)
        if dur <= 0:
            sys.exit(f"clip {idx} has invalid range: {start}..{end}")
        s = slug(str(clip.get("slug") or (clip.get("labels") or ["clip"])[0])) or "clip"
        kind = "short" if dur <= a.short_max else "long"
        entries.append({
            "talent": talent,
            "youtube_id": yt_id,
            "stream_date": date,
            "kind": kind,
            "clip_index": idx,
            "start_s": round(start, 3),
            "end_s": round(end, 3),
            "duration_s": dur,
            "slug": s,
            "filename": f"{talent}__{date}__{kind}__{idx:02d}__{s}.mp4",
            "thumb_required": kind == "long",
        })

    dest = Path(a.out) if a.out else sd / "clips_manifest.json"
    dest.write_text(json.dumps(entries, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"manifest": str(dest), "clips": len(entries),
                      "shorts": sum(e["kind"] == "short" for e in entries),
                      "longs": sum(e["kind"] == "long" for e in entries)}))


if __name__ == "__main__":
    main()
