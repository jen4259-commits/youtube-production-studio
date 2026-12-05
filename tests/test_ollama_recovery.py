import io
import json
import unittest
from unittest.mock import patch, MagicMock
from urllib.error import HTTPError
from research import OllamaClient, ResearchServiceError

def failure(message):
    return HTTPError(OllamaClient.CHAT_URL, 500, "Internal Server Error", {},
                     io.BytesIO(json.dumps({"error": message}).encode()))

class OllamaRecoveryTests(unittest.TestCase):
    def test_retries_local_runner_failure(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({
            "message": {"content": '{"scenes": []}'}
        }).encode()
        with patch("research.urlopen", side_effect=[failure("runner failed"), response]) as call:
            self.assertEqual(OllamaClient(model="qwen3:4b")._generate_json([]), {"scenes": []})
            self.assertEqual(call.call_count, 2)
            second = call.call_args.args[0]
            self.assertEqual(second.full_url, OllamaClient.CHAT_URL)
            self.assertEqual(json.loads(second.data)["options"]["num_ctx"], 8192)

    def test_reports_runner_error_without_paid_fallback(self):
        with patch("research.urlopen", side_effect=[failure("out of memory"), failure("runner stopped")]) as call:
            with self.assertRaisesRegex(ResearchServiceError, "runner stopped"):
                OllamaClient(model="qwen3:4b")._generate_json([])
            self.assertEqual(call.call_count, 2)
