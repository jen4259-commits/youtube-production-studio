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
    def test_mixed_news_exhibit_stays_in_inventory_not_primary_timeline(self):
        from crushd_fresh_source_plan import plan_fresh
        project=SimpleNamespace(target_duration=1800,case_info={"case_name":"Richard Taylor","catalog_episode_id":"EP-02"})
        row={"url":"https://www.youtube.com/watch?v=khH_J5iJdW8","title":"Richard Taylor trial: police interview excerpt","path":"fixture.mp4","sha256":"a"*64,"has_audio":True,"discovery_lane":"case_specific_exhibit_lead","duration":30,"cues":[{"start":0,"end":30,"text":"Synthetic fixture for mixed news exclusion."}]}
        plan=plan_fresh(project,[row])
        self.assertFalse(plan["selected_cuts"])
        self.assertTrue(plan["source_catalog"][0]["mixed_publisher_upload"])
        self.assertFalse(plan["source_catalog"][0]["candidate"])
        self.assertFalse(plan["publication_approved"])
    def test_specific_trial_ruling_with_incident_citation_is_retained(self):
        from crushd_case_scope import matches_scope
        scope=scope_for("Richard Taylor","EP-02")
        self.assertTrue(matches_scope(scope,"R. v. Taylor, 2022 ONSC 2693","Ontario Superior Court of Justice. Richard Taylor, applicant."))
        self.assertFalse(matches_scope(scope,"Richard Taylor","Ontario criminal matter with no identified incident or matching citation."))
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
    def test_gustafson_official_recording_scope(self):
        from crushd_case_scope import scope_for,matches_scope,recording_matches
        scope=scope_for("Alexis Gustafson","EP-201")
        self.assertTrue(matches_scope(scope,"El Paso County Sheriff's Office","Alexis Gustafson, abandoned vehicle and obstruction incident"))
        self.assertFalse(matches_scope(scope,"Another El Paso County arrest","A different incident"))
        self.assertTrue(recording_matches(scope,{"url":scope["video_leads"][0][0]}))
        self.assertFalse(recording_matches(scope,{"url":"https://example.com/edited","title":"Alexis Gustafson El Paso County commentary"}))

    def test_explicit_authority_is_kept_without_case_name(self):
        from crushd_case_scope import authority_matches
        scope=scope_for("Alexis Gustafson","EP-201")
        url="https://public.powerdms.com/ElPasoCSO/documents/1812278"
        row={"url":url,"title":"El Paso County Sheriff","content":"Policy 501: reasonable use of force."}
        self.assertTrue(authority_matches(scope,url,row["title"],row["content"]))
        self.assertEqual(split_records([row],scope)[0],[row])
        self.assertFalse(authority_matches(scope,"https://example.test/fake",row["title"],row["content"]))
        self.assertEqual(split_records([{**row,"content":"Unrelated generic terms"}],scope)[0],[])
        self.assertFalse(recording_matches(scope,row))

if __name__=="__main__":unittest.main()
