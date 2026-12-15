import unittest,tempfile,hashlib,sys
from pathlib import Path
from unified_director.gateway import Gateway
from unified_director.ledger import Ledger
from unified_director.authority import Actor
from unified_director.executor import execute
class ExecutorTests(unittest.TestCase):
    def test_real_execution(self):
        with tempfile.TemporaryDirectory() as d:
            l=Ledger(Path(d)/"events.db")
            g=Gateway(l,{hashlib.sha256(b"test").hexdigest():Actor("w","worker",1)},{"w":1})
            p=Path(d)/"artifact.txt"
            r=execute(g,"test",[sys.executable,"-c","from pathlib import Path; import sys; Path(sys.argv[1]).write_text('verified')",str(p)],p)
            self.assertEqual(r["sha256"],hashlib.sha256(b"verified").hexdigest())
            self.assertEqual([e["kind"] for e in l.since()],["started","finished"])
            with self.assertRaises(ValueError):
                execute(g,"test",[sys.executable,"-c","pass"],Path(d)/"missing")
            self.assertEqual([e["kind"] for e in l.since()][-3:],["started","failed","issue"])
