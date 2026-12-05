import unittest
import asyncio
from unittest.mock import AsyncMock, Mock
from research import ResearchServiceError
from editorial_radar import scan
from types import SimpleNamespace
from datetime import datetime
from zoneinfo import ZoneInfo
from editorial_radar import rank_groups, release_plan

def source(id, host, content="record " * 100):
    return SimpleNamespace(source_id=id, url=f"https://{host}/{id}", content=content)

class RadarTests(unittest.TestCase):
    def test_rank_separate_cases_and_reject_invented_sources(self):
        sources = [source("a","court.example"),source("b","news.example"),source("c","police.example")]
        groups = [{"title":"invented","source_ids":["fake"]},{"title":"single","source_ids":["c"]},
                  {"title":"strong","source_ids":["a","b"]},{"title":"duplicate","source_ids":["a"]}]
        result = rank_groups(groups,sources)
        self.assertEqual([r["title"] for r in result],["strong","single"])
        self.assertEqual(result[0]["runtime"],"undetermined")
    def test_existing_title_excluded(self):
        self.assertEqual(rank_groups([{"title":"Existing","source_ids":["a"]}],[source("a","court.example")],existing_titles=["existing"]),[])
    def test_teaser_waits_for_confirmed_episode(self):
        now = datetime(2026,12,5,18,tzinfo=ZoneInfo("America/Chicago"))
        plan = release_plan(now,[])
        self.assertEqual(plan["next_day"],"2026-12-06")
        self.assertEqual(plan["shorts_today"]["status"],"waiting_for_confirmed_episode")
        self.assertEqual(release_plan(now,[],"case-1")["shorts_today"]["episode_id"],"case-1")

    def test_generic_guide_and_fake_preferred_match_rejected(self):
        a = source("a","news.example","A privacy guide about removing data.")
        a.title = "Public Records Data Guide to Removing Personal Information"
        b = source("b","court.example","Warren Sapp appears in a court record.")
        b.title = "Warren Sapp court appearance"
        c = source("c","news.example","Another unrelated case.")
        c.title = "Unrelated case"
        groups = [{"title":a.title,"source_ids":["a"]},
                  {"title":"Warren Sapp alleged arrest","source_ids":["c"]},
                  {"title":"Warren Sapp court appearance","source_ids":["b"]}]
        result = rank_groups(groups,[a,b,c],preferred="Warren Sapp")
        self.assertEqual(len(result),1)
        self.assertTrue(result[0]["preferred_match"])

    def test_scan_recovers_with_smaller_batches(self):
        records = [source(str(i),f"news{i}.example", "Specific event details.") for i in range(6)]
        for i, item in enumerate(records):
            item.title = f"Case {i}"
            item.published_at = "2026-12-05"
        engine = SimpleNamespace(research_topic=AsyncMock(return_value=SimpleNamespace(sources=records,provider_errors={})))
        client = SimpleNamespace(_generate_json=Mock(side_effect=[
            ResearchServiceError("repeat limit"),
            {"groups":[{"title":"Case 0","source_ids":["1"]}]},
            {"groups":[{"title":"Case 3","source_ids":["1"]}]}
        ]))
        result, errors = asyncio.run(scan(engine,client,["bodycam"]))
        self.assertEqual(len(result),2)
        self.assertIn("grouping_1",errors)
        self.assertEqual(client._generate_json.call_count,3)

    def test_preferred_articles_use_one_dossier_not_three_episodes(self):
        records = [
            source("a","news1.example","Warren Sapp jail release coverage."),
            source("b","news2.example","Warren Sapp public records arrest coverage."),
            source("c","news3.example","Warren Sapp reporter exchange coverage."),
            source("d","news4.example","Separate case details."),
        ]
        groups = [{"title":"Warren Sapp jail release","source_ids":["a"]},
                  {"title":"Warren Sapp records arrest","source_ids":["b"]},
                  {"title":"Warren Sapp reporter exchange","source_ids":["c"]},
                  {"title":"Separate incident","source_ids":["d"]}]
        result = rank_groups(groups,records,preferred="Warren Sapp")
        self.assertEqual(len(result),2)
        self.assertEqual(result[0]["source_count"],3)
        self.assertEqual(result[0]["distinct_hosts"],3)
        self.assertTrue(result[0]["incident_relationship_review_required"])
        self.assertEqual(result[1]["title"],"Separate incident")

    def test_buzzword_search_matches_city_aliases_without_merging_incidents(self):
        a = source("a", "news1.example", "A deadly incident on a New York City subway.")
        b = source("b", "news2.example", "A separate Brooklyn subway incident.")
        c = source("c", "news3.example", "An incident on a Chicago subway.")
        groups = [{"title":"New York City subway fatality","source_ids":["a"]},
                  {"title":"Brooklyn subway incident","source_ids":["b"]},
                  {"title":"Chicago subway incident","source_ids":["c"]}]
        result = rank_groups(groups, [a,b,c], preferred="BREAKING NYC SUBWAY")
        self.assertEqual(len(result),3)
        self.assertTrue(result[0]["preferred_match"])
        self.assertTrue(result[1]["preferred_match"])
        self.assertFalse(result[2]["preferred_match"])
        self.assertTrue(all(r["source_count"]==1 for r in result))

    def test_topic_search_does_not_quote_buzzwords(self):
        from editorial_radar import preferred_queries, matches_preference
        self.assertEqual(preferred_queries("BREAKING NYC SUBWAY"),["nyc subway","New York City subway incident"])
        self.assertTrue(matches_preference("Man fatally stabbed in Manhattan subway","NYC subway killing"))
        self.assertFalse(matches_preference("Nonfatal subway service disruption in Boston","NYC subway killing"))
        self.assertFalse(matches_preference("Sapp appeared in court","Warren Sapp"))
        self.assertEqual(preferred_queries("Warren Sapp")[0],"Warren Sapp")

    def test_google_style_filters_and_synonyms(self):
        from google_query import SearchQuery
        query=SearchQuery('(NYC OR "New York City") subway (killing OR stabbing) -podcast site:example.org after:2026-12-01')
        good=SimpleNamespace(title="Man fatally stabbed on Manhattan MTA train platform",url="https://news.example.org/story",published_at="2026-12-04",content="")
        self.assertTrue(query.matches(good))
        self.assertFalse(query.matches(SimpleNamespace(**{**vars(good),"content":"podcast"})))
        self.assertFalse(query.matches(SimpleNamespace(**{**vars(good),"url":"https://example.org.fake/story"})))
        self.assertFalse(query.matches(SimpleNamespace(**{**vars(good),"published_at":""})))
        self.assertFalse(query.matches(SimpleNamespace(**{**vars(good),"published_at":"2026-11-30"})))
        self.assertFalse(query.matches(SimpleNamespace(**{**vars(good),"title":"Boston subway fatality"})))

    def test_explicit_phrase_and_negative_site(self):
        from google_query import SearchQuery
        q=SearchQuery('"public records" -site:bad.example filetype:pdf before:2026-12-05')
        good=SimpleNamespace(title="Public records release",url="https://court.example/a.pdf",published_at="2026-12-04",content="")
        self.assertTrue(q.matches(good))
        self.assertFalse(q.matches(SimpleNamespace(**{**vars(good),"title":"Records available to the public"})))
        self.assertFalse(q.matches(SimpleNamespace(**{**vars(good),"url":"https://bad.example/a.pdf"})))

    def test_preferred_topic_can_match_retrieved_body_not_generated_title(self):
        a=source("a","news.example","Police say the deadly attack happened on a Manhattan subway platform.")
        a.title="Man dies after attack"
        result=rank_groups([{"title":a.title,"source_ids":["a"]}],[a],preferred="NYC subway killing")
        self.assertTrue(result[0]["preferred_match"])

    def test_operator_query_not_rewritten(self):
        from editorial_radar import preferred_queries
        q='NYC subway (killing OR stabbing) -reaction after:2026-12-01'
        self.assertEqual(preferred_queries(q),[q])

    def test_unquoted_multiword_concepts_match_aliases(self):
        from google_query import SearchQuery
        q=SearchQuery("New York City subway killing")
        self.assertTrue(q.matches(SimpleNamespace(title="Deadly attack on Manhattan MTA platform")))
        self.assertTrue(SearchQuery("body camera").matches(SimpleNamespace(title="Bodycam footage released")))
        self.assertEqual(SearchQuery('NYC subway -podcast site:gov after:2026-12-01').registry_text(),"NYC subway")
