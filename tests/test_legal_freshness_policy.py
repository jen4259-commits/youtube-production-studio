import unittest, asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
from crushd_script_gate import build_review, validate
from diamond_editorial_integrity import template, validate as validate_final
from evidence_discovery import search_evidence

KEYS = ("law_at_incident_date", "current_law_and_precedent", "material_changes_and_interpretations")

class LegalFreshnessPolicyTests(unittest.TestCase):
    def test_old_script_review_cannot_skip_freshness_checks(self):
        p=SimpleNamespace(case_info={},sources=[{"id":"s","url":"https://example.test/order"}],scenes=[{"id":"a","source_ids":["s"],"dialogue":[{"speaker":"justice","text":"The court ruled."}]}])
        review=build_review(p)
        for k in KEYS:
            self.assertIn(k, review["checks"])
            self.assertIn("Unresolved editorial check: "+k,validate(review,review))
    def test_final_render_review_requires_legal_freshness(self):
        review=template()
        for k in KEYS:
            self.assertIn(k,review["checks"])
            self.assertTrue(any(e.startswith(k+":") for e in validate_final(review,"hash")))
    def test_discovery_searches_both_historical_and_current_law(self):
        engine=SimpleNamespace(research_topic=AsyncMock(return_value=SimpleNamespace(sources=[],provider_errors={})))
        asyncio.run(search_evidence(engine,"Example Case",legal=True))
        queries=[c.args[0] for c in engine.research_topic.call_args_list]
        self.assertTrue(any("law in effect incident date" in q for q in queries))
        self.assertTrue(any("statutory amendments subsequent appellate" in q for q in queries))
