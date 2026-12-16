import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tvcleaner import cleaner, debloat  # noqa: E402
from tvcleaner.adb import AdbError, Adb, ShellResult, valid_package  # noqa: E402
from tvcleaner.config import Config  # noqa: E402
from tvcleaner.parsers import fmt_kb, mem_available_kb, parse_df, parse_meminfo, parse_packages  # noqa: E402

MEMINFO = """MemTotal:        1862928 kB
MemFree:           81220 kB
MemAvailable:     520344 kB
Buffers:           10240 kB
Cached:           400000 kB
SwapTotal:             0 kB
"""

DF = """Filesystem       1K-blocks    Used Available Use% Mounted on
/dev/block/dm-9    4000000 2500000   1500000  63% /data
"""

DF_WRAPPED = """Filesystem       1K-blocks    Used Available Use% Mounted on
/dev/block/platform/soc/11230000.mmc/by-name/userdata
                   4000000 2500000   1500000  63% /data
"""


class FakeDevice:
    """Simula la tele. Guarda los comandos recibidos y un pequeño estado."""

    serial = "192.168.1.50:5555"

    def __init__(self):
        self.calls = []
        self.mem_avail = 500000
        self.data_avail = 1000000
        self.disabled = {"com.google.android.videos"}
        self.all = [
            "com.android.settings",
            "com.google.android.videos",
            "com.netflix.ninja",
            "com.sony.dtv.something",
            "com.mediatek.foo",
            "com.miapp.tv",
        ]
        self.user = ["com.netflix.ninja", "com.miapp.tv"]

    def shell(self, cmd, timeout=30):
        self.calls.append(cmd)
        if cmd == "cat /proc/meminfo":
            return ShellResult(0, f"MemTotal: 1862928 kB\nMemAvailable: {self.mem_avail} kB\n")
        if cmd == "df -k /data":
            return ShellResult(
                0,
                "Filesystem 1K-blocks Used Available Use% Mounted on\n"
                f"/dev/block/dm-9 4000000 2500000 {self.data_avail} 63% /data\n",
            )
        if cmd.startswith("pm trim-caches"):
            self.data_avail += 200000
            return ShellResult(0, "")
        if cmd == "am kill-all":
            self.mem_avail += 150000
            return ShellResult(0, "")
        if cmd.startswith("am force-stop"):
            return ShellResult(0, "")
        if cmd == "pm list packages":
            return ShellResult(0, "\n".join(f"package:{p}" for p in self.all))
        if cmd == "pm list packages -3":
            return ShellResult(0, "\n".join(f"package:{p}" for p in self.user))
        if cmd == "pm list packages -d":
            return ShellResult(0, "\n".join(f"package:{p}" for p in self.disabled))
        if cmd.startswith("pm disable-user --user 0 "):
            pkg = cmd.split()[-1]
            self.disabled.add(pkg)
            return ShellResult(0, f"Package {pkg} new state: disabled-user")
        if cmd.startswith("pm enable "):
            pkg = cmd.split()[-1]
            self.disabled.discard(pkg)
            return ShellResult(0, f"Package {pkg} new state: enabled")
        return ShellResult(127, f"unknown command: {cmd}")


class ParserTests(unittest.TestCase):
    def test_meminfo(self):
        info = parse_meminfo(MEMINFO)
        self.assertEqual(info["MemTotal"], 1862928)
        self.assertEqual(mem_available_kb(info), 520344)

    def test_meminfo_without_memavailable(self):
        info = parse_meminfo("MemTotal: 100 kB\nMemFree: 10 kB\nBuffers: 5 kB\nCached: 20 kB\n")
        self.assertEqual(mem_available_kb(info), 35)
        self.assertIsNone(mem_available_kb({}))

    def test_df(self):
        for text in (DF, DF_WRAPPED):
            d = parse_df(text)
            self.assertEqual(d["avail_kb"], 1500000)
            self.assertEqual(d["total_kb"], 4000000)
            self.assertEqual(d["mount"], "/data")

    def test_df_garbage(self):
        self.assertIsNone(parse_df(""))
        self.assertIsNone(parse_df("Filesystem\nfoo bar"))

    def test_packages(self):
        out = "package:com.a.b\npackage:/data/app/x/base.apk=com.c.d\nbasura\n"
        self.assertEqual(parse_packages(out), {"com.a.b", "com.c.d"})

    def test_fmt(self):
        self.assertEqual(fmt_kb(512), "512 KB")
        self.assertEqual(fmt_kb(2048), "2.0 MB")
        self.assertEqual(fmt_kb(3 * 1024 * 1024), "3.0 GB")
        self.assertEqual(fmt_kb(None), "?")


class ValidationTests(unittest.TestCase):
    def test_valid_package(self):
        self.assertTrue(valid_package("com.netflix.ninja"))
        for bad in ("", "com", "com.x; rm -rf /", "com.x && reboot", "../etc", "com.x y", None):
            self.assertFalse(valid_package(bad), bad)

    def test_connect_validates_endpoint(self):
        adb = Adb()
        for host, port in (("", 5555), ("1.2.3.4; ls", 5555), ("1.2.3.4", "abc"), ("1.2.3.4", 70000)):
            with self.assertRaises(AdbError):
                adb.connect(host, port)
        with self.assertRaises(AdbError):
            adb.pair("1.2.3.4", 37000, "12ab56")


