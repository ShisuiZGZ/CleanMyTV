import base64
import http.client
import json
import shlex
import socket
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_core import FakeDevice  # noqa: E402
from tvcleaner import apkinstall, backup, discovery, extras, launcher, launcher_config, notify  # noqa: E402
from tvcleaner.adb import Adb, AdbError, ShellResult, shell_quote  # noqa: E402
from tvcleaner.config import Config  # noqa: E402
from tvcleaner.messenger import MessageServer  # noqa: E402


class DiscoveryTests(unittest.TestCase):
    def test_subnet_hosts(self):
        hosts = discovery.subnet_hosts("192.168.1.50")
        self.assertEqual(len(hosts), 253)
        self.assertNotIn("192.168.1.50", hosts)
        self.assertEqual(discovery.subnet_hosts("nonsense"), [])

    def test_scan_hosts_finds_open_port(self):
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(5)
        port = srv.getsockname()[1]
        try:
            found = discovery.scan_hosts(["127.0.0.1", "127.0.0.2"], port=port, timeout=0.3)
        finally:
            srv.close()
        self.assertEqual(found, ["127.0.0.1"])

    def test_mdns_parse(self):
        class A(Adb):
            def run(self, args, timeout=30):
                return ShellResult(
                    0,
                    "List of discovered mdns services\n"
                    "adb-ABC-xyz\t_adb-tls-connect._tcp.\t192.168.1.50:41234\n"
                    "adb-ABC-xyz\t_adb-tls-pairing._tcp.\t192.168.1.50:37001\n"
                    "otro\t_ipp._tcp.\t192.168.1.9:631\n",
                )

        self.assertEqual(
            A().mdns_services(),
            [("connect", "192.168.1.50", 41234), ("pair", "192.168.1.50", 37001)],
        )


class ExtrasTests(unittest.TestCase):
    def test_keys_whitelist(self):
        dev = FakeDevice()
        extras.send_key(dev, "KEYCODE_HOME")  # FakeDevice responde 127, pero no debe lanzar
        self.assertIn("input keyevent KEYCODE_HOME", dev.calls)
        with self.assertRaises(AdbError):
            extras.send_key(dev, "KEYCODE_POWER; reboot")

    def test_private_dns_validation(self):
        dev = FakeDevice()
        for bad in ("", "no es host", "a.b; reboot", "x", "-bad.com", "dns.adguard-dns.com/../x"):
            with self.assertRaises(AdbError, msg=bad):
                extras.set_private_dns(dev, bad)
        extras.set_private_dns(dev, "DNS.AdGuard-DNS.com")
        self.assertIn("settings put global private_dns_specifier dns.adguard-dns.com", dev.calls)
        self.assertIn("settings put global private_dns_mode hostname", dev.calls)

    def test_animation_scale(self):
        dev = FakeDevice()
        extras.set_animation_scale(dev, "0.5")
        self.assertEqual(sum(c.startswith("settings put global") and c.endswith(" 0.5") for c in dev.calls), 3)
        with self.assertRaises(AdbError):
            extras.set_animation_scale(dev, "1; reboot")


class ApkTests(unittest.TestCase):
    def test_check_apk(self):
        with tempfile.TemporaryDirectory() as d:
            good = Path(d) / "a.apk"
            with zipfile.ZipFile(good, "w") as z:
                z.writestr("AndroidManifest.xml", "x")
            p, size = apkinstall.check_apk(good)
            self.assertGreater(size, 0)
            bad = Path(d) / "b.apk"
            bad.write_text("no soy zip")
            with self.assertRaises(AdbError):
                apkinstall.check_apk(bad)
            with self.assertRaises(AdbError):
                apkinstall.check_apk(Path(d) / "c.txt")
            with self.assertRaises(AdbError):
                apkinstall.check_apk(Path(d) / "no-existe.apk")

    def test_explain(self):
        self.assertIn("espacio", apkinstall.explain("Failure [INSTALL_FAILED_INSUFFICIENT_STORAGE]"))
        self.assertEqual(apkinstall.explain("Success"), "")


