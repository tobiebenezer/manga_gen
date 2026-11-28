#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Assemble multi-part YouTube scripts into FULL_SCRIPT.md, FULL_NARRATION_TTS.txt,
and CHAPTER_TIMESTAMPS.txt with exact spoken word counts and runtime verification.

Designed for the `youtube-script-writer` Multi-Hour Saga Pipeline (1–12+ hours).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

WORD_RE = re.compile(r"[A-Za-z0-9']+|\w+", re.UNICODE)
BRACKET_CUE_RE = re.compile(r"\[[^\]\n]+\]")
PART_NUM_RE = re.compile(r"(\d+)")


def format_timestamp(seconds: float, force_hours: bool = False) -> str:
    total = max(0, int(round(seconds)))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    if force_hours or h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def natural_part_key(path: Path) -> tuple[int, str]:
    m = PART_NUM_RE.search(path.stem)
    return (int(m.group(1)) if m else 10**9, path.name.lower())


def extract_part_title(raw_md: str, fallback: str) -> str:
    for line in raw_md.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return fallback


def strip_to_spoken_narration(raw_md: str) -> str:
    """Strip markdown structure and [BRACKETED] visual/audio cues to clean TTS-ready prose."""
    text = raw_md.strip()
    # Remove optional YAML frontmatter
    text = re.sub(r"^---\n.*?\n---\n", "", text, flags=re.S)

    paragraphs: list[str] = []
    cur_lines: list[str] = []

    def flush() -> None:
        if cur_lines:
            joined = " ".join(cur_lines)
            joined = re.sub(r"\s+", " ", joined).strip()
            if joined:
                paragraphs.append(joined)
            cur_lines.clear()

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            flush()
            continue
        # Skip headings, horizontal rules, blockquotes, tables, HTML comments
        if (
            line.startswith("#")
            or re.fullmatch(r"[-*_]{3,}", line)
            or line.startswith(">")
            or line.startswith("|")
            or line.startswith("<!--")
        ):
            flush()
            continue

        # Remove [BRACKETED] production cues (whole-line or inline)
        cleaned = BRACKET_CUE_RE.sub("", line).strip()
        if not cleaned:
            continue

        # Remove speaker/dialogue markdown formatting (**Name:** -> Name: or clean italics)
        cleaned = re.sub(r"\*\*(.*?)\*\*", r"\1", cleaned)
        cleaned = re.sub(r"__(.*?)__", r"\1", cleaned)
        cleaned = re.sub(r"(?<!\w)\*(?!\s)(.*?)(?<!\s)\*(?!\w)", r"\1", cleaned)
        cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
        cleaned = re.sub(r"\s+([,.;:!?])", r"\1", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()

        if cleaned:
            cur_lines.append(cleaned)

    flush()
    return "\n\n".join(paragraphs)


def assemble_project(
    project_dir: Path,
    wpm: float = 165.0,
    target_total_minutes: float | None = None,
    target_part_minutes: float | None = None,
) -> dict[str, Any]:
    if wpm <= 0:
        raise ValueError("--wpm must be positive.")

    parts_dir = project_dir / "parts"
    if not parts_dir.is_dir():
        raise FileNotFoundError(f"Parts directory not found: {parts_dir}")

    part_files = sorted(parts_dir.glob("part_*.md"), key=natural_part_key)
    if not part_files:
        part_files = sorted(parts_dir.glob("*.md"), key=natural_part_key)
    if not part_files:
        raise FileNotFoundError(f"No markdown part files found in {parts_dir}")

    # First pass: compute counts and durations so we know if total runtime >= 1 hour
    part_records: list[dict[str, Any]] = []
    total_words = 0
    for idx, pfile in enumerate(part_files, start=1):
        raw = pfile.read_text(encoding="utf-8")
        spoken = strip_to_spoken_narration(raw)
        words = len(WORD_RE.findall(spoken))
        est_sec = (words / wpm) * 60.0
        title = extract_part_title(raw, f"Part {idx}")
        total_words += words
        part_records.append({
            "index": idx,
            "file": pfile.name,
            "title": title,
            "raw_md": raw.strip(),
            "spoken_text": spoken,
            "spoken_words": words,
            "estimated_seconds": round(est_sec, 1),
        })

    total_seconds = sum(r["estimated_seconds"] for r in part_records)
    use_hours = total_seconds >= 3600

    # Second pass: assign cumulative YouTube chapter timestamps & budget checks
    cursor_sec = 0.0
    chapter_lines: list[str] = []
    part_summaries: list[dict[str, Any]] = []
    warnings: list[str] = []

    for r in part_records:
        ts = format_timestamp(cursor_sec, force_hours=use_hours)
        r["start_timestamp"] = ts
        r["start_seconds"] = int(round(cursor_sec))
        chapter_lines.append(f"{ts} {r['title']}")

        budget_status = "ok"
        if target_part_minutes:
            expected_words = target_part_minutes * wpm
            ratio = r["spoken_words"] / max(1.0, expected_words)
            if ratio < 0.85:
                budget_status = "under_budget"
                warnings.append(
                    f"{r['file']}: {r['spoken_words']} words is >15% below target (~{int(expected_words)} words)."
                )
            elif ratio > 1.15:
                budget_status = "over_budget"
                warnings.append(
                    f"{r['file']}: {r['spoken_words']} words is >15% above target (~{int(expected_words)} words)."
                )

        part_summaries.append({
            "part": r["index"],
            "file": r["file"],
            "title": r["title"],
            "start_timestamp": ts,
            "spoken_words": r["spoken_words"],
            "estimated_duration": format_timestamp(r["estimated_seconds"], force_hours=False),
            "budget_status": budget_status,
        })
        cursor_sec += r["estimated_seconds"]

    # Check total target runtime if supplied
    total_budget_status = "ok"
    if target_total_minutes:
        expected_total = target_total_minutes * wpm
        ratio = total_words / max(1.0, expected_total)
        if ratio < 0.85:
            total_budget_status = "under_budget"
            warnings.append(
                f"Total {total_words} words ({format_timestamp(total_seconds, force_hours=use_hours)}) is >15% below target {target_total_minutes} min (~{int(expected_total)} words)."
            )
        elif ratio > 1.15:
            total_budget_status = "over_budget"
            warnings.append(
                f"Total {total_words} words ({format_timestamp(total_seconds, force_hours=use_hours)}) is >15% above target {target_total_minutes} min (~{int(expected_total)} words)."
            )

    # Read optional story title from 00_master_bible.md
    story_title = project_dir.name.replace("-", " ").title()
    bible_path = project_dir / "00_master_bible.md"
    if bible_path.is_file():
        story_title = extract_part_title(bible_path.read_text(encoding="utf-8"), story_title)

    # Write FULL_SCRIPT.md
    full_script_sections = [
        f"# {story_title} — Full Production Script\n",
        f"- **Parts Assembled**: {len(part_records)}",
        f"- **Total Spoken Words**: {total_words:,}",
        f"- **Estimated Runtime @ {wpm} WPM**: `{format_timestamp(total_seconds, force_hours=use_hours)}`\n",
        "## Chapter Timestamps\n```text\n" + "\n".join(chapter_lines) + "\n```\n",
        "---\n",
    ]
    for r in part_records:
        full_script_sections.append(f"<!-- {r['file']} | starts @ {r['start_timestamp']} | {r['spoken_words']} spoken words -->\n")
        full_script_sections.append(r["raw_md"] + "\n\n---\n")

    full_script_path = project_dir / "FULL_SCRIPT.md"
    full_script_path.write_text("\n".join(full_script_sections).strip() + "\n", encoding="utf-8")

    # Write FULL_NARRATION_TTS.txt (pure spoken prose)
    tts_text = "\n\n".join(r["spoken_text"] for r in part_records if r["spoken_text"]).strip() + "\n"
    tts_path = project_dir / "FULL_NARRATION_TTS.txt"
    tts_path.write_text(tts_text, encoding="utf-8")

    # Write CHAPTER_TIMESTAMPS.txt
    chapters_path = project_dir / "CHAPTER_TIMESTAMPS.txt"
    chapters_path.write_text("\n".join(chapter_lines) + "\n", encoding="utf-8")

    return {
        "status": "ok",
        "project_dir": str(project_dir),
        "story_title": story_title,
        "wpm": wpm,
        "parts_count": len(part_records),
        "total_spoken_words": total_words,
        "estimated_runtime": format_timestamp(total_seconds, force_hours=use_hours),
        "estimated_minutes": round(total_seconds / 60.0, 1),
        "total_budget_status": total_budget_status,
        "warnings": warnings,
        "parts": part_summaries,
        "outputs": {
            "full_script": str(full_script_path),
            "full_narration_tts": str(tts_path),
            "chapter_timestamps": str(chapters_path),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Assemble multi-part YouTube scripts into FULL_SCRIPT.md, FULL_NARRATION_TTS.txt, and CHAPTER_TIMESTAMPS.txt."
    )
    parser.add_argument("project_dir", help="Path to saga project directory containing parts/part_*.md")
    parser.add_argument("--wpm", type=float, default=165.0, help="Creator speaking rate in words per minute (default: 165.0)")
    parser.add_argument("--target-total-minutes", type=float, default=None, help="Optional target total runtime in minutes for ±15%% check")
    parser.add_argument("--target-part-minutes", type=float, default=None, help="Optional target runtime per part in minutes for ±15%% check")
    args = parser.parse_args(argv)

    try:
        summary = assemble_project(
            Path(args.project_dir).expanduser().resolve(),
            wpm=args.wpm,
            target_total_minutes=args.target_total_minutes,
            target_part_minutes=args.target_part_minutes,
        )
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(json.dumps({"status": "error", "message": str(exc)}, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
