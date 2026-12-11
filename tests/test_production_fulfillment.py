import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from project_manager import Project
from production_fulfillment import inspect_project, runtime_floor, voice_parts, apply_manifest

class FulfillmentTests(unittest.TestCase):
    def test_short_draft_blocked_and_urgent_exception_not_asset_exception(self):
        with TemporaryDirectory() as d:
            p = Project("test", d)
            p.add_scene("Test", 120, dialogue=[{"speaker":"karma","text":"Test."}])
            p.build_scene_timeline()
            result = inspect_project(p)
            self.assertEqual(result["status"], "draft_incomplete")
            self.assertEqual(len(result["scenes"][0]["missing_voice_parts"]), 1)
            p.case_info.update(urgent_short_report_approved=True, urgent_short_report_reason="Verified urgent public interest")
            self.assertEqual(runtime_floor(p), 0)
            self.assertTrue(inspect_project(p)["preview_blockers"])

    def test_flexible_private_cut_keeps_all_other_gates(self):
        with TemporaryDirectory() as d:
            p = Project("test", d)
            p.add_scene("Test", 120, dialogue=[{"speaker":"karma","text":"Test."}])
            p.build_scene_timeline()
            p.case_info.update(private_review_only=True, publication_hold=True)
            self.assertEqual(runtime_floor(p), 0)
            r=inspect_project(p)
            self.assertFalse(any("planned minutes" in b for b in r["preview_blockers"]))
            self.assertIn("Cleared scene visuals missing.",r["preview_blockers"])
            self.assertIn("Exact approved host narration missing.",r["preview_blockers"])
            self.assertIn("Newsroom hold active.",r["release_blockers"])
            p.case_info["publication_hold"]=False
            self.assertEqual(runtime_floor(p),1800)

    def test_manifest_refuses_wrong_script(self):
        with TemporaryDirectory() as d:
            p = Project("test", d)
            p.add_scene("Test", 120, dialogue=[{"speaker":"karma","text":"Test."}])
            key = next(iter(voice_parts(p)))
            with self.assertRaises(ValueError):
                apply_manifest(p, {"approved":True,"voices":[{"scene_id":key[0],"turn":1,"part":1,"speaker":"karma",
                    "script_sha256":"wrong","approved_voice":True,"rights_status":"owned","path":"missing.wav"}]}, d)

    def test_model_auto_is_local(self):
        from research import create_ai_client, OllamaClient
        self.assertIsInstance(create_ai_client("auto"), OllamaClient)
