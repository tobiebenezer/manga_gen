"""Run the local stages of a manhwa production from the repo or installed skill."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

from image_queue import image_queue

ROOT = Path(__file__).resolve().parents[1]
COMPILER = ROOT / "youtube-video-compiler" / "scripts"


def run(script, *args):
    subprocess.run([sys.executable, str(script), *map(str, args)], check=True)


def draft_edits(production, parts):
    timings = json.loads((production / "audio_timings.json").read_text())["units"]
    manifest = json.loads((production / "production_manifest.json").read_text())
    output = production / "storyboard_drafts"
    output.mkdir(exist_ok=True)
    for part in manifest["parts"]:
        pid = part["part_id"]
        if parts != "all" and pid not in parts.split(","):
            continue
        unit = timings[pid]
        script = {s["seg_id"]: s for s in part["segments"]}
        huds = {h["id"]: h for h in part["huds"]}
        beats = []
        for s in unit["segments"]:
            start, end = (round(s[k] * 1000) for k in ("start", "end"))
            asset = s["panel_id"]
            hud = huds.get(s["hud_id"])
            overlays = []
            if hud:
                overlays.append(dict(text=hud["text"], label=hud["label"], in_ms=start, out_ms=end))
            beats.append(dict(beat_id=s["seg_id"], start_ms=start, end_ms=end, hold_ms=end-start,
                              asset_id=asset, image_filename=f"{asset}.png",
                              narration_trigger=script[s["seg_id"]]["text"], overlay_cues=overlays, panel_cues=[]))
        (output / f"{pid}.json").write_text(json.dumps(dict(part_id=pid,
            timing_basis=unit.get("timing_basis", "estimated segment positions"), beats=beats), indent=2))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=["prepare", "audio", "edits", "image-queue", "render"])
    p.add_argument("story", type=Path)
    p.add_argument("--parts", default="all", help="all or comma-separated IDs such as p01,p07")
    p.add_argument("--mode", choices=["local-preview", "assemble-wavs", "edge-tts", "gemini-api"], default="assemble-wavs")
    p.add_argument("--voice")
    p.add_argument("--model")
    p.add_argument("--style", help="Narrator delivery direction for Gemini API")
    p.add_argument("--overwrite", action="store_true", help="Regenerate cached narration after source/voice changes")
    p.add_argument("--concat-final", action="store_true")
    args = p.parse_args()
    story = args.story.resolve()
    if args.stage == "image-queue":
        print(json.dumps(image_queue(story / "production", args.parts), indent=2, ensure_ascii=False))
        return
    if args.stage == "prepare":
        run(ROOT / "youtube-script-writer/scripts/assemble_script.py", story)
        run(COMPILER / "parse_storyboard.py", story)
        return
    manifest = json.loads((story / "production/production_manifest.json").read_text())
    if args.parts != "all":
        unknown = set(args.parts.split(",")) - {u["part_id"] for u in manifest["parts"]}
        if unknown:
            p.error(f"Unknown part IDs: {sorted(unknown)}")
    if args.stage == "audio":
        options = []
        for name in ("voice", "model", "style"):
            if getattr(args, name):
                options.extend(["--" + name, getattr(args, name)])
        if args.overwrite:
            options.append("--overwrite")
        run(COMPILER / "generate_tts.py", story, "--parts", args.parts, "--mode", args.mode, *options)
    if args.stage in ("audio", "edits"):
        draft_edits(story / "production", args.parts)
    else:
        run(COMPILER / "render_hud_cards.py", story)
        run(COMPILER / "compile_video.py", story, "--full-bleed", "--enable-synthetic-hud",
            "--parts", args.parts, *(["--concat-final"] if args.concat_final else []))


if __name__ == "__main__":
    main()
