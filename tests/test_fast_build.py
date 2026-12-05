import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from project_manager import Project
from legacy_production_bridge import fast_discovery, fast_draft, build

class FastBuildTests(unittest.TestCase):
    def test_source_limit_and_title_filter(self):
        with TemporaryDirectory() as d:
            p=Project("case",d)
            p.case_info["case_name"]="Example Person"
            agent=Mock()
            agent.v133_find_source_leads.return_value=[
                {"url":"https://example.org/wrong","title":"Unrelated case"},
                *[{"url":f"https://example.org/{i}","title":"Example Person hearing"} for i in range(5)]]
            leads,records=fast_discovery(p,agent,Mock(),lambda _:None)
            self.assertEqual(len(leads),3)
            self.assertNotIn("https://example.org/wrong",[r["url"] for r in leads])
            self.assertTrue(all(not r["rights_reviewed"] for r in leads))
            self.assertEqual(agent.v133_find_source_leads.call_count,1)

    def test_fresh_fast_project_reports_preflight_failure(self):
        with TemporaryDirectory() as d:
            p=Project("case",d)
            p.case_info.update(case_name="Example Person",production_mode="fast")
            p.save()
            with patch("legacy_production_bridge.preflight",side_effect=FileNotFoundError("missing runtime")):
                report=build(p.root,lambda _:None)
            self.assertEqual(report["production_mode"],"fast")
            self.assertEqual(report["status"],"incomplete")
            self.assertTrue(Path(report["report_path"]).exists())

    def test_existing_draft_is_preserved(self):
        with TemporaryDirectory() as d:
            p=Project("case",d)
            p.add_scene("Original",10,dialogue=[{"speaker":"karma","text":"Original script."}])
            self.assertEqual(fast_draft(p,[],lambda _:None,client=Mock()),[])
            self.assertEqual(p.scenes[0]["title"],"Original")

    def test_single_transcript_binding_without_model_source_ids(self):
        from types import SimpleNamespace
        with TemporaryDirectory() as d:
            p=Project("case",d)
            first=p.add_source("Candidate A","https://example.org/a")
            p.add_source("Candidate B","https://example.org/b")
            a=SimpleNamespace(source_type="machine_transcript",content="Actual transcript A",url="https://example.org/a",title="Candidate A")
            b=SimpleNamespace(source_type="machine_transcript",content="Unrelated transcript B",url="https://example.org/b",title="Candidate B")
            client=Mock()
            client._generate_json.return_value={"scenes":[{"title":"Candidate account","text":"This recording presents an account that needs careful review before any conclusion about the incident."}]}
            gaps=fast_draft(p,[a,b],lambda _:None,client=client)
            self.assertEqual(p.scenes[0]["source_ids"],[first["id"]])
            self.assertNotIn("Unrelated transcript B",str(client._generate_json.call_args))
            self.assertEqual(client._generate_json.call_count,1)
            self.assertTrue(any("excluded" in gap for gap in gaps))

    def test_model_cannot_override_source_binding(self):
        from types import SimpleNamespace
        with TemporaryDirectory() as d:
            p=Project("case",d)
            p.add_source("Candidate","https://example.org/a")
            a=SimpleNamespace(source_type="machine_transcript",content="Transcript",url="https://example.org/a",title="Candidate")
            client=Mock()
            client._generate_json.return_value={"scenes":[{"title":"Candidate account","text":"This recording presents an account that needs careful review before any conclusion about the incident.","source_ids":["999"]}]}
            with self.assertRaisesRegex(ValueError,"no valid"):
                fast_draft(p,[a],lambda _:None,client=client)
            self.assertFalse(p.scenes)
