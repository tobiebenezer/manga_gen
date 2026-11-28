#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""
Plan Start-Frame -> End-Frame 10-second video clip jobs (e.g., gemini-omni-1.2-flash)
from production_manifest.json + audio_timings.json.
Pairs each selected beat's panel[i] (start) and panel[i+1] (end) with the exact
spoken narration window so animated hero clips flow seamlessly into the next panel.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

HERO_KEYWORDS = [
    "club", "whistling", "lunged", "shield", "arrow", "slams", "slam",
    "shatter", "portal", "blood-red", "knees", "collapses", "cleaver",
    "grabs", "grabbing", "choked", "thunder", "wyrm", "dragon", "steps",
    "banners", "rain", "flash", "teleport", "crack", "coin", "seal",
]


def select_hero_indices(blocks: list[dict], mode: str, max_clips: int) -> list[int]:
    if len(blocks) < 2:
        return []
    if mode == "all":
        return list(range(len(blocks) - 1))
    # Hero mode: always include opening hook (0, 1), final cliffhanger (len-2), plus highest-action beats
    scored: list[tuple[int, int]] = []
    for i, blk in enumerate(blocks[:-1]):
        score = 0
        if i in (0, 1):
            score += 100
        if i == len(blocks) - 2:
            score += 90
        txt = (blk.get("prompt", "") + " " + blk.get("narration", "")).lower()
        score += sum(5 for kw in HERO_KEYWORDS if kw in txt)
        if blk.get("motion"):
            score += 15
        if score > 0:
            scored.append((score, i))
    scored.sort(key=lambda x: (-x[0], x[1]))
    chosen = sorted([idx for _, idx in scored[:max_clips]])
    return chosen


def find_existing_panel(panels_dir: Path, panel_id: str) -> Path | None:
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        p = panels_dir / f"{panel_id}{ext}"
        if p.exists():
            return p
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Start->End 10s video clip jobs for gemini-omni-1.2-flash.")
    parser.add_argument("story_dir", type=Path)
    parser.add_argument("--parts", default="p01", help="Comma list like 'p01' or 'all'")
    parser.add_argument("--include-short", action="store_true")
    parser.add_argument("--short-mode", choices=["all", "hero"], default="all", help="Animate all short transitions or hero only")
    parser.add_argument("--max-clips-per-part", type=int, default=6, help="Max 10s hero clips per long-form part")
    args = parser.parse_args()

    prod_dir = args.story_dir.resolve() / "production"
    manifest = json.loads((prod_dir / "production_manifest.json").read_text(encoding="utf-8"))
    timings = json.loads((prod_dir / "audio_timings.json").read_text(encoding="utf-8"))
    panels_dir = prod_dir / "assets" / "panels"

    wanted = None if args.parts.lower() == "all" else {t.strip() for t in args.parts.split(",") if t.strip()}
    jobs: list[dict] = []

    def process_unit(unit_manifest: dict, unit_timing: dict, mode: str, max_clips: int, aspect: str) -> None:
        panel_prompts = {p["id"]: p["prompt"] for p in unit_manifest["panels"]}
        seg_texts = {s["seg_id"]: s["text"] for s in unit_manifest["segments"]}

        blocks: list[dict] = []
        for seg in unit_timing["segments"]:
            txt = seg_texts.get(seg["seg_id"], "")
            if blocks and blocks[-1]["panel_id"] == seg["panel_id"]:
                blocks[-1]["end"] = seg["end"]
                blocks[-1]["duration"] = round(blocks[-1]["end"] - blocks[-1]["start"], 2)
                blocks[-1]["narration"] += " " + txt
            else:
                blocks.append({
                    "panel_id": seg["panel_id"],
                    "start": seg["start"],
                    "end": seg["end"],
                    "duration": round(seg["duration"], 2),
                    "narration": txt,
                    "prompt": panel_prompts.get(seg["panel_id"], ""),
                    "motion": seg.get("motion"),
                })

        indices = select_hero_indices(blocks, mode, max_clips)
        for idx in indices:
            cur = blocks[idx]
            nxt = blocks[idx + 1]
            start_img = find_existing_panel(panels_dir, cur["panel_id"])
            end_img = find_existing_panel(panels_dir, nxt["panel_id"])
            if not start_img or not end_img:
                continue
            narration_excerpt = cur["narration"][:260].strip()
            motion_prompt = (
                f"Smooth cinematic Korean dark-fantasy manhwa animation (up to 10s) transitioning cleanly "
                f"from the START image to the END image, matching this narrated beat: \"{narration_excerpt}\". "
                f"Preserve exact character faces, outfits, and lighting. ZERO text, ZERO speech bubbles, ZERO watermarks."
            )
            jobs.append({
                "job_id": cur["panel_id"],
                "part_id": unit_manifest["part_id"],
                "aspect_ratio": aspect,
                "beat_duration_sec": cur["duration"],
                "target_clip_sec": min(10.0, max(5.0, cur["duration"])),
                "start_image": str(start_img),
                "end_image": str(end_img),
                "narration": cur["narration"],
                "motion_prompt": motion_prompt,
                "output_clip": str(prod_dir / "assets" / "clips" / f"{cur['panel_id']}.mp4"),
            })

    if args.include_short and manifest.get("teaser_short") and "teaser_short" in timings["units"]:
        process_unit(manifest["teaser_short"], timings["units"]["teaser_short"], args.short_mode, 10, "9:16")

    for p in manifest["parts"]:
        pid = p["part_id"]
        if wanted is not None and pid not in wanted:
            continue
        if pid in timings["units"]:
            process_unit(p, timings["units"][pid], "hero", args.max_clips_per_part, "4:3")

    (prod_dir / "video_clip_jobs.json").write_text(json.dumps({"jobs": jobs}, indent=2), encoding="utf-8")

    md = [
        "# 10-Second Animated Clip Jobs (`gemini-omni-1.2-flash` Start -> End Frame)",
        "",
        f"Total planned clips: **{len(jobs)}**",
        "",
    ]
    for j in jobs:
        md.append(f"## `{j['job_id']}` ({j['part_id']}, beat `{j['beat_duration_sec']}s`, `{j['aspect_ratio']}`)")
        md.append(f"- **Start Image**: `{j['start_image']}`")
        md.append(f"- **End Image**: `{j['end_image']}`")
        md.append(f"- **Output Clip**: `{j['output_clip']}`")
        md.append(f"- **Prompt**: {j['motion_prompt']}")
        md.append("")
    (prod_dir / "video_clip_prompts.md").write_text("\n".join(md), encoding="utf-8")

    print(json.dumps({"status": "ok", "total_jobs": len(jobs), "jobs_file": str(prod_dir / "video_clip_jobs.json")}, indent=2))


if __name__ == "__main__":
    main()
