import json
import tempfile
import unittest
from pathlib import Path
from jinxd_production import validate_episode_hook, select_outro, ProductionMediaError


class HookAndOutroTests(unittest.TestCase):
    def test_hook_must_be_first_unique_sourced_and_30_seconds(self):
        hook = {"section_type": "why_watch_hook", "duration": 30, "source_ids": ["s1"]}
        scene = {"section_type": "case_breakdown"}
        self.assertIs(validate_episode_hook([hook, scene]), hook)
        for invalid in ([scene], [scene, hook], [hook, hook],
                        [{**hook, "source_ids": []}], [{**hook, "duration": 45}]):
            with self.subTest(invalid=invalid), self.assertRaises(ProductionMediaError):
                validate_episode_hook(invalid)

    def test_outro_rotation_and_override(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for name in ("a.mp4", "b.mp4"):
                (root / name).touch()
            (root / "outros.json").write_text(json.dumps({"outros": [
                {"id": "a", "approved": True, "path": "a.mp4"},
                {"id": "b", "approved": True, "path": "b.mp4"},
                {"id": "draft", "approved": False},
            ]}))
            self.assertEqual(select_outro(root, 2)[0], "b")
            self.assertEqual(select_outro(root, 2, "a")[0], "a")
            with self.assertRaises(ProductionMediaError):
                select_outro(root, 1, "draft")
