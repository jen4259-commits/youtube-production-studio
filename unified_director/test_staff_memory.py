import unittest,tempfile
from pathlib import Path
from unified_director.staff_memory import StaffMemory
from unified_director.authority import Actor
class MemoryTests(unittest.TestCase):
    def test_isolation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"memory.db"
            a=Actor("a","worker",1);b=Actor("b","worker",1)
            StaffMemory(p).append(a,{"task":"draft"})
            self.assertEqual(StaffMemory(p).read(a),[{"task":"draft"}])
            self.assertEqual(StaffMemory(p).read(b),[])
