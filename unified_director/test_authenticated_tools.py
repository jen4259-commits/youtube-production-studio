import unittest
from unittest.mock import Mock
from unified_director.authenticated_tools import AuthenticatedTools
from unified_director.provisioning import Provisioner
from unified_director.tool_registry import Capability

class AuthenticatedToolsTests(unittest.TestCase):
    def setUp(self):
        self.p=Provisioner([{"id":"w1","role":"render","department":10,"status":"IDENTITY_REGISTERED"}],{"render":["render.preview","other"]})
        self.token=self.p.provision("w1",["render.preview","other"])
        self.g=Mock()
        self.g.authenticate.return_value=self.p.authorize(self.token,"render.preview")
        self.handler=Mock(return_value={"state":"PREVIEW"})
        self.service=AuthenticatedTools(self.p,self.g,[Capability("render.preview","render",self.handler),Capability("other","finance",self.handler)])
    def test_authorized(self):
        self.assertEqual(self.service.execute(self.token,"render.preview",{"job":"test"}),{"state":"PREVIEW"})
        self.handler.assert_called_once_with({"job":"test"})
    def test_bad_token(self):
        with self.assertRaises(PermissionError):
            self.service.execute("invalid","render.preview",{})
        self.handler.assert_not_called()
    def test_cross_role(self):
        with self.assertRaises(PermissionError):
            self.service.execute(self.token,"other",{})
        self.handler.assert_not_called()
    def test_identity_mismatch(self):
        self.g.authenticate.return_value=None
        with self.assertRaises(PermissionError):
            self.service.execute(self.token,"render.preview",{})
        self.handler.assert_not_called()
    def test_ungranted(self):
        with self.assertRaises(PermissionError):
            self.service.execute(self.token,"publish",{})
        self.handler.assert_not_called()
