import unittest
from unittest.mock import patch
from public_collections import archive_media, commons, collection_search

class PublicCollectionTests(unittest.TestCase):
    def test_archive_original_files_and_reported_license(self):
        search={"response":{"docs":[{"identifier":"case-record"}]}}
        item={"metadata":{"title":"Case records","creator":"Uploader","licenseurl":"https://example.org/license"},
              "files":[{"name":"raw bodycam.mp4","source":"original","size":"123"},
                       {"name":"private.mp4","private":"true"},{"name":"../bad.mp4"}]}
        with patch("public_collections.read_json",side_effect=[search,item]):
            result=archive_media("case",3)
        self.assertEqual(result[0]["media_candidates"],["https://archive.org/download/case-record/raw%20bodycam.mp4"])
        self.assertEqual(result[0]["reported_license"],"https://example.org/license")
        self.assertNotIn("rights_status",result[0])

    def test_commons_preserves_license_without_clearing(self):
        data={"query":{"pages":{"1":{"title":"File:Case.webm","imageinfo":[{"url":"https://upload.wikimedia.org/case.webm",
              "descriptionurl":"https://commons.wikimedia.org/wiki/File:Case.webm","mime":"video/webm",
              "extmetadata":{"Artist":{"value":"<b>Creator</b>"},"LicenseShortName":{"value":"CC BY 4.0"}}}]}}}}
        with patch("public_collections.read_json",return_value=data):
            result=commons("case",3)
        self.assertEqual(result[0]["reported_creator"],"Creator")
        self.assertEqual(result[0]["reported_license"],"CC BY 4.0")

    def test_saved_feed_is_searched_directly(self):
        feed=b'<rss><channel><item><title>Case bodycam</title><link>https://example.org/record</link></item><item><title>Unrelated</title><link>https://example.org/unrelated</link></item></channel></rss>'
        with patch("public_collections.collection_entries",return_value=[{"name":"Saved auditor","url":"https://example.org/feed","kind":"feed"}]),patch("public_collections.read_public",return_value=feed):
            result=collection_search("case bodycam",3)
        self.assertEqual([r["url"] for r in result],["https://example.org/record"])

    def test_optional_apis_do_not_call_without_credentials(self):
        import os
        from public_collections import national_archives,courtlistener
        with patch.dict(os.environ,{"NARA_API_KEY":"","COURTLISTENER_API_TOKEN":""}),patch("public_collections.read_json") as request:
            self.assertEqual(national_archives("case",3),[])
            self.assertEqual(courtlistener("case",3),[])
            request.assert_not_called()

    def test_nara_reads_documented_record_shape(self):
        import os
        from public_collections import national_archives
        data={"body":{"hits":{"hits":[{"_id":"123","_source":{"record":{"title":"Test record","useRestriction":{"status":"Unrestricted"}}}}]}}}
        with patch.dict(os.environ,{"NARA_API_KEY":"test-key"}),patch("public_collections.read_json",return_value=data):
            result=national_archives("case",3)
        self.assertEqual(result[0]["url"],"https://catalog.archives.gov/id/123")
        self.assertEqual(result[0]["reported_license"],"Unrestricted")
