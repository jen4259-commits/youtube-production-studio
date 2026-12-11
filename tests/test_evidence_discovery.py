import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from evidence_discovery import search_evidence, lanes_for, evidence_kind, VIDEO_SEARCH_SUFFIXES
from source_research import ResearchSource

class EvidenceDiscoveryTests(unittest.TestCase):
    def test_all_lanes_run_even_when_news_and_records_succeed(self):
        src=ResearchSource("a","Case records","https://documentcloud.org/documents/1",content="Case evidence")
        engine=SimpleNamespace(research_topic=AsyncMock(side_effect=[
            SimpleNamespace(sources=[src],provider_errors={}),
            SimpleNamespace(sources=[],provider_errors={"recent_news":"blocked"}),
            SimpleNamespace(sources=[],provider_errors={}),
            SimpleNamespace(sources=[],provider_errors={}),
            SimpleNamespace(sources=[src],provider_errors={}),
        ]))
        report=asyncio.run(search_evidence(engine,"Case"))
        self.assertEqual(engine.research_topic.call_count,5)
        self.assertEqual(len(report.sources),1)
        self.assertEqual(src.metadata["discovery_lanes"],["public_records","news_context"])
        self.assertIn("official_release:recent_news",report.provider_errors)
        self.assertIn("muckrock",engine.research_topic.call_args_list[0].kwargs["providers"])

    def test_explicit_filters_apply_to_every_lane(self):
        good=ResearchSource("a","Subway case","https://agency.gov/video",content="Subway police record")
        bad=ResearchSource("b","Subway case podcast","https://agency.gov/podcast",content="Subway podcast")
        fake=ResearchSource("c","Subway case","https://agency.gov.example/story",content="Subway police record")
        engine=SimpleNamespace(research_topic=AsyncMock(return_value=SimpleNamespace(sources=[good,bad,fake],provider_errors={})))
        result=asyncio.run(search_evidence(engine,"subway site:gov -podcast"))
        self.assertEqual([x.url for x in result.sources],[good.url])
        self.assertEqual(evidence_kind(good),"government_host")
        self.assertEqual(evidence_kind(fake),"other")

    def test_auditor_video_search_is_an_independent_pass(self):
        self.assertTrue(any("auditor" in suffix for suffix in VIDEO_SEARCH_SUFFIXES))
        self.assertIn("auditor_footage",[lane for lane,_,_ in lanes_for("case")])

    def test_legal_research_searches_historical_and_named_publishers(self):
        engine=SimpleNamespace(research_topic=AsyncMock(return_value=SimpleNamespace(sources=[],provider_errors={})))
        asyncio.run(search_evidence(engine,"Fictional Example",legal=True))
        calls=engine.research_topic.call_args_list
        for domain in ("lawandcrime.com","courttv.com","nbcnews.com","cnn.com","cbc.ca"):
            self.assertTrue(any(domain in c.args[0] and "historical_news" in c.kwargs["providers"] for c in calls),domain)
        self.assertTrue(any("recent_news" in c.kwargs["providers"] for c in calls))
        self.assertTrue(any("historical_news" in c.kwargs["providers"] for c in calls))

    def test_raw_publisher_recordings_have_independent_historical_lane(self):
        engine=SimpleNamespace(research_topic=AsyncMock(return_value=SimpleNamespace(sources=[],provider_errors={})))
        asyncio.run(search_evidence(engine,"Fictional Example",legal=True))
        calls=engine.research_topic.call_args_list
        matches=[call for call in calls if '"raw video"' in call.args[0] and '"raw interview"' in call.args[0]]
        self.assertEqual(len(matches),1)
        self.assertIn("Fictional Example",matches[0].args[0])
        self.assertIn("historical_news",matches[0].kwargs["providers"])

    def test_historical_news_does_not_change_recent_news_cutoff(self):
        from unittest.mock import patch,MagicMock
        from source_research import search_recent_news
        response=MagicMock()
        response.__enter__.return_value=response
        response.status_code=200
        response.iter_content.return_value=[b"""<rss><channel><item>
          <title>Fictional Example</title><link>https://example.invalid/report</link>
          <pubDate>Mon, 01 Jan 2001 12:00:00 GMT</pubDate>
          <source>Example reporting</source></item></channel></rss>"""]
        with patch("source_research.requests.get",return_value=response):
            self.assertEqual(search_recent_news("Fictional Example",3),[])
            rows=search_recent_news("Fictional Example",3,historical=True)
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]["url"],"https://example.invalid/report")
