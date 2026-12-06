import unittest
from diamond_dialogue_polish import spoken_text, edge_window

class DialoguePolishTests(unittest.TestCase):
    def test_editorial_prefixes_only(self):
        self.assertEqual(spoken_text("Karma: The Case: The record describes a hearing."),"The record describes a hearing.")
        self.assertEqual(spoken_text("K, Why watch this? The footage raises a question."),"The footage raises a question.")
        self.assertEqual(spoken_text("Why watch this?"),"Why watch this?")
        self.assertEqual(spoken_text("We still need to explain why watch this."),"We still need to explain why watch this.")
    def test_edge_trim_retains_internal_pause(self):
        log="silence_start: 0\nsilence_end: 0.5\nsilence_start: 2\nsilence_end: 3\nsilence_start: 4.5\nsilence_end: 5"
        head,tail=edge_window(log,5)
        self.assertAlmostEqual(head,.4)
        self.assertAlmostEqual(tail,4.65)
    def test_silent_clip_not_silently_removed(self):
        with self.assertRaises(ValueError):
            edge_window("silence_start: 0\nsilence_end: 5",5)
    def test_no_detected_edges(self):
        self.assertEqual(edge_window("",5),(0,5))
