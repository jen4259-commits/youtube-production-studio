import unittest,tempfile
from pathlib import Path
from unified_director.artifact_lock import artifact_lock,publish_bytes
class LockTests(unittest.TestCase):
    def test_exclusion(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"output"
            with artifact_lock(p):
                with self.assertRaises(BlockingIOError):
                    with artifact_lock(p):pass
            with artifact_lock(p):pass
    def test_publish(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"output"
            publish_bytes(p,b"original")
            with self.assertRaises(FileExistsError):publish_bytes(p,b"replacement")
            self.assertEqual(p.read_bytes(),b"original")
