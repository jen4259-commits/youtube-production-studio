import unittest
from diamond_capability_audit import filter_names, TOOLS

class CapabilityAuditTests(unittest.TestCase):
    def test_flag_layouts(self):
        self.assertEqual(filter_names(
            " TSC blackdetect V->V Detect black video\n"
            " .. loudnorm A->A Normalize audio\n"
            "     scale V->V Scale image\n"
            " ... overlay VV->V Overlay video\n"
            " ... sine |->A Generate tone\n"
            " ... concat N->N Join streams\n"
            "Filters:\n"), 
            {"blackdetect", "loudnorm", "scale", "overlay", "sine", "concat"})

    def test_python_whisper_not_invoked(self):
        self.assertIsNone(TOOLS["whisper"])