class LauncherConfigTests(unittest.TestCase):
    def test_validate_sanitizes(self):
        cfg = launcher_config.validate_config(
            {
                "theme": "no-existe",
                "accent": "rojo",
                "tile_shape": "pill",
                "idle_minutes": 9999,
                "greeting": "x" * 100,
                "rows": [
                    {"id": "a", "title": "Fav", "type": "apps", "apps": ["com.netflix.ninja", "com.x; reboot", 5]},
                    {"id": "A B", "title": "mal id"},
                    {"id": "a", "title": "duplicado"},
                    "basura",
                ],
                "hidden": ["com.a.b", "../x"],
                "quick": ["wifi", "wifi", "rakeet"],
            }
        )
        self.assertEqual(cfg["theme"], "aurora")
        self.assertEqual(cfg["accent"], "")
        self.assertEqual(cfg["tile_shape"], "pill")
        self.assertEqual(cfg["idle_minutes"], 5)
        self.assertEqual(len(cfg["greeting"]), 40)
        self.assertEqual([r["id"] for r in cfg["rows"]], ["a"])
        self.assertEqual(cfg["rows"][0]["apps"], ["com.netflix.ninja"])
        self.assertEqual(cfg["hidden"], ["com.a.b"])
        self.assertEqual(cfg["quick"], ["wifi"])

    def test_validate_accepts_good_accent_and_non_dict(self):
        self.assertEqual(launcher_config.validate_config({"accent": "#ff8800"})["accent"], "#FF8800")
        self.assertEqual(launcher_config.validate_config(None), launcher_config.DEFAULT_CONFIG)

    def test_payload_roundtrip(self):
        obj = {"text": "Hola ñandú 😀 'comillas' $(x)", "n": 3}
        enc = launcher_config.encode_payload(obj)
        self.assertRegex(enc, r"^[A-Za-z0-9+/=]+$")
        self.assertEqual(launcher_config.decode_payload(enc), obj)


