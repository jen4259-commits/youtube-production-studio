import tempfile
import unittest
from pathlib import Path
from flagship_asset_catalog import catalog

class AssetTests(unittest.TestCase):
    def test_unapproved_asset(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "host.glb"
            p.write_bytes(b"fixture")
            p.with_name("host.glb.license.json").write_text('{"license":"CC0"}')
            result = catalog(d)
            self.assertEqual(len(result), 1)
            self.assertEqual(result[0]["rights_status"], "REVIEW_REQUIRED")
            self.assertFalse(result[0]["identity_approved"])

    def test_mixed_tree_remains_sorted_and_ignores_links(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for name in ("z.WAV", "a.glb", "ignored.txt"):
                (root / name).write_bytes(b"fixture")
            (root / "fake.blend").mkdir()
            (root / "ignored-link.glb").symlink_to(root / "a.glb")
            (root / "a.glb.license.json").write_text('["invalid metadata"]')
            records = catalog(root)
            self.assertEqual([row["path"] for row in records], ["a.glb", "z.WAV"])
            self.assertIsNone(records[0]["license_claim"])
            self.assertTrue(all(row["rights_status"] == "REVIEW_REQUIRED" for row in records))
