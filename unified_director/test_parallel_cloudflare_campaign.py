import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from .commissioning import Commissioning
from .parallel_cloudflare_campaign import campaign

class CampaignTest(unittest.TestCase):
    def test_budget_and_resume(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            Commissioning(root/"cloudflare_staff.db")
            roster={str(i):{"name":str(i)} for i in range(60)}
            def fake(w,t,*,reserve):
                if not reserve(): raise PermissionError("Quota")
                return {"state":"PROPOSAL","text":"Review","provider":"cloudflare"}
            with patch("unified_director.parallel_cloudflare_campaign.propose",side_effect=fake) as mock:
                with self.assertRaises(PermissionError):
                    campaign(roster,root)
                with self.assertRaises(PermissionError):
                    campaign(roster,root,free_plan_confirmed=True)
                mock.assert_not_called()
                result=campaign(roster,root,free_plan_confirmed=True,verified_request_allowance=20)
                self.assertEqual(len(result["completed"]),20)
                result=campaign(roster,root,free_plan_confirmed=True,verified_request_allowance=60)
                self.assertEqual(len(result["completed"]),40)
                self.assertEqual(result["failures"],[])
                self.assertEqual(campaign(roster,root,free_plan_confirmed=True,verified_request_allowance=60)["completed"],[])
