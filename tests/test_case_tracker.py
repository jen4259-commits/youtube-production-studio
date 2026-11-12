import unittest

from case_tracker import parse_cases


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


if __name__ == "__main__":
    unittest.main()
