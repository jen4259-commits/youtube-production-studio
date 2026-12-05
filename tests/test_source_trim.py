import tempfile
import unittest
from pathlib import Path
from project_manager import Project

class SourceTrimTests(unittest.TestCase):
    def test_scene_timeline_keeps_source_offset(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            video = root / "record.mp4"
            video.touch()
            project = Project("EP-01", directory)
            asset = project.add_asset("video", str(video), rights_status="owned", copy_to_project=False)
            project.add_scene("Evidence", 10, asset_id=asset["id"], source_start=42)
            project.build_scene_timeline()
            self.assertEqual(project.timeline[0]["source_start"], 42)
            self.assertEqual(project.timeline[0]["start"], 0)
            project.save()
            self.assertEqual(Project.load(directory).scenes[0]["source_start"], 42)

    def test_invalid_offsets(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Project("EP-01", directory)
            for offset in (-1, float("nan"), float("inf")):
                with self.subTest(offset=offset), self.assertRaises(ValueError):
                    project.add_scene("Evidence", 10, source_start=offset)
