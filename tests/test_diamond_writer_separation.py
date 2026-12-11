import unittest
from staged_documentary import repeated_sentence_keys

class WriterSeparationTests(unittest.TestCase):
    def test_repeated_sentence_across_turns(self):
        sentence="The recorded statement does not establish the entire sequence of events."
        dup,seen=repeated_sentence_keys([{"speaker":"karma","text":sentence}])
        self.assertFalse(dup)
        dup,_=repeated_sentence_keys([{"speaker":"justice","text":sentence.upper()}],seen)
        self.assertEqual(len(dup),1)
    def test_repeated_sentence_inside_one_turn(self):
        sentence="The recorded statement does not establish the entire sequence of events."
        dup,_=repeated_sentence_keys([{"speaker":"karma","text":sentence+" "+sentence}])
        self.assertEqual(len(dup),1)
    def test_short_connective_phrases_allowed(self):
        dup,_=repeated_sentence_keys([{"speaker":"karma","text":"That's right. That's right."}])
        self.assertFalse(dup)
