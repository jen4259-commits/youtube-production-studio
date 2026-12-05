import tempfile
import unittest
from pathlib import Path
from jinxd_production import validate_recognition, ProductionMediaError
from project_manager import Project


class RecognitionSequenceTests(unittest.TestCase):
    def test_recognition_must_be_second_and_sourced(self):
        hook = {"section_type": "why_watch_hook"}
        recognition = {"section_type": "recognition", "source_ids": ["s"]}
        self.assertIs(validate_recognition([hook, recognition]), recognition)
        for scenes in ([hook], [hook, {"section_type": "case_breakdown"}],
                       [hook, {"section_type": "recognition"}]):
            with self.assertRaises(ProductionMediaError):
                validate_recognition(scenes)

    def test_cold_open_then_direct_host_handoff_then_recognition(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            project = Project("episode", d)
            hook = project.add_scene("Hook", 30, section_type="why_watch_hook")
            recognition = project.add_scene("Recognition", 12, section_type="recognition")
            a, b = root / "desk.mp4", root / "reply.mp4"
            for path in (a, b):
                path.touch()
                project.add_asset("video", str(path), rights_status="owned", copy_to_project=False)
            project.build_jinxd_timeline({
                "opening_pair_id": "desk", "opening_position": 1,
                "sequence": [
                    {"kind": "scene", "scene_id": hook["id"]},
                    {"kind": "segment", "path": str(a), "opening_role": "karma_intro"},
                    {"kind": "segment", "path": str(b), "opening_role": "justice_handoff"},
                    {"kind": "scene", "scene_id": recognition["id"]},
                ],
                "segments": {str(a): {"duration": 4}, str(b): {"duration": 5}},
            })
            self.assertEqual([i["start"] for i in project.timeline], [0, 30, 34, 39])
            self.assertEqual([i.get("speaker_role") for i in project.timeline], [None, "karma", "justice", None])
