"""Preflight uses the same pinned host identity resolver as narration."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from diamond_preflight import audit


class ApprovedVoicePreflightTests(unittest.TestCase):
    def test_all_host_identities_are_checked_and_legacy_names_not_required(self):
        def identity(role):
            if role == "anon":
                raise ValueError("Approved reference missing or changed")
            return Path("/unused"), "Approved reference text", role + "-identity"

        with tempfile.TemporaryDirectory() as directory:
            with patch("crushd_voice_identity.load_role", side_effect=identity) as loader, \
                    patch("diamond_preflight.approved_episode_opening", return_value=Path("/unused/opening.mp4")):
                report = audit(directory)
        self.assertEqual([call.args[0] for call in loader.call_args_list], ["karma", "anon", "justice"])
        self.assertTrue(report["host_media"]["karma_approved_reference"])
        self.assertFalse(report["host_media"]["anon_approved_reference"])
        self.assertTrue(report["host_media"]["justice_approved_reference"])
        self.assertIn("Missing host asset: anon_approved_reference", report["blockers"])
        self.assertNotIn("Missing host asset: Karma_Voice_Sample 2.wav", report["blockers"])
        self.assertEqual(report["justice_voice_identity"], report["voice_identities"]["justice"])
        self.assertFalse(report["local_preflight_passed"])
