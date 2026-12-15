import tempfile, unittest
from pathlib import Path
from unified_director.ledger import Ledger
class LedgerTests(unittest.TestCase):
    def test_persistence_and_cursor(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"events.db"
            a=Ledger(p); i=a.append("worker-1","issue",{"reason":"test"})
            b=Ledger(p); j=b.append("head-1","acknowledged",{"issue":i})
            self.assertEqual(len(b.since()),2)
            self.assertEqual(b.since(i)[0]["id"],j)
            self.assertEqual(b.since(j),[])
    def test_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            a=Ledger(Path(d)/"events.db")
            with self.assertRaises(ValueError): a.append("","issue",{})
            with self.assertRaises(ValueError): a.append("worker","invented",{})
            self.assertEqual(a.since(),[])
