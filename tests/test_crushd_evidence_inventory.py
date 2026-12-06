import unittest
from crushd_evidence_inventory import inventory,video_id,filename_hint

class InventoryTests(unittest.TestCase):
    def test_same_upload_different_bytes(self):
        rows=[{"path":"04_booking_cctv_full_1iuuyg94-yI.mp4","sha256":"a"},
              {"url":"https://www.youtube.com/watch?v=1iuuyg94-yI","sha256":"b"}]
        result=inventory(rows)
        self.assertEqual(result["possible_same_upload_groups"][0]["recording_ids"],[1,2])
        self.assertEqual(result["exact_hash_groups"],[])
        self.assertEqual(result["recordings"][0]["provenance_status"],"missing_source_url")
        self.assertFalse(result["publication_approved"])
    def test_exact_hash_stays_review_only(self):
        result=inventory([{"sha256":"a"},{"sha256":"a"}])
        self.assertEqual(result["exact_hash_groups"][0]["recording_ids"],[1,2])
        self.assertTrue(result["recordings"][0]["rights_review_required"])
    def test_untrusted_host_not_video_id(self):
        self.assertIsNone(video_id("https://youtube.com.example.org/watch?v=1iuuyg94-yI"))
        self.assertEqual(video_id("https://youtu.be/1iuuyg94-yI"),"1iuuyg94-yI")
        self.assertIsNone(filename_hint("abc.mp4"))
