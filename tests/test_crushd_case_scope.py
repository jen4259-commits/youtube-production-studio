import unittest
from types import SimpleNamespace
from crushd_case_scope import scope_for,split_records,recording_matches
from staged_documentary import draft_sections
from unittest.mock import Mock
import json

class CaseScopeTests(unittest.TestCase):
    def test_same_name_and_page_metadata_are_quarantined(self):
        scope=scope_for("Richard Taylor","EP-02")
        wrong={"url":"https://example.invalid/fbi","title":"Richard E. Taylor","content":"FBI FOIA request closed."}
        metadata={"url":"https://www.youtube.com/watch?v=h-whO_wXmH8","title":"Richard Taylor","content":"YouTube About Press Copyright"}
        correct={"url":"https://example.invalid/report","title":"Richard Taylor trial","content":"Carla Rutherford and Alan Rutherford, Dundas."}
        valid,held=split_records([wrong,metadata,correct],scope)
        self.assertEqual(valid,[correct])
        self.assertEqual(len(held),2)
        self.assertTrue(recording_matches(scope,{"url":metadata["url"]}))
        self.assertFalse(recording_matches(scope,{"title":"Richard E. Taylor FBI files","cues":[]}))
    def test_actual_clip_window_first(self):
        url="https://example.invalid/recording"
        source=SimpleNamespace(title="Fixture",publisher="",published_at="",url=url,
            content="[0.00–5.00 seconds] Earlier unrelated remark.\n[120.00–125.00 seconds] The selected passage discusses the committee minutes.\n[125.00–130.00 seconds] A member says the meeting was postponed.")
        response={"scenes":[{"title":"Meeting minutes","source_ids":["1"],"dialogue":[{"speaker":"karma","text":"The selected passage concerns the minutes. What does the written record establish about the postponed meeting?"}]}]}
        client=SimpleNamespace(_generate_json=Mock(return_value=response))
        flow={"anchor":{"source_url":url,"source_start":120,"duration":10},"chapter_change_candidate":False,"evidence_elapsed_seconds":10}
        draft_sections(client,SimpleNamespace(case_info={}),"Fixture only",[source],stages=(("evidence_exchange","Discuss exact passage"),),compact=True,flow_contexts=[flow])
        record=json.loads(client._generate_json.call_args.args[0][1]["content"])["records"][0]
        self.assertIn("selected passage",record["excerpt"])
        self.assertNotIn("Earlier unrelated remark",record["excerpt"])
        self.assertEqual(record["candidate_lens"],"exact_clip_machine_transcript")
if __name__=="__main__":unittest.main()
