import unittest
from crushd_animation_handoff import duration_allowed,frame_count,documentary_shot_requested
from crushd_standalone_animation import requested_duration

class DurationTests(unittest.TestCase):
    def test_documentary_animation_is_optional_and_bounded(self):
        bridge={"section_type":"legal_analysis","direction":{"focus":"record"}}
        exchange={"section_type":"host_exchange","direction":{"focus":"record"}}
        self.assertFalse(documentary_shot_requested(bridge,8))
        self.assertTrue(documentary_shot_requested(exchange,8))
        self.assertFalse(documentary_shot_requested(exchange,31))
        self.assertFalse(documentary_shot_requested(dict(exchange,direction={"presentation":"voiceover"}),8))
        self.assertTrue(documentary_shot_requested(dict(bridge,direction={"presentation":"animated_host"}),8))
        self.assertTrue(duration_allowed(120))
    def test_full_recording_not_capped(self):
        for seconds in (31.45,120,3600):
            self.assertEqual(requested_duration(seconds),seconds)
            self.assertTrue(duration_allowed(seconds))
    def test_mini_is_separate(self):
        with self.assertRaises(ValueError):requested_duration(31.45,mini=True)
        self.assertEqual(requested_duration(31.45,30,mini=True),30)
    def test_frames_cover_audio(self):
        frames=frame_count(31.45,24)
        self.assertEqual((frames-1)%4,0)
        self.assertGreaterEqual((frames-1)/24,31.45)
    def test_invalid_and_optional_bound(self):
        for value in (0,-1,float("nan"),float("inf")):
            self.assertFalse(duration_allowed(value))
        self.assertFalse(duration_allowed(31.45,30))
        with self.assertRaises(ValueError):requested_duration(10,11)

if __name__=="__main__":unittest.main()
