#!/usr/bin/env python3
"""
Auto-Queue Download Watcher for Google AI Studio (/browser) pipelines.
Watches ~/Downloads/ for new Generated Audio*.wav or Generated Image*.jpg/png,
waits for file size to stabilize, validates it, and moves it to the next
missing ID in production_manifest.json.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import time
from pathlib import Path


def probe_wav_duration(path: Path) -> float | None:
    try:
        res = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        return float(res.stdout.strip())
    except Exception:
        return None


def get_missing_queue(prod_dir: Path, kind: str, parts: list[str] | None) -> list[str]:
    manifest = json.loads((prod_dir / "production_manifest.json").read_text(encoding="utf-8"))
    queue: list[str] = []
    if kind == "audio":
        raw_dir = prod_dir / "audio" / "raw_wav"
        raw_dir.mkdir(parents=True, exist_ok=True)
        for p in manifest.get("parts", []):
            if parts and p["part_id"] not in parts:
                continue
            for ch in p.get("chunks", []):
                cid = ch["chunk_id"]
                if not (raw_dir / f"{cid}.wav").exists():
                    queue.append(cid)
    else:
        panels_dir = prod_dir / "assets" / "panels"
        panels_dir.mkdir(parents=True, exist_ok=True)
        existing = {f.stem for f in panels_dir.glob("*") if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")}
        for p in manifest.get("parts", []):
            if parts and p["part_id"] not in parts:
                continue
            for pan in p.get("panels", []):
                if pan["id"] not in existing:
                    queue.append(pan["id"])
    return queue


def wait_stable(path: Path) -> bool:
    prev = -1
    for _ in range(15):
        if not path.exists():
            return False
        sz = path.stat().st_size
        if sz > 10_000 and sz == prev:
            return True
        prev = sz
        time.sleep(0.5)
    return path.exists() and path.stat().st_size > 10_000


def main() -> None:
    parser = argparse.ArgumentParser(description="Auto-move AI Studio downloads to production queue.")
    parser.add_argument("story_dir", type=Path)
    parser.add_argument("--type", choices=["audio", "image"], required=True)
    parser.add_argument("--parts", default="all", help="Comma-separated part_ids like 'p02' or 'all'")
    parser.add_argument("--timeout", type=int, default=1800, help="Max seconds to run (default 30m)")
    args = parser.parse_args()

    prod_dir = args.story_dir.resolve() / "production"
    parts = None if args.parts.lower() == "all" else [t.strip() for t in args.parts.split(",") if t.strip()]
    queue = get_missing_queue(prod_dir, args.type, parts)
    if not queue:
        print("Queue empty: all items already present.")
        return

    print(f"Watching ~/Downloads/ for {len(queue)} {args.type} items: {queue}", flush=True)
    downloads = Path.home() / "Downloads"
    start_ts = time.time()
    # Only pick up files created after watcher starts (minus 5s grace)
    cutoff = start_ts - 5.0
    seen: set[Path] = set()

    while queue and (time.time() - start_ts) < args.timeout:
        exts = (".wav",) if args.type == "audio" else (".jpg", ".jpeg", ".png", ".webp")
        candidates = sorted(
            [p for p in downloads.iterdir() if p.is_file() and p.suffix.lower() in exts and p.stat().st_mtime >= cutoff and p not in seen],
            key=lambda p: p.stat().st_mtime,
        )
        for cand in candidates:
            if not queue:
                break
            if not wait_stable(cand):
                continue
            target_id = queue[0]
            if args.type == "audio":
                dur = probe_wav_duration(cand)
                if dur is None or dur < 2.0:
                    print(f"Skipping invalid wav {cand.name} (dur={dur})", flush=True)
                    seen.add(cand)
                    continue
                dest = prod_dir / "audio" / "raw_wav" / f"{target_id}.wav"
                shutil.move(str(cand), str(dest))
                print(f"MOVED {cand.name} -> {dest.name} ({dur:.1f}s)", flush=True)
            else:
                dest = prod_dir / "assets" / "panels" / f"{target_id}{cand.suffix.lower()}"
                shutil.move(str(cand), str(dest))
                print(f"MOVED {cand.name} -> {dest.name}", flush=True)
            queue.pop(0)
            seen.add(cand)
        time.sleep(2.0)

    print(f"Watcher finished. Remaining in queue: {len(queue)}", flush=True)


if __name__ == "__main__":
    main()
