import tempfile
import unittest
from pathlib import Path
from flagship_hybrid_preflight import preflight, receipt, resolve_unreal_editor

class HybridPreflightTests(unittest.TestCase):
    def test_no_paid_compute(self):
        self.assertFalse(preflight()["paid_compute_authorized"])
        self.assertFalse(preflight()["gpu_runtime_verified"])

    def test_discovers_cloud_editor_before_legacy_home_install(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            suffix = "UnrealEngine/5.9.0/EngineInstall/Engine/Binaries/Linux/UnrealEditor"
            cloud = root / "studio" / suffix
            legacy = root / "home" / suffix
            for editor in (cloud, legacy):
                editor.parent.mkdir(parents=True)
                editor.touch()
                editor.chmod(0o755)
            self.assertEqual(resolve_unreal_editor(home=root / "home",
                                                   studio_root=root / "studio",
                                                   environ={}), cloud)
            cloud.chmod(0o644)
            self.assertEqual(resolve_unreal_editor(home=root / "home",
                                                   studio_root=root / "studio",
                                                   environ={}), legacy)

    def test_explicit_root_is_respected_without_silent_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            editor = root / "override/Engine/Binaries/Linux/UnrealEditor"
            editor.parent.mkdir(parents=True)
            editor.touch()
            editor.chmod(0o755)
            self.assertEqual(resolve_unreal_editor(
                environ={"UNREAL_ROOT": str(root / "override")}), editor)
            self.assertIsNone(resolve_unreal_editor(
                environ={"UNREAL_ROOT": str(root / "missing")}))
            self.assertIsNone(resolve_unreal_editor(environ={"UNREAL_ROOT": ""}))

    def test_missing_media_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(ValueError):
                receipt(root / "missing.mp4", root / "receipt.json")
            self.assertFalse((root / "receipt.json").exists())

    def test_empty_media_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "empty.mp4").touch()
            with self.assertRaises(ValueError):
                receipt(root / "empty.mp4", root / "receipt.json")
