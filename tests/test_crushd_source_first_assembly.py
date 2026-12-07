"""Source-first dialogue placement regression tests."""
import unittest
from crushd_source_first_assembly import scene_anchors

class SourceFirstTests(unittest.TestCase):
    def test_hook_and_closing_wrap_evidence(self):
        sources=[{"id":"s1","url":"https://example.test/record"}]
        scenes=[{"id":"hook","section_type":"why_watch_hook","source_ids":["s1"]},
                {"id":"end","section_type":"closing_resources","source_ids":["s1"]}]
        anchors=scene_anchors(scenes,sources,["https://example.test/record"])
        self.assertEqual([s["id"] for s in anchors[0]],["hook"])
        self.assertEqual([s["id"] for s in anchors[1]],["end"])
    def test_use_exact_source_link_and_keep_other_records_separate(self):
        sources=[{"id":"s1","url":"https://example.test/record"},
                 {"id":"s2","url":"https://example.test/order"}]
        scenes=[{"id":"legal","section_type":"legal_analysis","source_ids":["s2"]},
                {"id":"exchange","section_type":"host_exchange","source_ids":["s1"]}]
        anchors=scene_anchors(scenes,sources,["https://example.test/other","https://example.test/record"])
        self.assertEqual([s["id"] for s in anchors[1]],["exchange"])
        self.assertEqual([s["id"] for s in anchors[2]],["legal"])
    def test_unbound_scene_is_not_inserted(self):
        scenes=[{"id":"unknown","source_ids":["missing"]},{"id":"empty","source_ids":[]}]
        self.assertEqual(scene_anchors(scenes,[],["https://example.test/record"]),{})

if __name__=="__main__":
    unittest.main()
