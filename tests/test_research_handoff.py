import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from project_manager import Project
from source_research import EpisodeResearchResult, ResearchReport, ResearchSource
from research_handoff import preserve_result, load_result

class ResearchHandoffTests(unittest.TestCase):
    def test_saved_result_survives_project_switch_and_rejects_other_project(self):
        with TemporaryDirectory() as d:
            first = Project("first", str(Path(d)/"first"))
            first.save()
            second = Project("second", str(Path(d)/"second"))
            second.save()
            result = EpisodeResearchResult(ResearchReport("test", [ResearchSource("id","Court record","https://example.org/record",content="record")]), [{"title":"draft"}])
            saved = preserve_result(first.root,result)
            self.assertEqual(load_result(saved,first.root).scenes,result.scenes)
            self.assertEqual(load_result(saved,first.root).report.sources[0].content,"record")
            with self.assertRaises(ValueError):
                load_result(saved,second.root)
            self.assertNotEqual(saved,preserve_result(first.root,result))
