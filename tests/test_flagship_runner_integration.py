import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class FlagshipRunnerIntegrationTests(unittest.TestCase):
    def run_cli(self, *args):
        runner = Path(__file__).resolve().parents[1] / "studio_runner.py"
        return subprocess.run([sys.executable, str(runner), "flagship-preflight", *args],
                              capture_output=True, text=True, check=False)

    def test_tool_discovery_is_not_compute_or_gpu_authorization(self):
        proc = self.run_cli()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        actual = json.loads(proc.stdout)
        self.assertFalse(actual["paid_compute_authorized"])
        self.assertFalse(actual["gpu_runtime_verified"])
        self.assertIn("ffmpeg", actual["tools"])

    def test_incomplete_arguments_fail(self):
        proc = self.run_cli("--media", "missing.mp4")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("Provide both", proc.stderr)

    def test_missing_media_does_not_issue_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "receipt.json"
            proc = self.run_cli("--media", str(p.with_suffix(".mp4")), "--receipt", str(p))
            self.assertNotEqual(proc.returncode, 0)
            self.assertFalse(p.exists())
