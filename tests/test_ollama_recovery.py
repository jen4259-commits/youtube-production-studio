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
    @patch.dict("os.environ", {"OLLAMA_NUM_CTX": "8192", "OLLAMA_FALLBACK_MODEL": ""})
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

    def test_context_bounded_from_first_request_and_local_fallback(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({
            "message": {"content": '{"scenes": []}'}
        }).encode()
        with patch.dict("os.environ", {"OLLAMA_NUM_CTX": "4096",
                                      "OLLAMA_FALLBACK_MODEL": "qwen3:1.7b"}):
            with patch("research.urlopen", side_effect=[failure("signal: killed"), response]) as call:
                OllamaClient(model="qwen3:4b")._generate_json([])
                requests = [json.loads(item.args[0].data) for item in call.call_args_list]
                self.assertEqual([r["model"] for r in requests], ["qwen3:4b", "qwen3:1.7b"])
                self.assertTrue(all(r["options"]["num_ctx"] == 4096 for r in requests))
                self.assertTrue(all(r["keep_alive"] == 0 and r["think"] is False for r in requests))

    def test_repeat_limit_changes_sampling_without_losing_sources(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            {"message":{"content":'{"groups":[]}'}}).encode()
        messages = [{"role":"user","content":"source evidence"}]
        with patch.dict("os.environ", {"OLLAMA_NUM_CTX":"8192","OLLAMA_FALLBACK_MODEL":""}):
            with patch("research.urlopen", side_effect=[failure("prediction aborted, token repeat limit reached"),response]) as call:
                OllamaClient(model="qwen3:1.7b")._generate_json(messages)
                first, second = [json.loads(c.args[0].data) for c in call.call_args_list]
                self.assertEqual(first["messages"],second["messages"])
                self.assertEqual(first["options"]["num_ctx"],second["options"]["num_ctx"])
                self.assertGreater(second["options"]["repeat_penalty"],1)
