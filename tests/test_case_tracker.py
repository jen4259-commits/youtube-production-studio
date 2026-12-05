import json
import os
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QHeaderView

from case_research import (
    CHECKLIST_ITEMS,
    build_case_research_instruction,
    build_case_research_query,
    build_episode_script,
    tracker_claims,
    tracker_lead_urls,
)
from case_tracker import CaseRecord, parse_cases
from case_tracker_ui import CLAIM_COLUMN_MAX_WIDTH, CaseTrackerPanel
from episode_blueprint import (
    build_episode_blueprint,
    build_master_tracker_blueprint,
    write_episode_blueprint,
    write_master_tracker_blueprint,
)
from project_manager import Project
from scripts.assemble_all_episodes_v10 import (
    build_parser,
    expand_media_roots,
    find_subtitle,
    main,
    validate_timeline,
    validate_episode,
)


class AssembleCommandTests(unittest.TestCase):
    def test_episode_format_validation(self):
        self.assertEqual(validate_episode("EP-01"), "EP-01")
        self.assertEqual(validate_episode("EP-100"), "EP-100")
        with self.assertRaises(ValueError):
            validate_episode("episode-one")
        with self.assertRaises(ValueError):
            validate_episode("EP-1")
        with self.assertRaises(ValueError):
            validate_episode("EP-1000")

    def test_actual_render_rejects_missing_timeline_sources(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            episode_dir = root / "EP-01"
            episode_dir.mkdir()
            (episode_dir / "precision_timeline.txt").write_text(
                "file '/missing/source.mp4'\n", encoding="utf-8"
            )
            code = main([
                "--ep", "EP-01",
                "--dir", str(root),
                "--host-media", str(root / "missing-host"),
                "--fix-black",
            ])
            self.assertEqual(code, 4)

    def test_timeline_validation_rejects_missing_source(self):
        with TemporaryDirectory() as temp_dir:
            timeline = Path(temp_dir) / "precision_timeline.txt"
            timeline.write_text("file 'missing.mp4'\n", encoding="utf-8")
            with self.assertRaises(FileNotFoundError):
                validate_timeline(timeline)

    def test_dry_run_does_not_create_episode_directory(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            code = main([
                "--ep", "EP-99",
                "--dir", str(root),
                "--dry-run",
                "--host-media", str(root / "HOST_MEDIA"),
            ])
            self.assertEqual(code, 0)
            self.assertFalse((root / "EP-99").exists())

    def test_actual_render_requires_nonempty_timeline(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            code = main([
                "--ep", "EP-01",
                "--dir", str(root),
                "--host-media", str(root / "HOST_MEDIA"),
                "--fix-black",
            ])
            self.assertEqual(code, 4)

    def test_repository_srt_is_discovered_for_episode(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            episode_dir = root / "EP-02"
            episode_dir.mkdir()
            srt = root / "data" / "episodes" / "EP-02" / "03_KARMA_CAPTIONS.srt"
            srt.parent.mkdir(parents=True)
            srt.write_text("1\n00:00:00,000 --> 00:00:01,000\nTest\n", encoding="utf-8")
            found = find_subtitle(episode_dir, root, "EP-02", None)
            self.assertEqual(found, srt.resolve())

    def test_parser_accepts_master_media_and_all_launcher_options(self):
        args = build_parser().parse_args([
            "--ep", "EP-01",
            "--dry-run",
            "--fix-black",
            "--dir", "/tmp/episodes",
            "--host-media", "/tmp/host",
            "--master-media", "/tmp/master",
        ])
        self.assertEqual(args.ep, "EP-01")
        self.assertTrue(args.dry_run)
        self.assertTrue(args.fix_black)
        self.assertEqual(args.episode_root, "/tmp/episodes")
        self.assertEqual(args.host_media, "/tmp/host")
        self.assertEqual(args.master_media, "/tmp/master")

    def test_media_roots_include_episode_master_and_host_media(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            episode = root / "EP-01"
            host = root / "HOST_MEDIA"
            master = root / "MASTER"
            (episode / "RAW_CLIPS").mkdir(parents=True)
            host.mkdir()
            (master / "EP-01" / "RAW_CLIPS").mkdir(parents=True)
            roots = expand_media_roots(episode, host, master)
            self.assertIn((episode / "RAW_CLIPS").resolve(), roots)
            self.assertIn(host.resolve(), roots)
            self.assertIn((master / "EP-01" / "RAW_CLIPS").resolve(), roots)


class ProjectModelTests(unittest.TestCase):
    def test_timeline_rejects_negative_start_and_zero_duration(self):
        with TemporaryDirectory() as temp_dir:
            project = Project("episode", temp_dir)
            asset_path = Path(temp_dir) / "source.mp4"
            asset_path.write_bytes(b"test")
            asset = project.add_asset("video", str(asset_path))

            with self.assertRaisesRegex(ValueError, "start"):
                project.add_timeline_item(asset["id"], -1, 5)
            with self.assertRaisesRegex(ValueError, "duration"):
                project.add_timeline_item(asset["id"], 0, 0)

    def test_project_save_is_atomic_and_reloadable(self):
        with TemporaryDirectory() as temp_dir:
            project = Project("episode", temp_dir)
            project.script = "Approved draft"
            project.save()

            loaded = Project.load(temp_dir)

            self.assertEqual(loaded.name, "episode")
            self.assertEqual(loaded.script, "Approved draft")
            self.assertFalse((Path(temp_dir) / ".project.json.tmp").exists())

    def test_timeline_rejects_nan_and_infinite_numbers(self):
        with TemporaryDirectory() as temp_dir:
            project = Project("episode", temp_dir)
            asset_path = Path(temp_dir) / "source.mp4"
            asset_path.write_bytes(b"test")
            asset = project.add_asset("video", str(asset_path))

            with self.assertRaisesRegex(ValueError, "finite"):
                project.add_timeline_item(asset["id"], float("nan"), 5)
            with self.assertRaisesRegex(ValueError, "finite"):
                project.add_timeline_item(asset["id"], 0, float("inf"))


class ParseCasesTests(unittest.TestCase):
    def test_finds_header_after_title_rows_and_parses_fields(self):
        csv_text = '''Tracker title,,,,,,,,,\nDescription,,,,,,,,,\nCase ID,Case Name,Category,Jurisdiction,Primary Footage Type,Raw Video / Court Cam Links,Paper Trail & FOIA Document Links,Key Plot Twist / Contradiction,Host Narration Setup Angle,Production Status\nCASE-01,Example case,Category A,Somewhere,Bodycam,Video lead,Records lead,Unverified claim,Narration angle,In production\n'''
        cases = parse_cases(csv_text)
        self.assertEqual(len(cases), 1)
        self.assertEqual(cases[0].case_id, "CASE-01")
        self.assertEqual(cases[0].name, "Example case")
        self.assertEqual(cases[0].footage_leads, "Video lead")
        self.assertEqual(cases[0].plot_twist, "Unverified claim")

    def test_requires_case_columns(self):
        with self.assertRaisesRegex(ValueError, "Case ID"):
            parse_cases("Title\nName,Category\nExample,Other\n")


class CaseResearchWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.case = CaseRecord(
            case_id="CASE-01",
            name="Example matter",
            jurisdiction="Example County",
            category="Court proceeding",
            footage_leads="A video link label",
            records_leads="A records link label",
            plot_twist="A claim to verify",
        )

    def test_all_tracker_claims_start_unverified(self):
        claims = tracker_claims(self.case)
        self.assertTrue(claims)
        self.assertTrue(all(claim["status"] == "unverified" for claim in claims))
        self.assertTrue(all(not claim["source"] for claim in claims))
        self.assertIn("Plot twist / contradiction", [claim["field"] for claim in claims])

    def test_import_script_has_curated_intro_outro_and_guardrails(self):
        script = build_episode_script(self.case)
        self.assertIn("CURATED INTRO", script)
        self.assertIn("CURATED OUTRO", script)
        self.assertIn("UNVERIFIED", script)
        self.assertIn("A claim to verify", script)
        self.assertIn("primary sources", script)

    def test_research_brief_searches_case_identity_and_keeps_tracker_leads_unverified(self):
        query = build_case_research_query(self.case)
        instruction = build_case_research_instruction(self.case)

        self.assertIn("CASE-01", query)
        self.assertIn("Example matter", query)
        self.assertIn("Example County", query)
        self.assertIn("court records appeal sentencing", query)
        self.assertIn("approximately 30-minute", instruction)
        self.assertIn("Treat every tracker field and lead as unverified", instruction)
        self.assertIn("appeal status", instruction)
        self.assertIn("reuse rights", instruction)
        self.assertNotIn("A claim to verify", instruction)

    def test_tracker_lead_urls_are_deduplicated_and_labeled_without_fetching(self):
        case = CaseRecord(
            case_id="CASE-02",
            name="Linked case",
            footage_leads="Video: https://media.example/video",
            records_leads=(
                "Doc: https://records.example/doc, duplicate https://records.example/doc."
            ),
        )

        self.assertEqual(
            tracker_lead_urls(case),
            [
                ("https://media.example/video", "Footage / court-cam lead"),
                ("https://records.example/doc", "Paper-trail / FOIA lead"),
            ],
        )

    def test_fact_check_checklist_is_defined(self):
        self.assertGreaterEqual(len(CHECKLIST_ITEMS), 5)
        self.assertIn("rights", [item_id for item_id, _ in CHECKLIST_ITEMS])


    def test_blueprint_contains_rights_aware_production_sections(self):
        blueprint = build_episode_blueprint(self.case)

        for section in (
            "Source and rights ledger",
            "Timestamped scene and clip plan",
            "Three-host narration cues",
            "Content warnings and platform review",
            "Local render and caption settings",
            "Cleanup and release checklist",
        ):
            self.assertIn(section, blueprint)
        self.assertIn("A video link label", blueprint)
        self.assertIn("RESEARCH DRAFT", blueprint)
        self.assertIn("Never delete original source files", blueprint)
        self.assertIn("does not publish or upload", blueprint)

    def test_blueprint_writer_creates_project_local_markdown(self):
        with TemporaryDirectory() as temp_dir:
            path = write_episode_blueprint(self.case, Path(temp_dir) / "episode_blueprint.md")

            self.assertTrue(path.is_file())
            self.assertEqual(path.read_text(encoding="utf-8"), build_episode_blueprint(self.case))

    def test_master_tracker_blueprint_keeps_claims_unverified_and_ignores_download_command(self):
        record = {
            "Episode_ID": "EP-01",
            "Case_Name_And_Title": "Sample matter",
            "Volume": "Vol 1",
            "Jurisdiction_And_Docket": "Sample County (Case 123)",
            "Official_Narrative_Claim": "Tracker narrative",
            "Video_Or_Forensic_Contradiction": "Tracker contradiction",
            "Verified_Legal_Outcome": "Tracker outcome",
            "Primary_Video_Source": "Watch Video",
            "Primary_Docket_Or_Report_Source": "View Report",
            "One_Click_yt_dlp_Command": 'yt-dlp "https://www.youtube.com/watch?v=example"',
            "Viewer_Advisories": "Review content warning",
            "Netflix_Render_Specifications": "4K request",
        }

        blueprint = build_master_tracker_blueprint(record)

        self.assertIn("Status: RESEARCH DRAFT", blueprint)
        self.assertIn("Tracker contradiction", blueprint)
        self.assertIn("<https://www.youtube.com/watch?v=example>", blueprint)
        self.assertIn("RIGHTS NOT REVIEWED", blueprint)
        self.assertIn("one-click downloader command was not included or executed", blueprint)
        self.assertNotIn("yt-dlp", blueprint)
        self.assertIn("No Netflix-grade or 4K capability is implied", blueprint)

    def test_master_tracker_writer_refuses_to_overwrite(self):
        with TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "episode_blueprint.md"
            path.write_text("Existing draft", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                write_master_tracker_blueprint({"Episode_ID": "EP-01", "Case_Name_And_Title": "Example"}, path)
            self.assertEqual(path.read_text(encoding="utf-8"), "Existing draft")


class CaseTrackerPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp_dir = TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.case = CaseRecord(
            case_id="CASE-UI-01",
            name="Example matter",
            plot_twist="An unverified claim to review",
        )

    def make_panel(self, case=None):
        case = case or self.case
        panel = CaseTrackerPanel()
        panel.cases = [case]
        panel.case_picker.addItem(f"{case.case_id} — {case.name}")
        panel.set_project(self.temp_dir.name, case)
        self.addCleanup(panel.close)
        return panel

    @staticmethod
    def claim_row(panel, claim_id="plot_twist"):
        return next(
            row
            for row in range(panel.claim_table.rowCount())
            if panel.claim_table.item(row, 0).data(Qt.ItemDataRole.UserRole) == claim_id
        )

    def verify_plot_twist(self, panel):
        row = self.claim_row(panel)
        panel.claim_table.item(row, 2).setText("https://court.example/record")
        panel.claim_table.setCurrentCell(row, 0)
        panel.verify_selected_claim()
        return row

    def test_replacing_citation_resets_and_persists_verification(self):
        panel = self.make_panel()
        row = self.verify_plot_twist(panel)
        self.assertEqual(panel.claim_table.item(row, 1).text(), "VERIFIED")

        panel.claim_table.item(row, 2).setText("https://court.example/updated-record")

        self.assertEqual(panel.claim_table.item(row, 1).text(), "UNVERIFIED")
        saved = json.loads(
            (Path(self.temp_dir.name) / "research_status.json").read_text(encoding="utf-8")
        )
        self.assertFalse(saved["claims"]["plot_twist"]["verified"])
        self.assertEqual(
            saved["claims"]["plot_twist"]["source"],
            "https://court.example/updated-record",
        )

    def test_changed_claim_text_resets_and_persists_verification(self):
        panel = self.make_panel()
        row = self.verify_plot_twist(panel)
        self.assertEqual(panel.claim_table.item(row, 1).text(), "VERIFIED")

        updated_case = replace(self.case, plot_twist="The wording has changed")
        panel.cases[0] = updated_case
        panel.set_project(self.temp_dir.name, updated_case)

        row = self.claim_row(panel)
        self.assertEqual(panel.claim_table.item(row, 1).text(), "UNVERIFIED")
        saved = json.loads(
            (Path(self.temp_dir.name) / "research_status.json").read_text(encoding="utf-8")
        )
        self.assertFalse(saved["claims"]["plot_twist"]["verified"])
        self.assertEqual(
            saved["claims"]["plot_twist"]["claim_text"],
            "The wording has changed",
        )

    def test_legacy_verified_claim_without_text_snapshot_is_reset(self):
        state_path = Path(self.temp_dir.name) / "research_status.json"
        state_path.write_text(
            json.dumps({
                "case_id": self.case.case_id,
                "checklist": {},
                "claims": {
                    "plot_twist": {
                        "verified": True,
                        "source": "https://court.example/record",
                    },
                },
            }),
            encoding="utf-8",
        )

        panel = self.make_panel()
        row = self.claim_row(panel)

        self.assertEqual(panel.claim_table.item(row, 1).text(), "UNVERIFIED")
        saved = json.loads(state_path.read_text(encoding="utf-8"))
        self.assertFalse(saved["claims"]["plot_twist"]["verified"])

    def test_claim_column_is_bounded_and_wraps_at_narrow_panel_width(self):
        long_case = replace(self.case, plot_twist=("Long claim wording " * 40).strip())
        panel = self.make_panel(long_case)
        panel.resize(840, 700)
        panel.show()
        self.app.processEvents()

        table = panel.claim_table
        header = table.horizontalHeader()
        row = self.claim_row(panel)
        self.assertEqual(header.sectionResizeMode(0), QHeaderView.ResizeMode.Interactive)
        self.assertLessEqual(header.maximumSectionSize(), CLAIM_COLUMN_MAX_WIDTH)
        self.assertLessEqual(table.columnWidth(0), CLAIM_COLUMN_MAX_WIDTH)
        self.assertTrue(table.wordWrap())
        self.assertGreaterEqual(table.columnWidth(2), 200)
        citation_column_end = (
            table.columnViewportPosition(2) + table.columnWidth(2)
        )
        self.assertLessEqual(citation_column_end, table.viewport().width())
        self.assertGreater(table.rowHeight(row), table.verticalHeader().defaultSectionSize())


if __name__ == "__main__":
    unittest.main()
