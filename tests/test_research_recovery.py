import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock
from source_research import SourceResearchEngine, ResearchReport, ResearchSource

class ResearchRecoveryTests(unittest.TestCase):
    def test_blocked_host_does_not_consume_all_fetches(self):
        with tempfile.TemporaryDirectory() as directory:
            with SourceResearchEngine(Path(directory) / "cache.db", providers={}) as engine:
                records = [ResearchSource.from_search_result({"url": f"https://blocked.example/{i}"})
                           for i in range(10)]
                good = ResearchSource.from_search_result({"url": "https://court.example/opinion"})
                good.content = "A court opinion."
                records.append(good)
                engine.asearch = AsyncMock(return_value=ResearchReport(query="case", sources=records))
                requested = []
                async def fake_fetch(urls):
                    urls = list(urls)
                    requested.extend(urls)
                    return [{"url": url, "error": "403 Forbidden"} if "blocked" in url
                            else good for url in urls]
                engine.fetch_many = fake_fetch
                result = asyncio.run(engine.research_topic("case"))
                self.assertEqual(result.sources, [good])
                self.assertEqual(sum("blocked" in url for url in requested), 1)
                self.assertIn("fetch", result.provider_errors)

    def test_recent_news_is_independent_provider(self):
        self.assertIn("recent_news", SourceResearchEngine.default_providers())

    def test_quick_prompt_direct_sources_avoid_unrelated_registry_results(self):
        from source_research import research_and_draft_episode
        sources = [ResearchSource.from_search_result({"url": f"https://example{i}.org/case"})
                   for i in range(2)]
        for source in sources:
            source.content = "Public case record."
        class FakeEngine:
            fetch_many = AsyncMock(return_value=sources)
            research_topic = AsyncMock(side_effect=AssertionError("unexpected registry search"))
        class Client:
            def draft_episode(self, project, instruction, research_sources):
                self.sources = research_sources
                return [{"title": "Case", "duration": 30}]
        engine, client = FakeEngine(), Client()
        prompt = "Case name " + " ".join(source.url for source in sources)
        result = asyncio.run(research_and_draft_episode(engine, client, object(), prompt))
        self.assertEqual(result.report.sources, sources)
        self.assertEqual(client.sources, sources)
        engine.research_topic.assert_not_awaited()
