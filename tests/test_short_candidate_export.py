import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from delivery_tools import sha256, media_info
from short_candidate_export import caption_track, export_candidate

SRT = "1\n00:00:01,000 --> 00:00:02,000\nTest evidence caption\n"

class ShortExportTests(unittest.TestCase):
    def test_caption_track_preserves_gaps(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            caption_track(path, SRT, 15)
            manifest = (path / "caption_track.ffconcat").read_text()
            self.assertEqual(manifest.count("duration "), 3)
            self.assertIn("duration 13.000000000", manifest)
            with Image.open(path / "caption_0001.png") as im:
                self.assertEqual(im.mode, "RGBA")
                self.assertIsNotNone(im.crop((0,0,1000,300)).getbbox())
            with Image.open(path / "caption_0000.png") as im:
                self.assertIsNone(im.crop((0,0,1000,300)).getbbox())

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "media tools required")
    def test_real_export_and_retry(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = root / "source.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=s=160x90:r=24:d=16",
                "-f","lavfi","-i","sine=frequency=440:duration=16","-c:v","mpeg4","-c:a","aac",
                "-shortest",str(source)],check=True)
            candidate = {"status":"candidate_private","source_path":str(source),
                         "source_sha256":sha256(source),"start_ms":0,"end_ms":15000,
                         "captions_srt":SRT,"platforms":{"youtube_shorts":{}}}
            dest = export_candidate(root / "exports",candidate)
            self.assertEqual(export_candidate(root / "exports",candidate),dest)
            info = media_info(dest / "clip.mp4")
            self.assertTrue(any(s.get("width")==1080 and s.get("height")==1920 for s in info["streams"]))
            self.assertFalse(json.loads((dest/"receipt.json").read_text())["publication_approved"])
            self.assertEqual((dest/"clip.srt").read_text(),SRT)
            self.assertFalse(list(dest.glob("caption_*.png")))
            # Verify actual pixels appear in the caption area at the expected time.
            def caption_pixels(second):
                return subprocess.run(["ffmpeg","-v","error","-ss",str(second),"-i",str(dest/"clip.mp4"),
                    "-frames:v","1","-vf","crop=1000:300:40:1400","-pix_fmt","gray","-f","rawvideo","-"],
                    check=True,capture_output=True).stdout
            self.assertGreater(sum(p>200 for p in caption_pixels(1.5)),100)
            self.assertLess(sum(p>200 for p in caption_pixels(3)),10)
