import unittest,tempfile
from pathlib import Path
from unified_director.staff_service import StaffService
from unified_director.provisioning import Provisioner
from unified_director.staff_memory import StaffMemory
from unified_director.gateway import Gateway
from unified_director.ledger import Ledger
class ServiceTests(unittest.TestCase):
    def test_authenticated_memory(self):
        with tempfile.TemporaryDirectory() as d:
            roster=[{"id":i,"role":"writer","department":1,"status":"IDENTITY_REGISTERED"} for i in ("a","b")]
            tools=["memory.write","memory.read","telemetry.heartbeat"]
            p=Provisioner(roster,{"writer":tools})
            a=p.provision("a",tools);b=p.provision("b",tools)
            ledger=Ledger(Path(d)/"ledger.db")
            g=Gateway(ledger,p.identities,{"a":1,"b":1})
            s=StaffService(p,StaffMemory(Path(d)/"memory.db"),g)
            s.remember(a,{"task":"draft"})
            self.assertEqual(s.recall(a),[{"task":"draft"}])
            self.assertEqual(s.recall(b),[])
            with self.assertRaises(PermissionError):s.recall("fake")
            s.heartbeat(a)
            self.assertEqual(ledger.since()[-1]["worker"],"a")
