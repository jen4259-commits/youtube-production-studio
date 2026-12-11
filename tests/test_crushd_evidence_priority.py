import unittest
from types import SimpleNamespace
from crushd_evidence_priority import category,media_leads,coverage
from crushd_fresh_source_plan import plan_fresh
from crushd_script_gate import build_review,validate

class PriorityTests(unittest.TestCase):
    def row(self,title,letter):
        return {"title":title,"path":"/tmp/"+letter+".mp4","url":"https://example.test/"+letter,
                "sha256":letter*64,"discovery_lane":"case_video","has_audio":True,"duration":120,
                "cues":[{"start":10,"end":17,"text":"Recorded statement"}]}
    def test_press_cannot_displace_incident_recordings(self):
        rows=[self.row("Press conference about bodycam","a"),self.row("Body camera footage news report","b"),
              self.row("Original body camera footage","c"),self.row("Booking room surveillance","d")]
        self.assertEqual([r["sha256"][0] for r in media_leads(rows)],["c","d"])
        p=SimpleNamespace(target_duration=1800,case_info={})
        plan=plan_fresh(p,rows)
        self.assertEqual({r["sha256"][0] for r in plan["selected_cuts"]},{"c","d"})
        self.assertEqual(coverage(rows,[])["emergency"]["status"],"not_found_or_not_released")
    def test_script_flags_do_not_approve_bad_draft(self):
        p=SimpleNamespace(case_info={},sources=[{"id":"s","url":"https://example.test"}],
            scenes=[{"id":"a","source_ids":["s"],"dialogue":[{"speaker":"justice","text":"The defense is correct. There is no evidence."}]}])
        review=build_review(p)
        self.assertIn("unsupported_endorsement",review["turns"][0]["risk_flags"])
        self.assertTrue(validate(review,review))
        self.assertFalse(review["approved_for_narration"])

    def test_police_explanation_is_not_automatic_legal_justification(self):
        p=SimpleNamespace(case_info={},sources=[{"id":"s","url":"https://example.test"}],
            scenes=[{"id":"a","source_ids":["s"],"dialogue":[{"speaker":"anon","text":"The officers had no choice. The police were just doing their job."}]}])
        review=build_review(p)
        self.assertIn("possible_police_justification_overclaim",review["turns"][0]["risk_flags"])
        self.assertFalse(review["approved_for_narration"])
        self.assertTrue(validate(review,review))
