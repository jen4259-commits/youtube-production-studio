import unittest
from unified_director.creative_modes import validate_creation

class CreativeModesTests(unittest.TestCase):
    def test_blank(self):
        self.assertIsNone(validate_creation({"mode":"create","description":"New studio"})["asset_id"])
    def test_no_forced_reuse(self):
        with self.assertRaises(ValueError):
            validate_creation({"mode":"create","description":"New studio","asset_id":"old"})
    def test_existing(self):
        for mode in ("reuse","customize"):
            self.assertEqual(validate_creation({"mode":mode,"description":"Studio","asset_id":"a"})["asset_id"],"a")
            with self.assertRaises(ValueError):
                validate_creation({"mode":mode,"description":"Studio"})
    def test_invalid(self):
        for request in ({},{"mode":"create","description":" "},{"mode":"other","description":"Studio"}):
            with self.assertRaises(ValueError):
                validate_creation(request)
    def test_no_implicit_execution(self):
        self.assertFalse(validate_creation({"mode":"create","description":"Studio","execution_authorized":True})["execution_authorized"])
