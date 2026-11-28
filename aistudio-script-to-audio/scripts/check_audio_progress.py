#!/usr/bin/env python3
"""
Resumable progress tracker for aistudio-script-to-audio.
Checks production_manifest.json against production/audio/raw_wav/ and validates
each existing .wav with ffprobe so multi-part sagas can resume cleanly.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path


def probe_duration(path: Path) -> float | None:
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
        return round(float(res.stdout.strip()), 2)
    except Exception:
        return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Check AI Studio TTS chunk synthesis progress.")
    parser.add_argument("story_dir", type=Path, help="Story directory containing production/production_manifest.json")
    parser.add_argument("--parts", default="all", help="Comma-separated part_ids like 'p01,p02' or 'all'")
    parser.add_argument("--include-short", action="store_true", help="Include teaser_short if present")
    args = parser.parse_args()

    prod_dir = args.story_dir.resolve() / "production"
    manifest_path = prod_dir / "production_manifest.json"
    if not manifest_path.exists():
        raise SystemExit(f"Manifest not found: {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    raw_wav_dir = prod_dir / "audio" / "raw_wav"
    chunks_dir = prod_dir / "audio" / "tts_chunks"
    downloads_dir = Path.home() / "Downloads"

    wanted = None if args.parts.strip().lower() == "all" else {t.strip() for t in args.parts.split(",") if t.strip()}

    units = []
    if args.include_short and manifest.get("teaser_short"):
        units.append(manifest["teaser_short"])
    for p in manifest.get("parts", []):
        if wanted is None or p["part_id"] in wanted:
            units.append(p)

    summary = {"parts": [], "total_chunks": 0, "done_chunks": 0, "missing_chunks": 0, "next_chunk": None}
    for u in units:
        pid = u["part_id"]
        done = []
        missing = []
        corrupt = []
        for ch in u.get("chunks", []):
            cid = ch["chunk_id"]
            wav_path = raw_wav_dir / f"{cid}.wav"
            txt_path = chunks_dir / f"{cid}_aistudio.txt"
            if wav_path.exists():
                dur = probe_duration(wav_path)
                if dur is not None and dur >= 2.0 and wav_path.stat().st_size > 10_000:
                    done.append({"chunk_id": cid, "duration_sec": dur, "words": ch.get("words", 0)})
                else:
                    corrupt.append({"chunk_id": cid, "wav_path": str(wav_path), "duration_sec": dur})
                    missing.append({"chunk_id": cid, "text_file": str(txt_path), "words": ch.get("words", 0)})
            else:
                missing.append({"chunk_id": cid, "text_file": str(txt_path), "words": ch.get("words", 0)})

        summary["total_chunks"] += len(u.get("chunks", []))
        summary["done_chunks"] += len(done)
        summary["missing_chunks"] += len(missing)
        if summary["next_chunk"] is None and missing:
            summary["next_chunk"] = missing[0]

        summary["parts"].append({
            "part_id": pid,
            "title": u.get("title", ""),
            "total": len(u.get("chunks", [])),
            "done": len(done),
            "missing_ids": [m["chunk_id"] for m in missing],
            "corrupt": corrupt,
        })

    recent_wavs = sorted(downloads_dir.glob("*.wav"), key=lambda p: p.stat().st_mtime, reverse=True)[:5] if downloads_dir.exists() else []
    summary["recent_downloads_wav"] = [
        {"name": p.name, "size_kb": round(p.stat().st_size / 1024, 1)} for p in recent_wavs
    ]

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
