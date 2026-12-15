import unittest,tempfile
from pathlib import Path
from unified_director.queue import Queue
from unified_director.media_runner import run_media
class RunnerTests(unittest.TestCase):
    def test_pipeline(self):
        with tempfile.TemporaryDirectory() as d:
            q=Queue(Path(d)/"q.db")
            q.enqueue("fixture")
            r=run_media(q,q.claim(),{"fixture":["ffmpeg","-nostdin","-v","error","-f","lavfi","-i","color=s=64x64:r=24","-f","lavfi","-i","anullsrc=r=48000","-t","1","-c:v","libx264","-c:a","aac"]},d)
            self.assertTrue(Path(r["path"]).is_file())
            self.assertEqual(r["streams"],["audio","video"])
            self.assertIsNone(q.claim())
