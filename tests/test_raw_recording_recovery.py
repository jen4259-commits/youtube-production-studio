"""Regression tests for raw publisher candidate recovery; no network/media needed."""
import unittest
from crushd_evidence_priority import category, media_leads, raw_recording_label, coverage


class RawRecordingTests(unittest.TestCase):
    def row(self, title, name="a"):
        return {"title": title, "url": "https://example.test/" + name}

    def test_explicit_raw_publisher_page_is_candidate_not_clearance(self):
        raw = self.row("Raw Video: 11-year-old defends home from burglar")
        self.assertTrue(raw_recording_label(raw["title"]))
        self.assertEqual(category(raw), "raw_recording")
        self.assertEqual(media_leads([raw]), [raw])
        result = coverage([raw], [])
        self.assertEqual(result["raw_recording"]["status"], "candidate_found")
        self.assertFalse(result["raw_recording"]["verified"])

    def test_uncut_interview_is_candidate(self):
        raw = self.row("Uncut interview with witness")
        self.assertTrue(raw_recording_label(raw["title"]))
        self.assertEqual(category(raw), "raw_recording")

    def test_edited_report_and_press_still_excluded(self):
        rows = [self.row("Raw video: press conference about bodycam", "p"),
                self.row("Raw video highlights: news report", "n"),
                self.row("Exclusive interview: commentary", "c"),
                self.row("Exclusive interview about the case", "e")]
        self.assertEqual(media_leads(rows), [])
        self.assertTrue(all(not raw_recording_label(row["title"]) for row in rows))

    def test_specific_recording_category_preserved(self):
        self.assertEqual(category(self.row("Raw body camera footage")), "bodycam")
        self.assertEqual(category(self.row("Recorded police interview")), "interview")
        self.assertEqual(category(self.row("Raw video of court hearing")), "court")


if __name__ == "__main__":
    unittest.main()
