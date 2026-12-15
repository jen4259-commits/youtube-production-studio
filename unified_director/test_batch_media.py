import unittest,tempfile
from pathlib import Path
from unified_director.queue import Queue
from unified_director.batch_media import process_batch
from unified_director.parallel_batch import BatchPolicy
class BatchMediaTests(unittest.TestCase):
    def test_real_parallel_media(self):
        with tempfile.TemporaryDirectory() as d:
            q=Queue(Path(d)/"q.db")
            for _ in range(3):q.enqueue("fixture")
            registry={"fixture":["ffmpeg","-nostdin","-v","error","-f","lavfi","-i","color=s=64x64:r=24","-f","lavfi","-i","anullsrc=r=48000","-t","1","-threads","1","-c:v","libx264","-c:a","aac"]}
            a=process_batch(q,registry,d,BatchPolicy(8,2))
            b=process_batch(q,registry,d,BatchPolicy(8,2))
            self.assertEqual([len(a),len(b)],[2,1])
            for x in a+b:
                self.assertEqual(x["state"],"RETURNED")
                self.assertTrue(Path(x["result"]["path"]).is_file())
                self.assertEqual(x["result"]["streams"],["audio","video"])
            self.assertEqual(process_batch(q,registry,d),[])
