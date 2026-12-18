import ast
from pathlib import Path
import unittest

source=Path(__file__).with_name('local_bridge.py').read_text()
tree=ast.parse(source)
fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='quick_context')
scope={}
exec(compile(ast.Module(body=[fn],type_ignores=[]),'local_bridge.py','exec'),scope)
window=scope['quick_context']

class QuickContextTest(unittest.TestCase):
    def test_keeps_recent_context_and_stable_prefix(self):
        items=list(range(100))
        for i in range(20,40):
            a=window(items[:2*i+1],i)
            b=window(items[:2*i+3],i+1)
            self.assertGreaterEqual(len(a),21)
            self.assertEqual(a[-1],2*i)
            if (i+1)%6:
                self.assertEqual(b[:len(a)],a)
    def test_short_history_unchanged(self):
        self.assertEqual(window([1,2,3],1),[1,2,3])
