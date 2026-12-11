import unittest
from crushd_local_claim_review import context,validate_result,turn_evidence
class LocalClaimTests(unittest.TestCase):
    def test_context_contains_complete_support(self):
        body="First sentence. The woman was cited and released at the scene. The review is ongoing."
        self.assertIn("The woman was cited and released at the scene.",context(body,"woman was cited")["text"])
        self.assertIsNone(context(body,"invented quote"))
    def test_no_unsupported_or_fake_quotes(self):
        evidence=[{"id":"E1","text":"The charge is pending."}]
        for support in ([],[{"id":"E2","quote":"The charge is pending."}],[{"id":"E1","quote":"The charge was dismissed."}]):
            with self.assertRaises(ValueError):validate_result({"verdict":"supported","reason":"reason","support":support},evidence)
        r=validate_result({"verdict":"supported","reason":"reason","support":[{"id":"E1","quote":"The charge is pending."}],"approved_for_narration":True},evidence)
        self.assertFalse(r["approved_for_narration"])
    def test_only_bound_public_source(self):
        scene={"direction":{"research_handoff":{"records":[{"speaker":"karma","url":"a","excerpt":"The charge is pending."},{"speaker":"karma","url":"b","excerpt":"Private transcript."}]}}}
        out=turn_evidence(scene,{"speaker":"karma"},{"a":"The charge is pending."},{"a","b"})
        self.assertEqual(len(out),1); self.assertEqual(out[0]["url"],"a")

    def test_legal_outcome_fails_closed(self):
        from crushd_local_claim_review import legal_outcome_hold
        for claim in ("A court dismissed the charge.", "The deputy was found guilty of misconduct.", "She was convicted.", "A lawsuit was filed."):
            result=legal_outcome_hold(claim,[{"id":"E1","text":"The family requested dismissal."}])
            self.assertEqual(result["verdict"],"insufficient")
            self.assertFalse(result["approved_for_narration"])
        self.assertIsNone(legal_outcome_hold("The lawyer announced plans to sue.",[]))
