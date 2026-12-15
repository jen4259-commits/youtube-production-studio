import unittest,tempfile,hashlib
from pathlib import Path
from unified_director.gateway import Gateway
from unified_director.ledger import Ledger
from unified_director.authority import Actor
class GatewayTests(unittest.TestCase):
    def test_authenticated_flow(self):
        with tempfile.TemporaryDirectory() as d:
            l=Ledger(Path(d)/"events.db")
            actors={"w":Actor("worker","worker",1),"h":Actor("head","head",1),"x":Actor("other","head",3)}
            g=Gateway(l,{hashlib.sha256(k.encode()).hexdigest():v for k,v in actors.items()},{"worker":1})
            i=g.submit("w","issue",{})
            for token in ("w","x","invalid"):
                with self.assertRaises(PermissionError): g.submit(token,"acknowledged",{"issue":i})
            g.submit("h","acknowledged",{"issue":i})
            self.assertEqual([e["worker"] for e in l.since()],["worker","head"])
