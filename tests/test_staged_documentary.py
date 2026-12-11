import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from staged_documentary import draft_sections, estimate_seconds, STAGES
from research import ResearchServiceError

class StagedDraftTests(unittest.TestCase):
    def test_exact_aliases_and_measured_words_not_model_duration(self):
        client=SimpleNamespace(_generate_json=Mock(return_value={"scenes":[{
            "title":"Specific record","duration":1800,
            "dialogue":[{"speaker":"karma","text":"This is the first record and these are the questions we still need to answer."}],
            "source_ids":["1"]}]}))
        source=SimpleNamespace(title="Record",publisher="Court",published_at="",url="https://example.org/record",content="Case record.")
        project=SimpleNamespace(case_info={"case_name":"Test case"},target_duration=1800)
        stages=[]
        result,gaps=draft_sections(client,project,"Use case records.",[source],stages.append)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]["source_urls"],[source.url])
        self.assertEqual(result[0]["duration"],estimate_seconds(result[0]["dialogue"]))
        self.assertLess(result[0]["duration"],10)
        self.assertTrue(any("do not pad" in g for g in gaps))
        self.assertEqual(client._generate_json.call_count,len(STAGES))
        self.assertTrue(stages)

    def test_unknown_source_cannot_be_assigned(self):
        client=SimpleNamespace(_generate_json=Mock(return_value={"scenes":[{
            "dialogue":[{"speaker":"karma","text":"This is not a source supported claim and must be rejected."}],"source_ids":["999"]}]}))
        source=SimpleNamespace(title="Record",publisher="",published_at="",url="https://example.org",content="Case record.")
        with self.assertRaises(ResearchServiceError):
            draft_sections(client,SimpleNamespace(case_info={}),"Test",[source])

    def test_failed_section_preserves_other_sections(self):
        source=SimpleNamespace(title="Record",publisher="",published_at="",url="https://example.org",content="Case record.")
        good={"scenes":[{"title":"Beat","source_ids":["1"],"dialogue":[{"speaker":"karma","text":"This particular record gives us several questions about what the documents actually show today."}]}]}
        client=SimpleNamespace(_generate_json=Mock(side_effect=[ResearchServiceError("repeat limit"),good]+[{"scenes":[]} for _ in range(len(STAGES)-2)]))
        result,gaps=draft_sections(client,SimpleNamespace(case_info={}),"Test",[source])
        self.assertEqual(len(result),1)
        self.assertTrue(any("repeat limit" in g for g in gaps))

    def test_compact_stops_repeated_timeouts(self):
        source=SimpleNamespace(title="Record",publisher="",published_at="",url="https://example.org",content="Case record.")
        client=SimpleNamespace(_generate_json=Mock(side_effect=ResearchServiceError("timed out")))
        with self.assertRaises(ResearchServiceError):
            draft_sections(client,SimpleNamespace(case_info={}),"Test",[source],compact=True)
        self.assertEqual(client._generate_json.call_count,2)

    def test_research_brief_routes_competing_passages_before_writing(self):
        from staged_documentary import research_brief
        common={"publisher":"Court","published_at":""}
        defense=SimpleNamespace(**common,title="Long record",url="https://example.org/defense",
            content="background "*400+"defense counsel filed a motion to suppress. "+"tail "*500)
        prosecution=SimpleNamespace(**common,title="Response",url="https://example.org/prosecution",
            content="background "*400+"government argues the motion should be denied. "+"tail "*500)
        rows,coverage=research_brief([defense,prosecution],"defense_perspective",excerpt_limit=180)
        self.assertEqual(coverage["defense"],"candidate_passage_found")
        self.assertEqual(coverage["prosecution"],"candidate_passage_found")
        self.assertEqual(coverage["law_and_rulings"],"not_found_in_retrieved_text")
        self.assertTrue(any("motion to suppress" in row["excerpt"] for row in rows))
        self.assertTrue(any("government argues" in row["excerpt"] for row in rows))
        by_url={s.url:s for s in (defense,prosecution)}
        for row in rows:
            a,b=row["retrieved_text_offsets"]
            self.assertEqual(row["excerpt"],by_url[row["url"]].content[a:b])
            self.assertFalse(row["verified"])
        import json
        client=SimpleNamespace(_generate_json=Mock(return_value={"scenes":[{"title":"Record",
            "source_ids":["1","2"],"dialogue":[{"speaker":"justice","text":"These records show the arguments that need a closer look before reaching a conclusion."}]}]}))
        scenes,_=draft_sections(client,SimpleNamespace(case_info={}),"Test",[defense,prosecution],
            stages=(("defense_perspective","Review both documented positions"),),compact=True)
        prompt=json.loads(client._generate_json.call_args.args[0][1]["content"])
        self.assertEqual(prompt["research_lane_coverage"]["prosecution"],"candidate_passage_found")
        self.assertFalse(scenes[0]["direction"]["research_handoff"]["verified"])

    def test_used_window_rotates_to_new_passage(self):
        from staged_documentary import research_brief
        source=SimpleNamespace(title="Record",publisher="Court",published_at="",
            url="https://example.org/record",content="A "*1200+"B "*1200+"C "*1200)
        first,_=research_brief([source],"case_breakdown",excerpt_limit=180)
        prior=[(source.url,*first[0]["retrieved_text_offsets"])]
        second,_=research_brief([source],"case_breakdown",excerpt_limit=180,prior_windows=prior)
        self.assertNotEqual(first[0]["retrieved_text_offsets"],second[0]["retrieved_text_offsets"])
        self.assertGreaterEqual(second[0]["retrieved_text_offsets"][0],first[0]["retrieved_text_offsets"][1])

    def test_compact_hook_retries_wrong_duration(self):
        short={"scenes":[{"title":"Hook","source_ids":["1"],"dialogue":[{"speaker":"karma","text":"This record presents a question about the decision and the evidence available to the committee."}]}]}
        long={"scenes":[{"title":"Hook","source_ids":["1"],"dialogue":[{"speaker":"karma","text":" ".join(["word"]*72)}]}]}
        source=SimpleNamespace(title="Record",publisher="Court",published_at="",
            url="https://example.org/record",content="A "*2000)
        client=SimpleNamespace(_generate_json=Mock(side_effect=[short,long]))
        scenes,gaps=draft_sections(client,SimpleNamespace(case_info={}),"Test",[source],
            stages=(("why_watch_hook","Write a source-bound hook"),),compact=True)
        self.assertEqual(client._generate_json.call_count,2)
        self.assertTrue(28<=scenes[0]["duration"]<=32)
        self.assertFalse(any("Opening hook needs" in g for g in gaps))

    def test_natural_callback_does_not_reject_new_analysis(self):
        from staged_documentary import repeated_sentence_keys,substantial_repetition,scene_similarity
        callback="The officer said the body camera was not recording that evening."
        earlier=[{"speaker":"anon","text":callback}]
        later=[{"speaker":"justice","text":callback+" The written policy establishes a separate requirement for recording. We need to compare the policy language with the available report before drawing conclusions."}]
        _,seen=repeated_sentence_keys(earlier)
        self.assertFalse(substantial_repetition(later,seen))
        self.assertFalse(scene_similarity(later[0]["text"],[callback]))
        self.assertTrue(substantial_repetition(earlier,seen))
        self.assertTrue(scene_similarity(callback,[later[0]["text"]]))

    def test_recycled_sentences_across_multiple_scenes_are_held(self):
        from staged_documentary import repeated_sentence_keys,substantial_repetition
        a="The report describes a witness returning to the station the next morning."
        b="The committee reviewed that account in a separate meeting with counsel."
        _,seen=repeated_sentence_keys([{"speaker":"anon","text":a},{"speaker":"justice","text":b}])
        repeated=[{"speaker":"karma","text":a+" "+b+" What changed?"}]
        self.assertTrue(substantial_repetition(repeated,seen))

    def test_invented_percentage_is_held(self):
        from staged_documentary import unsupported_percentages
        self.assertEqual(unsupported_percentages("In 37% of cases, the result changed.",[{"excerpt":"No statistical evidence here."}]),["37"])
        self.assertEqual(unsupported_percentages("37 percent of the participants responded.",[{"excerpt":"37% of the participants responded."}]),[])
        source=SimpleNamespace(title="Record",publisher="Court",published_at="",url="https://example.org/record",content="No statistical evidence here.")
        client=SimpleNamespace(_generate_json=Mock(return_value={"scenes":[{"title":"Fixture","source_ids":["1"],"dialogue":[{"speaker":"karma","text":"The record shows 37% of the participants responded to the question in this case."}]}]}))
        with self.assertRaises(ResearchServiceError):
            draft_sections(client,SimpleNamespace(case_info={}),"Test",[source],stages=(("evidence_exchange","Review record"),))


    def test_evidence_exchange_prefers_previously_unused_documents(self):
        from staged_documentary import research_brief
        a=SimpleNamespace(title="Record A",publisher="Court",published_at="",url="https://example.org/a",content="surveillance testimony and judgment. "*180)
        b=SimpleNamespace(title="Record B",publisher="Court",published_at="",url="https://example.org/b",content="surveillance testimony and judgment. "*180)
        rows,_=research_brief([a,b],"evidence_exchange",cap=1,excerpt_limit=180,prior_windows=[(a.url,0,180)])
        self.assertEqual(rows[0]["url"],b.url)
