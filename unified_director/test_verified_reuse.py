import unittest
import tempfile
import hashlib
from pathlib import Path
from unified_director.verified_reuse import fingerprint,reusable

class ReuseTests(unittest.TestCase):
    def test_provenance(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"source"; p.write_bytes(b"original")
            k=fingerprint({"source":p},{"quality":4},"v1")
            self.assertEqual(k,fingerprint({"source":p},{"quality":4},"v1"))
            self.assertNotEqual(k,fingerprint({"source":p},{"quality":2},"v1"))
            self.assertNotEqual(k,fingerprint({"source":p},{"quality":4},"v2"))
            p.write_bytes(b"changed")
            self.assertNotEqual(k,fingerprint({"source":p},{"quality":4},"v1"))
    def test_reuse(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"asset"; p.write_bytes(b"approved")
            receipt={"key":"k","approved":True,"sha256":hashlib.sha256(b"approved").hexdigest()}
            self.assertTrue(reusable(p,receipt,"k"))
            self.assertFalse(reusable(p,receipt,"other"))
            self.assertFalse(reusable(p,dict(receipt,approved=False),"k"))
            p.write_bytes(b"corrupt")
            self.assertFalse(reusable(p,receipt,"k"))
            p.unlink()
            self.assertFalse(reusable(p,receipt,"k"))
