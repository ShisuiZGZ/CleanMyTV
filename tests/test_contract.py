"""Comprueba que el launcher (Kotlin) y el programa de PC (Python) hablan el mismo idioma."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tvcleaner import launcher, launcher_config  # noqa: E402

KT = ROOT / "launcher" / "app" / "src" / "main" / "java" / "app" / "tvcleaner" / "home"


def kt(name):
    return (KT / name).read_text(encoding="utf-8")


def hex_of(argb):
    return "#" + argb[2:].upper()


class ContractTests(unittest.TestCase):
    def test_themes_match(self):
        src = kt("Themes.kt")
        found = re.findall(
            r'AppTheme\("(\w+)",\s*listOf\(Color\(0x(\w{8})\),\s*Color\(0x(\w{8})\),\s*Color\(0x(\w{8})\)\),\s*Color\(0x(\w{8})\)\)', src
        )
        kotlin = {i: ([hex_of(a), hex_of(b), hex_of(c)], hex_of(acc)) for i, a, b, c, acc in found}
        python = {t["id"]: ([c.upper() for c in t["colors"]], t["accent"].upper()) for t in launcher_config.THEMES}
        self.assertEqual(kotlin, python)

    def test_enums_match(self):
        src = kt("HomeConfig.kt")
        shapes = set(re.search(r'val SHAPES = setOf\(([^)]*)\)', src).group(1).replace('"', "").replace(" ", "").split(","))
        self.assertEqual(shapes, set(launcher_config.TILE_SHAPES))
        quick = re.search(r'val QUICK_ITEMS = listOf\(([^)]*)\)', src).group(1).replace('"', "").replace(" ", "").split(",")
        self.assertEqual(quick, launcher_config.QUICK_ITEMS)
        self.assertEqual(int(re.search(r"MAX_ROWS = (\d+)", src).group(1)), launcher_config.MAX_ROWS)
        self.assertEqual(int(re.search(r"MAX_APPS_PER_ROW = (\d+)", src).group(1)), launcher_config.MAX_APPS_PER_ROW)

    def test_json_keys_match(self):
        src = kt("HomeConfig.kt")
        kt_keys = set(re.findall(r'put\(\s*"(\w+)"', src))
        kt_keys -= {"id", "title", "type", "apps"}  # claves de las filas
        self.assertEqual(kt_keys, set(launcher_config.DEFAULT_CONFIG))

    def test_package_and_authority(self):
        manifest = (ROOT / "launcher" / "app" / "src" / "main" / "AndroidManifest.xml").read_text(encoding="utf-8")
        gradle = (ROOT / "launcher" / "app" / "build.gradle.kts").read_text(encoding="utf-8")
        self.assertIn(f'android:authorities="{launcher.AUTHORITY}"', manifest)
        self.assertIn(f'applicationId = "{launcher.LAUNCHER_PACKAGE}"', gradle)
        self.assertIn('android:name=".MainActivity"', manifest)

    def test_provider_methods_exist(self):
        src = kt("ConfigProvider.kt")
        for method in ("set_config", "show_message"):
            self.assertIn(f'"{method}"', src)
        self.assertIn('"apps"', src)
        self.assertIn("SHELL_UID = 2000", src)

    def test_workflow_matches_apk_name(self):
        wf = (ROOT / ".github" / "workflows" / "build-launcher.yml").read_text(encoding="utf-8")
        self.assertIn(launcher.APK_NAME, wf)


if __name__ == "__main__":
    unittest.main()
