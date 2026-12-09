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

    def test_execute_saves_scene_and_summary(self):
        import tempfile,json
        from pathlib import Path
        from crushd_editorial_triage import execute
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); packet=root/"editorial_review_packet.json"
            packet.write_text(json.dumps({"case":"Fixture","sources":[],"scenes":[{"id":"s1","dialogue":[]}],"retrieved_records":[],"recording_candidates":[]}))
            payload={"episode":"EP-01","case":"Fixture","workspace":tmp,"report":str(root/"build_report.json"),"packet":str(packet),"packet_sha256":"abc","script_sha256":"def"}
            with patch("crushd_editorial_triage.job_for",return_value=payload),patch("crushd_editorial_triage.review_local",return_value={"findings":[],"unresolved_checks":[]}):
                result=execute(payload,root)
            self.assertEqual(result["model_reviewed_count"],1)
            self.assertFalse(json.loads(Path(result["report"]).read_text())["approved_for_narration"])
