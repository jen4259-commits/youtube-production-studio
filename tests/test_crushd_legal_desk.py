import unittest
from types import SimpleNamespace
from crushd_legal_desk import audit

class LegalDeskTests(unittest.TestCase):
    def test_all_lanes_and_segments_never_clear_release(self):
        p=SimpleNamespace(case_info={"case_name":"Example"},sources=[{"id":"s1","url":"https://example.test/order"}],scenes=[])
        body="Defense counsel filed a motion to suppress. The prosecutor opposed the motion. The court denied it."
        r=audit(p,[{"url":"https://example.test/order","content":body}])
        self.assertEqual(len(r["checks"]),14)
        self.assertEqual(len(r["segments"]),5)
        self.assertTrue(r["checks"]["LI01"]["leads"])
        self.assertTrue(r["checks"]["LI02"]["leads"])
        self.assertFalse(r["publication_approved"])
        for lead in r["checks"]["LI01"]["leads"]:
            a,b=lead["excerpt_offsets"]
            self.assertEqual(body[a:b],lead["excerpt"])
    def test_missing_positions_and_unknown_source_remain_open(self):
        p=SimpleNamespace(case_info={},sources=[],scenes=[{"id":"a","source_ids":["unknown"],"dialogue":[{"text":"Obviously guilty."}]}])
        r=audit(p,[{"url":"https://example.test/order","content":"Defense counsel"}])
        self.assertFalse(r["checks"]["LI01"]["leads"])
        self.assertIn("missing_or_unknown_source",r["scene_reviews"][0]["flags"])
        self.assertIn("potential_loaded_language_requires_context_review",r["scene_reviews"][0]["flags"])
        self.assertFalse(r["editorial_clearance"])

if __name__=="__main__":unittest.main()
