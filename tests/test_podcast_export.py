import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from podcast_export import export_podcast

@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "media tools required")
class PodcastExportTests(unittest.TestCase):
    def test_real_export_and_retry(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            master=root/"master.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=s=64x64:r=10:d=2",
                "-f","lavfi","-i","sine=frequency=440:duration=2","-c:v","mpeg4",
                "-c:a","aac","-shortest",str(master)],check=True)
            project=SimpleNamespace(root=root,name="Test",case_info={"captions_reviewed":True})
            with patch("podcast_export.verify_receipt",return_value={"duration":2}):
                package=export_podcast(project,master)
                self.assertEqual(export_podcast(project,master),package)
                receipt=json.loads((package/"receipt.json").read_text())
                self.assertFalse(receipt["publication_approved"])
                self.assertTrue((package/"episode.mp3").is_file())
                (package/"episode.mp3").write_bytes(b"corrupt")
                with self.assertRaises(ValueError):
                    export_podcast(project,master)
    def test_unreviewed_master_is_blocked(self):
        project=SimpleNamespace(case_info={})
        with self.assertRaises(ValueError):
            export_podcast(project,"master.mp4")
