"""Integration tests for the 300-rule Fortune 500 + Law&Crime + Netflix Studio Engine bridge."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from crushd_script_gate import checkpoint as script_checkpoint
from project_manager import Project
from studio_engine_bridge import (
    ENGINE_DIR,
    PLUGINS_DIR,
    TRACKER_PATH,
    _load_module,
    audit_project_pre_tts,
    build_implementation_tracker,
    master_episode_video,
    package_finishing_artifacts,
)


class StudioEngineIntegrationTests(unittest.TestCase):
    def test_300_rule_specs_and_implementation_tracker_are_complete(self):
        tracker = build_implementation_tracker(write_path=None)
        self.assertEqual(tracker["total_rules"], 300)
        rules = tracker["rules"]
        for prefix in ("N", "L", "D"):
            for i in range(1, 101):
                key = f"{prefix}{i:03d}"
                self.assertIn(key, rules)
                self.assertIn(
                    rules[key]["status"],
                    {"IMPLEMENTED", "OPS_HUMAN_REQUIRED", "IN_PROGRESS", "PENDING"},
                )
                self.assertTrue(rules[key]["implementation"])

        self.assertTrue(TRACKER_PATH.is_file())
        saved = json.loads(TRACKER_PATH.read_text(encoding="utf-8"))
        self.assertEqual(saved["total_rules"], 300)

    def test_legal_integrity_reports_clear_hud_and_merged_90c396d_commit(self):
        legal_mod = _load_module(
            "jinxd_nse_legal_depts",
            PLUGINS_DIR / "plugin_legal_integrity_and_departments.py",
        )
        res = legal_mod.run_legal_and_department_audit(
            (
                "KARMA: Every story has another side. "
                "JUSTICE: According to the court filing, defense counsel filed a Fourth Amendment motion to suppress; "
                "prosecutors argue probable cause, and the court found disputed testimony. "
                "ANON: Under dispatch protocol, alleged timelines require verification."
            ),
            "EP-23",
            ENGINE_DIR / "studio_config.json",
        )
        self.assertEqual(res["status"], "PASS")
        self.assertEqual(res["legal_integrity_lanes_count"], 14)
        self.assertEqual(res["clear_hud_visual_compliance"]["status"], "PASS")
        self.assertEqual(res["clear_hud_visual_compliance"]["blur_radius"], 0)
        self.assertTrue(res["ecosystem_bridge"]["commit_90c396d_present_locally"])

    def test_pre_tts_audit_and_script_gate_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = Project("EP-TEST", str(root / "proj"))
            project.case_info.update(
                episode="EP-23",
                case_name="Synthetic Record Check",
                private_review_only=True,
                publication_hold=True,
            )
            src = project.add_source("Court Filing", "https://example.invalid/docket")
            project.add_scene(
                "Cold Open & Analysis",
                12,
                dialogue=[
                    {"speaker": "karma", "text": "At 2:14 a.m., dispatch logs conflict with the report."},
                    {"speaker": "justice", "text": "According to court filings, prosecutors argue probable cause while defense counsel challenges the warrant."},
                    {"speaker": "anon", "text": "Dispatch protocol requires bodycam timestamps to match written logs. Every story has another side."},
                ],
                source_ids=[src["id"]],
                section_type="why_watch_hook",
            )
            project.save()

            work = root / "work"
            work.mkdir()
            audit = audit_project_pre_tts(project, work_dir=work, strict_runtime=False)
            self.assertEqual(audit["status"], "PASS")
            self.assertTrue(audit["clear_hud_locked"])
            self.assertFalse(audit["publication_approved"])
            self.assertFalse(audit["editorial_clearance"])
            self.assertTrue((work / "fortune500_script_audit.json").is_file())
            self.assertTrue((work / "BUILD_RECEIPT.json").is_file())

            gate_work = root / "gate_work"
            gate_work.mkdir()
            gate = script_checkpoint(project, gate_work)
            self.assertEqual(gate["status"], "held")
            self.assertEqual(gate["fortune500_audit"]["status"], "PASS")
            self.assertTrue(gate["fortune500_audit"]["clear_hud_locked"])
            self.assertFalse(gate["publication_approved"])

    def test_pre_tts_audit_flags_pii_and_unhedged_guilt(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Project("EP-BAD", str(Path(tmp) / "proj"))
            project.case_info.update(episode="EP-99", case_name="Bad Draft")
            project.add_scene(
                "Unsafe",
                10,
                dialogue=[
                    {"speaker": "karma", "text": "Hey guys, he is guilty of murder and call 555-123-4567."},
                ],
            )
            audit = audit_project_pre_tts(project, strict_runtime=False)
            self.assertEqual(audit["status"], "REVIEW_REQUIRED")
            failures = audit["retention_lint"]["failures"]
            self.assertTrue(any("PII" in f for f in failures))
            self.assertTrue(any("Unhedged legal" in f for f in failures))
            self.assertTrue(any("Zero-Throat-Clearing" in f for f in failures))

    def test_finishing_package_generates_ass_chapters_plan_and_fts5(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = Project("EP-FIN", str(root / "proj"))
            project.case_info.update(episode="EP-23", case_name="Synthetic Finishing")
            project.add_scene(
                "Act 1",
                10,
                dialogue=[
                    {"speaker": "karma", "text": "According to the docket, Anan reviewed the bodycam log for Jynxed."}
                ],
            )
            srt = root / "captions.srt"
            srt.write_text(
                "1\n00:00:00,000 --> 00:00:04,000\nAnan reviewed the JiN-Xd court filing.\n\n"
                "2\n00:00:05,000 --> 00:00:09,000\nDispatch audio says he could not breathe.\n\n",
                encoding="utf-8",
            )
            pkg = package_finishing_artifacts(project, srt, root / "finishing_out")
            self.assertEqual(pkg["status"], "packaged_pending_independent_review")
            self.assertFalse(pkg["publication_approved"])
            self.assertFalse(pkg["editorial_clearance"])
            self.assertTrue(pkg["clear_hud_locked"])
            ass_path = Path(pkg["caption_qc"]["outputs"]["styled_ass"])
            self.assertTrue(ass_path.is_file())
            ass_text = ass_path.read_text(encoding="utf-8")
            self.assertIn("Anon reviewed the JiN-Xd", ass_text)
            self.assertTrue(Path(pkg["youtube_chapters_seo"]["output_json"]).is_file())
            self.assertTrue(Path(pkg["million_dollar_stack"]["programmatic_plan_path"]).is_file())
            self.assertTrue(Path(pkg["million_dollar_stack"]["blender_template_path"]).is_file())
            self.assertTrue(Path(pkg["million_dollar_stack"]["fts5_transcript_index"]["db_path"]).is_file())
            self.assertTrue(Path(pkg["build_receipt_path"]).is_file())

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "Media tools required")
    def test_netflix_clear_hud_mastering_and_photon_qc(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inp = root / "in.mp4"
            out = root / "master.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30:duration=2",
                    "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=2",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "128k",
                    str(inp),
                ],
                check=True,
            )
            res = master_episode_video(inp, out, work_dir=root / "cache", proxy=True)
            self.assertEqual(res["status"], "SHIP_READY")
            self.assertFalse(res["publication_approved"])
            self.assertEqual(res["hud_mode"], "clear_hud_zero_blur_12pct_tint_30pct_hairline")
            self.assertEqual(res["qc"]["status"], "PASS")
            self.assertTrue(out.is_file())
            self.assertTrue(Path(res["artifacts"]["master_ship_manifest"]).is_file())
            self.assertTrue(Path(res["artifacts"]["imf_video_stem"]).is_file())
            self.assertTrue(Path(res["artifacts"]["podcast_mp3_stem"]).is_file())

    def test_diamond_cli_studio_audit_and_local_runners_import(self):
        import crushd_recover_director_queue
        import studio_runner

        self.assertTrue(callable(crushd_recover_director_queue.recover))
        self.assertTrue(callable(studio_runner.status))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = Project("EP-CLI", str(root / "proj"))
            project.case_info.update(episode="EP-23", case_name="CLI Audit Test")
            src = project.add_source("Docket", "https://example.invalid/doc")
            project.add_scene(
                "Hook",
                10,
                dialogue=[
                    {"speaker": "karma", "text": "According to the docket, timestamps conflict."},
                    {"speaker": "justice", "text": "Defense counsel argues the statute bars admission."},
                    {"speaker": "anon", "text": "Dispatch protocol requires bodycam verification."},
                ],
                source_ids=[src["id"]],
            )
            project.save()

            proc = subprocess.run(
                [sys.executable, "diamond_cli.py", "studio-audit", str(project.root)],
                cwd=str(Path(__file__).resolve().parent.parent),
                capture_output=True,
                text=True,
                check=True,
            )
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["status"], "PASS")
            self.assertFalse(payload["publication_approved"])


if __name__ == "__main__":
    unittest.main()
