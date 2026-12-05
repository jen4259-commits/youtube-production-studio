import unittest
from datetime import datetime, timezone
from sponsor_inventory import eligible_ads, business_links

class SponsorTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026,12,5,tzinfo=timezone.utc)
        self.campaign = dict(campaign_id="one", review_status="approved", contract_status="active",
            payment_status="confirmed", placements=["home"], sponsor_name="Example sponsor",
            destination_url="https://example.org/", starts_at="2026-12-01T00:00:00+00:00",
            ends_at="2026-12-10T00:00:00+00:00")
    def test_reviewed_paid_placement(self):
        ads = eligible_ads({"enabled":True},{"view":"home"},[self.campaign],self.now)
        self.assertEqual(ads[0]["label"],"Sponsored")
    def test_unpaid_or_sensitive_suppressed(self):
        for context in ({"view":"home","breaking":True},{"view":"case_detail"}):
            self.assertFalse(eligible_ads({"enabled":True},context,[self.campaign],self.now))
        self.assertFalse(eligible_ads({"enabled":True},{"view":"home"},
            [{**self.campaign,"payment_status":"pending"}],self.now))
    def test_links_are_configured_not_invented(self):
        self.assertEqual(business_links({"enabled":True,"advertise_url":"https://example.org/apply"}),
            [{"label":"Advertise with JiN-Xd","url":"https://example.org/apply"}])
