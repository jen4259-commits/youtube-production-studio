import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from crushd_operations_queue import Queue

class OperationsTests(unittest.TestCase):
    def test_priority_dedup_pause_and_completion(self):
        with tempfile.TemporaryDirectory() as d:
            q=Queue(Path(d)/"q.db")
            try:
                a=q.enqueue("fresh_assignment",{"case":"A"},1)
                b=q.enqueue("fresh_assignment",{"case":"B"},5)
                self.assertEqual(a,q.enqueue("fresh_assignment",{"case":"A"},1))
                q.pause()
                self.assertIsNone(q.claim())
                q.pause(False)
                job=q.claim()
                self.assertEqual(job["id"],b)
                self.assertIsNone(q.claim())
                with self.assertRaises(ValueError):q.finish(b,"wrong",{},complete=True)
                q.finish(b,job["lease"],{"status":"review"},complete=True)
                self.assertEqual(q.claim()["id"],a)
                self.assertFalse(q.status()["publication_enabled"])
            finally:q.close()
    def test_expiry_holds_instead_of_replaying(self):
        with tempfile.TemporaryDirectory() as d:
            q=Queue(Path(d)/"q.db")
            try:
                with patch("crushd_operations_queue.time.time",return_value=1000):
                    a=q.enqueue("fresh_assignment",{"case":"A"})
                    q.claim(30)
                with patch("crushd_operations_queue.time.time",return_value=1031):
                    self.assertIsNone(q.claim())
                    self.assertEqual(q.status()["jobs"][0]["state"],"held")
            finally:q.close()

if __name__=="__main__":unittest.main()
