import unittest
from .concurrency_benchmark import benchmark

class BenchmarkTests(unittest.TestCase):
    def test_sizes(self):
        for n in (4,8,16):
            r=benchmark(range(32),lambda j:{"state":"PROPOSAL","text":"ok"},concurrency=n,authorize=lambda *a:True)
            self.assertTrue(r["benchmark_passed"])
            self.assertEqual(r["passed"],32)
    def test_denied(self):
        with self.assertRaises(PermissionError):
            benchmark(range(16),lambda j:self.fail("Unauthorized execution"),concurrency=16,authorize=lambda *a:False)
    def test_failure(self):
        r=benchmark(range(32),lambda j:{"state":"INVALID"},concurrency=8,authorize=lambda *a:True)
        self.assertEqual(r["attempted"],8)
        self.assertFalse(r["benchmark_passed"])
