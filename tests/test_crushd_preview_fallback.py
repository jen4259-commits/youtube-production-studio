import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from crushd_preview_fallback import render_with_fallback

class PreviewFallbackTests(unittest.TestCase):
    def setUp(self):
        self.project=SimpleNamespace(total_duration=lambda:82.32)
        self.free=lambda:20_000_000_000
    def test_one_technical_fallback(self):
        calls=[]
        def render(project,path,**kw):
            calls.append(kw)
            if len(calls)==1:raise OSError("encoder failed")
        with tempfile.TemporaryDirectory() as tmp:
            output,measured,attempts=render_with_fallback(self.project,tmp,render,
                lambda p:dict(duration=82.32,has_audio=True,width=640,height=360),self.free)
            self.assertEqual(len(calls),2)
            self.assertIn("FALLBACK",output.name)
            self.assertEqual([a["status"] for a in attempts],["technical_failure","validated"])
            self.assertFalse(json.loads((Path(tmp)/"render_attempts.json").read_text())["publication_approved"])
    def test_invalid_media_does_not_trigger_retry(self):
        calls=[]
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                render_with_fallback(self.project,tmp,lambda *a,**k:calls.append(k),
                    lambda p:dict(duration=82.32,has_audio=False,width=960,height=540),self.free)
        self.assertEqual(len(calls),1)
    def test_missing_media_does_not_trigger_retry(self):
        calls=[]
        def render(*args,**kwargs):
            calls.append(kwargs)
            raise FileNotFoundError("missing original recording")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                render_with_fallback(self.project,tmp,render,lambda p:{},self.free)
        self.assertEqual(len(calls),1)
    def test_reserve_blocks_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(RuntimeError):
                render_with_fallback(self.project,tmp,lambda *a,**k:self.fail("render should not run"),lambda p:{},lambda:0)
