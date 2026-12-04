import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from reportlab.pdfgen import canvas
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse
import io
from urllib.error import HTTPError
from PyQt6.QtCore import QMimeData, QUrl

from blueprint import export_blueprint
from credentials import load_api_key, store_api_key
from narration import CAPCUT_MAX_CHARACTERS, export_capcut_scripts, split_tts_text
from project_manager import Project, PROJECT_SCHEMA_VERSION
from research import (
    DocumentCloudClient,
    GDELTClient,
    GeminiClient,
    InternetArchiveClient,
    MuckRockClient,
    OllamaClient,
    OpenAIClient,
    ResearchServiceError,
    create_ai_client,
)
from render import _placeholder_frame
from source_research import (
    InvalidSourceURLError,
    MediaDownloadError,
    RateLimitedError,
    ResearchReport,
    ResearchSource,
    SourceResearchError,
    SourceCache,
    SourceResearchEngine,
    research_and_draft_episode,
)
from subtitles import build_subtitles
from ui import SourceLinkDropArea


class DropTargetTests(unittest.TestCase):
    def test_source_link_drop_extracts_only_unique_http_urls(self):
        mime_data = QMimeData()
        mime_data.setUrls(
            [
                QUrl("https://archive.org/details/example"),
                QUrl("file:///tmp/not-a-source"),
            ]
        )
        mime_data.setText(
            "https://archive.org/details/example, https://court.example/case"
        )

        self.assertEqual(
            SourceLinkDropArea.extract_links(mime_data),
            [
                "https://archive.org/details/example",
                "https://court.example/case",
            ],
        )


class FakeResponse:
    def __init__(self, payload, headers=None, status_code=200):
        if isinstance(payload, bytes):
            self.payload = payload
        elif isinstance(payload, str):
            self.payload = payload.encode("utf-8")
        else:
            self.payload = json.dumps(payload).encode("utf-8")
        self.headers = headers or {}
        self.status_code = status_code

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return self.payload

    @property
    def is_redirect(self):
        return False

    @property
    def is_permanent_redirect(self):
        return False

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def iter_content(self, chunk_size):
        yield self.payload

    def close(self):
        pass


