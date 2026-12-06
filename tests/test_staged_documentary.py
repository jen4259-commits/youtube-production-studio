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
