"""Translate a reviewed v3 per-part cut into timed render blocks."""
import json
from pathlib import Path

from render_hud_cards import render_hud


def read_edit(path: Path, duration: float, work: Path, vertical: bool) -> list[dict]:
    beats = json.loads(path.read_text(encoding="utf-8"))["beats"]
    blocks = []
    cursor = 0
    for beat in beats:
        start, end = beat["start_ms"], beat["end_ms"]
        if type(start) is not int or type(end) is not int or start != cursor or end <= start:
            raise ValueError(f"Gap, overlap or invalid interval at {beat['beat_id']}")
        filename = beat["image_filename"]
        if Path(filename).name != filename or not Path(filename).stem:
            raise ValueError(f"Expected a panel filename, got {filename!r}")
        cues = beat.get("overlay_cues", [])
        panels = beat.get("panel_cues", [])
        cuts = {start, end}
        for cue in [*cues, *panels]:
            a, b = cue["in_ms"], cue["out_ms"]
            if type(a) is not int or type(b) is not int or not start <= a < b <= end:
                raise ValueError(f"Cue outside {beat['beat_id']}: {a}, {b}")
            cuts.update((a, b))
        for panel in panels:
            x, y, w, h = panel["rect"]
            if min(x, y) < 0 or min(w, h) <= 0 or x + w > 1.000001 or y + h > 1.000001:
                raise ValueError(f"Invalid normalized panel rectangle in {beat['beat_id']}")
        cuts = sorted(cuts)
        for a, b in zip(cuts, cuts[1:]):
            active = [c for c in cues if c["in_ms"] <= a < c["out_ms"]]
            hud = None
            if active:
                hud = work / f"edit_hud_{len(blocks):05d}.png"
                render_hud(active[0].get("label", ""), " | ".join(c["text"] for c in active), hud, vertical)
            blocks.append(dict(image_filename=filename, panel_id=Path(filename).stem, hud_id=None, edit_hud=hud,
                               duration=(b-a)/1000, start=a/1000, end=b/1000,
                               masks=[c["rect"] for c in panels if not c["in_ms"] <= a < c["out_ms"]]))
        cursor = end
    if not beats or cursor != round(duration * 1000):
        raise ValueError(f"Edit ends at {cursor} ms; narration ends at {round(duration * 1000)} ms")
    return blocks
