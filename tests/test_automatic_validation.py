import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from types import SimpleNamespace
from production_validation import validate_render

class AutomaticValidationTests(unittest.TestCase):
    def test_decode_flags_not_clearance(self):
        with TemporaryDirectory() as temp:
            f=Path(temp)/"fixture.mp4"; f.write_bytes(b"fixture")
            with patch("delivery_tools.media_info",return_value={"duration":20}),patch("production_validation.shutil.which",return_value="ffmpeg"),patch("production_validation.subprocess.run",return_value=SimpleNamespace(returncode=0,stderr="black_start:8 black_end:10 silence_start:11 silence_end:14")):
                report=validate_render(f,20)
            self.assertEqual(report["status"],"decoded_with_review_flags")
            self.assertFalse(report["publication_clearance"])
            self.assertEqual(report["black_intervals"],[{"start":8,"end":10}])
    def test_decode_failure_is_not_success(self):
        with patch("delivery_tools.media_info",return_value={"duration":20}),patch("production_validation.shutil.which",return_value="ffmpeg"),patch("production_validation.subprocess.run",return_value=SimpleNamespace(returncode=1,stderr="broken stream")):
            with self.assertRaises(RuntimeError):validate_render("bad.mp4",20)
