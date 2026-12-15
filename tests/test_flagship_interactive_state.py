import unittest
from flagship_interactive_state import Studio
class TestStudio(unittest.TestCase):
 def test_wardrobe_identity(self):
  s=Studio(); s.apply("register_actor",id="a",identity="canonical",approved_voice="voice")
  s.apply("wardrobe",id="a",slot="shirt",asset="black",asset_verified=True)
  self.assertEqual(s.state["actors"]["a"]["identity"],"canonical")
  s.undo(); self.assertEqual(s.state["actors"]["a"]["wardrobe"],{})
  s.redo(); self.assertEqual(s.state["actors"]["a"]["wardrobe"]["shirt"],"black")
 def test_unverified(self):
  s=Studio()
  with self.assertRaises(ValueError): s.apply("place_prop",id="p",asset="x",position=[0,0,0])
  self.assertEqual(s.state["props"],{})
