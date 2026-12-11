import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone
from unittest.mock import patch, MagicMock

import released_evidence as evidence
import diamond_trend_feed as trend
from diamond_local_acceptance import assess
from diamond_daily_runner import gate_for_build

NOW=datetime(2026,12,6,14,tzinfo=timezone.utc)

class ReadinessTests(unittest.TestCase):
    def test_public_response_attachment_chain(self):
        responses=[
            [{"id":1,"title":"Case A","embargo_status":"embargo"},
             {"id":2,"title":"Case A","embargo_status":"public"}],
            [{"id":3,"foia":2,"response":False,"files":[8]},
             {"id":4,"foia":99,"response":True,"files":[9]},
             {"id":5,"foia":2,"response":True,"files":[10,11]}],
            [{"id":10,"title":"Released report","ffile":"https://cdn.muckrock.com/foia_files/report.pdf"},
             {"id":11,"title":"Not trusted","ffile":"https://unrelated.example/a.pdf"},
             {"id":12,"title":"Wrong file","ffile":"https://cdn.muckrock.com/wrong.pdf"}]]
        with patch.object(evidence,"_list",side_effect=responses) as calls:
            rows=evidence.muckrock_leads("Case A",lambda a,b:a==b)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["file_id"],"10")
        self.assertEqual(rows[0]["request_id"],"2")
        self.assertEqual(calls.call_args_list[1].args[1]["foia"],"2")
        self.assertEqual(calls.call_args_list[2].args[1]["communication"],"5")

    def test_private_pdf_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            project=MagicMock();project.sources=[]
            project.add_source.return_value={"url":"https://cdn.muckrock.com/a.pdf"}
            engine=MagicMock()
            def download(url,folder,typ,max_bytes):
                self.assertEqual(typ,"document")
                self.assertEqual(max_bytes,evidence.MAX_PDF)
                p=folder/"a.pdf";p.write_bytes(b"%PDF-test");return p
            engine.download_media.side_effect=download
            engine._parse_body.return_value=("actual fixture text",[],{"page_count":1})
            lead={"url":"https://cdn.muckrock.com/a.pdf","title":"Case A","parent":"https://www.muckrock.com/foi/2/","provider":"MuckRock"}
            with patch.object(evidence,"muckrock_leads",return_value=[lead]),patch.object(evidence.DocumentCloudClient,"search",return_value=[]),patch.object(evidence.shutil,"disk_usage",return_value=MagicMock(free=20_000_000_000)):
                result=evidence.collect(project,"Case A",lambda *_:True,engine,root,lambda _:None)
            receipt=result["attachments"][0]
            self.assertEqual(receipt["status"],"private_document_retrieved")
            self.assertTrue(Path(receipt["path"]).is_file())
            self.assertEqual(len(receipt["sha256"]),64)
            self.assertFalse(receipt["publication_approved"])
            self.assertTrue((root/"released_evidence"/"receipt.json").is_file())

    def test_fresh_trends_only(self):
        xml=b"""<rss xmlns:ht="urn:trends"><channel>
        <item><title>Example trial</title><pubDate>Sun, 06 Dec 2026 07:00:00 GMT</pubDate><ht:approx_traffic>20K+</ht:approx_traffic></item>
        <item><title>Example trial</title><pubDate>Sun, 06 Dec 2026 08:00:00 GMT</pubDate></item>
        <item><title>Old police case</title><pubDate>Thu, 03 Dec 2026 07:00:00 GMT</pubDate></item>
        <item><title>Future trial</title><pubDate>Mon, 07 Dec 2026 07:00:00 GMT</pubDate></item>
        <item><title>Football team</title><pubDate>Sun, 06 Dec 2026 07:00:00 GMT</pubDate></item>
        </channel></rss>"""
        rows=trend.parse(xml,NOW)
        self.assertEqual([r["term"] for r in rows],["Example trial"])
        self.assertEqual(rows[0]["property"],"Google Search")
        self.assertEqual(trend.matches("New Example trial coverage",rows),rows)
        self.assertFalse(trend.matches("Example trialist",rows))
        with self.assertRaises(ValueError):trend.parse(b"<rss><channel/></rss>",NOW)

    def test_footage_gate(self):
        rows={"candidates":[{"title":"No footage"},{"title":"Lead","videoLeads":["https://example.org/a.mp4"]}]}
        self.assertEqual(len(gate_for_build(rows)["candidates"]),1)
        self.assertEqual(len(rows["candidates"]),2)

    def test_full_technical_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"fixture.mp4";p.write_bytes(b"fixture")
            report={"status":"private_review_rendered","measured_media":{"duration":1800},"output":str(p),
                    "render_validation":{"status":"decoded","sha256":"fixture","warnings":[]},"omitted_scene_ids":[]}
            self.assertTrue(assess(report))
            self.assertFalse(assess({**report,"status":"partial_private_review"}))
            self.assertFalse(assess({**report,"omitted_scene_ids":["scene_1"]}))
            self.assertFalse(assess({**report,"measured_media":{"duration":600}}))
            self.assertFalse(assess({**report,"render_validation":{}}))
            source_first={**report,"status":"source_first_private_review_rendered",
                          "caption_visibility":{"status":"sampled_visible"},"pending_host_visuals":0,
                          "voiceover_visual_gaps":[]}
            self.assertTrue(assess(source_first))
            self.assertFalse(assess({**source_first,"caption_visibility":{}}))
            self.assertFalse(assess({**source_first,"voiceover_visual_gaps":[{"scene_id":"gap"}]}))
            self.assertFalse(assess({**source_first,"pending_host_visuals":1}))

if __name__=="__main__":
    unittest.main()
