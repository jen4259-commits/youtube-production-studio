import tempfile
import unittest
from pathlib import Path
from project_manager import Project
from diamond_source_edit import prepare_source_edit
from subtitles import parse_srt

class SourceEditTests(unittest.TestCase):
    def test_source_sequence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            p=root/"evidence.mp4";p.write_bytes(b"fixture")
            project=Project("case",str(root/"original"))
            media=[{"path":str(p),"duration":100,"sha256":"fixture","url":""}]
            a={"path":str(p),"sha256":"fixture","source_start":10,"duration":20,
               "transcript_cues":[{"start":12,"end":14,"text":"Example evidence."},{"start":29,"end":32,"text":"Boundary caption."}]}
            b={**a,"source_start":40,"duration":25,"transcript_cues":[]}
            plan={"private_only":True,"publication_approved":False,"selected_cuts":[a,b]}
            receipt=prepare_source_edit(project,plan,media,root/"edit")
            edit=Project.load(str(root/"edit"))
            self.assertEqual(receipt["source_seconds"],45)
            self.assertEqual(len(edit.assets),1)
            self.assertEqual(len(edit.timeline),2)
            self.assertEqual(edit.timeline[1]["start"],20)
            self.assertFalse(any(x["mute_source"] for x in edit.timeline))
            self.assertTrue(edit.case_info["publication_hold"])
            cue=parse_srt((root/"edit"/"captions.srt").read_text())[0]
            self.assertEqual(cue["start"],2)
            self.assertEqual(cue["end"],4)
            edge=parse_srt((root/"edit"/"captions.srt").read_text())[1]
            self.assertEqual((edge["start"],edge["end"],edge["text"]),(19,20,"Boundary caption."))
            self.assertFalse(project.timeline)
            with self.assertRaises(ValueError):
                prepare_source_edit(project,{**plan,"selected_cuts":[a,a]},media,root/"bad")
            self.assertFalse((root/"bad").exists())
