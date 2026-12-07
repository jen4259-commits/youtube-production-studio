import unittest
from crushd_cue_timing import bind_scene_timing

class CueTimingTests(unittest.TestCase):
    def setUp(self):
        self.scene={"id":"test","dialogue":[{"speaker":"karma","text":"Question?"},{"speaker":"anon","text":"Answer."},{"speaker":"justice","text":"Qualification."}],
                    "direction":{"breakin":{"kind":"evidence"},"sound":{"kind":"glass_tick"},"pointer":{"target_description":"Record"}}}
        self.parts=[{"scene_id":"test","turn":i,"part":1,"speaker":s["speaker"],"text":s["text"],"duration":d}
                    for i,(s,d) in enumerate(zip(self.scene["dialogue"],(1.76,1.65,2.29)),1)]
    def test_actual_duration_not_script_estimate(self):
        p=bind_scene_timing(self.scene,self.parts,22.32,60)
        self.assertAlmostEqual(p["turns"][1]["start"],24.08)
        self.assertAlmostEqual(p["turns"][2]["start"],25.73)
        self.assertAlmostEqual(p["breakin"]["at"],28.02)
        self.assertAlmostEqual(p["end"],88.02)
        self.assertEqual(p["evidence"]["start"],p["voice_end"])
        self.assertTrue(p["evidence"]["preserve_original_audio"])
        self.assertFalse(p["publication_approved"])
        self.assertFalse(p["sound"]["render_approved"])
        self.assertIsNone(p["pointer"]["coordinates"])
    def test_missing_turn_rejected(self):
        with self.assertRaises(ValueError):
            bind_scene_timing(self.scene,self.parts[:2],0)
    def test_wrong_speaker_rejected(self):
        self.parts[1]["speaker"]="justice"
        with self.assertRaises(ValueError):
            bind_scene_timing(self.scene,self.parts,0)
    def test_duplicate_or_invalid_duration_rejected(self):
        with self.assertRaises(ValueError):
            bind_scene_timing(self.scene,self.parts+[self.parts[0]],0)
        self.parts[0]["duration"]=float("nan")
        with self.assertRaises(ValueError):
            bind_scene_timing(self.scene,self.parts,0)

if __name__=="__main__":unittest.main()
