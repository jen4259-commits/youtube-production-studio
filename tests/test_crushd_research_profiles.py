import tempfile
import unittest
from pathlib import Path
from crushd_research_profiles import select_profile,ordered_lanes,video_suffixes
from crushd_evidence_flow import hook_candidates

class ResearchProfileTests(unittest.TestCase):
    def test_matching_catalog_title_routes_without_fact_clearance(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"data/episodes/EP-02/episode_blueprint.md"
            p.parent.mkdir(parents=True)
            p.write_text("# EP-02 — Interrogation of Fictional Example\n- Video / forensic contradiction claimed by tracker: CCTV recording.\n")
            profile=select_profile("Fictional Example","EP-02",d)
            self.assertIn("interrogation",profile["profiles"])
            self.assertEqual(profile["priority_lanes"][0],"interview")
            self.assertFalse(profile["verified"])
            rows=[("bodycam","a"),("interview","b"),("surveillance","c")]
            self.assertEqual(ordered_lanes(rows,profile),[rows[1],rows[2],rows[0]])
            self.assertEqual(select_profile("Unrelated Example","EP-02",d)["profiles"],["general"])

    def test_no_irrelevant_category_exclusion(self):
        suffixes=list(range(8))
        routed=video_suffixes(suffixes,select_profile("fictional interrogation case"))
        self.assertEqual(routed[0],5)
        self.assertCountEqual(routed,suffixes)

    def test_hook_is_bounded_candidate_not_clearance(self):
        media=[{"path":"/tmp/example.mp4","url":"https://example.invalid/interview"}]
        cut={"path":"/tmp/example.mp4","source_start":100,"duration":60,"sha256":"a"*64,
             "transcript_cues":[{"start":100+i*5,"end":105+i*5,"text":"A statement and evidence question?"} for i in range(12)]}
        rows=hook_candidates({"selected_cuts":[cut]},media)
        self.assertTrue(rows)
        for r in rows:
            self.assertGreaterEqual(r["source_start"],100)
            self.assertLessEqual(r["source_end"],160)
            self.assertLessEqual(r["source_end"]-r["source_start"],30)
            self.assertFalse(r["publication_approved"])
        for a,b in zip(rows,rows[1:]):
            self.assertTrue(a["source_end"]<=b["source_start"] or b["source_end"]<=a["source_start"])

if __name__=="__main__":unittest.main()
