import unittest
from diamond_evidence_playback import allocate, candidates, free_ranges

class EvidencePlaybackTests(unittest.TestCase):
    def setUp(self):
        self.scene={"id":"s1","section_type":"case_breakdown","dialogue":[{"text":"The return receipt documents explain the dispute."}]}
        self.media=[{"path":"source.mp4","url":"","duration":240,
                     "cues":[{"start":float(t),"end":float(t+5),"text":"Return receipt documents."} for t in range(0,230,10)]}]
    def test_long_context(self):
        options=candidates(self.scene,self.media,{})
        self.assertTrue(any(row["duration"]>30 for row in options))
        self.assertTrue(all(row["original_audio"] for row in options))
    def test_budget_and_nonoverlap(self):
        used={"source.mp4":[(0,30)]}
        rows=allocate([self.scene],self.media,used,120)["s1"]
        self.assertTrue(rows)
        self.assertLessEqual(sum(row["duration"] for row in rows),120.001)
        self.assertTrue(all(row["source_start"]>=30 for row in rows))
        intervals=sorted(used["source.mp4"])
        self.assertTrue(all(a[1]<=b[0]+.001 for a,b in zip(intervals,intervals[1:])))
    def test_silent_footage_is_not_inferred(self):
        self.assertEqual(candidates(self.scene,[{"path":"silent.mp4","duration":3600,"cues":[]}],{}),[])
    def test_recognition_not_covered_by_crime_footage(self):
        self.assertEqual(candidates({**self.scene,"section_type":"recognition"},self.media,{}),[])
    def test_overlapping_reserved_ranges(self):
        self.assertEqual(free_ranges(100,[(10,30),(20,50)]),[(0,10),(50,100)])
