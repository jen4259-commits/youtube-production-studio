import tempfile
import unittest
from pathlib import Path

from short_candidate_plan import clip_captions, plan_candidates, save_candidate_plan

class ShortCandidateTests(unittest.TestCase):
    def setUp(self):
        self.media = [{"path":"source.mp4","url":"https://example.com/source",
                       "sha256":"a"*64,"duration":100,"title":"Source",
                       "cues":[{"start":8,"end":12,"text":"First"},
                               {"start":25,"end":32,"text":"Second"},
                               {"start":50,"end":55,"text":"Third"}]}]
        self.segment = {"path":"source.mp4","url":"https://example.com/source",
                        "source_start":10,"duration":20}

    def test_clipped_captions_use_local_time(self):
        srt = clip_captions(self.media[0]["cues"],10,30)
        self.assertIn("00:00:00,000 --> 00:00:02,000",srt)
        self.assertIn("00:00:15,000 --> 00:00:20,000",srt)
        self.assertNotIn("Third",srt)

    def test_duplicate_windows_and_unbound_sources_are_rejected(self):
        result = plan_candidates(self.media,[self.segment,self.segment,
                         {**self.segment,"url":"https://example.org/other"}],"Case")
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]["status"],"candidate_private")
        self.assertFalse(result[0]["rights_reviewed"])
        self.assertTrue(all(p["remote_id"] is None for p in result[0]["platforms"].values()))

    def test_out_of_bounds_is_skipped(self):
        self.assertEqual(plan_candidates(self.media,
            [{**self.segment,"source_start":90}],"Case"),[])

    def test_plan_is_idempotent_and_preserves_versions(self):
        with tempfile.TemporaryDirectory() as d:
            candidates = plan_candidates(self.media,[self.segment],"Case")
            first = save_candidate_plan(d,candidates)
            self.assertEqual(first,save_candidate_plan(d,candidates))
            second = save_candidate_plan(d,[])
            self.assertNotEqual(first,second)
            self.assertTrue(first.exists())
            self.assertEqual(len(list(Path(d).glob("*.json"))),2)
