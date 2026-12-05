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


class EvidenceDrivenSequenceTests(unittest.TestCase):
    def test_no_generic_breakin_even_after_eight_minutes(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from jinxd_production import (build_episode_plan, HOST_MEDIA_RELATIVE,
                                      BROLL_RELATIVE, OPENING_CLIPS, CLOSING_CLIPS)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            hosts = root / HOST_MEDIA_RELATIVE
            hosts.mkdir(parents=True)
            (root / BROLL_RELATIVE).mkdir(parents=True)
            for filename in (*OPENING_CLIPS, *CLOSING_CLIPS):
                (hosts / filename).touch()
            scenes = [
                {"id": "hook", "section_type": "why_watch_hook", "duration": 30, "source_ids": ["s1"]},
                {"id": "recognition", "section_type": "recognition", "duration": 20, "source_ids": ["s1"]},
                {"id": "evidence1", "section_type": "case_breakdown", "duration": 600},
                {"id": "anon", "section_type": "host_exchange", "duration": 30,
                 "dialogue": [{"speaker": "anon", "text": "Explain the documented procedure."}]},
                {"id": "evidence2", "section_type": "case_breakdown", "duration": 600},
            ]
            project = SimpleNamespace(name="EP-01", case_info={}, scenes=scenes,
                                      get_asset_by_id=lambda _: None)
            with patch("jinxd_production.probe_video", return_value={
                "duration": 5, "has_audio": True, "width": 1920, "height": 1080,
            }):
                plan = build_episode_plan(project, root)
            self.assertEqual(plan["chapter_break_count"], 0)
            self.assertEqual([x["scene_id"] for x in plan["sequence"] if x["kind"] == "scene"],
                             [x["id"] for x in scenes])
            self.assertFalse(any(x.get("chapter_break") for x in plan["sequence"]))
