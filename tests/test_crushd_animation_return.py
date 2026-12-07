"""Test protected evidence, exact voice binding and safe replacement."""
import unittest
from crushd_animation_return import replace_window, interval, key

def clip(start,duration,**kw):
    return dict(asset_id="evidence",role="video",scene_id="scene_1",
                start=start,duration=duration,source_start=10,
                mute_source=True,**kw)

class ReturnTests(unittest.TestCase):
    def test_exact_window_preserves_audio_and_duration(self):
        a=clip(0,10)
        voice=dict(asset_id="voice",role="narration",start=2,duration=3)
        evidence=dict(asset_id="raw",role="video",start=10,duration=8,
                      source_start=50,mute_source=False)
        original=[a,voice,evidence]
        result=replace_window(original,2,5,"scene_1","host")
        self.assertEqual(len(result),5)
        self.assertIn(voice,result)
        self.assertIn(evidence,result)
        self.assertIn(dict(a,duration=2),result)
        self.assertIn(dict(a,start=5,duration=5,source_start=15),result)
        host=next(x for x in result if x["asset_id"]=="host")
        self.assertEqual(interval(host),(2,5))
        self.assertTrue(host["mute_source"])
        self.assertEqual(a["duration"],10)
    def test_crosses_two_contiguous_muted_clips(self):
        a=clip(0,3)
        b=clip(3,5)
        result=replace_window([a,b],2,6,"scene_1","host")
        self.assertEqual([interval(x) for x in result],[(0,2),(2,6),(6,8)])
        self.assertEqual(result[-1]["source_start"],13)
    def test_voiceover_only_visual_is_protected(self):
        with self.assertRaises(ValueError):
            replace_window([clip(0,5,animation_requested=False)],1,3,"scene_1","host")
    def test_explicit_animation_can_fill_private_gap(self):
        gap=dict(role="placeholder",scene_id="scene_1",start=0,duration=5,source_start=0,
                 mute_source=True,animation_requested=True,voiceover_visual_gap=True)
        result=replace_window([gap],0,5,"scene_1","host")
        self.assertEqual(result[0]["asset_id"],"host")
        self.assertFalse(result[0].get("voiceover_visual_gap",False))
    def test_reject_unmuted_evidence(self):
        a=clip(0,5);a["mute_source"]=False
        with self.assertRaises(ValueError):
            replace_window([a],1,3,"scene_1","host")
    def test_reject_gap_or_overlap(self):
        for b in [clip(4,3),clip(2,3)]:
            with self.subTest(b=b),self.assertRaises(ValueError):
                replace_window([clip(0,3),b],1,5,"scene_1","host")
    def test_reject_opening_and_transition(self):
        for a in [dict(clip(0,5),role="production_interstitial"),
                  dict(clip(0,5),video_fade_out=1)]:
            with self.subTest(a=a),self.assertRaises(ValueError):
                replace_window([a],1,3,"scene_1","host")
    def test_identity_includes_exact_audio_and_script(self):
        row=dict(scene_id="s",turn=1,part=1,speaker="karma",
                 script_sha256="script",audio_sha256="audio")
        for k,v in [("speaker","anon"),("audio_sha256","changed"),
                    ("script_sha256","changed"),("part",2)]:
            self.assertNotEqual(key(row),key(dict(row,**{k:v})))

if __name__=="__main__":
    unittest.main()
