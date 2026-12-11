import tempfile
import unittest
from pathlib import Path
from crushd_business_records import import_ledger,totals,save_lead,outreach_draft

class BusinessTests(unittest.TestCase):
    def test_exact_money_and_duplicate_protection(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"business.db"
            row={"id":"txn1","currency":"USD","status":"actual","direction":"expense","date":"2026-12-01","amount":"12.34","category":"software","source":"statement line 1"}
            self.assertEqual(import_ledger(p,[row])["added"],1)
            self.assertEqual(import_ledger(p,[row])["added"],0)
            self.assertEqual(totals(p)["months"]["2026-12"]["net_cents"],-1234)
            with self.assertRaises(ValueError):import_ledger(p,[dict(row,amount="13.00")])
    def test_opt_out_is_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"business.db"
            lead={"id":"abc","organization":"Example","source":"https://example.test"}
            save_lead(p,lead)
            self.assertFalse(outreach_draft(p,"abc")["outreach_sent"])
            save_lead(p,dict(lead,opt_out=True))
            save_lead(p,lead)
            with self.assertRaises(ValueError):outreach_draft(p,"abc")

if __name__=="__main__":unittest.main()
