import unittest,tempfile,sqlite3
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from unified_director.queue import Queue
class QueueTests(unittest.TestCase):
    def test_claim_race(self):
        with tempfile.TemporaryDirectory() as d:
            q=Queue(Path(d)/"q.db");q.enqueue("test")
            with ThreadPoolExecutor(8) as pool:
                results=list(pool.map(lambda _:q.claim(),range(8)))
            self.assertEqual(sum(r is not None for r in results),1)
    def test_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            q=Queue(Path(d)/"q.db");i=q.enqueue("test",True)
            _,_,old=q.claim()
            with sqlite3.connect(q.path) as c:c.execute("UPDATE jobs SET deadline=0")
            _,_,new=q.claim()
            self.assertNotEqual(old,new)
            with self.assertRaises(PermissionError):q.finish(i,old)
            q.heartbeat(i,new);q.finish(i,new)
            self.assertIsNone(q.claim())
    def test_nonretryable(self):
        with tempfile.TemporaryDirectory() as d:
            q=Queue(Path(d)/"q.db");q.enqueue("test");q.claim()
            with sqlite3.connect(q.path) as c:c.execute("UPDATE jobs SET deadline=0")
            self.assertIsNone(q.claim())
            with sqlite3.connect(q.path) as c:self.assertEqual(c.execute("SELECT state FROM jobs").fetchone()[0],"blocked")
