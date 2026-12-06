import tempfile
import unittest
from pathlib import Path
from diamond_legacy_timeline import timestamp,verify_ranges,csv_cuts,ep01_cuts

class LegacyTimelineTests(unittest.TestCase):
    def test_time(self):
        self.assertEqual(timestamp("01:02:03.5"),3723.5)
        for invalid in ("nan","-1","inf"):
            with self.assertRaises(ValueError):timestamp(invalid)
    def test_ranges(self):
        media=[{"path":"/private/raw.mp4","duration":100,"render_duration":99.99,"has_audio":True,"sha256":"fixture","cues":[]}]
        specs=[{"filename":"raw.mp4","start":0,"duration":80},{"filename":"raw.mp4","start":79,"duration":10},{"filename":"raw.mp4","start":90,"duration":10}]
        valid,issues=verify_ranges(specs,media)
        self.assertEqual(len(valid),1)
        self.assertEqual(len(issues),2)
        self.assertTrue(valid[0]["source_audio_available"])
        self.assertFalse(valid[0]["publication_approved"])
    def test_missing_or_ambiguous_source(self):
        specs=[{"filename":"raw.mp4","start":0,"duration":10}]
        rows=[{"path":"/a/raw.mp4","duration":30},{"path":"/b/raw.mp4","duration":30}]
        self.assertFalse(verify_ranges(specs,rows)[0])
    def test_csv(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"Cut_List.csv"
            path.write_text("Source_Clip,In_Time,Out_Time,Host_Speaker\\nraw.mp4,00:10,02:10,RAW_ONLY\\n".replace("\\n","\n"))
            self.assertEqual(csv_cuts(path)[0]["duration"],120)
    def test_script_not_executed(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"legacy.py"
            path.write_text("raise RuntimeError('never execute')\n"
                            "def ensure_raw_clips():\n"
                            "    bodycam = RAW_DIR / 'body.mp4'\n"
                            "    bystander_news = RAW_DIR / 'witness.mp4'\n"
                            "    local_booking = RAW_DIR / 'booking.mp4'\n"
                            "def main():\n"
                            "    add_seg(bodycam, start=1, duration=5)\n"
                            "    # BEAT 3: ACT 1\n"
                            "    add_seg(bodycam, start=10, duration=120)\n"
                            "    add_seg(bodycam, start=140, duration=vo_duration, mute=True)\n"
                            "    add_seg(local_booking, start=60, duration=90)\n")
            rows=ep01_cuts(path)
            self.assertEqual([r["duration"] for r in rows],[120,90])
