import unittest
from types import SimpleNamespace
from unittest.mock import patch
from youtube_chapters import build_chapters, timestamp

class ChapterTests(unittest.TestCase):
    def setUp(self):
        self.p = SimpleNamespace(total_duration=lambda: 120)
        self.rows = [{"start": t, "end": t+10, "scene_id": str(i), "kind": "source_evidence",
                      "title": "Section "+str(i), "source_url": "https://example.com"}
                     for i,t in enumerate([0, 5, 30, 70, 115])]
    def test_chapters(self):
        with patch("crushd_retention.timeline_map", return_value={"rows":self.rows}):
            result = build_chapters(self.p, 120, "abc")
        self.assertEqual([r["start_seconds"] for r in result["chapters"]], [0,30,70])
        self.assertIn("0:30 Section 2", result["pinned_comment_draft"])
        self.assertEqual(len(result["source_index"]), 5)
        self.assertEqual(result["master_sha256"], "abc")
        self.assertEqual(timestamp(3661), "1:01:01")
    def test_too_few(self):
        with patch("crushd_retention.timeline_map", return_value={"rows":self.rows[:2]}):
            self.assertEqual(build_chapters(self.p,120,"abc")["chapters"], [])
    def test_stale_duration(self):
        with self.assertRaises(ValueError):
            build_chapters(self.p,100,"abc")
