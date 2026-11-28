#!/usr/bin/env python3
"""
Resumable progress tracker for aistudio-manhwa-image-gen.
Checks production_manifest.json against production/assets/panels/ and lists
missing panels, exact prompts, and recent ~/Downloads/ images ready to move.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="Check AI Studio Nano Banana 2.1 panel generation progress.")
    parser.add_argument("story_dir", type=Path, help="Story directory containing production/production_manifest.json")
    parser.add_argument("--parts", default="all", help="Comma-separated part_ids like 'p01,p02' or 'all'")
    parser.add_argument("--include-short", action="store_true", help="Include teaser_short if present")
    parser.add_argument("--limit-missing", type=int, default=15, help="Max missing panel prompts to print in detail")
    args = parser.parse_args()

    prod_dir = args.story_dir.resolve() / "production"
    manifest_path = prod_dir / "production_manifest.json"
    if not manifest_path.exists():
        raise SystemExit(f"Manifest not found: {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    panels_dir = prod_dir / "assets" / "panels"
    chars_dir = prod_dir / "assets" / "characters"
    downloads_dir = Path.home() / "Downloads"

    existing_stems = {
        p.stem for p in panels_dir.glob("*")
        if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp") and p.stat().st_size > 10_000
    } if panels_dir.exists() else set()

    char_sheets = sorted([
        p.name for p in chars_dir.glob("*")
        if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")
    ]) if chars_dir.exists() else []

    wanted = None if args.parts.strip().lower() == "all" else {t.strip() for t in args.parts.split(",") if t.strip()}

    units = []
    if args.include_short and manifest.get("teaser_short"):
        units.append(manifest["teaser_short"])
    for p in manifest.get("parts", []):
        if wanted is None or p["part_id"] in wanted:
            units.append(p)

    summary = {
        "character_sheets": char_sheets,
        "parts": [],
        "total_panels": 0,
        "done_panels": 0,
        "missing_panels": 0,
        "next_missing_batch": [],
    }

    for u in units:
        pid = u["part_id"]
        panels = u.get("panels", [])
        done_count = sum(1 for pan in panels if pan["id"] in existing_stems)
        missing = [pan for pan in panels if pan["id"] not in existing_stems]

        summary["total_panels"] += len(panels)
        summary["done_panels"] += done_count
        summary["missing_panels"] += len(missing)

        summary["parts"].append({
            "part_id": pid,
            "title": u.get("title", ""),
            "total": len(panels),
            "done": done_count,
            "missing_count": len(missing),
            "missing_ids": [m["id"] for m in missing],
        })

        for m in missing:
            if len(summary["next_missing_batch"]) < args.limit_missing:
                summary["next_missing_batch"].append({
                    "id": m["id"],
                    "section": m.get("section", ""),
                    "ambience": m.get("ambience", ""),
                    "prompt": m.get("prompt", ""),
                })

    recent_imgs = sorted(
        [p for p in downloads_dir.glob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )[:6] if downloads_dir.exists() else []

    summary["recent_downloads_images"] = [
        {"name": p.name, "size_kb": round(p.stat().st_size / 1024, 1)} for p in recent_imgs
    ]

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
