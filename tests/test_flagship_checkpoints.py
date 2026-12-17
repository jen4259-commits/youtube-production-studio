import tempfile
import unittest
from pathlib import Path
from flagship_checkpoints import save_checkpoint, can_resume, estimate_gpu

class CheckpointTests(unittest.TestCase):
    def test_resume_and_changed_artifact(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            artifact = root / "output"
            artifact.write_text("original")
            checkpoint = root / "checkpoint.json"
            save_checkpoint(checkpoint, "render", [], [artifact])
            self.assertTrue(can_resume(checkpoint, "render"))
            artifact.write_text("changed")
            self.assertFalse(can_resume(checkpoint, "render"))

    def test_budget_default_denial(self):
        self.assertFalse(estimate_gpu(.79, 3600, 30)["eligible_for_manual_review"])
        self.assertFalse(estimate_gpu(.79, 3600, .1, True)["eligible_for_manual_review"])
        self.assertFalse(estimate_gpu(.79, 3600, 30, True)["auto_activate"])

    def test_invalid_budget(self):
        with self.assertRaises(ValueError):
            estimate_gpu(float("nan"), 3600, 30)
