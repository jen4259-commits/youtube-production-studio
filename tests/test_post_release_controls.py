import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from netflix_studio_engine.post_release_controls import verify_hls, record_release

class PostReleaseTests(unittest.TestCase):
    def test_playlist_integrity_and_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"index.m3u8"
            s=p.parent/"seg.ts"
            s.write_bytes(b"synthetic byte fixture, not playable video")
            p.write_text("#EXTM3U\n#EXTINF:2.0,\nseg.ts\n#EXT-X-ENDLIST\n")
            r=verify_hls(p)
            self.assertFalse(r["playback_verified"])
            self.assertEqual(r["duration_seconds"],2)
            verify_hls(p,r)
            s.write_bytes(b"changed")
            with self.assertRaises(ValueError): verify_hls(p,r)
    def test_unsafe_or_incomplete_playlist(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"index.m3u8"
            for uri in ("../seg.ts","https://example.org/seg.ts","seg.ts?key=x"):
                p.write_text("#EXTM3U\n#EXTINF:2,\n"+uri+"\n#EXT-X-ENDLIST\n")
                with self.assertRaises(ValueError): verify_hls(p)
            p.write_text("#EXTM3U\n#EXTINF:2,\n#EXT-X-ENDLIST\n")
            with self.assertRaises(ValueError): verify_hls(p)
    def test_release_review_only_and_parent(self):
        db=sqlite3.connect(":memory:")
        try:
            with patch("netflix_studio_engine.post_release_controls.media_proof",return_value={"sha256":"a"*64}):
                r=record_release(db,"EP01","v1.0","fixture",10)
                self.assertFalse(r["publication_authorized"])
                record_release(db,"EP01","v1.1","fixture",10,"v1.0")
                with self.assertRaises(sqlite3.IntegrityError):
                    record_release(db,"EP01","v1.2","fixture",10,"v9.0")
                with self.assertRaises(sqlite3.IntegrityError):
                    record_release(db,"EP01","v1.0","fixture",10)
        finally: db.close()
