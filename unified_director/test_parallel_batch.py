import unittest,tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from unified_director.queue import Queue
from unified_director.parallel_batch import run_batch
class BatchTests(unittest.TestCase):
    def test_concurrent_claims(self):
        with tempfile.TemporaryDirectory() as d:
            q=Queue(Path(d)/"jobs.db")
            ids={q.enqueue("test") for _ in range(16)}
            with ThreadPoolExecutor(max_workers=4) as p:
                batches=list(p.map(lambda _:q.claim_batch(4),range(4)))
            claimed=[j[0] for b in batches for j in b]
            self.assertEqual(len(claimed),16)
            self.assertEqual(set(claimed),ids)
            self.assertEqual(q.claim_batch(),[])
    def test_parallel_results(self):
        def execute(x):
            if x==0:raise ValueError("test")
            return x*2
        r=run_batch([1,0,2],execute)
        self.assertEqual([x["state"] for x in r],["RETURNED","FAILED","RETURNED"])
        self.assertEqual(r[2]["result"],4)
