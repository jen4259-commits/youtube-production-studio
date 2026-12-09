import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from crushd_operations_queue import Queue
from crushd_editorial_handoff import continuation_args,scan,verify_reviewed_sources,verify_reviewed_cuts

class EditorialHandoffTests(unittest.TestCase):
    def test_continuation_revalidates_before_starting(self):
        p={"workspace":"/w","report":"/r","approval_sha256":"a","script_sha256":"s","case":"Case","episode":"EP-201","request_id":""}
        with patch("crushd_editorial_handoff.inspect",return_value=p):
            args=continuation_args(p)
            self.assertIn("--resume-acquisition",args)
            self.assertNotIn("--redraft",args)
        with patch("crushd_editorial_handoff.inspect",return_value={**p,"approval_sha256":"changed"}):
            with self.assertRaises(ValueError):continuation_args(p)
    def test_filtered_claim_respects_pause_and_other_jobs(self):
        with tempfile.TemporaryDirectory() as d:
            q=Queue(Path(d)/"q.db")
            try:
                q.enqueue("fresh_assignment",{},100)
                e=q.enqueue("editorial_continuation",{},90)
                q.pause();self.assertIsNone(q.claim(kind="editorial_continuation"))
                q.pause(False);self.assertEqual(q.claim(kind="editorial_continuation")["id"],e)
                self.assertIsNone(q.claim())
            finally:q.close()
    def test_no_approval_no_job(self):
        import json
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);r=p/"report.json";r.write_text(json.dumps({"stage":"pre_narration_editorial_gate"}))
            (p/"batch_a.json").write_text(json.dumps({"project":"/w","engine_report":str(r)}))
            q=Queue(p/"q.db")
            try:
                with patch("crushd_editorial_handoff.inspect",side_effect=ValueError("Independent editorial approval missing")):
                    self.assertEqual(scan(q,p)[0]["status"],"held")
                self.assertFalse(q.status()["jobs"])
            finally:q.close()

    def test_changed_or_new_sources_hold(self):
        old={"sources":[{"url":"https://example.test/a","content_sha256":"a"}]}
        verify_reviewed_sources(old,old)
        for new in ({"sources":[{"url":"https://example.test/a","content_sha256":"b"}]},
                    {"sources":old["sources"]+[{"url":"https://example.test/b","content_sha256":"c"}]},
                    {**old,"recovery_incomplete":True},{"sources":[]}):
            with self.assertRaises(RuntimeError):verify_reviewed_sources(old,new)
    def test_changed_cuts_hold(self):
        old={"selected_cuts":[{"sha256":"a","source_start":0,"source_end":4}]}
        verify_reviewed_cuts(old,old)
        with self.assertRaises(RuntimeError):verify_reviewed_cuts(old,{"selected_cuts":[{"sha256":"a","source_start":1,"source_end":4}]})
