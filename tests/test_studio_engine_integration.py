"""Integration tests for the 600-rule (300 Core + 100 Cloud-5TB + 100 Retention + 100 CrUsH-3D) studio engine bridge."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from cloud_5tb_tier import (
    archive_and_reclaim_episode,
    cloud_tier_status,
    cloud_tool_env,
    ensure_cloud_5tb_layout,
    generate_contact_sheet,
    partition_episode_legal_state,
    pull_episode_for_production,
    resolve_tool,
    scrub_media_metadata,
    stage_colab_gpu_job,
    sync_specs_to_5tb,
    verify_colab_render,
)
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
    def test_600_rule_specs_and_implementation_tracker_are_complete(self):
        tracker = build_implementation_tracker(write_path=None)
        self.assertEqual(tracker["core_rules"], 300)
        self.assertEqual(tracker["cloud_enhancement_rules"], 100)
        self.assertEqual(tracker["retention_rules"], 100)
        self.assertEqual(tracker["crush3d_asset_rules"], 100)
        self.assertEqual(tracker["total_rules"], 600)
        rules = tracker["rules"]
        valid_statuses = {
            "IMPLEMENTED",
            "CONFIG_WIRED",
            "BLENDER_53_BUILTIN",
            "STUDIO_IMPLEMENTED",
            "5TB_STAGEABLE_FREE",
            "OPS_HUMAN_REQUIRED",
            "IN_PROGRESS",
            "PENDING",
        }
        for prefix in ("N", "L", "D", "C", "R", "A"):
            for i in range(1, 101):
                key = f"{prefix}{i:03d}"
                self.assertIn(key, rules)
                self.assertIn(rules[key]["status"], valid_statuses)
                self.assertTrue(rules[key]["implementation"])

        saved = build_implementation_tracker(write_path=TRACKER_PATH)
        self.assertTrue(TRACKER_PATH.is_file())
        self.assertEqual(saved["total_rules"], 600)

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
            warnings = audit["retention_lint"]["warnings"]
        self.assertTrue(any("Review opening pacing" in w for w in warnings))
        self.assertFalse(any("Zero-Throat-Clearing" in f for f in failures))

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

    def test_cloud_5tb_ephemeral_pull_legal_partition_sync_and_reclaim(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cloud_root = root / "JiNXd_Studio_5TB"
            ensure_cloud_5tb_layout(cloud_root)
            self.assertTrue((cloud_root / "Tools_And_Enhancements" / "bin").is_dir())
            self.assertTrue((cloud_root / "Case_Exhibits").is_dir())
            self.assertTrue((cloud_root / "Episode_Masters").is_dir())

            # Cloud tool path resolver finds tool stored in 5TB vault without local install
            fake_tool = cloud_root / "Tools_And_Enhancements" / "bin" / "cloud_custom_tool"
            fake_tool.write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
            fake_tool.chmod(0o755)
            resolved_tool = resolve_tool("cloud_custom_tool", cloud_root=cloud_root)
            self.assertIsNotNone(resolved_tool)
            self.assertEqual(Path(resolved_tool).resolve(), fake_tool.resolve())
            env = cloud_tool_env(base_env={}, cloud_root=cloud_root)
            self.assertIn(str(fake_tool.parent.name), env["PATH"])

            # Seed cloud episode with a mutable legal verdict field that must be quarantined on pull
            ep_dir = cloud_root / "Case_Exhibits" / "EP-207"
            ep_dir.mkdir(parents=True, exist_ok=True)
            (ep_dir / "exhibit.txt").write_text("Primary FOIA exhibit", encoding="utf-8")
            (ep_dir / "project.json").write_text(
                json.dumps(
                    {
                        "case_info": {
                            "episode": "EP-207",
                            "case_name": "Synthetic 5TB Pull",
                            "verdict": "stale_cached_verdict",
                            "charges": ["stale_charge"],
                        }
                    }
                ),
                encoding="utf-8",
            )

            pull_res = pull_episode_for_production("EP-207", root / "local_stage", cloud_root=cloud_root)
            self.assertEqual(pull_res["mutable_legal_ttl_sec"], 0)
            self.assertTrue(pull_res["requires_live_legal_refresh"])
            self.assertFalse(pull_res["publication_approved"])
            self.assertIn("case_info.verdict", pull_res["quarantined_legal_keys"])
            self.assertIn("case_info.charges", pull_res["quarantined_legal_keys"])

            staged_dir = Path(pull_res["ephemeral_staging_dir"])
            pulled_proj = json.loads((staged_dir / "project.json").read_text(encoding="utf-8"))
            self.assertNotIn("verdict", pulled_proj["case_info"])
            self.assertEqual(pulled_proj["fresh_legal_gate"]["mutable_legal_ttl_sec"], 0)

            sync_res = sync_specs_to_5tb(cloud_root=cloud_root)
            self.assertEqual(sync_res["status"], "SYNCED_TO_5TB")
            self.assertTrue((cloud_root / "Studio_Specs" / "CLOUD_100_ENHANCEMENTS_SPEC.json").is_file())
            self.assertTrue((cloud_root / "Studio_Specs" / "IMPLEMENTATION_TRACKER.json").is_file())

            # Archive finished artifacts SHA-256 verified to 5TB and reclaim ephemeral staging
            out_file = staged_dir / "EP-207_PRIVATE_MASTER.txt"
            out_file.write_text("master-output", encoding="utf-8")
            arch_res = archive_and_reclaim_episode(
                "EP-207",
                staged_dir,
                [out_file],
                cloud_root=cloud_root,
                reclaim_local=True,
            )
            self.assertTrue(arch_res["local_staging_reclaimed"])
            self.assertFalse(staged_dir.exists())
            self.assertFalse(arch_res["publication_approved"])
            self.assertTrue((cloud_root / "Episode_Masters" / "EP-207" / "EP-207_PRIVATE_MASTER.txt").is_file())

            # Fail-closed Colab queue + status probe
            job_path = stage_colab_gpu_job("EP-207", {"task": "blender_proxy"}, cloud_root=cloud_root)
            self.assertTrue(job_path.is_file())
            with mock.patch.dict(os.environ, {"JINXD_CLOUD_5TB_ROOT": str(cloud_root)}):
                st = cloud_tier_status(include_remote_quota=False)
                self.assertEqual(st["status"], "PASS")
                self.assertEqual(st["cloud_enhancement_rules"], 100)
                self.assertIn("cloud_custom_tool", st["cloud_tools"])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "Media tools required")
    def test_cloud_metadata_scrub_contact_sheet_and_fail_closed_colab_verify(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inp = root / "tagged.mp4"
            scrubbed = root / "scrubbed.mp4"
            sheet = root / "sheet.png"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=10:duration=2",
                    "-metadata", "artist=ConfidentialSource",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    str(inp),
                ],
                check=True,
            )
            res = scrub_media_metadata(inp, scrubbed)
            self.assertEqual(res["status"], "SCRUBBED")
            probe = json.loads(
                subprocess.run(
                    ["ffprobe", "-v", "error", "-show_entries", "format_tags", "-of", "json", str(scrubbed)],
                    capture_output=True, text=True, check=True,
                ).stdout
            )
            self.assertNotIn("artist", probe.get("format", {}).get("tags", {}))

            cs = generate_contact_sheet(scrubbed, sheet, cols=2, rows=2, tile_width=160)
            self.assertEqual(cs["status"], "CONTACT_SHEET_READY")
            self.assertTrue(sheet.is_file())

            receipt = root / "done.json"
            receipt.write_text(json.dumps({"output_media_path": str(scrubbed), "output_sha256": res["output_sha256"]}), encoding="utf-8")
            verified = verify_colab_render(receipt, min_bytes=100)
            self.assertEqual(verified["status"], "VERIFIED_MEDIA_AND_CHECKSUM")

            bad_receipt = root / "bad_done.json"
            bad_receipt.write_text(json.dumps({"output_media_path": str(scrubbed), "output_sha256": "0" * 64}), encoding="utf-8")
            with self.assertRaises(RuntimeError):
                verify_colab_render(bad_receipt, min_bytes=100)

    def test_viewer_retention_100_and_crush3d_assets_100_integrations(self):
        from crush3d_animation_100 import CORE_ACTIONS, CORE_CAMERA_ANGLES, CORE_SETS, stage_crush3d_vault_pack, status_summary as crush_summary
        from viewer_retention_100 import audit_script_retention, build_retention_ffmpeg_filters, status_summary as ret_summary

        self.assertEqual(ret_summary()["total_rules"], 100)
        self.assertEqual(crush_summary()["total_assets_and_plugins"], 100)
        self.assertGreaterEqual(len(CORE_CAMERA_ANGLES), 8)
        self.assertGreaterEqual(len(CORE_SETS), 7)
        self.assertGreaterEqual(len(CORE_ACTIONS), 8)

        good = audit_script_retention(
            "EP-205: Unsealed Camera Timestamps Contradict the Initial Filing",
            [
                {"duration_sec": 3.0, "text": "At 2:14 a.m., Camera 1 captured something unexpected."},
                {"duration_sec": 9.0, "text": "Notice the timeline gap across every filing."},
            ],
            chapters=["00:00 Hook", "01:00 Narrative", "04:00 Evidence", "09:00 Records", "15:00 Status"],
            has_next_ep_bridge=True,
            clear_hud_blur_radius=0,
        )
        self.assertTrue(good["passes_gate"])
        self.assertGreaterEqual(good["retention_score"], 90)

        bad = audit_script_retention(
            "He Was Sentenced to Life After Court",
            [
                {"duration_sec": 22.0, "text": "Thanks for watching today."},
                {"duration_sec": 8.0, "text": "Final chapter."},
            ],
            chapters=["00:00 Intro"],
            has_next_ep_bridge=False,
            clear_hud_blur_radius=12,
        )
        self.assertFalse(bad["passes_gate"])
        self.assertLess(bad["retention_score"], 75)

        filters = build_retention_ffmpeg_filters("master")
        self.assertIn("silenceremove", filters["audio_filter"])
        self.assertIn("hqdn3d", filters["video_filter"])

        with tempfile.TemporaryDirectory() as tmp:
            res = stage_crush3d_vault_pack(tmp)
            self.assertEqual(res["status"], "STAGED_IN_5TB")
            self.assertTrue(Path(res["setup_script"]).is_file())


if __name__ == "__main__":
    unittest.main()
