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
