import unittest
from types import SimpleNamespace
from crushd_writer_handoff import compile_draft

class WriterHandoffTests(unittest.TestCase):
    def setUp(self):
        self.project=SimpleNamespace(case_info={"case_name":"Fixture","episode":"EP-99"})
        self.url="https://example.invalid/record"
        self.excerpt="The written report states that the committee postponed its scheduled hearing."
        self.sources=[SimpleNamespace(url=self.url,content=self.excerpt)]
        self.payload={"case":"Fixture","episode":"EP-99","private_only":True,"publication_approved":False,"scenes":[{"title":"Hearing","section_type":"legal_analysis","dialogue":[{"speaker":"justice","text":"The written report describes a postponed hearing. What does the record say about the reason for the postponement?","support":[{"url":self.url,"excerpt":self.excerpt}]}]}]}
    def test_import_retains_exact_source_locator_and_review_hold(self):
        scenes,issues=compile_draft(self.payload,self.project,self.sources,{},[])
        self.assertEqual(scenes[0]["source_urls"],[self.url])
        self.assertFalse(scenes[0]["direction"]["research_handoff"]["verified"])
        self.assertIn("Insufficient substantive coverage"," ".join(issues))
    def test_reject_changed_excerpt_and_self_approval(self):
        self.payload["scenes"][0]["dialogue"][0]["support"][0]["excerpt"]="A different passage that does not exist."
        with self.assertRaises(ValueError):compile_draft(self.payload,self.project,self.sources,{},[])
        self.payload["scenes"][0]["dialogue"][0]["support"][0]["excerpt"]=self.excerpt
        self.payload["approved_for_narration"]=True
        with self.assertRaises(ValueError):compile_draft(self.payload,self.project,self.sources,{},[])
    def test_wrong_case_and_unknown_anchor(self):
        self.payload["case"]="Other"
        with self.assertRaises(ValueError):compile_draft(self.payload,self.project,self.sources,{},[])
        self.payload["case"]="Fixture"
        self.payload["scenes"][0]["evidence_anchor"]={"after_cut":1}
        with self.assertRaises(ValueError):compile_draft(self.payload,self.project,self.sources,{},[])
