import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from diamond_case_inputs import blueprint_inventory,recovery_inputs,prior_records,register,local_records,case_match
from diamond_evidence_recovery import local_import
from project_manager import Project

class CaseInputsTests(unittest.TestCase):
    def test_catalog_match_and_blueprint_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            ep=root/"01_Episodes_Master_EP01-EP100"/"EP-01_Karen_Garner"
            raw=ep/"RAW_CLIPS";raw.mkdir(parents=True)
            clip=raw/"EP01_abcdefghijk.mp4";clip.write_bytes(b"test clip")
            (ep/"BLUEPRINT.txt").write_text("Source lead: https://www.youtube.com/watch?v=abcdefghijk")
            plans,links,videos,issues=blueprint_inventory(root,"Karen Garner","EP-01")
            self.assertEqual(len(plans),1)
            self.assertEqual(videos[0]["url"],links[0])
            self.assertEqual(Path(videos[0]["path"]).resolve(),clip.resolve())
            self.assertEqual(issues,[])
            self.assertFalse(blueprint_inventory(root,"Different Person","EP-01")[2])
    def test_legacy_raw_folder_and_cut_sheet_priority(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            ep=root/"01_Episodes_Master_EP01-EP100"/"EP-01_Karen_Garner"
            raw=ep/"06_RAW_CLIPS"/"nested"
            raw.mkdir(parents=True)
            clip=raw/"historical.mp4"
            clip.write_bytes(b"test clip")
            for i in range(35):
                (ep/f"blueprint_{i:02}.txt").write_text("Draft")
            cut=ep/"zz_Cut_List.csv"
            cut.write_text("Source_Clip,In_Time,Out_Time\nhistorical.mp4,0,60\n")
            plans,links,videos,issues=blueprint_inventory(root,"Karen Garner","EP-01")
            self.assertIn(str(cut),[p["path"] for p in plans])
            self.assertEqual([Path(v["path"]) for v in videos],[clip.resolve()])
            self.assertEqual(issues,[])

    def test_import_handoff_and_changed_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"report.txt";source.write_text("Jacqueline McNeill received a letter.")
            for _ in range(2):local_import(root,"wrongful arrest","https://www.muckrock.com/foi/224961/",[str(source)])
            docs,media,issues=recovery_inputs(root,"Jacqueline McNeill","224961")
            self.assertEqual(len(docs),1)
            self.assertFalse(recovery_inputs(root,"Different Person","224961")[0])
            self.assertFalse(recovery_inputs(root,"wrongful arrest")[0])
            project=Project("test",str(root/"project"))
            register(project,root,root,"Jacqueline McNeill",request_id="224961")
            sources,records=local_records(project)
            self.assertEqual(len(sources),1)
            self.assertIn("Jacqueline McNeill",records[0]["content"])
            self.assertFalse(project.sources[0]["verified"])
            source.write_text("changed")
            self.assertFalse(local_records(project)[0])
    def test_cached_case_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            workspace=root/"workspaces"/"case_previous";workspace.mkdir(parents=True)
            (workspace/"project.json").write_text(json.dumps({"case_info":{"case_name":"Karen Garner arrest"}}))
            with sqlite3.connect(workspace/"research_cache.sqlite3") as db:
                db.execute("CREATE TABLE research_sources(payload text)")
                row={"url":"https://example.org/doc","title":"Karen Garner","content":"Retrieved case text","fetched_at":"2026-12-06T01:00:00+00:00"}
                db.execute("INSERT INTO research_sources VALUES(?)",(json.dumps(row),))
            self.assertEqual(len(prior_records(root,"Karen Garner")),1)
            self.assertFalse(prior_records(root,"Jacqueline McNeill"))
    def test_generic_keyword_is_not_case(self):
        self.assertFalse(case_match("wrongful arrest","Jane Doe wrongful arrest"))
        self.assertTrue(case_match("Karen Garner","Karen Garner arrest"))

    def test_scanned_pdf_fallback_only_for_empty_text_layer(self):
        from unittest.mock import patch
        from diamond_case_inputs import document_text
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);pdf=root/"document.pdf";pdf.write_bytes(b"%PDF-fixture")
            with patch("source_research.SourceResearchEngine._parse_body",return_value=("embedded text",[],{})),patch("diamond_case_inputs.scanned_pdf_text") as ocr:
                self.assertEqual(document_text(pdf,root/"ocr"),"embedded text")
                ocr.assert_not_called()
            with patch("source_research.SourceResearchEngine._parse_body",return_value=("",[],{})),patch("diamond_case_inputs.scanned_pdf_text",return_value="recognized text") as ocr:
                self.assertEqual(document_text(pdf),"")
                ocr.assert_not_called()
                self.assertEqual(document_text(pdf,root/"ocr"),"recognized text")
                ocr.assert_called_once_with(pdf,root/"ocr")

    def test_ocr_cache_by_original_digest(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        from diamond_case_inputs import scanned_pdf_text
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);pdf=root/"document.pdf";pdf.write_bytes(b"%PDF-fixture")
            interpreter=root/"swift";interpreter.touch()
            response=SimpleNamespace(returncode=0,stdout=json.dumps(["[Page 1 — machine recognition]\nJacqueline McNeill"]))
            with patch("diamond_case_inputs.sys.platform","darwin"),patch("diamond_case_inputs.shutil.which",return_value=str(interpreter)),patch("diamond_case_inputs.subprocess.run",return_value=response) as run:
                first=scanned_pdf_text(pdf,root/"ocr")
                self.assertIn("Jacqueline McNeill",first)
                self.assertEqual(scanned_pdf_text(pdf,root/"ocr"),first)
                self.assertEqual(run.call_count,1)
                self.assertEqual(pdf.read_bytes(),b"%PDF-fixture")
                pdf.write_bytes(b"%PDF-changed")
                scanned_pdf_text(pdf,root/"ocr")
                self.assertEqual(run.call_count,2)

if __name__=="__main__":unittest.main()
