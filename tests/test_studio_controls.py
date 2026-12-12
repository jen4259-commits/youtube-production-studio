import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from netflix_studio_engine.studio_controls import (
    dependency_order, zero_cost, preflight, aggregate_analytics, organic_link,
    open_ledger, catalog_draft, correspondence_draft, set_consent, opted_in,
)
from netflix_studio_engine.enterprise_foundation import DEPARTMENTS, DEPENDENCIES

class StudioControlTests(unittest.TestCase):
    def test_all_departments_topologically_ordered(self):
        order=dependency_order()
        self.assertEqual(set(order),set(DEPARTMENTS))
        self.assertEqual(len(order),len(set(order)))
        for key,deps in DEPENDENCIES.items():
            for dep in deps:
                self.assertLess(order.index(dep),order.index(key))
        self.assertFalse(preflight()["publication_authorized"])
        self.assertFalse(preflight()["cloud_compute_verified"])
    def test_cycle_fails(self):
        with patch.dict(DEPENDENCIES,{"investigation":("legal",)}):
            with self.assertRaises(ValueError):
                dependency_order()
    def test_zero_cost_requires_all_conditions(self):
        valid=dict(paid_credits=0,price_cents=0,license_cleared=True,runtime_available=True)
        self.assertTrue(zero_cost(**valid))
        for k,v in [("paid_credits",1),("price_cents",1),("paid_credits",False),
                    ("license_cleared",False),("runtime_available",False),("price_cents",-1)]:
            self.assertFalse(zero_cost(**{**valid,k:v}))
    def test_aggregate_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"metrics.csv"
            p.write_text("episode,views,watch_minutes\nA,2,8\nA,3,12\n")
            self.assertEqual(aggregate_analytics(p)["A"]["average_minutes"],4)
            p.write_text("episode,views,watch_minutes,email\nA,2,8,a@example.org\n")
            with self.assertRaises(ValueError): aggregate_analytics(p)
            p.write_text("episode,views,watch_minutes\nA,2,NaN\n")
            with self.assertRaises(ValueError): aggregate_analytics(p)
    def test_link(self):
        self.assertEqual(organic_link("https://example.org/show","youtube","organic","ep01"),
            "https://example.org/show?utm_source=youtube&utm_medium=organic&utm_campaign=ep01")
        with self.assertRaises(ValueError):
            organic_link("https://example.org/?email=a@example.org","youtube","organic","ep01")
    def test_ledger_draft_and_opt_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=open_ledger(Path(tmp)/"studio.sqlite")
            try:
                p=Path(tmp)/"asset.txt";p.write_text("synthetic test asset")
                r=catalog_draft(db,"EP01","Draft",0,p)
                self.assertEqual(r["status"],"DRAFT")
                self.assertFalse(r["publication_authorized"])
                self.assertGreater(correspondence_draft(db,"press","Synthetic case"),0)
                self.assertFalse(opted_in(db,"test"))
                set_consent(db,"test",True)
                self.assertTrue(opted_in(db,"test"))
                set_consent(db,"test",False)
                self.assertFalse(opted_in(db,"test"))
            finally:
                db.close()
