import tempfile,unittest
from pathlib import Path
from .commissioning import Commissioning
from .shared_commission import REVISION
from .workforce_status import snapshot

class WorkforceStatusTest(unittest.TestCase):
    def test_status(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"staff.db"
            Commissioning(p).run(["a"],lambda w:{"state":"PROPOSAL","text":"Review","provider":"cloudflare"},REVISION)
            result=snapshot(p,{"a":{"name":"A","department":1},"b":{"name":"B","department":2}})
            self.assertEqual(result["registered"],2)
            self.assertEqual(result["reasoning_verified"],1)
            self.assertTrue(all(s["production_status"]=="UNVERIFIED" for s in result["staff"]))
