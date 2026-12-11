import hashlib, json, shutil, subprocess, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from crushd_director_bridge import validate, process, digest

class DirectorBridgeTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.ref=self.root/"master.wav"
        self.ref.write_bytes(b"test only")
        self.voice="fixture-identity"
        self.image=self.root/"fixture.png"
        self.image.write_bytes(b"synthetic fixture")
        self.audio=self.root/"voice.wav"
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","sine=frequency=440:duration=1","-c:a","pcm_s16le",str(self.audio)],check=True)
        self.identity=dict(episode="TEST",scene_id="s",turn=1,part=1,speaker="karma",script_sha256="test",audio_sha256=digest(self.audio),image_sha256=digest(self.image),duration=1.0,prompt="TEST ONLY",voice_identity=self.voice)
        self.approval=patch("crushd_director_bridge.load_role",return_value=(self.ref,"fixture",self.voice))
        self.approval.start();self.addCleanup(self.approval.stop)
        self.pin=patch.dict("crushd_director_bridge.MASTERS",{"karma":digest(self.ref)});self.pin.start();self.addCleanup(self.pin.stop)
    def queue(self,**changes):
        identity=dict(self.identity,**changes)
        key=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()[:24]
        p=self.root/key;p.mkdir()
        shutil.copyfile(self.audio,p/"voice.wav")
        shutil.copyfile(self.image,p/"reference.png")
        (p/"job.json").write_text(json.dumps(dict(identity,job_id=key,schema_version=1,private_only=True,image="reference.png",audio="voice.wav")))
        return p
    def test_exact_inputs(self):
        p=self.queue()
        self.assertEqual(validate(p)[0]["speaker"],"karma")
        (p/"voice.wav").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"audio changed"):validate(p)
    def test_legacy_or_changed_identity(self):
        for value in ("","different"):
            with self.assertRaises(ValueError):validate(self.queue(voice_identity=value))
    def test_justice_ref_must_be_canonical(self):
        with self.assertRaisesRegex(ValueError,"canonical"):validate(self.queue(speaker="justice"))
    def test_disk_reserve(self):
        with patch("crushd_director_bridge.shutil.disk_usage",return_value=SimpleNamespace(free=1)):
            with self.assertRaisesRegex(RuntimeError,"reserve"):process(self.queue())
    def test_synthetic_media_roundtrip_not_real_animation(self):
        p=self.queue()
        def fixture(image,wav,out):
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=c=blue:s=160x90:r=24:d=1.25","-c:v","libx264","-pix_fmt","yuv420p",str(out)],check=True)
        with patch("crushd_director_bridge.shutil.disk_usage",return_value=SimpleNamespace(free=20_000_000_000)):
            r=process(p,renderer=fixture)
            self.assertEqual(r["status"],"rendered_pending_review")
            self.assertFalse(r["publication_approved"])
            self.assertEqual(r["video_sha256"],digest(p/"animation.mp4"))
            self.assertFalse((p/"render.lock").exists())
            with self.assertRaises(FileExistsError):process(p,renderer=fixture)
    def test_frame_rounded_duration_covers_narration(self):
        p=self.queue()
        def fixture(image,wav,out):
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=c=blue:s=160x90:r=25:d=1","-c:v","libx264","-pix_fmt","yuv420p",str(out)],check=True)
        with patch("crushd_director_bridge.shutil.disk_usage",return_value=SimpleNamespace(free=20_000_000_000)):
            r=process(p,renderer=fixture)
            self.assertEqual(r["duration"],1.0)
    def test_invalid_output_retains_attempt_and_unlocks(self):
        p=self.queue()
        def fixture(image,wav,out):out.write_bytes(b"not video")
        with patch("crushd_director_bridge.shutil.disk_usage",return_value=SimpleNamespace(free=20_000_000_000)):
            with self.assertRaises(Exception):process(p,renderer=fixture)
        self.assertFalse((p/"result.json").exists())
        self.assertFalse((p/"render.lock").exists())
        self.assertTrue(list(p.glob("local_attempt_*/candidate.mp4")))

if __name__=="__main__":unittest.main()
