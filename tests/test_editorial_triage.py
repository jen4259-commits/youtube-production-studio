import unittest
from unittest.mock import patch
from crushd_editorial_triage import scene_packet,review_local

class TriageTests(unittest.TestCase):
    def test_reject_unbound_and_unavailable_excerpt(self):
        scene={"id":"s","dialogue":[],"direction":{"research_handoff":{"records":[{"url":"a","excerpt":"exact record","speaker":"karma"},{"url":"b","excerpt":"bad"},{"url":"c","excerpt":"missing"}]}}}
        r=scene_packet(scene,{"a":"This is an exact record.","c":"other"},{},{"a","c"})
        self.assertEqual(len(r["support"]),1)
        self.assertEqual(len(r["flags"]),2)
    def test_model_cannot_approve(self):
        import json
        from io import BytesIO
        response=BytesIO(json.dumps({"message":{"content":json.dumps({"findings":["check law"],"unresolved_checks":[],"approved_for_narration":True})}}).encode())
        with patch("urllib.request.urlopen",return_value=response):
            r=review_local({"dialogue":[]})
        self.assertEqual(r,{"findings":["check law"],"unresolved_checks":[]})
