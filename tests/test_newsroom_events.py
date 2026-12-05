import unittest
from newsroom_events import ingest_event, public_case

class NewsroomTests(unittest.TestCase):
    def event(self, kind="breaking"):
        return {"event_id":"event-1","kind":kind,"case_id":"case-1","source_url":"https://agency.example/release"}
    def test_dedup_and_interrupt(self):
        state = {}
        a = ingest_event(state,self.event())
        self.assertEqual(a["priority"],"interrupt")
        self.assertEqual(a,ingest_event(state,self.event()))
        self.assertEqual(len(state["events"]),1)
    def test_resolved_alert_holds_related_publications(self):
        case = {"case_id":"case-1","public_review":"approved","publication_items":[{"status":"published"},{"status":"scheduled"}]}
        state = {"cases":{"case-1":case}}
        ingest_event(state,self.event("resolved_alert"))
        self.assertIsNone(public_case(case))
        self.assertTrue(all(x["review_required"] for x in case["publication_items"]))
        self.assertEqual(case["publication_items"][0]["status"],"published")
    def test_public_projection_default_deny(self):
        self.assertIsNone(public_case({"case_id":"case-1"}))
        case = {"case_id":"case-1","public_review":"approved","public_title":"Case",
                "private_notes":"secret","sources":[{"url":"https://example.org","public_review":"approved","private_notes":"secret"},
                 {"url":"https://private.example","public_review":"unreviewed"}]}
        result = public_case(case)
        self.assertNotIn("private_notes",result)
        self.assertEqual(result["sources"],[{"url":"https://example.org"}])
