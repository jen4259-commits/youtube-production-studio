import unittest
from unified_director.monitor import snapshot
class MonitorTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(snapshot([],100)["workers"],{})
    def test_alert(self):
        e=[dict(id=1,worker="w",kind="started",payload={},created=0),dict(id=2,worker="w",kind="issue",payload={},created=1)]
        s=snapshot(e,21)
        self.assertTrue(s["workers"]["w"]["warning_light"])
        self.assertEqual(s["issues"][2]["escalation"],"JINX")
        e.append(dict(id=3,worker="head",kind="acknowledged",payload={"issue":2},created=22))
        self.assertEqual(snapshot(e,22)["issues"][2]["escalation"],"ACKNOWLEDGED")
    def test_stale(self):
        e=[dict(id=1,worker="w",kind="started",payload={},created=0)]
        self.assertEqual(snapshot(e,31)["workers"]["w"]["state"],"STALE")
