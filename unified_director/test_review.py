import unittest
from unified_director.review import Review, ORDER
class ReviewTests(unittest.TestCase):
    def test_full_review(self):
        r=Review()
        for d in ORDER[:15]: r.record(d,True,"receipt")
        self.assertEqual(r.status,"REVERSE")
        for d in ORDER[15:]: r.record(d,True,"receipt")
        self.assertEqual(r.status,"AWAITING_EXECUTIVE_CLEARANCE")
    def test_order(self):
        with self.assertRaises(ValueError): Review().record(2,True,"receipt")
    def test_failure(self):
        r=Review(); r.record(1,False,"defect")
        self.assertEqual(r.status,"BLOCKED")
        with self.assertRaises(ValueError): r.record(1,True,"receipt")
        self.assertEqual(r.restart_after_repair().cursor,0)
    def test_receipt(self):
        with self.assertRaises(ValueError): Review().record(1,True,"")
    def test_verdict(self):
        with self.assertRaises(ValueError): Review().record(1,"PASS","receipt")
