import unittest
from types import SimpleNamespace
from unittest.mock import patch
from production_validation import inspect_loudness

class LocalAudioMeasurementTests(unittest.TestCase):
    def measure(self, stderr):
        with patch("production_validation.shutil.which",return_value="ffmpeg"), patch("production_validation.subprocess.run",return_value=SimpleNamespace(returncode=0,stderr=stderr)):
            return inspect_loudness("fixture.mp4", 20)

    def test_final_summary_not_instantaneous_reading(self):
        report=self.measure("I: -30.0 LUFS\nSummary:\n  Integrated loudness:\n    I: -14.2 LUFS\n  True peak:\n    Peak: -1.5 dBFS\n")
        self.assertEqual(report["status"],"measured")
        self.assertEqual(report["integrated_lufs"],-14.2)
        self.assertEqual(report["true_peak_dbfs"],-1.5)
        self.assertFalse(report["publication_clearance"])

    def test_high_peak_flagged(self):
        report=self.measure("Summary:\n I: -14.0 LUFS\n Peak: 0.2 dBFS")
        self.assertEqual(report["status"],"measured_with_review_flags")
        self.assertTrue(report["warnings"])

    def test_missing_summary_fails_to_measure(self):
        self.assertEqual(self.measure("no summary")["status"],"measurement_unavailable")
