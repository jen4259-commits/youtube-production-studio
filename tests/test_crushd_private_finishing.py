import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from crushd_private_finishing import dependency_manifest, affected, privacy_leads

class FinishingTests(unittest.TestCase):
    def test_caption_flags_do_not_repeat_sensitive_values(self):
        rows=[{"start":1,"end":2,"text":"Call 555-010-1234 or example@example.test."}]
        r=privacy_leads(rows)
        self.assertEqual({x["kind"] for x in r["caption_flags"]},{"email","phone_candidate"})
        self.assertNotIn("555-010-1234",str(r))
        self.assertFalse(r["privacy_cleared"])
    def test_fingerprint_detects_changed_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"asset"
            path.write_bytes(b"old")
            p=SimpleNamespace(assets=[{"id":"a","path":str(path),"source_url":"https://example.test"}],
                sources=[],scenes=[],timeline=[{"asset_id":"a","start":0,"duration":1}])
            old=dependency_manifest(p)
            path.write_bytes(b"new")
            new=dependency_manifest(p)
            self.assertEqual(affected(old,new),[0])
            self.assertEqual(affected(new,new),[])
            self.assertEqual(affected(new,new,["https://example.test"]),[0])

if __name__=="__main__":unittest.main()
