import tempfile
import unittest
from pathlib import Path
from crushd_wardrobe import ANGLES, choose, register, pin_for_episode

class WardrobeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.registry=self.root/"wardrobe.json"
        self.assets={}
        for angle in ANGLES:
            p=self.root/(angle+".png")
            p.write_bytes(angle.encode())
            self.assets[angle]=str(p)

    def add(self,look,hair="up"):
        return register(look,self.assets,karma_hair=hair,justice_hair="down",approved=True,path=self.registry)

    def test_missing_registry_is_pending(self):
        result=choose("EP-01",self.registry)
        self.assertIsNone(result["selected_set"])
        self.assertEqual(result["status"],"awaiting_approved_wardrobe_assets")

    def test_approved_rotation_and_resume_pin(self):
        self.add("01_signature")
        info={}
        first=pin_for_episode(info,"EP-02",self.registry)
        self.add("02_midnight","down")
        self.assertEqual(choose("EP-02",self.registry)["selected_set"]["id"],"02_midnight")
        self.assertEqual(pin_for_episode(info,"EP-02",self.registry),first)
        self.assertEqual(first["selected_set"]["hair"]["karma"],"up")

    def test_changed_reference_rejected(self):
        self.add("01_signature")
        Path(self.assets["justice"]).write_bytes(b"changed")
        with self.assertRaises(ValueError):
            choose("EP-01",self.registry)

    def test_approval_and_hair_rules(self):
        with self.assertRaises(ValueError):
            register("01_signature",self.assets,karma_hair="up",justice_hair="down",path=self.registry)
        with self.assertRaises(ValueError):
            register("01_signature",self.assets,karma_hair="new haircut",justice_hair="down",approved=True,path=self.registry)

    def test_missing_angle_rejected(self):
        assets=dict(self.assets)
        del assets["wide"]
        with self.assertRaises(ValueError):
            register("01_signature",assets,karma_hair="up",justice_hair="down",approved=True,path=self.registry)

if __name__=="__main__":unittest.main()
