import unittest,tempfile,subprocess
from pathlib import Path
from unified_director.media_validation import validate_media
class MediaTests(unittest.TestCase):
    def test_real_media(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=s=64x64:r=24","-f","lavfi","-i","anullsrc=r=48000","-t","1","-c:v","libx264","-c:a","aac",str(p)],check=True,timeout=60)
            r=validate_media(p)
            self.assertEqual(r["streams"],["audio","video"])
            self.assertGreater(r["duration"],0)
    def test_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.mp4";p.write_bytes(b"not media")
            with self.assertRaises(subprocess.CalledProcessError):validate_media(p)
            with self.assertRaises(ValueError):validate_media(Path(d)/"missing")
