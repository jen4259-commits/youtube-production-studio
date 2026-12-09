import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from crushd_animation_handoff import collect_final_mp4, run_job, digest

class OutputRecoveryTests(unittest.TestCase):
    def test_final_saved_marker_selects_last_window(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); a=root/"first.mp4"; b=root/"final.mp4"
            a.write_bytes(b"a"); b.write_bytes(b"b")
            log=root/"render.log"
            log.write_text(f"Video file saved to Path: {a}\nVideo file saved to Path: {b}\n")
            self.assertEqual(collect_final_mp4(root,log),b.resolve())
    def test_outside_or_missing_path_blocks(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); out=root/"out";out.mkdir()
            a=root/"outside.mp4";a.touch();log=root/"log"
            for path in (a,out/"missing.mp4"):
                log.write_text(f"Video file saved to Path: {path}\n")
                with self.assertRaises(ValueError):collect_final_mp4(out,log)
    def test_failed_output_verification_keeps_render(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);folder=root/"shot";folder.mkdir()
            engine=root/"engine";engine.mkdir();(engine/"wgp.py").touch()
            preset=root/"preset.json";preset.write_text("{}")
            image=folder/"reference.png";image.write_bytes(b"image")
            audio=folder/"voice.wav";audio.write_bytes(b"audio")
            job=dict(schema_version=1,job_id="shot",private_only=True,speaker="karma",duration=3.3,image=image.name,audio=audio.name,image_sha256=digest(image),audio_sha256=digest(audio),prompt="test",scene_id="s",turn=1,part=1,script_sha256="fixture")
            (folder/"job.json").write_text(json.dumps(job))
            def execute(cmd,**kw):
                if "wgp.py" in str(cmd[1]):
                    out=Path(cmd[cmd.index("--output-dir")+1])
                    first=out/"first.mp4";last=out/"last.mp4"
                    first.write_bytes(b"first");last.write_bytes(b"last")
                    kw["stdout"].write(f"Video file saved to Path: {first}\nVideo file saved to Path: {last}\n")
            def probe(path):
                return {"format":{"duration":"1.0" if path.suffix==".mp4" else "3.3"},"streams":[{"codec_type":"video"}]}
            with patch("crushd_animation_handoff.subprocess.run",side_effect=execute),patch("crushd_animation_handoff.probe",side_effect=probe):
                with self.assertRaisesRegex(ValueError,"duration does not match"):run_job(folder,engine,preset,25,max_seconds=8)
            self.assertEqual(len(list(folder.glob("render_attempt_*/output/*.mp4"))),2)
            self.assertFalse((folder/"result.json").exists())
            self.assertFalse((folder/"render.lock").exists())
if __name__=="__main__":unittest.main()
