"""Arte, películas y tiempo: todo con red simulada (no se llama a ningún servidor real)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from test_core import FakeDevice  # noqa: E402
from tvcleaner import art, launcher_config, movies, weather  # noqa: E402
from tvcleaner.adb import AdbError, ShellResult  # noqa: E402
from tvcleaner.netutil import NetError  # noqa: E402

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 64
KEY = "a" * 32


class PushDevice(FakeDevice):
    def __init__(self):
        super().__init__()
        self.pushed = []
        self.remote = []

    def push(self, local, remote, timeout=120):
        self.pushed.append((Path(local).name, remote))

    def shell(self, cmd, timeout=30):
        self.calls.append(cmd)
        if cmd.startswith("ls "):
            return ShellResult(0, " ".join(self.remote))
        return ShellResult(0, "")


class WeatherTests(unittest.TestCase):
    def test_geocode(self):
        fake = lambda url, **kw: {"results": [{"name": "Zaragoza", "latitude": 41.6488, "longitude": -0.8891}]}  # noqa: E731
        r = weather.geocode("zaragoza", fetch=fake)
        self.assertEqual(r, {"city": "Zaragoza", "lat": 41.6488, "lon": -0.8891})

    def test_geocode_not_found_and_empty(self):
        with self.assertRaises(NetError):
            weather.geocode("xyz", fetch=lambda url, **kw: {})
        with self.assertRaises(NetError):
            weather.geocode("  ")


class WeatherNowTests(unittest.TestCase):
    def test_fetch_now(self):
        r = weather.fetch_now(40.0, -3.0, "c", fetch=lambda url: {"current": {"temperature_2m": 11.6, "weather_code": 3}})
        self.assertEqual((r["now_temp"], r["now_code"]), (12, 3))
        self.assertGreater(r["now_ts"], 0)

    def test_validate_keeps_now(self):
        c = launcher_config.validate_config({"weather": {"enabled": True, "lat": 1, "lon": 2, "now_temp": 9, "now_code": 61, "now_ts": 1700000000}})
        self.assertEqual(c["weather"]["now_temp"], 9)


class MusicConfigTests(unittest.TestCase):
    def test_music_validation(self):
        c = launcher_config.validate_config({"music": {"mode": "always", "seconds": 99}})
        self.assertEqual((c["music"]["mode"], c["music"]["seconds"]), ("always", 6))
        c = launcher_config.validate_config({"music": {"mode": "x; rm"}})
        self.assertEqual(c["music"]["mode"], "auto")

    def test_allow_listener_command(self):
        from tvcleaner import launcher
        dev = FakeDevice()
        launcher.allow_music(dev)
        self.assertTrue(any("allow_listener app.tvcleaner.home/app.tvcleaner.home.MediaListener" in c for c in map(str, dev.calls)))


class TvMessagesConfigTests(unittest.TestCase):
    def test_requires_valid_pin(self):
        c = launcher_config.validate_config({"messages": {"enabled": True, "pin": "ab", "port": 80}})
        self.assertFalse(c["messages"]["enabled"])
        self.assertEqual(c["messages"]["port"], 8765)
        c = launcher_config.validate_config({"messages": {"enabled": True, "pin": "4821", "port": 9000}})
        self.assertEqual((c["messages"]["enabled"], c["messages"]["pin"], c["messages"]["port"]), (True, "4821", 9000))


class NetCheckTests(unittest.TestCase):
    def test_reports_dns_problem(self):
        class Dev:
            def shell(self, cmd, timeout=30):
                if "8.8.8.8" in cmd:
                    return ShellResult(0, "1 packets transmitted, 1 received, 0% packet loss")
                return ShellResult(1, "ping: unknown host api.met.no")

        text = weather.check_tv_network(Dev())
        self.assertIn("✔ Internet", text)
        self.assertIn("no sabe resolver", text)


class ArtTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)

    def test_add_filters_and_sanitizes(self):
        src = self.base / "origen"
        src.mkdir()
        (src / "Mi playa (1).jpg").write_bytes(JPEG)
        (src / "virus.exe").write_bytes(b"x")
        added, skipped = art.add_photos(self.base, [src / "Mi playa (1).jpg", src / "virus.exe"])
        self.assertEqual(len(added), 1)
        self.assertRegex(added[0], r"^[A-Za-z0-9._-]+\.jpg$")
        self.assertEqual(skipped, ["virus.exe"])
        self.assertEqual(len(art.list_art(self.base)), 1)

    def test_remove_rejects_path_tricks(self):
        (art.art_dir(self.base) / "a.jpg").write_bytes(JPEG)
        art.remove_photo(self.base, "../../a.jpg")  # solo toma el nombre base, nunca sale de la carpeta
        self.assertEqual(art.list_art(self.base), [])
        with self.assertRaises(ValueError):
            art.remove_photo(self.base, "index.json")

    def test_public_art_search_filters_portrait(self):
        data = {"data": [
            {"id": 1, "image_id": "abc-123", "title": "Paisaje", "artist_title": "X", "thumbnail": {"width": 3000, "height": 2000}},
            {"id": 2, "image_id": "def-456", "title": "Retrato", "artist_title": "Y", "thumbnail": {"width": 1000, "height": 2000}},
            {"id": 3, "image_id": None, "title": "Sin imagen", "thumbnail": {"width": 3000, "height": 2000}},
        ]}
        out = art.search_public_art("paisaje", 10, fetch=lambda url, **kw: data)
        self.assertEqual([w["id"] for w in out], [1])

    def test_download_public_art(self):
        works = [{"id": 7, "image_id": "abc-123", "title": "Paisaje", "artist": "Monet"}]
        urls = []

        def fetch(url, **kw):
            urls.append(url)
            return JPEG

        added = art.download_public_art(self.base, search=lambda q, n: works, fetch=fetch)
        self.assertEqual(added, ["aic_7.jpg"])
        self.assertTrue(urls[0].startswith("https://www.artic.edu/iiif/2/abc-123/"))
        self.assertEqual(art.list_art(self.base)[0]["artist"], "Monet")

    def test_download_falls_back_to_smaller_size(self):
        works = [{"id": 8, "image_id": "abc-123", "title": "T", "artist": "A"}]
        urls = []

        def fetch(url, **kw):
            urls.append(url)
            if "/1686," in url:
                raise NetError("HTTP Error 403")
            return JPEG

        added = art.download_public_art(self.base, search=lambda q, n: works, fetch=fetch)
        self.assertEqual(added, ["aic_8.jpg"])
        self.assertIn("/843,/", urls[-1])

    def test_download_reports_real_error(self):
        works = [{"id": 9, "image_id": "abc-123", "title": "T", "artist": "A"}]

        def fetch(url, **kw):
            raise NetError("No se pudo descargar: HTTP Error 403: Forbidden")

        with self.assertRaises(NetError) as cm:
            art.download_public_art(self.base, search=lambda q, n: works, fetch=fetch)
        self.assertIn("403", str(cm.exception))

    def test_met_fallback_when_aic_blocked(self):
        def aic(base, q, n, progress=None):
            raise NetError("HTTP Error 403: Forbidden")

        def met(base, q, n, progress=None):
            return ["met_1.jpg"]

        names, source = art.download_art(self.base, sources=[("AIC", aic), ("Met", met)])
        self.assertEqual((names, source), (["met_1.jpg"], "Met"))
        with self.assertRaises(NetError) as cm:
            art.download_art(self.base, sources=[("AIC", aic), ("Met", aic)])
        self.assertIn("AIC", str(cm.exception))

    def test_met_download(self):
        def meta(url, **kw):
            if "/search" in url:
                return {"objectIDs": [10, 11]}
            oid = int(url.rsplit("/", 1)[1])
            ok = oid == 10
            return {"isPublicDomain": True, "primaryImage": f"https://images.metmuseum.org/x/{oid}.jpg" if ok else "https://evil.example/a.jpg",
                    "title": "Vista", "artistDisplayName": "Cole"}

        art._is_landscape = lambda path: True  # las imágenes de prueba no son reales
        added = art.download_met_art(self.base, limit=5, fetch_meta=meta, fetch=lambda url, **kw: JPEG)
        self.assertEqual(added, ["met_10.jpg"])
        self.assertEqual(art.list_art(self.base)[0]["artist"], "Cole")

    def test_push_art_syncs_remote(self):
        (art.art_dir(self.base) / "a.jpg").write_bytes(JPEG)
        dev = PushDevice()
        dev.remote = ["a.jpg", "vieja.jpg", "index.json"]
        n = art.push_art(dev, self.base)
        self.assertEqual(n, 1)
        self.assertIn(f"rm -f {art.REMOTE_DIR}/vieja.jpg", dev.calls)
        self.assertNotIn(f"rm -f {art.REMOTE_DIR}/index.json", dev.calls)
        self.assertIn(("a.jpg", f"{art.REMOTE_DIR}/a.jpg"), dev.pushed)
        self.assertTrue(any(name == "_index_tv.json" for name, _ in dev.pushed))

    def test_screensaver_commands(self):
        cmds = art.screensaver_commands(True)
        self.assertTrue(any("screensaver_components app.tvcleaner.home/app.tvcleaner.home.ArtDream" in c for c in cmds))
        self.assertEqual(art.screensaver_commands(False), ["settings put secure screensaver_enabled 0"])


def _tmdb_fetch(url, headers=None):
    if "/watch/providers/movie" in url:
        return {"results": [{"provider_id": 8, "provider_name": "Netflix"}, {"provider_id": 337, "provider_name": "Disney Plus"}]}
    if "/discover/movie" in url:
        assert "with_watch_providers=8" in url
        return {"total_pages": 1, "results": [
            {"id": 11, "title": "Peli A", "release_date": "2020-05-01", "vote_average": 7.84, "genre_ids": [28, 99999],
             "poster_path": "/abc.jpg", "overview": "Una peli."},
            {"id": 12, "title": "Peli B", "release_date": "", "vote_average": 6.5, "genre_ids": [35], "poster_path": "/../evil.jpg"},
        ]}
    if "/movie/11" in url:
        return {"id": 11, "runtime": 101, "genres": [{"id": 28}], "watch/providers": {"results": {"ES": {"flatrate": [{"provider_name": "Netflix"}]}}}}
    raise NetError("sin detalle")


class MoviesTests(unittest.TestCase):
    def test_offline_catalog_is_valid(self):
        offline = movies.load_offline()
        self.assertGreater(len(offline), 100)
        ids = [m["id"] for m in offline]
        self.assertEqual(len(ids), len(set(ids)))
        for m in offline:
            self.assertTrue(m["title"] and m["genres"] and 60 < m["runtime"] < 260 and 0 < m["rating"] <= 10, m)
            self.assertTrue(all(g in movies.GENRES for g in m["genres"]), m)

    def test_key_validation(self):
        self.assertTrue(movies.valid_key(KEY))
        self.assertFalse(movies.valid_key("corta"))
        self.assertFalse(movies.valid_key("a b" * 20))

    def test_sync_catalog(self):
        result = movies.sync_catalog(KEY, ["Netflix"], fetch=_tmdb_fetch)
        a = next(m for m in result if m["id"] == 11)
        self.assertEqual((a["runtime"], a["rating"], a["genres"], a["providers"], a["poster"]), (101, 7.8, [28], ["Netflix"], "/abc.jpg"))
        b = next(m for m in result if m["id"] == 12)
        self.assertIsNone(b["poster"])  # ruta sospechosa descartada
        self.assertEqual(b["year"], 0)

    def test_sync_unknown_platform(self):
        with self.assertRaises(NetError):
            movies.sync_catalog(KEY, ["PlataformaInventada"], fetch=_tmdb_fetch)

    def test_bearer_token_goes_in_header(self):
        seen = {}

        def fetch(url, headers=None):
            seen["url"], seen["headers"] = url, headers
            return {"results": []}

        movies._get("/x", "eyJ" + "a" * 40, {"p": 1}, fetch)
        self.assertNotIn("api_key", seen["url"])
        self.assertTrue(seen["headers"]["Authorization"].startswith("Bearer eyJ"))

    def test_posters_and_push(self):
        with tempfile.TemporaryDirectory() as tmp:
            ms = [{"id": 11, "poster": "/abc.jpg"}, {"id": 12, "poster": None}]
            movies.download_posters(tmp, ms, fetch=lambda url, **kw: JPEG)
            self.assertEqual(ms[0]["poster"], "11.jpg")
            movies.save_catalog(tmp, ms)
            dev = PushDevice()
            self.assertEqual(movies.push_catalog(dev, tmp), 2)
            names = [n for n, _ in dev.pushed]
            self.assertIn("movies.json", names)
            self.assertIn("11.jpg", names)

    def test_push_without_catalog(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(NetError):
                movies.push_catalog(PushDevice(), tmp)


if __name__ == "__main__":
    unittest.main()
