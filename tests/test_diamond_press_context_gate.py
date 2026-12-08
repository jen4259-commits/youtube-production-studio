import unittest
from crushd_evidence_priority import audit_selected_cuts

class PressContextGateTests(unittest.TestCase):
    def test_press_dominates(self):
        rows=[{"path":"press.mp4","title":"Police press conference"},{"path":"bodycam.mp4","title":"Bodycam recording"}]
        cuts=[{"path":"press.mp4","duration":1500},{"path":"bodycam.mp4","duration":60}]
        self.assertEqual(audit_selected_cuts(cuts,rows)["status"],"press_context_dominates")
    def test_brief_press_context_permitted_for_review(self):
        rows=[{"path":"press.mp4","title":"Police press conference"},{"path":"bodycam.mp4","title":"Bodycam recording"}]
        cuts=[{"path":"press.mp4","duration":30},{"path":"bodycam.mp4","duration":600}]
        report=audit_selected_cuts(cuts,rows)
        self.assertEqual(report["status"],"requires_editorial_review")
        self.assertFalse(report["verified"])
        self.assertFalse(report["publication_approved"])

    def test_legacy_playback_rejects_context_even_with_matching_dialogue(self):
        from diamond_evidence_playback import candidates
        from legacy_production_bridge import choose_segments
        from crushd_evidence_priority import category
        scene={"id":"s","title":"Return receipt documents","dialogue":[{"text":"Return receipt documents explain the dispute."}]}
        row={"path":"police_media_availability.mp4","title":"Bodycam case update","url":"https://example.test/a","duration":120,"cues":[{"start":10,"end":15,"text":"Return receipt documents."},{"start":20,"end":25,"text":"Return receipt documents explain the dispute."}]}
        self.assertEqual(category(row),"press_context")
        self.assertEqual(choose_segments(scene,[row],30,{}),[])
        self.assertEqual(candidates(scene,[row],{}),[])
        news={**row,"path":"news.mp4","title":"Bodycam footage news report"}
        self.assertEqual(choose_segments(scene,[news],30,{}),[])
        self.assertEqual(candidates(scene,[news],{}),[])
        original={**row,"path":"bodycam.mp4","title":"Original bodycam footage"}
        self.assertTrue(choose_segments(scene,[original],30,{}))
        self.assertTrue(candidates(scene,[original],{}))
