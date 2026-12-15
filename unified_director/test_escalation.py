import unittest
from unified_director.escalation import escalation, suggestion_status
class EscalationTests(unittest.TestCase):
    def test_boundaries(self):
        for t,s in [(0,"DEPARTMENT_HEAD"),(9.99,"DEPARTMENT_HEAD"),(10,"ADJACENT_DEPARTMENT"),(20,"JINX")]:
            self.assertEqual(escalation(t),s)
    def test_ack(self):
        self.assertEqual(escalation(20,True),"ACKNOWLEDGED")
    def test_suggestion(self):
        self.assertEqual(suggestion_status(172799),"SUPERVISOR_PENDING")
        self.assertEqual(suggestion_status(172800),"ESCALATE_FORWARDING_UNVERIFIED")
        self.assertEqual(suggestion_status(172800,True),"ESCALATE_OWNER_PENDING")
        self.assertEqual(suggestion_status(172800,True,True),"RESPONDED")
    def test_negative(self):
        with self.assertRaises(ValueError): escalation(-1)
        with self.assertRaises(ValueError): suggestion_status(-1)
