import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from crushd_voice_studio import Studio, parse, catalog_match, case_subject
from crushd_assignments import resolve

class SpokenEpisodeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        for ep,title in [("EP-02","His Shoes Gave Him Away: The Interrogation of Richard Taylor"),
                         ("EP-01","The Arrest of Karen Garner")]:
            p=self.root/"data"/"episodes"/ep/"episode_blueprint.md"
            p.parent.mkdir(parents=True)
            p.write_text(f"# {ep} — {title}\n",encoding="utf-8")
    def test_number_and_title(self):
        self.assertEqual(parse("Produce episode two."),("produce",2,""))
        self.assertEqual(parse("Episode 2 Richard Taylor"),("produce",2,"Richard Taylor"))
        self.assertEqual(parse("Episode two"),("produce",2,""))
        self.assertIsNone(parse("What happened in episode two?"))
        self.assertEqual(parse("Please produce episode his shoes gave him away the interrogation of Richard Taylor"),
                         ("produce",None,"his shoes gave him away the interrogation of Richard Taylor"))
        self.assertEqual(case_subject(resolve("2",self.root,self.root)),"Richard Taylor")
        for q in ("Richard Taylor","His shoes gave him away the interrogation of Richard Taylor"):
            self.assertEqual([a["episode"] for a in catalog_match(q,self.root,self.root)],["EP-02"])
    def test_dispatch_real_production_route(self):
        from crushd_voice_studio import catalog_match as match
        from crushd_assignments import resolve as lookup
        studio=Studio()
        with patch("jinxd_production.default_library_root",return_value=self.root), \
             patch("crushd_assignments.resolve",side_effect=lambda ep,lib,*args:lookup(ep,lib,self.root)), \
             patch("crushd_voice_studio.catalog_match",side_effect=lambda q,lib:match(q,lib,self.root)), \
             patch("crushd_voice_studio.private_workspace",return_value=(None,{})), \
             patch.object(studio,"launch",return_value="started") as launch:
            for phrase in ("Episode 2 Richard Taylor","Episode two","Produce episode two","Produce episode 2, Richard Taylor",
                           "Please produce episode his shoes gave him away the interrogation of Richard Taylor",
                           "Produce Richard Taylor"):
                self.assertEqual(studio.dispatch(phrase),"started")
                args=launch.call_args.args[1]
                self.assertIn("EP-02",args)
                self.assertEqual(args[args.index("--case")+1],"Richard Taylor")
            launch.reset_mock()
            self.assertIn("does not match",studio.dispatch("Produce episode 2, Karen Garner"))
            self.assertIn("does not match",studio.dispatch("Episode 2 Karen Garner"))
            self.assertIn("couldn't match",studio.dispatch("Produce episode Unknown Fictional Title"))
            launch.assert_not_called()
    def test_explicit_new_case_route(self):
        self.assertEqual(parse("Make an episode about a fictional library dispute."),
                         ("new_case",None,"a fictional library dispute"))
        self.assertIsNone(parse("How do I make an episode about this case?"))
        studio=Studio()
        with patch("jinxd_production.default_library_root",return_value=self.root), \
             patch("crushd_voice_studio.catalog_match",return_value=[]), \
             patch.object(studio,"launch",return_value="started") as launch:
            self.assertEqual(studio.dispatch("Make an episode about a fictional library dispute"),"started")
            self.assertEqual(launch.call_args.args[1],["diamond_batch_production.py","--new-case","--case","a fictional library dispute"])


if __name__=="__main__":unittest.main()