class ProjectModelTests(unittest.TestCase):
    def test_load_migrates_legacy_project_defaults_and_saves_schema(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "project.json"
            path.write_text(json.dumps({
                "project_name": "legacy",
                "assets": [],
                "timeline": [],
                "script": "Existing narration",
            }), encoding="utf-8")

            project = Project.load(temp_dir)

            self.assertEqual(project.name, "legacy")
            self.assertEqual(project.script, "Existing narration")
            self.assertEqual(project.case_info, {})
            self.assertEqual(project.target_duration, 1800)
            project.save()
            self.assertEqual(
                json.loads(path.read_text(encoding="utf-8"))["schema_version"],
                PROJECT_SCHEMA_VERSION,
            )

    def test_load_rejects_newer_project_schema_without_overwriting_it(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "project.json"
            original = json.dumps({"schema_version": PROJECT_SCHEMA_VERSION + 1})
            path.write_text(original, encoding="utf-8")

            with self.assertRaises(ValueError):
                Project.load(temp_dir)

            self.assertEqual(path.read_text(encoding="utf-8"), original)

    def test_sources_scenes_and_copied_asset_cleanup_preserve_original(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "project"
            original = Path(temp_dir) / "original.mp4"
            original.write_bytes(b"test media")
            project = Project("episode", str(root))
            source = project.add_source(
                "Court record",
                "https://example.test/case",
                publisher="Court",
            )
            asset = project.add_asset(
                "video",
                str(original),
                rights_status="licensed",
                source_url="https://example.test/license",
                attribution="Court archive",
            )
            project.assets.append({
                "id": "legacy_external_asset",
                "type": "video",
                "path": str(original),
                "managed_copy": False,
            })
            project.add_scene(
                "Evidence",
                40,
                narration="A sourced line /// pause",
                cue="Play evidence audio",
                asset_id=asset["id"],
                source_ids=[source["id"]],
            )
            project.save()
            self.assertTrue(Path(asset["path"]).exists())

            deleted = project.cleanup_working_assets()
            project.save()

            self.assertEqual(deleted, [str(Path(asset["path"]).resolve())])
            self.assertTrue(original.exists())
            self.assertFalse(Path(asset["path"]).exists())
            loaded = Project.load(str(root))
            self.assertTrue(loaded.assets[0]["local_copy_deleted"])
            self.assertEqual(loaded.sources[0]["url"], source["url"])
            self.assertEqual(loaded.scenes[0]["source_ids"], [source["id"]])

    def test_build_scene_timeline_uses_placeholders_for_uncleared_media_and_keeps_audio(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Project("episode", temp_dir)
            source = project.add_source("Court record", "https://court.example/record")
            scene = project.add_scene(
                "Evidence review",
                45,
                narration="A sourced claim.",
                cue="Insert cleared court footage.",
                source_ids=[source["id"]],
            )
            audio_path = Path(temp_dir) / "voice.wav"
            audio_path.write_bytes(b"test audio")
            audio = project.add_asset(
                "audio",
                str(audio_path),
                rights_status="owned",
            )
            project.add_timeline_item(audio["id"], 0, 60, role="narration")

            missing = project.build_scene_timeline()

            self.assertEqual(missing, [scene["id"]])
            self.assertEqual(project.timeline[0]["role"], "placeholder")
            self.assertEqual(project.timeline[0]["scene_id"], scene["id"])
            self.assertEqual(project.timeline[0]["duration"], 45)
            self.assertEqual(project.timeline[1]["asset_id"], audio["id"])
            self.assertEqual(project.total_duration(), 60)

    def test_source_links_require_http_or_https_and_scenes_require_known_sources(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Project("episode", temp_dir)
            with self.assertRaises(ValueError):
                project.add_source("Bad URL", "file:///etc/passwd")
            source = project.add_source("Valid", "https://example.test")
            with self.assertRaises(ValueError):
                project.add_scene("Bad scene", 10, source_ids=["missing"])
            project.add_scene("Good scene", 10, source_ids=[source["id"]])
            self.assertEqual(project.scenes[0]["source_ids"], [source["id"]])


class ResearchClientTests(unittest.TestCase):
    def test_api_key_is_saved_and_loaded_from_secure_credential_store(self):
        with patch("credentials.keyring.set_password") as save, patch(
            "credentials.keyring.get_password",
            return_value="stored-secret",
        ) as load:
            store_api_key("openai", "stored-secret")
            result = load_api_key("openai")

        save.assert_called_once_with("YouTubeProductionStudio", "openai", "stored-secret")
        load.assert_called_once_with("YouTubeProductionStudio", "openai")
        self.assertEqual(result, "stored-secret")

    def test_api_key_storage_rejects_placeholder_values(self):
        with patch("credentials.keyring.set_password") as save:
            with self.assertRaises(ValueError):
                store_api_key("openai", "YOUR_API_KEY")
        save.assert_not_called()

    def test_openai_uses_keychain_when_environment_contains_placeholder(self):
        with patch.dict("os.environ", {"OPENAI_API_KEY": "YOUR_API_KEY"}), patch(
            "research.load_api_key",
            return_value="keychain-secret",
        ) as load:
            client = OpenAIClient()

        self.assertEqual(client.api_key, "keychain-secret")
        load.assert_called_once_with("openai")

    def test_internet_archive_search_returns_record_links_without_downloading(self):
        with patch("research.urlopen") as mock_urlopen:
            mock_urlopen.return_value = FakeResponse({
                "response": {
                    "docs": [{
                        "identifier": "case-record",
                        "title": "Court recording",
                        "creator": "Public archive",
                        "date": "2024",
                        "mediatype": "movies",
                    }]
                }
            })
            results = InternetArchiveClient().search("court recording")

        self.assertEqual(results[0]["url"], "https://archive.org/details/case-record")
        query = parse_qs(urlparse(mock_urlopen.call_args.args[0].full_url).query)
        self.assertEqual(query["q"], ["court recording"])

    def test_openai_draft_uses_configured_api_and_preserves_source_links(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Project("episode", temp_dir)
            project.add_source("Court record", "https://example.test/case")
            payload = {
                "choices": [{
                    "message": {
                        "content": json.dumps({
                            "scenes": [{
                                "title": "Opening",
                                "duration": 30,
                                "narration": "A verified fact.",
                                "cue": "Pause for evidence.",
                                "notes": "Check citation.",
                                "source_urls": ["https://example.test/case"],
                            }]
                        })
                    }
                }]
            }
            with patch("research.urlopen", return_value=FakeResponse(payload)) as mock_urlopen:
                result = OpenAIClient(api_key="test-key").draft_episode(project, "Draft an outline")

        self.assertEqual(result[0]["source_urls"], ["https://example.test/case"])
        request = mock_urlopen.call_args.args[0]
        self.assertEqual(request.headers["Authorization"], "Bearer test-key")

    def test_ollama_draft_uses_local_json_api_without_authentication(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Project("episode", temp_dir)
            payload = {
                "message": {
                    "content": json.dumps({
                        "scenes": [{
                            "title": "Opening",
                            "duration": 30,
                            "narration": "A sourced opening.",
                        }]
                    })
                }
            }
            with patch("research.urlopen", return_value=FakeResponse(payload)) as mock_urlopen:
                scenes = OllamaClient(model="qwen3:4b").draft_episode(
                    project,
                    "Draft a sourced outline",
                )

        request = mock_urlopen.call_args.args[0]
        body = json.loads(request.data)
        self.assertEqual(request.full_url, OllamaClient.CHAT_URL)
        self.assertNotIn("Authorization", request.headers)
        self.assertEqual(body["model"], "qwen3:4b")
        self.assertEqual(body["format"], "json")
        self.assertEqual(scenes[0]["title"], "Opening")

    def test_ollama_missing_model_error_includes_pull_command(self):
        error = HTTPError(
            OllamaClient.CHAT_URL,
            404,
            "Not Found",
            {},
            io.BytesIO(b'{"error":"model not found"}'),
        )
        with patch("research.urlopen", side_effect=error):
            with self.assertRaisesRegex(ResearchServiceError, "ollama pull qwen3:4b"):
                OllamaClient().draft_episode(None, "Draft an outline")

    def test_openai_placeholder_key_is_rejected_before_network_call(self):
        client = OpenAIClient(api_key="YOUR_API_KEY")
        with patch("research.urlopen") as mock_urlopen:
            with self.assertRaisesRegex(ResearchServiceError, "usable key"):
                client.draft_episode(None, "Draft an outline")
        mock_urlopen.assert_not_called()

    def test_openai_auth_error_does_not_echo_api_key_from_provider_response(self):
        secret = "test-secret-that-must-not-leak"
        body = json.dumps({
            "error": {
                "message": f"Incorrect API key provided: {secret}",
                "code": "invalid_api_key",
            }
        }).encode("utf-8")
        error = HTTPError(
            OpenAIClient.CHAT_COMPLETIONS_URL,
            401,
            "Unauthorized",
            {},
            io.BytesIO(body),
        )
        with tempfile.TemporaryDirectory() as temp_dir, patch(
            "research.urlopen",
            side_effect=error,
        ):
            project = Project("episode", temp_dir)
            with self.assertRaises(ResearchServiceError) as raised:
                OpenAIClient(api_key=secret).draft_episode(project, "Draft an outline")
        self.assertIn("rejected the API credentials", str(raised.exception))
        self.assertNotIn(secret, str(raised.exception))

    def test_documentcloud_search_normalizes_public_document_records(self):
        with patch("research.urlopen", return_value=FakeResponse({
            "results": [{
                "title": "Public records",
                "canonical_url": "https://www.documentcloud.org/documents/123-record/",
                "source": "County",
                "page_count": 12,
                "created_at": "2025-01-01",
            }]
        })):
            results = DocumentCloudClient().search("police records")
        self.assertEqual(results[0]["source_type"], "DocumentCloud")
        self.assertEqual(results[0]["publisher"], "County")
        self.assertEqual(results[0]["mediatype"], "12 pages")

    def test_muckrock_search_uses_public_page_without_api_credentials(self):
        html = """
        <a href="/news/">Investigations</a>
        <table>
          <tr><td><a href="/news/archives/2025/01/01/example/">Public report</a></td><td>News</td></tr>
          <tr><td><a href="/foi/city/request-records/">Request record</a></td><td>FOIA request</td></tr>
          <tr><td><a href="/agency/city/">City agency</a></td><td>Agency</td></tr>
        </table>
        """
        with patch.dict("os.environ", {}, clear=True), patch(
            "research.urlopen",
            return_value=FakeResponse(html),
        ) as mock_urlopen:
            results = MuckRockClient().search("body camera")

        request = mock_urlopen.call_args.args[0]
        self.assertEqual(request.full_url.split("?", 1)[0], MuckRockClient.PUBLIC_SEARCH_URL)
        self.assertEqual(parse_qs(urlparse(request.full_url).query), {"q": ["body camera"]})
        self.assertEqual([result["title"] for result in results], ["Public report", "Request record", "City agency"])
        self.assertEqual(results[0]["mediatype"], "News article")
        self.assertEqual(results[1]["url"], "https://www.muckrock.com/foi/city/request-records/")
        self.assertTrue(all(result["source_type"] == "MuckRock" for result in results))

    def test_muckrock_search_uses_v2_api_and_bearer_auth(self):
        with patch("research.urlopen", return_value=FakeResponse({
            "results": [{
                "title": "Body camera footage",
                "absolute_url": "/foi/123/body-camera-footage/",
                "status": "fulfilled",
            }]
        })) as mock_urlopen:
            results = MuckRockClient(access_token="short-lived-token").search("body camera")

        request = mock_urlopen.call_args.args[0]
        self.assertEqual(request.full_url.split("?", 1)[0], MuckRockClient.REQUESTS_URL)
        self.assertEqual(request.get_header("Authorization"), "Bearer short-lived-token")
        self.assertEqual(
            results[0]["url"],
            "https://www.muckrock.com/foi/123/body-camera-footage/",
        )

    def test_muckrock_can_request_access_token_using_environment_credentials(self):
        token_response = FakeResponse({"access": "fresh-token", "refresh": "refresh-token"})
        records_response = FakeResponse({"results": []})
        with patch.dict("os.environ", {}, clear=True), patch(
            "research.urlopen",
            side_effect=[token_response, records_response],
        ) as mock_urlopen:
            client = MuckRockClient(username="reporter", password="secret")
            self.assertEqual(client.search("court records"), [])

        auth_request = mock_urlopen.call_args_list[0].args[0]
        self.assertEqual(auth_request.full_url, MuckRockClient.TOKEN_URL)
        self.assertEqual(
            json.loads(auth_request.data),
            {"username": "reporter", "password": "secret"},
        )

    def test_gdelt_search_normalizes_public_news_results_without_api_key(self):
        with patch("research.urlopen", return_value=FakeResponse({
            "articles": [{
                "title": "Court ruling coverage",
                "url": "https://news.example/court-ruling",
                "domain": "news.example",
                "seendate": "20260101T120000Z",
                "language": "English",
            }]
        })) as mock_urlopen:
            results = GDELTClient().search("court ruling", rows=5)

        request = mock_urlopen.call_args.args[0]
        query = parse_qs(urlparse(request.full_url).query)
        self.assertEqual(query["query"], ["court ruling"])
        self.assertEqual(query["format"], ["json"])
        self.assertEqual(query["maxrecords"], ["5"])
        self.assertEqual(results[0]["source_type"], "GDELT News")
        self.assertEqual(results[0]["publisher"], "news.example")
        self.assertEqual(results[0]["url"], "https://news.example/court-ruling")

    def test_openai_summary_returns_claims_with_source_ids(self):
        source = ResearchSource.from_search_result({
            "title": "Court opinion",
            "url": "https://court.example/opinion",
        })
        source.content = "The court issued an opinion on January 1."
        payload = {
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "summary": "The court issued an opinion.",
                        "findings": [{
                            "claim": "An opinion was issued.",
                            "source_ids": [source.source_id],
                        }],
                        "conflicts": [],
                        "open_questions": [],
                    })
                }
            }]
        }
        with patch("research.urlopen", return_value=FakeResponse(payload)):
            result = OpenAIClient(api_key="test-key").summarize_findings(
                [source],
                "What happened?",
            )
        self.assertEqual(result["findings"][0]["source_ids"], [source.source_id])

    def test_gemini_draft_uses_generate_content_json_and_api_key_header(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Project("episode", temp_dir)
            project.add_source("Court record", "https://example.test/case")
            payload = {
                "candidates": [{
                    "content": {
                        "parts": [{
                            "text": json.dumps({
                                "scenes": [{
                                    "title": "Opening",
                                    "duration": 30,
                                    "narration": "A verified fact.",
                                    "cue": "Pause for evidence.",
                                    "source_urls": ["https://example.test/case"],
                                }]
                            })
                        }]
                    }
                }]
            }
            with patch("research.urlopen", return_value=FakeResponse(payload)) as mock_urlopen:
                result = GeminiClient(api_key="gemini-test-key").draft_episode(
                    project,
                    "Draft an outline",
                )

        request = mock_urlopen.call_args.args[0]
        body = json.loads(request.data)
        self.assertEqual(result[0]["source_urls"], ["https://example.test/case"])
        self.assertEqual(request.get_header("X-goog-api-key"), "gemini-test-key")
        self.assertTrue(request.full_url.endswith(":generateContent"))
        self.assertEqual(body["generationConfig"]["responseMimeType"], "application/json")

    def test_gemini_summary_returns_source_linked_findings(self):
        source = ResearchSource.from_search_result({
            "title": "Court opinion",
            "url": "https://court.example/opinion",
        })
        source.content = "The court issued an opinion on January 1."
        payload = {
            "candidates": [{
                "content": {
                    "parts": [{
                        "text": json.dumps({
                            "summary": "The court issued an opinion.",
                            "findings": [{
                                "claim": "An opinion was issued.",
                                "source_ids": [source.source_id],
                            }],
                            "conflicts": [],
                            "open_questions": [],
                        })
                    }]
                }
            }]
        }
        with patch("research.urlopen", return_value=FakeResponse(payload)):
            result = GeminiClient(api_key="gemini-test-key").summarize_findings(
                [source],
                "What happened?",
            )
        self.assertEqual(result["findings"][0]["source_ids"], [source.source_id])

    def test_ai_client_factory_selects_provider_from_environment(self):
        with patch.dict("os.environ", {"AI_PROVIDER": "gemini", "GEMINI_API_KEY": "test-key"}):
            client = create_ai_client()
        self.assertIsInstance(client, GeminiClient)

    def test_ai_client_factory_selects_ollama_without_a_key(self):
        client = create_ai_client("ollama")
        self.assertIsInstance(client, OllamaClient)


class SubtitleTests(unittest.TestCase):
    def test_capcut_script_export_splits_and_numbers_text_under_500_characters(self):
        long_text = ("A verified sentence about the case. " * 30).strip()
        chunks = split_tts_text(long_text)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(chunk) <= CAPCUT_MAX_CHARACTERS for chunk in chunks))

        with tempfile.TemporaryDirectory() as temp_dir:
            manifest = export_capcut_scripts([
                {"title": "Opening", "duration": 25, "narration": long_text},
                {"title": "Outcome", "duration": 20, "narration": "The court issued its ruling."},
            ], temp_dir)
            script_files = sorted(Path(temp_dir).glob("scene_*_part_*.txt"))
            contents = [path.read_text(encoding="utf-8") for path in script_files]
            instructions = (Path(temp_dir) / "CAPCUT_INSTRUCTIONS.txt").read_text(
                encoding="utf-8"
            )

        self.assertEqual(len(manifest), len(chunks) + 1)
        self.assertTrue(all(len(text) <= 500 for text in contents))
        self.assertEqual(script_files[0].name, "scene_001_part_01.txt")
        self.assertIn("scene_001_part_01.wav", instructions)
        self.assertEqual(manifest[-1]["target_start_seconds"], 25)

    def test_scene_subtitles_follow_timing_including_pause_scenes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(build_subtitles([
                {"text": "Opening", "duration": 5},
                {"text": "", "duration": 7},
                {"text": "Conclusion", "duration": 4},
            ], temp_dir))
            content = path.read_text(encoding="utf-8")

        self.assertIn("00:00:00,000 --> 00:00:05,000\nOpening", content)
        self.assertIn("00:00:12,000 --> 00:00:16,000\nConclusion", content)

    def test_missing_footage_placeholder_is_renderable_frame(self):
        frame = _placeholder_frame({
            "title": "Court evidence",
            "cue": "Play the verified recording /// pause",
        }, 640, 360)
        self.assertEqual(frame.shape, (360, 640, 3))


class BlueprintTests(unittest.TestCase):
    def test_blueprint_default_name_contains_sources_scenes_and_rights(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Project("episode", temp_dir)
            project.update_case_info(
                episode_name="Court Episode",
                case_name="Example case",
                outcome="Sentencing pending verification",
            )
            source = project.add_source(
                "Court record",
                "https://example.test/record",
                publisher="Court",
                notes="Verify sentencing.",
            )
            project.add_scene(
                "Evidence review",
                75,
                narration="A sourced narration.",
                cue="Pause for raw evidence.",
                source_ids=[source["id"]],
            )
            original = Path(temp_dir) / "licensed-audio.wav"
            original.write_bytes(b"audio")
            asset = project.add_asset(
                "audio",
                str(original),
                rights_status="licensed",
                attribution="Court archive",
            )

            pdf_path = Path(export_blueprint(project))

            self.assertEqual(pdf_path.name, "Court Episode.blueprint.pdf")
            self.assertTrue(pdf_path.read_bytes().startswith(b"%PDF-"))
            self.assertGreater(pdf_path.stat().st_size, 1000)


class SourceResearchTests(unittest.TestCase):
    def test_default_search_providers_include_keyless_gdelt_news(self):
        providers = SourceResearchEngine.default_providers()
        self.assertIn("gdelt", providers)

    def test_one_prompt_pipeline_drafts_only_from_retrieved_source_text(self):
        source = ResearchSource.from_search_result({
            "title": "Court opinion",
            "url": "https://court.example/opinion",
            "source_type": "court",
        })
        source.content = "The opinion affirmed the lower court's ruling."
        report = ResearchReport(query="Example v. State", sources=[source])

        class FakeEngine:
            async def research_topic(self, query, providers=None, rows_per_provider=5):
                self.query = query
                return report

        class FakeClient:
            def draft_episode(self, project, instruction, research_sources=None):
                self.project = project
                self.instruction = instruction
                self.research_sources = research_sources
                return [{"title": "Outcome", "duration": 30}]

        engine = FakeEngine()
        client = FakeClient()
        result = asyncio.run(research_and_draft_episode(
            engine,
            client,
            object(),
            "Draft a sourced episode.",
            query="Example v. State",
        ))

        self.assertEqual(engine.query, "Example v. State")
        self.assertEqual(result.report, report)
        self.assertEqual(result.scenes[0]["title"], "Outcome")
        self.assertEqual(client.research_sources, [source])

    def test_one_prompt_pipeline_refuses_to_draft_without_retrieved_text(self):
        source = ResearchSource.from_search_result({
            "title": "Search record",
            "url": "https://example.test/record",
        })

        class FakeEngine:
            async def research_topic(self, query, providers=None, rows_per_provider=5):
                return ResearchReport(query=query, sources=[source])

        with self.assertRaises(SourceResearchError):
            asyncio.run(research_and_draft_episode(
                FakeEngine(),
                object(),
                object(),
                "Draft a sourced episode.",
            ))

    def test_html_parser_extracts_clean_text_and_tables(self):
        text, tables, metadata = SourceResearchEngine._parse_body(
            b"""
            <html><head><title>Records</title><script>ignore()</script></head>
            <body><nav>Nav text</nav><main><p>Useful finding</p>
            <table><tr><th>Agency</th><th>Status</th></tr>
            <tr><td>Police</td><td>Released</td></tr></table></main></body></html>
            """,
            "text/html",
            "https://example.test/records",
        )
        self.assertIn("Useful finding", text)
        self.assertNotIn("ignore()", text)
        self.assertNotIn("Nav text", text)
        self.assertEqual(tables[0][0], {"Agency": "Police", "Status": "Released"})
        self.assertEqual(metadata["table_count"], 1)

    def test_cache_supports_edits_and_sync_state(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            cache = SourceCache(Path(temp_dir) / "research.sqlite3")
            source = ResearchSource.from_search_result({
                "title": "Court opinion",
                "url": "https://court.example/opinion",
                "source_type": "court",
            })
            cache.upsert(source)
            edited = cache.update(source.url, verified=True, rights_status="public_domain")
            self.assertTrue(edited.verified)
            self.assertEqual(edited.rights_status, "public_domain")
            self.assertEqual(len(cache.dirty_sources()), 1)

            synced = cache.sync(lambda record: "remote-123")
            self.assertEqual(synced[0].remote_id, "remote-123")
            self.assertEqual(cache.dirty_sources(), [])
            cache.update(source.url, title="Amended opinion")
            self.assertEqual(len(cache.dirty_sources()), 1)

    def test_search_refresh_preserves_cached_content_and_user_verification(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            cache = SourceCache(Path(temp_dir) / "research.sqlite3")
            source = ResearchSource.from_search_result({
                "title": "Court opinion",
                "url": "https://court.example/opinion",
            })
            source.content = "Extracted court text"
            source.tables = [[{"judge": "A. Judge"}]]
            source.verified = True
            source.rights_status = "licensed"
            cache.upsert(source)

            refreshed = ResearchSource.from_search_result({
                "title": "Updated title",
                "url": source.url,
            })
            cache.upsert(refreshed)
            cached = cache.get(source.url)

            self.assertEqual(cached.content, "Extracted court text")
            self.assertTrue(cached.verified)
            self.assertEqual(cached.rights_status, "licensed")
            self.assertEqual(cached.title, "Updated title")

    def test_async_search_supports_dynamic_providers_and_reports_failures(self):
        async def run_search():
            with tempfile.TemporaryDirectory() as temp_dir:
                engine = SourceResearchEngine(
                    cache_path=Path(temp_dir) / "cache.sqlite3",
                    max_workers=1,
                    providers={
                        "one": lambda query, rows: [{
                            "title": query,
                            "url": "https://example.test/source",
                            "snippet": "Open record",
                        }],
                        "broken": lambda query, rows: (_ for _ in ()).throw(
                            RuntimeError("provider unavailable")
                        ),
                    },
                )
                try:
                    return await engine.asearch("case records")
                finally:
                    engine.close()

        report = asyncio.run(run_search())
        self.assertEqual(report.sources[0].title, "case records")
        self.assertIn("broken", report.provider_errors)

    def test_public_url_validation_rejects_local_hosts(self):
        with self.assertRaises(InvalidSourceURLError):
            SourceResearchEngine._validate_public_url("http://127.0.0.1/private")

    def test_link_check_uses_head_and_does_not_read_source_body(self):
        response = FakeResponse("", status_code=200)
        with tempfile.TemporaryDirectory() as temp_dir, \
                patch("source_research.socket.getaddrinfo", return_value=[
                    ("AF_INET", 1, 6, "", ("93.184.216.34", 443)),
                ]), \
                patch("source_research.requests.head", return_value=response) as head, \
                patch("source_research.requests.get") as get:
            with SourceResearchEngine(
                cache_path=Path(temp_dir) / "cache.sqlite3",
                per_host_delay=0,
            ) as engine:
                result = engine.check_link("https://example.test/record")

        self.assertEqual(result["status"], "available")
        self.assertEqual(result["http_status"], 200)
        self.assertTrue(head.call_args.kwargs["stream"])
        get.assert_not_called()

    def test_link_check_marks_restricted_and_failed_responses_for_manual_review(self):
        import requests

        with tempfile.TemporaryDirectory() as temp_dir, \
                patch("source_research.socket.getaddrinfo", return_value=[
                    ("AF_INET", 1, 6, "", ("93.184.216.34", 443)),
                ]), \
                patch("source_research.requests.head", side_effect=[
                    FakeResponse("", status_code=403),
                    requests.Timeout("timed out"),
                ]):
            with SourceResearchEngine(
                cache_path=Path(temp_dir) / "cache.sqlite3",
                per_host_delay=0,
            ) as engine:
                restricted = engine.check_link("https://example.test/restricted")
                failed = engine.check_link("https://example.test/timeout")

        self.assertEqual(restricted["status"], "check_manually")
        self.assertEqual(restricted["http_status"], 403)
        self.assertEqual(failed["status"], "check_manually")
        self.assertEqual(failed["http_status"], 0)

    def test_link_check_validates_redirect_targets_before_requesting_them(self):
        redirect = FakeResponse(
            "",
            headers={"Location": "http://127.0.0.1/private"},
            status_code=302,
        )
        with tempfile.TemporaryDirectory() as temp_dir, \
                patch("source_research.socket.getaddrinfo", side_effect=[
                    [("AF_INET", 1, 6, "", ("93.184.216.34", 443))],
                    [("AF_INET", 1, 6, "", ("127.0.0.1", 80))],
                ]), \
                patch("source_research.requests.head", return_value=redirect) as head:
            with SourceResearchEngine(
                cache_path=Path(temp_dir) / "cache.sqlite3",
                per_host_delay=0,
            ) as engine:
                result = engine.check_link("https://example.test/redirect")

        self.assertEqual(result["status"], "check_manually")
        head.assert_called_once()

    def test_fetch_reports_rate_limit_and_retry_after(self):
        response = FakeResponse(
            {"error": "slow down"},
            headers={"Retry-After": "30"},
            status_code=429,
        )
        with tempfile.TemporaryDirectory() as temp_dir, \
                patch("source_research.socket.getaddrinfo", return_value=[
                    ("AF_INET", 1, 6, "", ("93.184.216.34", 443)),
                ]), \
                patch("source_research.requests.get", return_value=response):
            with SourceResearchEngine(
                cache_path=Path(temp_dir) / "cache.sqlite3",
                per_host_delay=0,
            ) as engine:
                with self.assertRaises(RateLimitedError) as raised:
                    engine.fetch("https://example.test/record")
        self.assertEqual(raised.exception.retry_after, 30)

    def test_direct_media_download_checks_type_and_writes_file(self):
        response = FakeResponse(
            b"video",
            headers={
                "Content-Type": "video/mp4",
                "Content-Length": "5",
            },
        )
        with tempfile.TemporaryDirectory() as temp_dir, \
                patch("source_research.socket.getaddrinfo", return_value=[
                    ("AF_INET", 1, 6, "", ("93.184.216.34", 443)),
                ]), \
                patch("source_research.requests.get", return_value=response):
            with SourceResearchEngine(
                cache_path=Path(temp_dir) / "cache.sqlite3",
                per_host_delay=0,
            ) as engine:
                downloaded = engine.download_media(
                    "https://media.example/evidence.mp4",
                    Path(temp_dir) / "downloads",
                    "video",
                )
                self.assertEqual(downloaded.name, "evidence.mp4")
                self.assertEqual(downloaded.read_bytes(), b"video")

    def test_direct_media_download_rejects_non_media_response(self):
        response = FakeResponse(
            "<html>Not a video</html>",
            headers={"Content-Type": "text/html"},
        )
        with tempfile.TemporaryDirectory() as temp_dir, \
                patch("source_research.socket.getaddrinfo", return_value=[
                    ("AF_INET", 1, 6, "", ("93.184.216.34", 443)),
                ]), \
                patch("source_research.requests.get", return_value=response):
            with SourceResearchEngine(
                cache_path=Path(temp_dir) / "cache.sqlite3",
                per_host_delay=0,
            ) as engine:
                with self.assertRaises(MediaDownloadError):
                    engine.download_media(
                        "https://media.example/watch",
                        Path(temp_dir) / "downloads",
                        "video",
                    )

    def test_fetch_parses_and_caches_public_html(self):
        response = FakeResponse(
            "<html><head><title>Court record</title></head>"
            "<body><main><p>Verified public docket text</p></main></body></html>",
            headers={"Content-Type": "text/html; charset=utf-8"},
        )
        with tempfile.TemporaryDirectory() as temp_dir, \
                patch("source_research.socket.getaddrinfo", return_value=[
                    ("AF_INET", 1, 6, "", ("93.184.216.34", 443)),
                ]), \
                patch("source_research.requests.get", return_value=response) as get:
            with SourceResearchEngine(
                cache_path=Path(temp_dir) / "cache.sqlite3",
                per_host_delay=0,
            ) as engine:
                first = engine.fetch("https://court.example/docket")
                second = engine.fetch("https://court.example/docket")

        self.assertIn("Verified public docket text", first.content)
        self.assertEqual(first.metadata["title"], "Court record")
        self.assertEqual(second.content, first.content)
        get.assert_called_once()

    def test_parser_extracts_pdf_text_and_csv_rows(self):
        buffer = io.BytesIO()
        document = canvas.Canvas(buffer)
        document.drawString(72, 720, "Court hearing transcript")
        document.save()
        text, tables, metadata = SourceResearchEngine._parse_body(
            buffer.getvalue(),
            "application/pdf",
            "https://court.example/transcript.pdf",
        )
        self.assertIn("Court hearing transcript", text)
        self.assertEqual(metadata["format"], "pdf")
        self.assertEqual(tables, [])

        csv_text, csv_tables, csv_meta = SourceResearchEngine._parse_body(
            b"date,status\n2025-01-01,released\n",
            "text/csv",
            "https://agency.example/releases.csv",
        )
        self.assertEqual(csv_tables[0][0]["status"], "released")
        self.assertEqual(csv_meta["row_count"], 1)


if __name__ == "__main__":
    unittest.main()
