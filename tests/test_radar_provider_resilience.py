import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, AsyncMock, MagicMock
from urllib.parse import urlsplit, parse_qs

from research import MuckRockClient, DocumentCloudClient
from source_research import SourceResearchEngine, ResearchReport, ResearchSource, MalformedSourceError


class ProviderResilienceTests(unittest.TestCase):
    def test_muckrock_public_api_no_credentials(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({"results": [
            {"id": 12, "title": "Public request", "absolute_url": "/foi/12/", "embargo_status": "public", "status": "done"},
            {"id": 13, "title": "Private request", "absolute_url": "/foi/13/", "embargo_status": "embargo"}
        ]}).encode()
        with patch.dict("os.environ", {}, clear=True), patch("muckrock_sdk.configured_rows", return_value=None), patch("research.urlopen", return_value=response) as get:
            result = MuckRockClient().search("bodycam", 2)
        request = get.call_args.args[0]
        self.assertEqual(urlsplit(request.full_url).path, "/api_v2/requests/")
        self.assertEqual(parse_qs(urlsplit(request.full_url).query)["embargo_status"], ["public"])
        self.assertIsNone(request.get_header("Authorization"))
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["reported_request_status"], "done")

    def test_documentcloud_public_assets_preserve_provenance(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({"results": [
            {"title": "Public record", "canonical_url": "https://www.documentcloud.org/documents/1-test/", "access": "public",
             "resources": {"pdf": "https://assets.documentcloud.org/documents/1/test.pdf"}},
            {"title": "Private record", "canonical_url": "https://www.documentcloud.org/documents/2-test/", "access": "private"}
        ]}).encode()
        with patch("research.urlopen", return_value=response):
            result = DocumentCloudClient().search("bodycam")
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["url"], "https://assets.documentcloud.org/documents/1/test.pdf")
        self.assertEqual(result[0]["collection_url"], "https://www.documentcloud.org/documents/1-test/")

    def test_html_page_with_pdf_suffix_is_not_a_pdf(self):
        text, _, metadata = SourceResearchEngine._parse_body(
            b"<!DOCTYPE html><html><body>Document landing page</body></html>",
            "text/html", "https://example.org/wiki/test.pdf")
        self.assertEqual(metadata["format"], "html")
        self.assertIn("Document landing page", text)

    def test_mislabeled_pdf_rejected(self):
        with self.assertRaises(MalformedSourceError):
            SourceResearchEngine._parse_body(b"<!DOCTYPE html>", "application/pdf", "https://example.org/test.pdf")

    def test_cooldown_carries_across_lanes(self):
        with tempfile.TemporaryDirectory() as tmp:
            with SourceResearchEngine(Path(tmp)/"cache.sqlite3", providers={}) as engine:
                first = ResearchSource("1", "Blocked", "https://blocked.example/one")
                second = ResearchSource("2", "Blocked again", "https://blocked.example/two")
                good = ResearchSource("3", "Available", "https://available.example/one", content="Actual source text")
                engine.asearch = AsyncMock(side_effect=[
                    ResearchReport("first", [first]), ResearchReport("second", [second, good])])
                engine.fetch_many = AsyncMock(side_effect=[
                    [{"url": first.url, "status": "error", "error": "403 Forbidden"}], [good]])
                async def scan():
                    await engine.research_topic("first")
                    return await engine.research_topic("second")
                result = asyncio.run(scan())
                self.assertEqual(result.sources, [good])
                self.assertIn("temporarily deferred", result.provider_errors["fetch"])

if __name__ == "__main__":
    unittest.main()
