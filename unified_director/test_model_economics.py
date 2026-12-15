import unittest
from unified_director.model_economics import estimate,select,RATES

class EconomicsTests(unittest.TestCase):
    def test_rates(self):
        for model,(a,b) in RATES.items():
            self.assertEqual(estimate(model,1000000,1000000),(a+b)*1000)
    def test_round_up(self):
        self.assertEqual(estimate("@cf/ibm-granite/granite-4.0-h-micro",1,0),2)
    def test_qualified_only(self):
        baseline,fast,granite,qwen=RATES
        self.assertEqual(select("routine",{("routine",baseline):True,("routine",granite):False},500,512),baseline)
        self.assertEqual(select("routine",{("routine",baseline):True,("routine",granite):True},500,512),granite)
    def test_no_cross_role_qualification(self):
        with self.assertRaises(PermissionError):
            select("legal",{("routine",next(iter(RATES))):True},500,512)
    def test_invalid(self):
        with self.assertRaises(ValueError):
            estimate(next(iter(RATES)),-1,512)
