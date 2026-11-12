import unittest

from case_research import CHECKLIST_ITEMS, build_episode_script, tracker_claims
from case_tracker import CaseRecord, parse_cases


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

    def test_fact_check_checklist_is_defined(self):
        self.assertGreaterEqual(len(CHECKLIST_ITEMS), 5)
        self.assertIn("rights", [item_id for item_id, _ in CHECKLIST_ITEMS])


if __name__ == "__main__":
    unittest.main()
