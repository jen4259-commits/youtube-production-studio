import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import diamond_evidence_recovery as recovery
import muckrock_sdk as sdk
from released_evidence import request_rank

class RecoveryTests(unittest.TestCase):
    def test_import_reference_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            source=root/"original.txt";source.write_text("test evidence")
            result=recovery.local_import(root,"Case A","https://example.org/source",[str(source)])
            receipt=json.loads(Path(result["reportPath"]).read_text())
            row=receipt["attachments"][0]
            self.assertEqual(Path(row["path"]).resolve(),source.resolve())
            self.assertEqual(row["sha256"],recovery.hash_file(source))
            self.assertFalse(row["publication_approved"])
            self.assertEqual(source.read_text(),"test evidence")
            self.assertEqual(result["mediaFiles"][0]["kind"],"document")
    def test_bad_import_url(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):recovery.local_import(tmp,"Case A","file:///secret",[])
    def test_failed_links(self):
        links=recovery.failed_source_links({"blocked":"403 at https://example.org/a, retry https://example.org/a"})
        self.assertEqual(len(links),1)
        self.assertEqual(links[0]["url"],"https://example.org/a")
    def test_completed_request_ranking(self):
        self.assertGreater(request_rank({"status":"done","datetime_done":"2025-01-01"}),request_rank({"status":"processed","datetime_updated":"2026-01-01"}))
        self.assertGreater(request_rank({"status":"done","datetime_done":"2025-02-01"}),request_rank({"status":"done","datetime_done":"2025-01-01"}))
    def test_transient_retry_and_no_auth_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            interpreter=Path(tmp)/"python";interpreter.touch()
            with patch.object(sdk,"SDK_PYTHON",interpreter),patch.object(sdk.sys,"platform","darwin"),patch("research.reserve_muckrock_read"),patch.object(sdk.time,"sleep"),patch.object(sdk.subprocess,"run",side_effect=[SimpleNamespace(returncode=2,stdout='{"error":"http_503"}'),SimpleNamespace(returncode=0,stdout='[{"id":1}]')]) as run:
                self.assertEqual(sdk.configured_rows("requests",{"embargo_status":"public"}),[{"id":1}])
                self.assertEqual(run.call_count,2)
            with patch.object(sdk,"SDK_PYTHON",interpreter),patch.object(sdk.sys,"platform","darwin"),patch("research.reserve_muckrock_read"),patch.object(sdk.subprocess,"run",return_value=SimpleNamespace(returncode=2,stdout='{"error":"http_401"}')) as run:
                with self.assertRaisesRegex(RuntimeError,"http_401"):sdk.configured_rows("requests",{"embargo_status":"public"})
                self.assertEqual(run.call_count,1)
if __name__=="__main__":unittest.main()
