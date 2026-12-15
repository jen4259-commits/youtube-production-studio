import unittest
from unified_director.authority import Actor, can_acknowledge, can_forward, can_owner_respond
class AuthorityTests(unittest.TestCase):
    def test_head(self):
        self.assertTrue(can_acknowledge(Actor("h","head",1),1,{2},0))
        self.assertFalse(can_acknowledge(Actor("h","head",2),1,{2},9))
        self.assertTrue(can_acknowledge(Actor("h","head",2),1,{2},10))
    def test_director(self):
        self.assertFalse(can_acknowledge(Actor("j","director"),1,{2},19))
        self.assertTrue(can_acknowledge(Actor("j","director"),1,{2},20))
    def test_worker(self):
        a=Actor("w","worker",1)
        self.assertFalse(can_acknowledge(a,1,{2},100))
        self.assertFalse(can_forward(a,1))
        self.assertFalse(can_owner_respond(a))
    def test_owner(self):
        a=Actor("o","owner")
        self.assertTrue(can_owner_respond(a))
        self.assertTrue(can_forward(a,1))
