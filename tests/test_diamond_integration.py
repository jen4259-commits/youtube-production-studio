import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from delivery_tools import sha256
from distribution_package import reviewed_short, queue_short
from tracker_projection import episode_id, private_snapshot, public_projection
from youtube_delivery import deliver_private_short

class DiamondIntegrationTests(unittest.TestCase):
    def test_episode_identity_recovers_explicit_case_labels_and_spacing(self):
        for label in ("EP-29 ANDREW BROWN JUNIOR", "EP - 29 ANDREW BROWN", "EP_029 Case"):
            with self.subTest(label=label):
                p=SimpleNamespace(name="fast_20261205_222343_210491",case_info={"case_name":label})
                self.assertEqual(episode_id(p),"EP-29")
        p=SimpleNamespace(name="draft",case_info={"case_name":"Compare with EP-29"})
        with self.assertRaises(ValueError):
            episode_id(p)
        p=SimpleNamespace(name="EP-01",case_info={"case_name":"EP - 29 Case"})
        with self.assertRaises(ValueError):
            episode_id(p)

    def test_tracker_preserves_empty_episodes_and_excludes_held(self):
        p=SimpleNamespace(name="EP-01 Case",case_info={},public_release_blockers=lambda:[])
        report={"master":"missing","archive":"unconfirmed","shorts":[],"podcast":None,"destinations":[]}
        with patch("tracker_projection.status",return_value=report):
            data=private_snapshot([p])
            self.assertEqual(len(data["episodes"]),200)
            self.assertEqual(data["episodes"][-1]["episode_id"],"EP-200")
            self.assertEqual(data["episodes"][-1]["state"],"unconfirmed")
            with self.assertRaises(ValueError):
                private_snapshot([p,p])
        entry={"EP-01":{"public_reviewed":True,"public_title":"Approved title",
                        "public_video_url":"https://youtu.be/abcdefghijk","private_path":"/secret"}}
        result=public_projection([p],entry)
        self.assertEqual(len(result["episodes"]),1)
        self.assertNotIn("private_path",json.dumps(result))
        p.case_info["publication_hold"]=True
        self.assertEqual(public_projection([p],entry)["episodes"],[])

    def test_short_approval_and_archive_binding(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            master=root/"master.mp4"
            master.write_bytes(b"master")
            srt="1\n00:00:00,000 --> 00:00:01,000\nTest\n"
            candidate={"captions_srt":srt,"source_sha256":"a"*64,"source_url":"https://example.com/source"}
            ident=hashlib.sha256(json.dumps(candidate,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
            package=root/"output"/"short_candidates"/"exports"/ident
            package.mkdir(parents=True)
            v=package/"clip.mp4"
            v.write_bytes(b"short")
            c=package/"clip.srt"
            c.write_text(srt)
            (package/"candidate.json").write_text(json.dumps(candidate))
            (package/"receipt.json").write_text(json.dumps({"candidate_sha256":ident,"source_sha256":"a"*64,"video_sha256":sha256(v)}))
            entries={"short_"+ident+"_clip.mp4":sha256(v),"short_"+ident+"_clip.srt":sha256(c)}
            approval={k:True for k in ("rights_reviewed","editorial_reviewed","caption_reviewed","privacy_reviewed","private_upload_approved")}
            approval.update(video_sha256=sha256(v),caption_sha256=sha256(c),master_sha256=sha256(master),
                            metadata={"title":"Example","description":"Reviewed","tags":[],"reviewed":True})
            p=SimpleNamespace(root=root,case_info={},sources=[{"verified":True,"url":candidate["source_url"]}])
            with patch("distribution_package._release",return_value=(master,entries)),patch("distribution_package.media_info",return_value={"duration":30,"streams":[{"width":1080,"height":1920}]}):
                # macOS temporary directories may be reached via /var or /private/var.
                self.assertEqual(reviewed_short(p,package,approval)[0],v.resolve(strict=True))
                queued=queue_short(p,package,approval,{"youtube_shorts":"account","tiktok":"account"})
                self.assertFalse(queued["publication_approved"])
                self.assertEqual(queued["destinations"][0]["state"],"private_adapter_available")
                self.assertEqual(queued["destinations"][1]["state"],"adapter_not_connected")
                with patch("youtube_delivery._deliver_media") as upload:
                    deliver_private_short(p,None,"channel",package,approval)
                    self.assertEqual(upload.call_args.args[-2],"youtube_shorts")
                approval["caption_reviewed"]=False
                with self.assertRaises(ValueError):
                    reviewed_short(p,package,approval)
