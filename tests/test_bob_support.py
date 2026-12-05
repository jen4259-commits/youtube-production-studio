import unittest
from bob_support import support_prompt

class BobTests(unittest.TestCase):
    def setUp(self):
        self.config = {"enabled": True, "support_url": "https://example.org/support"}
        self.context = {"view": "home"}

    def test_opt_in_and_configured_link(self):
        self.assertIsNotNone(support_prompt(self.config, self.context, 4000))
        self.assertIsNone(support_prompt({"enabled": True}, self.context, 4000))

    def test_suppress_sensitive_context(self):
        for flag in ("breaking", "missing_person", "sensitive", "dismissed_session"):
            self.assertIsNone(support_prompt(self.config, {**self.context, flag: True}, 4000))
        self.assertIsNone(support_prompt(self.config, {"view": "case_detail"}, 4000))

    def test_frequency_limit(self):
        self.assertIsNone(support_prompt(self.config, {**self.context, "last_shown_seconds": 3000}, 4000))
        self.assertIsNotNone(support_prompt(self.config, {**self.context, "last_shown_seconds": 1000}, 4000))

    def test_bob_quotes_justice(self):
        self.assertIn('"justice"', support_prompt(self.config, self.context, 4000)["message"])
