import unittest
from legacy_production_bridge import relevant_title, choose_segments

class LegacyBridgeTests(unittest.TestCase):
    def test_title_match_and_commentary_filter(self):
        self.assertTrue(relevant_title("Example Person","Example Person full official hearing"))
        self.assertFalse(relevant_title("Example Person","Other unrelated hearing"))
        self.assertFalse(relevant_title("Example Person","Example Person reaction compilation"))

    def test_real_offsets_no_repeat(self):
        scene={"title":"Return receipt documents","dialogue":[{"speaker":"karma","text":"The return receipt was presented as evidence."}]}
        media=[{"path":"/example/video.mp4","url":"https://example.org/video","duration":80,
                "cues":[{"start":10,"end":15,"text":"The return receipt was presented."},
                        {"start":45,"end":50,"text":"Return receipt documents."}]}]
        used={}
        result=choose_segments(scene,media,40,used)
        self.assertEqual(sum(s["duration"] for s in result),40)
        self.assertTrue(all(s["source_start"]>=0 and s["source_start"]+s["duration"]<=80 for s in result))
        for i,a in enumerate(result):
            for b in result[i+1:]:
                self.assertLessEqual(min(a["source_start"]+a["duration"],b["source_start"]+b["duration"]),max(a["source_start"],b["source_start"]))

    def test_recognition_does_not_use_crime_footage(self):
        self.assertEqual(choose_segments({"section_type":"recognition","title":"Person"},[],30,{}),[])

    def test_segments_do_not_claim_more_coverage_than_available(self):
        scene={"title":"Return receipt documents","dialogue":[{"speaker":"karma","text":"The return receipt was presented as evidence."}]}
        media=[{"path":"/example/a.mp4","url":"https://example.org/a","duration":12,"cues":[{"start":2,"end":5,"text":"Return receipt documents."}]}]
        result=choose_segments(scene,media,180,{},minimum_terms=2)
        self.assertLessEqual(sum(s["duration"] for s in result),12)
