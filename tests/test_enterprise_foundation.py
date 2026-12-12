import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from netflix_studio_engine.enterprise_foundation import (
    inventory, exact_statement, youtube_chapters, media_proof,
    write_media_receipt, sha256_file,
)
from netflix_studio_engine.unified_jinxd_orchestrator import run_orchestrator

class TestEnterpriseFoundation(unittest.TestCase):
    def test_inventory_is_not_completion(self):
        inv = inventory()
        self.assertFalse(inv["paid_credits_allowed"])
        departments = {d["id"]: d for d in inv["departments"]}
        self.assertTrue({"investigation", "press_desk", "legal", "writing", "performance",
                         "virtual_production", "finishing", "broadcast", "delivery_compliance",
                         "social", "operations", "wardrobe"}.issubset(departments))
        self.assertIn("wardrobe", departments["virtual_production"]["depends_on"])
        self.assertIn("legal", departments["wardrobe"]["depends_on"])
        self.assertIn("delivery_compliance", departments["social"]["depends_on"])
        for department in departments.values():
            self.assertTrue(set(department["depends_on"]).issubset(departments))
        self.assertTrue(all(c["status"] == "UNVERIFIED" for d in inv["departments"] for c in d["capabilities"]))

    def test_statement_requires_verbatim_and_distinguishes_claims(self):
        r = exact_statement("Agency said X.", "said X", "https://example.org/statement", "Agency", "2026-12-11")
        self.assertEqual(r["classification"], "ATTRIBUTED_CLAIM")
        self.assertFalse(r["underlying_claim_verified"])
        with self.assertRaises(ValueError):
            exact_statement("Agency said X.", "said Y", "https://example.org/statement", "Agency", "2026-12-11")

    def test_chapters_require_real_markers(self):
        self.assertEqual(youtube_chapters([(0,"Intro"),(10,"Context"),(25,"Conclusion")],40), "00:00 Intro\n00:10 Context\n00:25 Conclusion")
        for entries in ([(1,"A"),(12,"B"),(24,"C")],[(0,"A"),(9,"B"),(24,"C")],[(0,"A"),(10,"B"),(35,"C")]):
            with self.assertRaises(ValueError):
                youtube_chapters(entries,40)

    def test_missing_media_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "missing.mp4"
            with self.assertRaises(ValueError):
                media_proof(p)
            p.touch()
            with self.assertRaises(ValueError):
                media_proof(p)

    def test_media_probe_requires_streams_duration_and_hash(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "sample.mp4"
            p.write_bytes(b"fixture bytes, mocked probe")
            valid = {"streams":[{"codec_type":"video","width":1920,"height":1080},{"codec_type":"audio","channels":2}], "format":{"duration":"30"}}
            with patch("netflix_studio_engine.enterprise_foundation.shutil.which", return_value="/mock/ffprobe"):
                with patch("netflix_studio_engine.enterprise_foundation.subprocess.run", return_value=SimpleNamespace(stdout=json.dumps(valid))):
                    proof = write_media_receipt(p, Path(tmp)/"receipt.json", 20)
                    self.assertEqual(proof["sha256"], sha256_file(p))
                    with self.assertRaises(ValueError):
                        media_proof(p, 31)
                    with self.assertRaises(ValueError):
                        media_proof(p, expected_sha256="0"*64)
                for invalid in ({**valid,"streams":valid["streams"][:1]}, {**valid,"format":{"duration":"NaN"}}, {**valid,"format":{"duration":"0"}}):
                    with patch("netflix_studio_engine.enterprise_foundation.subprocess.run", return_value=SimpleNamespace(stdout=json.dumps(invalid))):
                        with self.assertRaises(ValueError):
                            media_proof(p)

    def test_no_production_success_without_inputs(self):
        r = run_orchestrator()
        self.assertEqual(r["status"], "GATE_ATTENTION_REQUIRED")
        self.assertIn("retention_manifest", r["missing"])
        self.assertEqual(r["gates_passed"], 0)

if __name__ == "__main__":
    unittest.main()