class LauncherFake(FakeDevice):
    """Tele con el launcher instalado y rol HOME."""

    def __init__(self, accept_role=True):
        super().__init__()
        self.installed = True
        self.home = "com.google.android.apps.tv.launcherx"
        self.accept_role = accept_role
        self.config_calls = []

    def shell(self, cmd, timeout=30):
        if cmd.startswith("pm list packages app.tvcleaner.home"):
            self.calls.append(cmd)
            return ShellResult(0, "package:app.tvcleaner.home" if self.installed else "")
        if cmd.startswith("cmd role get-role-holders"):
            self.calls.append(cmd)
            return ShellResult(0, self.home)
        if cmd.startswith("cmd role add-role-holder"):
            self.calls.append(cmd)
            pkg = cmd.split()[-1]
            if self.accept_role or pkg != launcher.LAUNCHER_PACKAGE:
                self.home = pkg
            return ShellResult(0, "")
        if cmd.startswith("cmd role remove-role-holder"):
            self.calls.append(cmd)
            self.home = "com.google.android.apps.tv.launcherx"
            return ShellResult(0, "")
        if cmd.startswith("cmd package set-home-activity"):
            self.calls.append(cmd)
            return ShellResult(0, "")
        if cmd.startswith("am start -n"):
            self.calls.append(cmd)
            return ShellResult(0, "Starting: Intent { cmp=app.tvcleaner.home/.MainActivity }")
        if cmd.startswith("content call"):
            self.calls.append(cmd)
            self.config_calls.append(cmd)
            return ShellResult(0, "Result: Bundle[{ok=true}]")
        if cmd.startswith("content query"):
            self.calls.append(cmd)
            apps = json.dumps([{"package": "com.netflix.ninja", "label": "Netflix"}, {"package": "bad pkg", "label": "x"}])
            return ShellResult(0, "Row: 0 json=" + apps)
        return super().shell(cmd, timeout)


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg = Config(Path(self.tmp.name) / "config.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_set_home_and_restore(self):
        dev = LauncherFake()
        prev = launcher.set_as_home(dev, self.cfg)
        self.assertEqual(prev, "com.google.android.apps.tv.launcherx")
        self.assertEqual(dev.home, launcher.LAUNCHER_PACKAGE)
        self.assertEqual(self.cfg.data["launcher_state"]["previous_home"], prev)
        launcher.restore_home(dev, self.cfg)
        self.assertEqual(dev.home, prev)

    def test_set_home_rolls_back_when_rejected(self):
        dev = LauncherFake(accept_role=False)
        with self.assertRaises(AdbError):
            launcher.set_as_home(dev, self.cfg)
        self.assertEqual(dev.home, "com.google.android.apps.tv.launcherx")

    def test_open_launcher(self):
        dev = LauncherFake()
        launcher.open_launcher(dev)
        self.assertIn("am start -n app.tvcleaner.home/.MainActivity", dev.calls)
        dev.installed = False
        with self.assertRaises(AdbError):
            launcher.open_launcher(dev)

    def test_not_installed(self):
        dev = LauncherFake()
        dev.installed = False
        self.assertFalse(launcher.is_installed(dev))
        with self.assertRaises(AdbError):
            launcher.set_as_home(dev, self.cfg)

    def test_push_config_and_fetch_apps(self):
        dev = LauncherFake()
        launcher.push_config(dev, {"theme": "ember", "quick": ["wifi"]})
        cmd = dev.config_calls[-1]
        arg = shlex.split(cmd)[-1]
        sent = launcher_config.decode_payload(arg)
        self.assertEqual(sent["theme"], "ember")
        self.assertEqual(launcher.fetch_apps(dev), [{"package": "com.netflix.ninja", "label": "Netflix"}])


class NotifyTests(unittest.TestCase):
    def test_launcher_path_sends_base64_only(self):
        dev = LauncherFake()
        how = notify.send_message(dev, "Cena", "¡A cenar! 'ya' $(reboot) `x`", 10)
        self.assertEqual(how, "launcher")
        cmd = dev.config_calls[-1]
        self.assertNotIn("reboot", cmd)  # el texto viaja codificado
        payload = launcher_config.decode_payload(shlex.split(cmd)[-1])
        self.assertEqual(payload["seconds"], 10)
        self.assertIn("$(reboot)", payload["text"])

    def test_notification_fallback_is_quoted(self):
        dev = FakeDevice()
        dev.shell = lambda cmd, timeout=30, _calls=dev.calls: (_calls.append(cmd), ShellResult(0, ""))[1]
        dev.installed = False
        evil = "it's $(reboot); `id` && rm -rf /"
        # Sin launcher: 'pm list packages app.tvcleaner.home' devuelve vacío en este fake
        how = notify.send_message(dev, "Aviso'; reboot; '", evil, 5)
        self.assertEqual(how, "notification")
        cmd = dev.calls[-1]
        tokens = shlex.split(cmd)
        self.assertEqual(tokens[:5], ["cmd", "notification", "post", "-S", "bigtext"])
        self.assertEqual(tokens[5], "-t")
        self.assertEqual(tokens[6], "Aviso'; reboot; '")
        self.assertEqual(tokens[7], "tvcleaner")
        self.assertEqual(tokens[8], evil)
        self.assertEqual(len(tokens), 9)

    def test_empty_message(self):
        with self.assertRaises(AdbError):
            notify.send_message(FakeDevice(), "x", "   ", 5)

    def test_shell_quote_roundtrip(self):
        for text in ["hola", "it's", "a b", "$(x)", "`x`", "a\nb", "ñ 😀", ""]:
            self.assertEqual(shlex.split(shell_quote(text)), [" ".join(text.split("\n")) if "\n" in text else text] if text else [""])


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg = Config(Path(self.tmp.name) / "config.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_roundtrip_file(self):
        dev = FakeDevice()
        data = backup.export_backup(dev, self.cfg)
        path = backup.save_backup(data, Path(self.tmp.name) / "copias")
        self.assertEqual(backup.load_backup(path)["disabled_packages"], ["com.google.android.videos"])

    def test_load_rejects_garbage(self):
        p = Path(self.tmp.name) / "x.json"
        p.write_text("[1,2,3]")
        with self.assertRaises(AdbError):
            backup.load_backup(p)
        p.write_text(json.dumps({"version": 1, "disabled_packages": "no"}))
        with self.assertRaises(AdbError):
            backup.load_backup(p)

    def test_restore(self):
        dev = FakeDevice()
        dev.disabled = {"com.google.android.videos", "com.miapp.tv"}
        self.cfg.data["disabled_by_tool"] = {"com.miapp.tv": {"when": "x", "device": ""}}
        data = {
            "version": 1,
            "disabled_packages": [
                "com.google.android.videos",
                "com.netflix.ninja",
                "com.android.settings",  # protegida
                "com.no.instalada",  # la tele no la tiene
                "com.x; reboot",  # inválida
            ],
            "settings": {
                "clean": {"trim_caches": False, "force_stop": ["com.miapp.tv", "malo; x"]},
                "extra_safe": ["com.a.b", 3],
                "launcher": {"theme": "forest"},
            },
        }
        d, e, s, f = backup.restore_backup(dev, self.cfg, data, log=lambda m: None)
        self.assertEqual((d, e, f), (1, 1, 0))
        self.assertEqual(s, 2)  # protegida + no instalada
        self.assertIn("com.netflix.ninja", dev.disabled)
        self.assertNotIn("com.miapp.tv", dev.disabled)
        self.assertFalse(any("reboot" in c for c in dev.calls))
        self.assertFalse(self.cfg.data["clean"]["trim_caches"])
        self.assertEqual(self.cfg.data["clean"]["force_stop"], ["com.miapp.tv"])
        self.assertEqual(self.cfg.data["extra_safe"], ["com.a.b"])
        self.assertEqual(self.cfg.data["launcher"]["theme"], "forest")


class MessengerTests(unittest.TestCase):
    def setUp(self):
        self.sent = []

        def send(title, text, seconds, sender=""):
            self.sent.append((title, text, seconds))
            return True, "Enviado"

        self.send = send

    def _server(self, **kw):
        srv = MessageServer(self.send, host="127.0.0.1", port=0, min_interval=kw.pop("min_interval", 0), **kw)
        srv.start()
        self.addCleanup(srv.stop)
        return srv

    def _post(self, srv, body, ctype="application/json", raw=None):
        conn = http.client.HTTPConnection("127.0.0.1", srv.port, timeout=5)
        data = raw if raw is not None else json.dumps(body)
        conn.request("POST", "/send", body=data, headers={"Content-Type": ctype})
        resp = conn.getresponse()
        return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_page_and_send(self):
        srv = self._server()
        conn = http.client.HTTPConnection("127.0.0.1", srv.port, timeout=5)
        conn.request("GET", "/")
        r = conn.getresponse()
        html = r.read().decode("utf-8")
        self.assertEqual(r.status, 200)
        self.assertIn("Mensaje a la tele", html)
        self.assertNotIn('id="pin"', html)
        status, body = self._post(srv, {"title": "Hola", "text": "Cena lista", "seconds": 8})
        self.assertEqual((status, body["ok"]), (200, True))
        self.assertEqual(self.sent, [("Hola", "Cena lista", 8)])

    def test_rejects_non_json_and_bad_bodies(self):
        srv = self._server()
        self.assertEqual(self._post(srv, None, ctype="text/plain", raw="text=hola")[0], 415)
        self.assertEqual(self._post(srv, None, raw="{no json")[0], 400)
        self.assertEqual(self._post(srv, None, raw="[1]")[0], 400)
        self.assertEqual(self._post(srv, {"text": "x" * 301})[0], 400)
        self.assertEqual(self._post(srv, {"text": "   "})[0], 400)
        self.assertEqual(self._post(srv, None, raw="x" * 5000)[0], 400)
        self.assertEqual(self.sent, [])

    def test_pin_and_lockout(self):
        srv = self._server(pin="1234")
        conn = http.client.HTTPConnection("127.0.0.1", srv.port, timeout=5)
        conn.request("GET", "/")
        self.assertIn('id="pin"', conn.getresponse().read().decode("utf-8"))
        self.assertEqual(self._post(srv, {"text": "hola", "pin": "0000"})[0], 403)
        self.assertEqual(self.sent, [])
        self.assertEqual(self._post(srv, {"text": "hola", "pin": "1234"})[0], 200)
        for _ in range(5):
            status, _b = self._post(srv, {"text": "hola", "pin": "9999"})
        self.assertEqual(status, 403)
        self.assertEqual(self._post(srv, {"text": "hola", "pin": "1234"})[0], 429)  # bloqueado un minuto
        self.assertEqual(len(self.sent), 1)

    def test_rate_limit(self):
        srv = self._server(min_interval=60)
        self.assertEqual(self._post(srv, {"text": "uno"})[0], 200)
        self.assertEqual(self._post(srv, {"text": "dos"})[0], 429)
        self.assertEqual(len(self.sent), 1)

    def test_send_error_is_reported(self):
        def boom(t, x, s, f=""):
            raise AdbError("tele apagada")

        srv = MessageServer(boom, host="127.0.0.1", port=0, min_interval=0)
        srv.start()
        self.addCleanup(srv.stop)
        status, body = self._post(srv, {"text": "hola"})
        self.assertEqual(status, 502)
        self.assertFalse(body["ok"])
        self.assertIn("tele apagada", body["message"])


if __name__ == "__main__":
    unittest.main()
