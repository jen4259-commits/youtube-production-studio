import unittest
import numpy as np
from diamond_signature_opening import find_warning_boundary
from diamond_dialogue_polish import spoken_text

class SignatureOpeningTests(unittest.TestCase):
    def test_exact_warning_boundary(self):
        frames=np.full((85,18,32,3),120,dtype=np.uint8)
        card=np.zeros((18,32,3),dtype=np.uint8)
        card[6:9,5:25]=255
        frames[33:]=card
        self.assertAlmostEqual(find_warning_boundary(frames),16.3)
    def test_reject_unrecognized_card(self):
        with self.assertRaises(ValueError):
            find_warning_boundary(np.zeros((85,18,32,3),dtype=np.uint8))
    def test_actual_why_watch_heading(self):
        self.assertEqual(spoken_text("Why Watch? The record describes the event."),"The record describes the event.")
