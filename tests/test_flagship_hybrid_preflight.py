import tempfile
import unittest
from pathlib import Path
from flagship_hybrid_preflight import preflight, receipt

class HybridPreflightTests(unittest.TestCase):
    def test_no_paid_compute(self):
        self.assertFalse(preflight()["paid_compute_authorized"])
        self.assertFalse(preflight()["gpu_runtime_verified"])

    def test_missing_media_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(ValueError):
                receipt(root / "missing.mp4", root / "receipt.json")
            self.assertFalse((root / "receipt.json").exists())

    def test_empty_media_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "empty.mp4").touch()
            with self.assertRaises(ValueError):
                receipt(root / "empty.mp4", root / "receipt.json")
