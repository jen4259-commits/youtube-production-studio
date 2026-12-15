import tempfile
import unittest
from pathlib import Path
import sqlite3
from unified_director.director import route, submit

class DirectorTests(unittest.TestCase):
    def test_divisions(self):
        for brief, division in [
            ("true crime episode", "true_crime"),
            ("animated cartoon", "animation"),
            ("cinematic movie", "cinema"),
            ("open-world game", "gaming"),
            ("TV series", "tv_series"),
        ]:
            with self.subTest(division=division):
                result = route("Jinx, " + brief)
                self.assertEqual(result["division"], division)
                self.assertFalse(result["execution_authorized"])
                self.assertEqual(result["rules"]["paid_budget_usd"], 0)
                self.assertTrue(result["rules"]["publication_hold"])
                self.assertFalse(result["rules"]["automatic_local_fallback"])
    def test_activation(self):
        self.assertEqual(route("make a movie")["status"], "NOT_ACTIVATED")
    def test_ambiguity(self):
        self.assertEqual(route("Jinx, animated movie")["status"], "NEEDS_DIRECTION")
    def test_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "jobs.sqlite"
            result = submit("Jinx, make a movie", db)
            with sqlite3.connect(db) as conn:
                self.assertEqual(conn.execute("SELECT id FROM jobs").fetchone()[0], result["job_id"])

if __name__ == "__main__":
    unittest.main()
