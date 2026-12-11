import contextlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from scripts import studio_media_gate as gate
from scripts.assemble_all_episodes_v10 import main

class VerifiedMasterTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.episode=self.root/"EP-01"
        self.raw=self.episode/"RAW_CLIPS"
        self.raw.mkdir(parents=True)
        self.source=self.raw/"fixture.mp4"
        self.srt=self.episode/"fixture.srt"
        self.srt.write_text("1\n00:00:00,000 --> 00:00:00,900\nTEST FIXTURE\n")
        (self.episode/"precision_timeline.txt").write_text("file '"+str(self.source)+"'\n")
        self.output=self.episode/"08_EXPORTS/EP-01_PICTURE_LOCK_ALL_CAPTIONS_BURNED.mp4"
        self.receipt=self.output.with_suffix(".media-receipt.json")

    def fixture(self):
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=s=160x90:r=10:d=1","-f","lavfi","-i","sine=frequency=440:duration=1","-c:v","libx264","-c:a","aac","-shortest",str(self.source)],check=True)

    def args(self, duration="1"):
        return ["--ep","EP-01","--dir",str(self.root),"--fix-black","--duration",duration,"--subtitle",str(self.srt)]

    def test_dry_run_no_success_or_receipt(self):
        out=io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(self.args()+["--dry-run"]),0)
        self.assertIn("PLAN ONLY",out.getvalue())
        self.assertNotIn("[OK]",out.getvalue())
        self.assertFalse(self.receipt.exists())

    def test_real_master_and_no_overwrite(self):
        self.fixture()
        self.assertEqual(main(self.args()),0)
        result=gate.verify("master",self.output,self.receipt)
        self.assertFalse(result["publication_approved"])
        before=self.output.read_bytes()
        self.assertNotEqual(main(self.args()),0)
        self.assertEqual(self.output.read_bytes(),before)

    def test_wrong_length_issues_no_receipt(self):
        self.fixture()
        self.assertNotEqual(main(self.args("3")),0)
        self.assertFalse(self.receipt.exists())

    def test_tamper_rejected(self):
        self.fixture()
        gate.issue("master",self.source,self.receipt.parent.parent/"source.receipt.json",expected_duration=1)
        with self.source.open("ab") as f:f.write(b"tamper")
        with self.assertRaises(gate.MediaRejected):
            gate.verify("master",self.source,self.receipt.parent.parent/"source.receipt.json")
