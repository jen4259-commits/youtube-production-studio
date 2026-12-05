import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from editorial_radar import queue_candidates
from project_manager import Project

class RadarQueueTests(unittest.TestCase):
    def test_separate_projects_and_no_overwrite(self):
        with TemporaryDirectory() as d:
            candidates = [{"title":"Case A","source_urls":["https://example.org/a"]},
                          {"title":"Case B","source_urls":["https://example.org/b"]}]
            first = queue_candidates(candidates,d)
            self.assertNotEqual(first[0]["project_path"],first[1]["project_path"])
            p = Project.load(first[0]["project_path"])
            p.case_info["test_preserved"] = True
            p.save()
            queue_candidates(candidates,d)
            self.assertTrue(Project.load(first[0]["project_path"]).case_info["test_preserved"])
            self.assertEqual(Project.load(first[1]["project_path"]).sources[0]["url"],"https://example.org/b")
