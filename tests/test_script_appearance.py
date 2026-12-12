import unittest
from netflix_studio_engine.script_appearance import compile_script

SAMPLE='''Title: Test
INT. STUDIO - DAY 1 - MORNING
[[LIGHTING: warm]]
[[CAST_STATE: HOST_A(wardrobe="navy", hair="bun", makeup="clean")]]
HOST A (calm)
[[CAM: CAM_1 | LENS: 50mm]]
Test dialogue.
---
INT. ARCHIVE - DAY 2 - NIGHT
[[LIGHTING: noir]]
[[CAST_STATE: HOST_A(wardrobe="coat")]]
HOST A (urgent)
[[CAM: CAM_2 | LENS: 85mm]]
Another line.
'''
class ScriptAppearanceTests(unittest.TestCase):
    def test_state_and_timing(self):
        result=compile_script(SAMPLE,"EP01",{"HOST_A":"approved_test_voice"})
        first,second=result["shots"]
        self.assertEqual(first["appearance_overrides"]["HOST_A"]["wardrobe"],"navy")
        self.assertEqual(second["appearance_overrides"]["HOST_A"],{"wardrobe":"coat","hair":"bun","makeup":"clean"})
        self.assertEqual(second["story_day"],"DAY_2")
        self.assertEqual(second["camera"]["focal_length_mm"],85)
        self.assertEqual(second["speech_timing"]["approved_voice_id"],"approved_test_voice")
        self.assertIsNone(second["speech_timing"]["duration_seconds"])
        self.assertFalse(result["publication_authorized"])
    def test_unknown_voice_or_invalid_metadata(self):
        with self.assertRaises(ValueError): compile_script(SAMPLE,"EP01",{"OTHER":"test"})
        with self.assertRaises(ValueError): compile_script(SAMPLE.replace("85mm","999mm"),"EP01",{"HOST_A":"test"})
        with self.assertRaises(ValueError): compile_script(SAMPLE.replace('hair="bun", ',""),"EP01",{"HOST_A":"test"})
