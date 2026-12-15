import unittest
from unified_director.provisioning import Provisioner
class ProvisionTests(unittest.TestCase):
    def test_grants(self):
        p=Provisioner([{"id":"D01-W01","role":"scriptwriter","department":1,"status":"IDENTITY_REGISTERED"}],{"scriptwriter":["draft"]})
        with self.assertRaises(PermissionError):p.provision("D01-W01",["publish"])
        token=p.provision("D01-W01",["draft"])
        self.assertEqual(p.authorize(token,"draft").id,"D01-W01")
        with self.assertRaises(PermissionError):p.authorize(token,"publish")
        with self.assertRaises(PermissionError):p.authorize("fake","draft")
        with self.assertRaises(ValueError):p.provision("D01-W01",["draft"])
