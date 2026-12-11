import unittest
from crushd_illustration_fallback import choose

class IllustrationTests(unittest.TestCase):
    def setUp(self):
        self.scene={"id":"scene1","section_type":"legal_analysis","source_ids":["s1"],
                    "direction":{"illustration":{"preset":"silhouette"}}}
        self.sources=[{"id":"s1","url":"https://example.test/record"}]
        self.records=[{"url":"https://example.test/record","content":"A witness provided a statement."}]
        self.parts=[{"turn":1,"part":1,"duration":7.5}]
    def choose(self,evidence=()):
        return choose(self.scene,self.sources,self.records,evidence,self.parts)
    def test_missing_footage_gets_labeled_generic_illustration(self):
        result=self.choose()
        self.assertEqual(result["preset"],"silhouette")
        self.assertTrue(result["never_primary_evidence"])
        self.assertFalse(result["publication_approved"])
        self.assertEqual(result["duration"],7.5)
    def test_original_evidence_takes_priority(self):
        self.assertIsNone(self.choose([self.sources[0]["url"]]))
    def test_missing_or_unrelated_record(self):
        self.records=[]
        self.assertIsNone(self.choose())
        self.records=[{"url":self.sources[0]["url"],"content":"Unrelated weather report."}]
        self.assertIsNone(self.choose())
    def test_no_unreviewed_action_or_victim_portrayal(self):
        self.scene["direction"]["illustration"]["preset"]="attack"
        self.assertIsNone(self.choose())
        self.scene["direction"]["illustration"]["preset"]="silhouette"
        self.scene["section_type"]="recognition"
        self.assertIsNone(self.choose())
    def test_long_part_is_never_truncated(self):
        self.parts[0]["duration"]=15
        self.assertIsNone(self.choose())

if __name__=="__main__":
    unittest.main()
