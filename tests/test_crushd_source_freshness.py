import unittest
from types import SimpleNamespace
from crushd_source_freshness import capture,refresh,text_hash,now

class FreshnessTests(unittest.TestCase):
    def snapshot(self):
        return capture("Example", [{"url":"https://example.test/order","title":"Order",
                    "content":"Original order","fetched_at":now(),
                    "content_sha256":text_hash("Original order")}])
    def test_changed_text_holds(self):
        def fetch(url,force=False):
            self.assertTrue(force)
            return SimpleNamespace(content="New order",fetched_at=now())
        result=refresh(self.snapshot(),fetch)
        self.assertEqual(result["status"],"hold_or_recheck")
        self.assertEqual(result["records"][0]["status"],"changed")
        self.assertFalse(result["publication_approved"])
    def test_success_is_not_legal_verification(self):
        result=refresh(self.snapshot(),lambda url,force:SimpleNamespace(content="Original  order",fetched_at=now()))
        self.assertEqual(result["status"],"retrieved_text_unchanged")
        self.assertFalse(result["case_status_verified"])
    def test_outage_and_empty_coverage_hold(self):
        def unavailable(url,force):
            raise OSError("offline")
        self.assertEqual(refresh(self.snapshot(),unavailable)["status"],"hold_or_recheck")
        self.assertEqual(refresh(capture("Example",[]),unavailable)["status"],"hold_or_recheck")
    def test_old_timestamp_holds(self):
        result=refresh(self.snapshot(),lambda url,force:SimpleNamespace(content="Original order",fetched_at="2020-01-01T00:00:00+00:00"))
        self.assertEqual(result["records"][0]["status"],"unavailable")

if __name__=="__main__":
    unittest.main()
