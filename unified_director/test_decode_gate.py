import unittest,tempfile,subprocess,hashlib
from pathlib import Path
from unified_director.decode_gate import verify

class DecodeGateTests(unittest.TestCase):
    def test_real_media(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=s=64x64:r=25:d=1","-f","lavfi","-i","sine=duration=1","-c:v","libx264","-c:a","aac","-shortest",str(p)],check=True)
            h=hashlib.sha256(p.read_bytes()).hexdigest()
            self.assertTrue(verify(p,h)["full_decode"])
            self.assertFalse(verify(p,h)["visual_sync_verified"])
            with self.assertRaises(ValueError):
                verify(p,"0"*64)
            with p.open("ab") as f:
                f.write(b"changed")
            with self.assertRaises(ValueError):
                verify(p,h)
    def test_missing(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                verify(Path(d)/"missing.mp4","0"*64)
