"""Exercise the real source-first assembly and render with synthetic fixtures."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image
from project_manager import Project,SCENE_SECTION_TYPES
from staged_documentary import STAGES
from production_fulfillment import voice_parts,probe
from crushd_wardrobe import digest
from crushd_source_first_assembly import build

class IntegratedSourceFirstTests(unittest.TestCase):
    def test_all_draft_stages_are_supported_by_project(self):
        self.assertTrue({kind for kind,_ in STAGES}<=SCENE_SECTION_TYPES)
        from crushd_evidence_flow import flow_tasks
        media=[{"path":"/tmp/fixture.mp4","url":"https://example.invalid/interview"}]
        cuts=[{"path":"/tmp/fixture.mp4","sha256":"a"*64,"source_start":i*100.,"duration":100.,
               "transcript_cues":[]} for i in range(4)]
        tasks,_=flow_tasks({"selected_cuts":cuts},media)
        self.assertIn("evidence_exchange",{kind for kind,_ in tasks})
        self.assertTrue({kind for kind,_ in tasks}<=SCENE_SECTION_TYPES)
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"Media tools required")
    def test_real_private_assembly_with_three_voices_and_original_audio(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            # Synthetic inputs only; never use or certify actual case footage.
            footage=root/"fixture.mp4"
            voice=root/"voice.wav"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=c=navy:s=320x180:r=24:d=2",
                "-f","lavfi","-i","sine=frequency=440:duration=2","-c:v","libx264","-pix_fmt","yuv420p",
                "-c:a","aac","-shortest",str(footage)],check=True)
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","sine=frequency=660:duration=1",
                "-c:a","pcm_s16le",str(voice)],check=True)
            stills={}
            for role in ("wide","karma","anon","justice"):
                path=root/(role+".png");Image.new("RGB",(320,180),(70,50,90)).save(path)
                stills[role]={"path":str(path),"sha256":digest(path)}
            parent=Project("Synthetic",str(root/"parent"),target_duration=6)
            parent.case_info.update(episode="EP-01",case_name="Synthetic fixture",private_review_only=True,
                publication_hold=True,local_first_batch=True,fresh_assignment=True,
                wardrobe={"selected_set":{"id":"01_signature","owner_approved":True,"assets":stills}})
            s=parent.add_source("Synthetic record","https://example.test/fixture")
            scene=parent.add_scene("Legal fixture",3,dialogue=[{"speaker":r,"text":"Synthetic test audio."}
                for r in ("karma","anon","justice")],source_ids=[s["id"]],section_type="legal_analysis")
            parent.save()
            parts=[{"scene_id":k[0],"turn":k[1],"part":k[2],"speaker":k[3],"script_sha256":h,
                    "duration":probe(voice,"audio"),"path":str(voice),"text":"Synthetic test audio."}
                    for k,h in voice_parts(parent).items()]
            work=root/"work";work.mkdir()
            edit=Project("Fixture source",str(work/"source_edit"))
            edit.case_info.update(case_name="Synthetic fixture",episode="EP-01",private_review_only=True,publication_hold=True)
            edit.save()
            base=Project("Fixture base",str(work/"base"),case_info=dict(parent.case_info))
            asset=base.add_asset("video",str(footage),duration=2,source_url=s["url"],copy_to_project=False)
            asset["sha256"]=digest(footage)
            base.timeline=[{"asset_id":asset["id"],"role":"production_interstitial","start":0,
                "duration":1,"source_start":0,"mute_source":False,"embedded_opening_notice":True},
                {"asset_id":asset["id"],"role":"video","start":1,"duration":1,"source_start":1,"mute_source":False}]
            base.save()
            (base.root/"captions.srt").write_text("1\n00:00:01,000 --> 00:00:02,000\nSynthetic evidence.\n\n")
            with patch("diamond_private_assembly.assemble",return_value=(base,{"opening_seconds":1,"source_seconds":1})),patch.dict(os.environ,{"CRUSH3D_SHARED_ROOT":""}),patch("crushd_source_first_assembly.shutil.disk_usage",return_value=shutil._ntuple_diskusage(40_000_000_000,0,40_000_000_000)):
                report=build(parent,{"library":str(root)},{"project":str(edit.root)},parts,work,lambda _:None,allow_storyboard_render=True)
            self.assertEqual(report["status"],"source_first_private_review_rendered")
            self.assertEqual(report["pending_host_visuals"],3)
            self.assertAlmostEqual(report["timeline_seconds"],5,places=2)
            self.assertEqual(report["finishing"]["status"],"private_finishing_package_ready",report["errors"])
            saved=Project.load(report["project"])
            self.assertTrue(saved.public_release_blockers())
            self.assertTrue(any(x.get("mute_source") is False and x["role"]=="video" for x in saved.timeline))
            self.assertTrue(Path(report["output"]).is_file())
            # Normal documentary mode works without wardrobe or a Colab queue.
            # Existing topical B-roll is used under voice, never frozen hosts.
            work2=root/"voiceover_work";work2.mkdir()
            source2=work2/"source_edit";source2.mkdir()
            parent.case_info.pop("wardrobe",None)
            clips=[]
            for i in range(3):
                p=root/f"broll_{i}.mp4";shutil.copyfile(footage,p)
                clips.append({"path":str(p)})
            with patch("diamond_private_assembly.assemble",return_value=(base,{"opening_seconds":1,"source_seconds":1})),patch.dict(os.environ,{"CRUSH3D_SHARED_ROOT":""}),patch("jinxd_production._match_scene_broll",side_effect=clips),patch("crushd_source_first_assembly.shutil.disk_usage",return_value=shutil._ntuple_diskusage(40_000_000_000,0,40_000_000_000)):
                normal=build(parent,{"library":str(root)},{"project":str(source2)},parts,work2,lambda _:None)
            self.assertEqual(normal["status"],"source_first_private_review_rendered",normal["errors"])
            self.assertEqual(normal["pending_host_visuals"],0)
            self.assertEqual(normal["voiceover_visual_gaps"],[])
            self.assertEqual(len(normal["voiceover_visuals"]),3)
            self.assertEqual(normal["caption_visibility"]["status"],"sampled_visible")
            self.assertTrue(Path(normal["output"]).is_file())

if __name__=="__main__":unittest.main()
