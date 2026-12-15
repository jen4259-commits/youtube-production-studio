import unittest
from unified_director.adaptive_benchmark import qualify

class AdaptiveTests(unittest.TestCase):
    def run_campaign(self, authorize=lambda n,c: True, persist=lambda r: True, execute=lambda j: {"state":"PROPOSAL","text":str(j)}):
        return qualify(range(60),execute,authorize=authorize,persist=persist)

    def test_all_tiers(self):
        receipts=[]
        result=self.run_campaign(persist=lambda r: (receipts.append(r) or True))
        self.assertEqual(result["qualified"],60)
        self.assertEqual(sum(r["attempted"] for r in receipts),120)

    def test_authorization_stop(self):
        result=self.run_campaign(authorize=lambda n,c:c<=8)
        self.assertEqual(result["qualified"],8)
        self.assertEqual(result["state"],"AUTHORIZATION_BLOCKED")

    def test_failed_inference(self):
        result=self.run_campaign(execute=lambda j: {"state":"PROPOSAL","text":str(j)} if j<4 else {})
        self.assertEqual(result["qualified"],4)
        self.assertEqual(result["state"],"BENCHMARK_FAILED")

    def test_receipt_failure(self):
        with self.assertRaises(RuntimeError):
            self.run_campaign(persist=lambda r:False)
