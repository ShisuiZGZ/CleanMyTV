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
        # claves de las filas y de los sub-objetos (se comprueban aparte)
        sub = {"id", "title", "type", "apps", "mode", "interval", "dim", "show_caption", "enabled",
               "city", "lat", "lon", "unit", "now_temp", "now_code", "now_ts", "platforms", "region", "seconds", "pin", "port"}
        kt_keys -= sub
        self.assertEqual(kt_keys, set(launcher_config.DEFAULT_CONFIG))
        d = launcher_config.DEFAULT_CONFIG
        sub_expected = set(d["wallpaper"]) | set(d["art"]) | set(d["weather"]) | set(d["movies"]) | set(d["music"]) | set(d["messages"])
        self.assertTrue(sub_expected <= set(re.findall(r'put\(\s*"(\w+)"', src)))
        self.assertEqual(int(re.search(r'"version", (\d+)', src).group(1)), d["version"])

    def test_message_page_asset_matches_pc_page(self):
        from tvcleaner.messenger import PAGE
        asset = (ROOT / "launcher" / "app" / "src" / "main" / "assets" / "message_page.html").read_text(encoding="utf-8")
        self.assertEqual(asset, PAGE)

    def test_music_modes_match(self):
        src = kt("HomeConfig.kt")
        modes = set(re.search(r'val MUSIC_MODES = setOf\(([^)]*)\)', src).group(1).replace('"', "").replace(" ", "").split(","))
        self.assertEqual(modes, set(launcher_config.MUSIC_MODES))

    def test_v2_enums_match(self):
        src = kt("HomeConfig.kt")
        modes = set(re.search(r'val WALLPAPER_MODES = setOf\(([^)]*)\)', src).group(1).replace('"', "").replace(" ", "").split(","))
        self.assertEqual(modes, set(launcher_config.WALLPAPER_MODES))
        units = set(re.search(r'val WEATHER_UNITS = setOf\(([^)]*)\)', src).group(1).replace('"', "").replace(" ", "").split(","))
        self.assertEqual(units, set(launcher_config.WEATHER_UNITS))
        self.assertEqual(int(re.search(r"MAX_DOCK = (\d+)", src).group(1)), launcher_config.MAX_DOCK)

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

    def test_dream_and_permissions(self):
        manifest = (ROOT / "launcher" / "app" / "src" / "main" / "AndroidManifest.xml").read_text(encoding="utf-8")
        self.assertIn('android:name=".ArtDream"', manifest)
        self.assertIn("android.permission.BIND_DREAM_SERVICE", manifest)
        self.assertIn("android.permission.INTERNET", manifest)
        self.assertIn("android.permission.PACKAGE_USAGE_STATS", manifest)
        self.assertTrue((KT / "ArtDream.kt").exists())

    def test_pc_and_tv_share_media_folders(self):
        from tvcleaner import art, movies

        media = kt("Media.kt")
        self.assertIn('File(baseDir(ctx), "art")', media)
        self.assertIn('File(baseDir(ctx), "movies")', media)
        self.assertTrue(art.REMOTE_DIR.endswith("/files/art"))
        self.assertTrue(movies.REMOTE_DIR.endswith("/files/movies"))
        self.assertIn(f"/Android/data/{launcher.LAUNCHER_PACKAGE}/", art.REMOTE_DIR)
        self.assertIn('"movies_offline.json"', kt("Movies.kt"))
        self.assertTrue((ROOT / "launcher" / "app" / "src" / "main" / "assets" / "movies_offline.json").exists())

    def test_movie_genres_match(self):
        from tvcleaner import movies

        src = kt("Movies.kt")
        kt_ids = {int(i) for i in re.findall(r"(\d+) to \"", src)}
        self.assertEqual(kt_ids, set(movies.GENRES))

    def test_workflow_matches_apk_name(self):
        wf = (ROOT / ".github" / "workflows" / "build-launcher.yml").read_text(encoding="utf-8")
        self.assertIn(launcher.APK_NAME, wf)


if __name__ == "__main__":
    unittest.main()
