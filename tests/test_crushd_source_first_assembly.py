"""Source-first dialogue placement regression tests."""
import unittest
from crushd_source_first_assembly import scene_anchors

class SourceFirstTests(unittest.TestCase):
    def test_hook_and_closing_wrap_evidence(self):
        sources=[{"id":"s1","url":"https://example.test/record"}]
        scenes=[{"id":"hook","section_type":"why_watch_hook","source_ids":["s1"]},
                {"id":"end","section_type":"closing_resources","source_ids":["s1"]}]
        anchors=scene_anchors(scenes,sources,["https://example.test/record"])
        self.assertEqual([s["id"] for s in anchors[0]],["hook"])
        self.assertEqual([s["id"] for s in anchors[1]],["end"])
    def test_use_exact_source_link_and_keep_other_records_separate(self):
        sources=[{"id":"s1","url":"https://example.test/record"},
                 {"id":"s2","url":"https://example.test/order"}]
        scenes=[{"id":"legal","section_type":"legal_analysis","source_ids":["s2"]},
                {"id":"exchange","section_type":"host_exchange","source_ids":["s1"]}]
        anchors=scene_anchors(scenes,sources,["https://example.test/other","https://example.test/record"])
        self.assertEqual([s["id"] for s in anchors[1]],["exchange"])
        self.assertEqual([s["id"] for s in anchors[2]],["legal"])
    def test_unbound_scene_is_not_inserted(self):
        scenes=[{"id":"unknown","source_ids":["missing"]},{"id":"empty","source_ids":[]}]
        self.assertEqual(scene_anchors(scenes,[],["https://example.test/record"]),{})

    def test_exact_anchor_repeated_url_and_stale_window(self):
        url="https://example.test/interview"
        sources=[{"id":"s","url":url}]
        windows=[{"source_url":url,"source_sha256":"a"*64,"source_start":t,"duration":60.} for t in (0.,180.,360.)]
        anchor=dict(windows[1],after_cut=2)
        scene={"id":"response","source_ids":["s"],"direction":{"evidence_anchor":anchor}}
        self.assertEqual(scene_anchors([scene],sources,[url]*3,evidence_windows=windows),{2:[scene]})
        changed=[dict(w) for w in windows]
        changed[1]["source_start"]=181.
        self.assertEqual(scene_anchors([scene],sources,[url]*3,evidence_windows=changed),{})

    def test_flow_tasks_preserve_hook_and_close(self):
        from crushd_evidence_flow import flow_tasks
        media=[{"path":"/tmp/example.mp4","url":"https://example.test/interview","title":"Interview"}]
        cuts=[{"path":"/tmp/example.mp4","sha256":"a"*64,"source_start":i*200.,"duration":100.,
               "transcript_cues":[{"start":i*200.,"end":i*200.+5,"text":"Candidate passage"}]} for i in range(6)]
        tasks,contexts=flow_tasks({"selected_cuts":cuts},media)
        self.assertEqual(tasks[0][0],"why_watch_hook")
        self.assertEqual(tasks[-1][0],"closing_resources")
        self.assertIsNone(contexts[0])
        self.assertIsNone(contexts[-1])
        self.assertEqual([x["anchor"]["after_cut"] for x in contexts[1:-1]],list(range(1,7)))
        self.assertTrue(any(x["chapter_change_candidate"] for x in contexts[1:-1]))
        expanded, expanded_contexts=flow_tasks({"selected_cuts":cuts},media,expand_short=True)
        self.assertEqual([x["anchor"]["after_cut"] for x in expanded_contexts if x],list(range(1,7)))
        self.assertEqual(expanded[-1][0],"closing_resources")
        self.assertIn("legal_analysis",[k for k,g in expanded])
        self.assertEqual(len(expanded),len(expanded_contexts))

if __name__=="__main__":
    unittest.main()
