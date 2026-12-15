import unittest
from unified_director.concurrency_benchmark import benchmark

class ExpandedConcurrencyTests(unittest.TestCase):
    def test_full_workforce(self):
        for tier in (32,60):
            result=benchmark(range(60),lambda job: {"state":"PROPOSAL","text":str(job)},concurrency=tier,authorize=lambda n,c: n==60 and c==tier)
            self.assertTrue(result["benchmark_passed"])
            self.assertEqual(result["passed"],60)

    def test_denied_full_workforce(self):
        with self.assertRaises(PermissionError):
            benchmark(range(60),lambda job: self.fail("Unauthorized execution"),concurrency=60,authorize=lambda n,c: False)
