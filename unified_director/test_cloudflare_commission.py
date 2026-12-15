import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from .cloudflare_commission import commission

class CloudflareCommissionTest(unittest.TestCase):
    def test_resume_and_cap(self):
        with tempfile.TemporaryDirectory() as d:
            checkpoint=Path(d)/"checkpoint.db"
            budget=Path(d)/"budget.db"
            roster={str(i):{"name":str(i)} for i in range(10)}
            calls=[]
            def fake(worker,task,*,reserve):
                if not reserve():
                    raise PermissionError("Quota exhausted")
                calls.append(worker["name"])
                return {"state":"PROPOSAL","text":"Verify assigned work"}
            with patch("unified_director.cloudflare_commission.propose",side_effect=fake):
                with self.assertRaises(PermissionError):
                    commission(roster,checkpoint,budget)
                self.assertEqual(calls,[])
                self.assertEqual(commission(roster,checkpoint,budget,free_plan_confirmed=True,limit=4),list("0123"))
                self.assertEqual(commission(roster,checkpoint,budget,free_plan_confirmed=True,limit=4),list("4567"))
                with self.assertRaises(PermissionError):
                    commission(roster,checkpoint,budget,free_plan_confirmed=True)
                self.assertEqual(calls,list("01234567"))
