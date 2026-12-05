import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from project_manager import Project
from delivery_tools import snapshot

class DeliveryTests(unittest.TestCase):
    def test_snapshot_changes_when_caption_changes(self):
        with TemporaryDirectory() as d:
            p=Project("test",d)
            captions=Path(d)/"captions.srt"
            captions.write_text("first")
            before=snapshot(p)
            captions.write_text("changed")
            self.assertNotEqual(before,snapshot(p))