class ClassifyTests(unittest.TestCase):
    def test_classify(self):
        self.assertEqual(debloat.classify("com.android.settings", True), "protected")
        self.assertEqual(debloat.classify("com.mediatek.foo", True), "protected")
        self.assertEqual(debloat.classify("com.google.android.gms", True), "protected")
        self.assertEqual(debloat.classify("com.netflix.ninja", True), "safe")
        self.assertEqual(debloat.classify("com.sony.dtv.something", True), "caution")
        self.assertEqual(debloat.classify("com.miapp.tv", False), "user")
        self.assertEqual(debloat.classify("com.sony.dtv.something", True, extra_safe=["com.sony.dtv.something"]), "safe")
        self.assertEqual(debloat.classify("com.miapp.tv", False, extra_protected=["com.miapp.tv"]), "protected")


class CleanerTests(unittest.TestCase):
    def test_run_clean(self):
        dev = FakeDevice()
        res = cleaner.run_clean(
            dev,
            {
                "trim_caches": True,
                "kill_background": True,
                "force_stop": ["com.miapp.tv", "com.android.settings", "com.x; reboot"],
            },
            log=lambda m: None,
            settle=0,
        )
        self.assertIn("pm trim-caches 999999999999", dev.calls)
        self.assertIn("am kill-all", dev.calls)
        self.assertIn("am force-stop com.miapp.tv", dev.calls)
        # protegida y con inyección: nunca llegan a la tele
        self.assertNotIn("am force-stop com.android.settings", dev.calls)
        self.assertFalse(any("reboot" in c for c in dev.calls))
        self.assertEqual(res["after"]["data_avail_kb"] - res["before"]["data_avail_kb"], 200000)
        self.assertEqual(res["after"]["mem_avail_kb"] - res["before"]["mem_avail_kb"], 150000)
        text = cleaner.summarize(res)
        self.assertIn("Almacenamiento libre", text)
        self.assertIn("+", text)

    def test_nothing_selected_only_measures(self):
        dev = FakeDevice()
        cleaner.run_clean(dev, {}, log=lambda m: None, settle=0)
        self.assertFalse(any(c.startswith(("pm ", "am ")) for c in dev.calls))


class DebloatTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg = Config(Path(self.tmp.name) / "config.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_list_apps(self):
        apps = {a.package: a for a in debloat.list_apps(FakeDevice())}
        self.assertEqual(len(apps), 6)
        self.assertTrue(apps["com.google.android.videos"].disabled)
        self.assertTrue(apps["com.google.android.videos"].system)
        self.assertFalse(apps["com.miapp.tv"].system)
        self.assertEqual(apps["com.netflix.ninja"].label, "Netflix")

    def test_disable_enable_and_restore(self):
        dev = FakeDevice()
        ok, _ = debloat.disable(dev, "com.netflix.ninja", self.cfg)
        self.assertTrue(ok)
        self.assertIn("pm disable-user --user 0 com.netflix.ninja", dev.calls)
        self.assertIn("com.netflix.ninja", self.cfg.data["disabled_by_tool"])
        # persistido en disco
        saved = json.loads((Path(self.tmp.name) / "config.json").read_text(encoding="utf-8"))
        self.assertIn("com.netflix.ninja", saved["disabled_by_tool"])

        debloat.disable(dev, "com.miapp.tv", self.cfg)
        done, failed = debloat.restore_all(dev, self.cfg, log=lambda m: None)
        self.assertEqual((done, failed), (2, 0))
        self.assertEqual(self.cfg.data["disabled_by_tool"], {})
        self.assertNotIn("com.netflix.ninja", dev.disabled)

    def test_refuses_protected_and_injection(self):
        dev = FakeDevice()
        ok, _ = debloat.disable(dev, "com.android.settings", self.cfg)
        self.assertFalse(ok)
        ok, _ = debloat.disable(dev, "com.x; rm -rf /data", self.cfg)
        self.assertFalse(ok)
        ok, _ = debloat.enable(dev, "com.x && reboot", self.cfg)
        self.assertFalse(ok)
        self.assertFalse(any(c.startswith("pm disable") or c.startswith("pm enable") for c in dev.calls))


class ConfigTests(unittest.TestCase):
    def test_roundtrip_and_defaults_merge(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "config.json"
            path.write_text(json.dumps({"host": "10.0.0.5", "clean": {"trim_caches": False}}), encoding="utf-8")
            cfg = Config(path)
            self.assertEqual(cfg.data["host"], "10.0.0.5")
            self.assertFalse(cfg.data["clean"]["trim_caches"])
            self.assertTrue(cfg.data["clean"]["kill_background"])  # valor por defecto conservado
            cfg.add_history({"type": "clean", "summary": "x"})
            self.assertEqual(len(Config(path).data["history"]), 1)

    def test_corrupt_file_is_kept(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "config.json"
            path.write_text("{no es json", encoding="utf-8")
            cfg = Config(path)
            self.assertEqual(cfg.data["port"], 5555)
            self.assertTrue((Path(d) / "config.json.bad").exists())


if __name__ == "__main__":
    unittest.main()
