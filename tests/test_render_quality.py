"""Regression checks for source timing, ducking and HUD fitting."""
import unittest
from unittest.mock import patch
import numpy as np
from PIL import Image, ImageDraw
from render import _source_window, _duck_gain, _hud_fit, _hud_font, _opening_notice_frame, _glass_hud_frame


class RenderQualityTests(unittest.TestCase):
    def test_moviepy_resize_with_current_pillow(self):
        from moviepy.editor import ImageClip
        self.assertEqual(Image.ANTIALIAS, Image.Resampling.LANCZOS)
        clip = ImageClip(np.full((48, 64, 3), 120, dtype=np.uint8)).set_duration(1)
        resized = clip.resize(0.5)
        try:
            self.assertEqual(resized.get_frame(0).shape, (24, 32, 3))
        finally:
            resized.close()
            clip.close()

    def test_source_offset_is_not_timeline_start(self):
        self.assertEqual(_source_window({"start": 90, "source_start": 12}, 30, 5), (12, 5))
        self.assertEqual(_source_window({"start": 90}, 30, 5), (0, 5))

    def test_invalid_source_ranges_fail(self):
        for start in (-1, float("nan"), 30, 29):
            with self.subTest(start=start), self.assertRaises(ValueError):
                _source_window({"source_start": start}, 30, 5)

    def test_duck_envelope_and_release(self):
        values = _duck_gain(np.array([0.0, 0.94, 1.0, 1.5, 2.0, 2.125, 2.25, 3.0]), [(1.0, 2.0)])
        np.testing.assert_allclose(values, [1, .575, .15, .15, .15, .575, 1, 1], atol=1e-6)

    def test_close_narration_intervals_do_not_jump_to_full_volume(self):
        self.assertLess(float(_duck_gain(2.05, [(1, 2), (2.1, 3)])), 1.0)

    def test_hud_text_is_measured(self):
        draw = ImageDraw.Draw(Image.new("RGB", (400, 100)))
        font = _hud_font(22)
        fitted = _hud_fit(draw, "W" * 100, font, 150)
        self.assertLessEqual(draw.textlength(fitted, font=font), 150)

    def test_opening_notice_uses_only_black_red_white_palette_and_antialiasing(self):
        frame = _opening_notice_frame(960, 540)
        self.assertTrue((frame[0, 0] == 0).all())
        red = (frame[:,:,0] > 120) & (frame[:,:,0] > frame[:,:,1] * 1.5)
        self.assertTrue(red.any())
        self.assertTrue((frame == 255).all(axis=2).any())

    def test_hud_leaves_overwhelming_majority_of_frame_untouched(self):
        frame = np.full((540, 960, 3), 120, dtype=np.uint8)
        changed = _glass_hud_frame(frame, "SOURCE", "Court document")
        self.assertLess(np.any(frame != changed, axis=2).mean(), .025)
        np.testing.assert_array_equal(frame[100:], changed[100:])

    def test_glass_keeps_background_detail_and_arrow_requires_review(self):
        frame = np.full((540, 960, 3), 120, dtype=np.uint8)
        plain = _glass_hud_frame(frame, "SOURCE", "Court document")
        unreviewed = _glass_hud_frame(frame, "SOURCE", "Court document",
                                     {"x": .7, "y": .6})
        np.testing.assert_array_equal(plain, unreviewed)
        reviewed = _glass_hud_frame(frame, "SOURCE", "Court document",
                                   {"x": .7, "y": .6, "reviewed": True})
        self.assertTrue(np.any(reviewed[300:330, 640:680] != plain[300:330, 640:680]))
        np.testing.assert_array_equal(frame[100:280], reviewed[100:280])
        # Isolate the glass background from font-dependent glyphs and shadows.
        # Sample inside the fill, away from its hairline outline.
        with patch.object(ImageDraw.ImageDraw, "text"):
            glass_only = _glass_hud_frame(frame, "SOURCE", "Court document")
        expected = Image.alpha_composite(
            Image.new("RGBA", (1, 1), (120, 120, 120, 255)),
            Image.new("RGBA", (1, 1), (10, 18, 28, 30)),
        ).convert("RGB").getpixel((0, 0))
        np.testing.assert_array_equal(glass_only[25, 30], expected)
        self.assertTrue((glass_only[25, 30] >= 105).all())


if __name__ == "__main__":
    unittest.main()
