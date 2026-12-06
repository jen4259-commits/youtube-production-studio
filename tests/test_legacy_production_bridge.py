import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from legacy_production_bridge import relevant_title, choose_segments, build_private, build
from project_manager import Project

class LegacyBridgeTests(unittest.TestCase):
    def test_title_match_and_commentary_filter(self):
        self.assertTrue(relevant_title("Example Person","Example Person full official hearing"))
        self.assertFalse(relevant_title("Example Person","Other unrelated hearing"))
        self.assertFalse(relevant_title("Example Person","Example Person reaction compilation"))

    def test_real_offsets_no_repeat(self):
        scene={"title":"Return receipt documents","dialogue":[{"speaker":"karma","text":"The return receipt was presented as evidence."}]}
        media=[{"path":"/example/video.mp4","url":"https://example.org/video","duration":80,
                "cues":[{"start":10,"end":15,"text":"The return receipt was presented."},
                        {"start":45,"end":50,"text":"Return receipt documents."}]}]
        used={}
        result=choose_segments(scene,media,40,used)
        self.assertEqual(sum(s["duration"] for s in result),40)
        self.assertTrue(all(s["source_start"]>=0 and s["source_start"]+s["duration"]<=80 for s in result))
        for i,a in enumerate(result):
            for b in result[i+1:]:
                self.assertLessEqual(min(a["source_start"]+a["duration"],b["source_start"]+b["duration"]),max(a["source_start"],b["source_start"]))

    def test_recognition_does_not_use_crime_footage(self):
        self.assertEqual(choose_segments({"section_type":"recognition","title":"Person"},[],30,{}),[])

    def test_segments_do_not_claim_more_coverage_than_available(self):
        scene={"title":"Return receipt documents","dialogue":[{"speaker":"karma","text":"The return receipt was presented as evidence."}]}
        media=[{"path":"/example/a.mp4","url":"https://example.org/a","duration":12,"cues":[{"start":2,"end":5,"text":"Return receipt documents."}]}]
        result=choose_segments(scene,media,180,{},minimum_terms=2)
        self.assertLessEqual(sum(s["duration"] for s in result),12)

    def test_uses_renderer_length_when_container_duration_differs(self):
        scene={"title":"Return receipt documents","dialogue":[{"speaker":"karma","text":"Return receipt documents."}]}
        media=[{"path":"/example/a.mp4","url":"https://example.org/a","duration":12.009,
                "render_duration":12.0,"cues":[{"start":3,"end":5,"text":"Return receipt documents."}]}]
        result=choose_segments(scene,media,30,{})
        self.assertTrue(result)
        self.assertTrue(all(s["source_start"]+s["duration"]<=12.0 for s in result))

    def test_private_timeline_has_warning_real_clip_and_exact_voice(self):
        with TemporaryDirectory() as directory:
            root=Path(directory)
            p=Project("case",str(root/"project"))
            p.add_scene("Return receipt documents",10,dialogue=[{"speaker":"karma","text":"Return receipt documents explain the dispute."}])
            p.save()
            clip=root/"source.mp4"; clip.write_bytes(b"test fixture")
            voice=root/"voice.mp3"; voice.write_bytes(b"test fixture")
            host=root/"host.mp4"; host.write_bytes(b"test fixture")
            opening=root/"JINXD_Episode_Opening_V5_Diamond.mp4"; opening.write_bytes(b"test fixture")
            work=root/"build"; work.mkdir()
            data=[{"path":str(clip),"url":"https://example.org/video","duration":30,
                   "cues":[{"start":1,"end":5,"text":"Return receipt documents explain the dispute."}]}]
            parts=[{"scene_id":p.scenes[0]["id"],"turn":1,"part":1,"speaker":"karma","path":str(voice),
                    "duration":3.0,"script_sha256":"test","text":"Return receipt documents explain the dispute."}]
            with patch("legacy_production_bridge.approved_episode_opening",return_value=opening), \
                 patch("legacy_production_bridge.select_outro",return_value=("test",host)), \
                 patch("legacy_production_bridge.CLOSING_CLIPS",(host.name,)), \
                 patch("legacy_production_bridge.probe_video",return_value={"duration":2.0,"has_audio":True}), \
                 patch("render.render_project") as render, \
                 patch("production_validation.validate_render",return_value={"warnings":[],"status":"decoded"}), \
                 patch("delivery_tools.media_info",return_value={"duration":7.0,"streams":[{"codec_type":"video"},{"codec_type":"audio"}]}):
                result=build_private(p,{"library":str(root)},data,[],parts,work,lambda _:None)
            self.assertEqual(result["status"],"private_review_short_of_target")
            self.assertEqual(render.call_count,1)
            review=render.call_args.args[0]
            self.assertTrue(review.case_info["publication_hold"])
            self.assertEqual(review.timeline[0]["role"],"production_interstitial")
            self.assertTrue(review.timeline[0]["embedded_opening_notice"])
            self.assertEqual(review.timeline[0]["start"],0)
            self.assertEqual(review.timeline[0]["duration"],2)
            self.assertEqual(review.total_duration(),7.0)
            self.assertEqual(sum(bool(i.get("embedded_opening_notice")) for i in review.timeline),1)
            self.assertEqual(Path(review.get_asset_by_id(review.timeline[0]["asset_id"])["path"]),opening.resolve())
            self.assertTrue(any(i.get("mute_source") for i in review.timeline))
            self.assertTrue(any(i.get("role")=="narration" and i["duration"]==3 for i in review.timeline))
            self.assertTrue(any(a["rights_status"]=="unverified" for a in review.assets))
            self.assertEqual(Project.load(str(p.root)).scenes[0]["duration"],10)

    def test_failed_preflight_preserves_diagnostic_report(self):
        with TemporaryDirectory() as directory:
            p=Project("case",str(Path(directory)/"project"))
            p.add_scene("Test scene",10,dialogue=[{"speaker":"karma","text":"Test."}])
            p.save()
            with patch("legacy_production_bridge.preflight",side_effect=FileNotFoundError("Missing runtime fixture")):
                result=build(p.root,lambda _:None)
            self.assertEqual(result["status"],"incomplete")
            self.assertEqual(result["stage"],"preflight")
            self.assertIn("Missing runtime fixture",result["errors"])
            self.assertEqual(json.loads(Path(result["report_path"]).read_text()),result)

    def test_missing_media_tools_preserves_preflight(self):
        with TemporaryDirectory() as directory:
            p=Project("case",str(Path(directory)/"project"))
            p.add_scene("Test scene",10,dialogue=[{"speaker":"karma","text":"Test."}])
            p.save()
            config={"tools":{"ffmpeg":None,"ffprobe":"/fixture/ffprobe","yt-dlp":"/fixture/yt-dlp"}}
            with patch("legacy_production_bridge.preflight",return_value=config),patch("legacy_production_bridge.load_legacy") as load:
                result=build(p.root,lambda _:None)
            self.assertEqual(result["status"],"incomplete")
            self.assertEqual(result["preflight"],config)
            self.assertEqual(result["stage"],"preflight")
            self.assertTrue(Path(result["report_path"]).is_file())
            load.assert_not_called()
