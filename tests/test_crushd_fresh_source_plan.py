"""Regression tests for fresh assignment planning, no network or GPU."""
import unittest
from types import SimpleNamespace
from crushd_fresh_source_plan import plan_fresh

class FreshPlanTests(unittest.TestCase):
    def project(self):
        return SimpleNamespace(target_duration=1800,case_info={"episode":"EP-01","case_name":"Example"})
    def row(self,**kw):
        r={"path":"/tmp/raw.mp4","title":"Full body camera footage",
           "sha256":"a"*64,"url":"https://example.test/raw.mp4",
           "discovery_lane":"case_video","has_audio":True,"duration":120,
           "cues":[{"start":10,"end":17,"text":"First candidate statement"},
                   {"start":45,"end":55,"text":"Second candidate statement"}]}
        r.update(kw)
        return r
    def test_new_candidates_only(self):
        old=self.row(discovery_lane=None,sha256="b"*64)
        edited=self.row(title="Body camera footage news report",sha256="c"*64)
        actual=self.row()
        result=plan_fresh(self.project(),[old,edited,actual])
        self.assertEqual(len(result["selected_cuts"]),2)
        self.assertTrue(all(c["sha256"]==actual["sha256"] for c in result["selected_cuts"]))
        self.assertFalse(result["publication_approved"])
    def test_no_duplicate_bytes_or_overlap(self):
        row=self.row()
        result=plan_fresh(self.project(),[row,self.row(path="/tmp/duplicate.mp4")])
        self.assertEqual(len(result["selected_cuts"]),2)
        a,b=result["selected_cuts"]
        self.assertLessEqual(a["source_end"],b["source_start"])
    def test_untranscribed_not_selected(self):
        result=plan_fresh(self.project(),[self.row(cues=[])])
        self.assertFalse(result["selected_cuts"])
    def test_no_padding_for_target(self):
        p=self.project();p.target_duration=185
        result=plan_fresh(p,[self.row()])
        self.assertEqual(result["planned_source_seconds"],0)
    def test_no_audio_not_selected(self):
        self.assertFalse(plan_fresh(self.project(),[self.row(has_audio=False)])["selected_cuts"])

if __name__=="__main__":
    unittest.main()
