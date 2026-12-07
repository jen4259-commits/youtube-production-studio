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
