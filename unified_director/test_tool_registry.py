import unittest
from unified_director.tool_registry import Capability,ToolRegistry
from unified_director.authority import Actor

class RegistryTests(unittest.TestCase):
    def test_role_discovery(self):
        r=ToolRegistry([Capability("inspect","research",lambda p:p)])
        self.assertEqual(r.available("research"),["inspect"])
        self.assertEqual(r.available("writer"),[])
    def test_duplicate_rejected(self):
        c=Capability("inspect","research",lambda p:p)
        with self.assertRaises(ValueError):ToolRegistry([c,c])
    def test_unbound_execution_denied(self):
        calls=[]
        r=ToolRegistry([Capability("inspect","research",calls.append)])
        with self.assertRaises(PermissionError):
            r.execute(Actor("test","worker",9),"inspect",{})
        self.assertEqual(calls,[])
