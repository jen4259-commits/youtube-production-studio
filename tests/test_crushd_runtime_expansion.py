import unittest
from crushd_runtime_expansion import expansion

class RuntimeExpansionTests(unittest.TestCase):
    def test_independent_triggers(self):
        a=[{"sha256":"a","duration":600}]
        self.assertFalse(expansion(a,1800)["required"])
        self.assertEqual(expansion(a,1799)["reasons"],["episode_under_30_minutes"])
        self.assertEqual(expansion([{"sha256":"b","duration":599}],1800)["reasons"],["raw_footage_under_10_minutes"])
    def test_no_double_count_or_generated(self):
        rows=[{"sha256":"a","duration":300},{"sha256":"a","duration":300},
              {"sha256":"b","duration":500,"generated":True},{"duration":900}]
        r=expansion(rows,900)
        self.assertEqual(r["raw_candidate_seconds"],300)
        self.assertEqual(r["runtime_gap_seconds"],900)
        self.assertEqual(len(r["reasons"]),2)
        self.assertEqual(len(r["work_orders"]),4)
        self.assertFalse(r["publication_approved"])
    def test_unknown_runtime(self):
        self.assertIsNone(expansion([],None)["runtime_gap_seconds"])
