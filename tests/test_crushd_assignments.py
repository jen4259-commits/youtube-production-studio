import tempfile
import unittest
from pathlib import Path
from crushd_assignments import CATALOG_DIR, resolve, batch_arguments, normalize_episode

class AssignmentTests(unittest.TestCase):
    def test_empty_folder_is_assignment(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/CATALOG_DIR/"EP-01_Karen_Garner").mkdir(parents=True)
            row=resolve("1",root,root)
            self.assertEqual(row["status"],"assignment_present")
            self.assertFalse(row["local_raw_media_required"])
            self.assertIn("--fresh-assignment",batch_arguments(row,"Karen Garner",True))
            self.assertIn("--plan-only",batch_arguments(row,"Karen Garner",True))
            with self.assertRaises(ValueError):
                batch_arguments(row,"Different Case")

    def test_full_blueprint_without_local_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            p=root/"data"/"episodes"/"EP-98"/"episode_blueprint.md"
            p.parent.mkdir(parents=True)
            p.write_text("# EP-98 — Example Case Name\n\nUnverified claims",encoding="utf-8")
            row=resolve("EP-98",root,root)
            self.assertEqual(row["status"],"assignment_present")
            self.assertEqual(row["blueprint_title"],"Example Case Name")
            self.assertFalse(row["case_evidence_verified"])

    def test_duplicates_block_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name in ("EP-25_First_Case","EP-25_Second_Case"):
                (root/CATALOG_DIR/name).mkdir(parents=True)
            row=resolve("25",root,root)
            self.assertEqual(row["status"],"ambiguous_assignment")
            with self.assertRaises(ValueError):
                batch_arguments(row,"First Case")

    def test_missing_and_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            row=resolve("200",tmp,tmp)
            self.assertEqual(row["status"],"assignment_missing")
            with self.assertRaises(ValueError):
                batch_arguments(row,"Case")
        for bad in ("0","201","../../1"):
            with self.assertRaises(ValueError):
                normalize_episode(bad)

if __name__=="__main__":
    unittest.main()
