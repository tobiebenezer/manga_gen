import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from image_queue import image_queue


class QueueTests(unittest.TestCase):
    def test_repeated_job_blocked_then_ready_then_existing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "prompts").mkdir()
            job = dict(asset_id="D01", output="panel.png", prompt="Use the provided style.\nHold the reaction.",
                       references=[dict(path="anchor.png", role="identity")])
            for part in ("p01", "p02"):
                (root / "prompts" / f"{part}.json").write_text(json.dumps({"assets": [job]}))
            self.assertEqual(image_queue(root)["blocked"], [{"asset_id":"D01","missing":["anchor.png"]}])
            (root / "anchor.png").write_bytes(b"fixture")
            self.assertEqual(image_queue(root)["ready"], [job])
            (root / "panel.png").write_bytes(b"fixture")
            self.assertEqual(image_queue(root)["existing_for_review"], ["D01"])
            job["prompt"] = "Conflicting revision"
            (root / "prompts/p02.json").write_text(json.dumps({"assets":[job]}))
            with self.assertRaisesRegex(ValueError, "Conflicting"):
                image_queue(root)
