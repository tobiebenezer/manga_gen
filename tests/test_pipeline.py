import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "youtube-video-compiler/scripts"))
from parse_storyboard import parse_markdown_part
from storyboard_edit import read_edit


class PipelineTests(unittest.TestCase):
    def test_production_cues_stay_out_of_speech_and_art_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            md = Path(tmp, "part_07.md")
            md.write_text("# Dock\n[PANEL: empty bays]\nOne truck.\n[ON-SCREEN: 41 employees]\nHe waits.")
            part = parse_markdown_part(md, "p07")
            self.assertEqual(part["chunks"][0]["text_plain"], "One truck.\n\nHe waits.")
            self.assertEqual(part["panels"][0]["prompt"], "empty bays")
            self.assertEqual(part["huds"][0]["text"], "41 employees")

    def test_reviewed_edit_masks_and_timed_overlay(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "p01.json")
            b = dict(beat_id="A", start_ms=0, end_ms=5000, image_filename="shared.png",
                     panel_cues=[dict(in_ms=1500, out_ms=5000, rect=[0, .8, 1, .2])],
                     overlay_cues=[dict(in_ms=2000, out_ms=4000, text="Four")])
            path.write_text(json.dumps({"beats": [b]}))
            blocks = read_edit(path, 5, path.parent, False)
            self.assertEqual([v["start"] for v in blocks], [0, 1.5, 2, 4])
            self.assertEqual([bool(v["edit_hud"]) for v in blocks], [False, False, True, False])
            self.assertEqual([bool(v["masks"]) for v in blocks], [True, False, False, False])
            b["start_ms"] = 1
            path.write_text(json.dumps({"beats": [b]}))
            with self.assertRaises(ValueError):
                read_edit(path, 5, path.parent, False)
