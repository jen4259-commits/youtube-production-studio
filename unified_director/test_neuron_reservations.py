import unittest
import tempfile
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from unified_director.neuron_reservations import reserve

class ReservationTests(unittest.TestCase):
    def test_concurrent_ceiling(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"budget.db"
            day=datetime.now(timezone.utc).date().isoformat()
            with ThreadPoolExecutor(max_workers=60) as pool:
                results=list(pool.map(lambda i:reserve(p,str(i),1000,30000,day),range(60)))
            self.assertEqual(sum(results),30)

    def test_duplicate(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"budget.db"
            day=datetime.now(timezone.utc).date().isoformat()
            self.assertTrue(reserve(p,"one",1000,30000,day))
            self.assertFalse(reserve(p,"one",1000,30000,day))

    def test_stale_day(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                reserve(Path(d)/"budget.db","one",1000,30000,"2000-01-01")
