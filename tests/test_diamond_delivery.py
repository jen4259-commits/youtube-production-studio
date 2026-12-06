import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from delivery_journal import DeliveryJournal
from delivery_metadata import build_metadata
from delivery_tools import sha256
from youtube_delivery import deliver_private

class DiamondDeliveryTests(unittest.TestCase):
    def test_pending_upload_blocks_duplicate(self):
        with tempfile.TemporaryDirectory() as d:
            ledger=DeliveryJournal(Path(d)/"delivery.db")
            key=("youtube_full","channel","a"*64)
            self.assertIsNone(ledger.claim(*key,{"title":"Case"}))
            with self.assertRaises(ValueError):
                ledger.claim(*key,{"title":"Case"})
            ledger.submitted(*key,"video1")
            self.assertEqual(ledger.claim(*key,{"title":"Case"})["remote_id"],"video1")
            with self.assertRaises(ValueError):
                ledger.claim(*key,{"title":"Changed"})
            ledger.claim_caption(*key)
            with self.assertRaises(ValueError):
                ledger.claim_caption(*key)
            ledger.caption(*key,"caption1")
            ledger.verify_private(*key)
            self.assertEqual(ledger.get(*key)["state"],"private_verified")
            self.assertIsNone(ledger.get("rumble","channel","a"*64))

    def test_metadata_uses_only_reviewed_sources(self):
        p=SimpleNamespace(name="Example",case_info={"episode_name":"Case name","outcome":"Unverified allegation",
                "public_store_url":"https://example.com/store"},sources=[
                {"url":"https://example.com/verified","verified":True},
                {"url":"https://example.com/unverified","verified":False}])
        m=build_metadata(p)
        self.assertIn("Case name",m["title"])
        self.assertIn("https://example.com/verified",m["description"])
        self.assertIn("https://example.com/store",m["description"])
        self.assertNotIn("Unverified allegation",m["description"])
        self.assertNotIn("/unverified",m["description"])
        self.assertFalse(m["reviewed"])

    def test_private_upload_and_caption_retry(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            out=root/"output"
            out.mkdir()
            video=out/"final_video.mp4"
            video.write_bytes(b"test video")
            captions=root/"captions.srt"
            captions.write_text("1\n00:00:00,000 --> 00:00:01,000\nTest\n")
            (out/"drive_archive").mkdir()
            (out/"drive_archive"/"manifest.json").write_text(json.dumps({"archive_folder_id":"folder","files":[
                {"path":video.name,"id":"v","sha256":sha256(video)},
                {"path":captions.name,"id":"s","sha256":sha256(captions)}]}))
            p=SimpleNamespace(root=root,name="Case",case_info={"captions_reviewed":True,"drive_archive_status":"verified",
                 "private_cloud_archive_confirmed":True,"drive_archive_folder_id":"folder"},sources=[],
                 public_release_blockers=lambda:[])
            m=build_metadata(p)
            m["reviewed"]=True
            channel="UC"+"a"*22
            svc=MagicMock()
            svc.channels().list().execute.return_value={"items":[{"id":channel}]}
            svc.videos().insert().next_chunk.return_value=(None,{"id":"remote"})
            svc.videos().list().execute.return_value={"items":[{"id":"remote","snippet":{"channelId":channel},
                "status":{"privacyStatus":"private","uploadStatus":"processed"},"processingDetails":{"processingStatus":"succeeded"}}]}
            svc.captions().list().execute.return_value={"items":[]}
            svc.captions().insert().execute.return_value={"id":"track"}
            svc.videos().insert.reset_mock()
            svc.captions().insert.reset_mock()
            with patch("youtube_delivery.inspect_project",return_value={"release_blockers":[]}),patch("youtube_delivery.verify_receipt"):
                with self.assertRaises(ValueError):
                    deliver_private(p,svc,"UC"+"b"*22,m)
                self.assertEqual(svc.videos().insert.call_count,0)
                result=deliver_private(p,svc,channel,m)
                self.assertTrue(result["caption_processing"])
                self.assertEqual(svc.videos().insert.call_count,1)
                self.assertEqual(svc.videos().insert.call_args.kwargs["body"]["status"]["privacyStatus"],"private")
                svc.captions().list().execute.return_value={"items":[{"id":"track","snippet":{
                    "language":"en","name":"English (JiN-Xd "+sha256(captions)[:12]+")","status":"serving"}}]}
                result=deliver_private(p,svc,channel,m)
                self.assertEqual(result["state"],"private_verified")
                self.assertEqual(svc.videos().insert.call_count,1)
                self.assertEqual(svc.captions().insert.call_count,1)
                p.case_info["publication_hold"]=True
                with self.assertRaises(ValueError):
                    deliver_private(p,svc,channel,m)

    def test_legacy_history_blocks_reupload(self):
        from youtube_delivery import legacy_upload_guard
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            ledger=DeliveryJournal(root/"delivery.db")
            history=root/"youtube_uploaded.json"
            history.write_text(json.dumps({"EP-01":{"video_id":"existing","file":"old.mp4"}}))
            p=SimpleNamespace(root=root,name="EP-01 Case",case_info={})
            key=("youtube_full","channel","a"*64)
            with patch.dict("os.environ",{"JINXD_LEGACY_UPLOAD_HISTORY":str(history)}):
                with self.assertRaises(ValueError):
                    legacy_upload_guard(p,root/"final_video.mp4",ledger,key)

    def test_read_only_status_missing_project_outputs(self):
        from delivery_status import status
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            p=SimpleNamespace(root=root,name="Case",case_info={})
            result=status(p)
            self.assertEqual(result["master"],"missing")
            self.assertFalse(result["cleanup_allowed"])
            self.assertFalse(result["publication_confirmed"])
            self.assertEqual(len(result["destinations"]),7)
            self.assertFalse((root/"output").exists())
