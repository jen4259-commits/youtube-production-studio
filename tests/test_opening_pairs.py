import json
import tempfile
import unittest
from pathlib import Path
from jinxd_production import select_opening_pair, ProductionMediaError
from project_manager import Project


class OpeningPairTests(unittest.TestCase):
    def test_approved_pair_rotation_and_override(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for name in ("a.mp4", "b.mp4", "c.mp4", "d.mp4"):
                (root / name).touch()
            (root / "opening_pairs.json").write_text(json.dumps({"pairs": [
                {"id": "side", "approved": True, "karma_intro": "a.mp4", "justice_handoff": "b.mp4"},
                {"id": "desk", "approved": True, "karma_intro": "c.mp4", "justice_handoff": "d.mp4"},
                {"id": "draft", "approved": False},
            ]}))
            self.assertEqual(select_opening_pair(root, 2)[0], "desk")
            self.assertEqual(select_opening_pair(root, 2, "side")[1][0].name, "a.mp4")
            with self.assertRaises(ProductionMediaError):
                select_opening_pair(root, 1, "draft")

    def test_renamed_opening_keeps_direct_cut(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            project = Project("episode", d)
            a, b = root / "side_take.mp4", root / "camera_reply.mp4"
            for path in (a, b):
                path.write_bytes(b"test")
                project.add_asset("video", str(path), rights_status="owned", copy_to_project=False)
            project.build_jinxd_timeline({
                "opening_pair_id": "side",
                "sequence": [
                    {"kind": "segment", "path": str(a), "opening_role": "karma_intro"},
                    {"kind": "segment", "path": str(b), "opening_role": "justice_handoff"},
                ],
                "segments": {str(a): {"duration": 4}, str(b): {"duration": 5}},
            })
            self.assertEqual([(i["speaker_role"], i["start"]) for i in project.timeline],
                             [("karma", 0.0), ("justice", 4.0)])

    def test_signature_is_default_and_uses_single_intact_asset(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            signature = root / "JINXD_MASTER_INTRO_APPROVED.mp4"
            with self.assertRaises(ProductionMediaError):
                select_opening_pair(root, 18, "ep18_original_signature")
            signature.write_bytes(b"test")
            for ep in (1, 7, 18, 100):
                self.assertEqual(select_opening_pair(root, ep), ("ep18_original_signature", (signature.resolve(),)))
            project = Project("episode", d)
            project.add_asset("video", str(signature), rights_status="owned", copy_to_project=False)
            project.build_jinxd_timeline({
                "opening_pair_id": "ep18_original_signature",
                "sequence": [{"kind": "segment", "path": str(signature), "opening_role": "signature_intro"}],
                "segments": {str(signature): {"duration": 7.2}},
            })
            self.assertEqual(len(project.timeline), 1)
            self.assertEqual(project.timeline[0]["duration"], 7.2)
            self.assertEqual(project.timeline[0]["handoff_part"], "signature_intro")
            self.assertNotIn("speaker_role", project.timeline[0])
