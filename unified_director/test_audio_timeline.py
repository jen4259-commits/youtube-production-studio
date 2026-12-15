import unittest
import tempfile
import wave
import hashlib
from pathlib import Path
from unified_director.audio_timeline import build_timeline

class AudioTimelineTests(unittest.TestCase):
    def test_timing_and_identity(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"sample.wav"
            with wave.open(str(p),"wb") as w:
                w.setparams((1,2,8000,0,"NONE","not compressed"))
                w.writeframes(bytes(12000))
            h=hashlib.sha256(p.read_bytes()).hexdigest()
            turns=[{"speaker":"karma","path":p}]*2
            rows=build_timeline(turns,{("karma",h):True})
            self.assertEqual(rows[0]["end"],.75)
            self.assertEqual(rows[1]["start"],.75)
            self.assertEqual(rows[1]["end"],1.5)
            with self.assertRaises(PermissionError):
                build_timeline(turns,{("justice",h):True})
    def test_empty(self):
        with self.assertRaises(ValueError):
            build_timeline([],{})
