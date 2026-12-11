import unittest
from crushd_transcript_review import review_transcripts

class TranscriptReviewTests(unittest.TestCase):
    def test_repeat_is_flag_not_correction(self):
        cues=[{"start":1,"end":3,"text":"Do you know what crime she committed?"},
              {"start":5,"end":8,"text":"Do you know what crime she committed?"}]
        report=review_transcripts([{"path":"example.mp4","cues":cues}])
        self.assertEqual(len(report["sources"][0]["flags"]),1)
        self.assertEqual(report["sources"][0]["flags"][0]["start"],5)
        self.assertEqual(cues[1]["text"],cues[0]["text"])
        self.assertFalse(report["verbatim_quotations_verified"])
    def test_clean_text_still_unverified(self):
        report=review_transcripts([{"cues":[{"start":1,"end":2,"text":"One statement."}]}])
        self.assertEqual(report["sources"][0]["flags"],[])
        self.assertEqual(report["sources"][0]["review_status"],"machine_transcript_unverified")
        self.assertFalse(report["publication_approved"])
    def test_missing_transcript(self):
        self.assertEqual(review_transcripts([{}])["sources"][0]["review_status"],"no_transcript_available")
