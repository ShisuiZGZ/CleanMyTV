"""Contrato de configuración entre el programa de PC y el launcher de la tele.

El launcher (carpeta launcher/) valida lo mismo en Kotlin: si cambias algo aquí,
cámbialo también en launcher/.../HomeConfig.kt.
"""
import base64
import copy
import json
import re

from .adb import valid_package

THEMES = [
    {"id": "aurora", "name": "Aurora", "colors": ["#0F2027", "#203A43", "#2C5364"], "accent": "#4FC3F7"},
    {"id": "midnight", "name": "Medianoche", "colors": ["#0B0F1A", "#141B33", "#1B2440"], "accent": "#7C9CFF"},
    {"id": "sunset", "name": "Atardecer", "colors": ["#2B1055", "#7B2C6F", "#D8456B"], "accent": "#FFB86B"},
    {"id": "forest", "name": "Bosque", "colors": ["#07150F", "#12362A", "#1E4D3A"], "accent": "#6EE7B7"},
    {"id": "ember", "name": "Brasas", "colors": ["#1A0707", "#3D130C", "#5A1E12"], "accent": "#FF8A50"},
    {"id": "ocean", "name": "Océano", "colors": ["#001B33", "#003F73", "#0A6FA8"], "accent": "#5EEAD4"},
    {"id": "mono", "name": "Monocromo", "colors": ["#0A0A0A", "#161616", "#2A2A2A"], "accent": "#FFFFFF"},
]
THEME_IDS = [t["id"] for t in THEMES]
TILE_SHAPES = ["rounded", "square", "pill"]
QUICK_ITEMS = ["settings", "wifi", "bluetooth", "display", "sound"]

MAX_ROWS = 12
MAX_APPS_PER_ROW = 40
MAX_DOCK = 8
WALLPAPER_MODES = ["photos", "theme"]
WEATHER_UNITS = ["c", "f"]
MUSIC_MODES = ["off", "home", "auto", "always"]
# Plataformas de streaming entre las que elegir (nombres como los usa TMDB en España)
PLATFORM_CHOICES = [
    "Netflix",
    "Disney Plus",
    "Max",
    "Amazon Prime Video",
    "Movistar Plus+",
    "Filmin",
    "Apple TV Plus",
    "SkyShowtime",
    "Rakuten TV",
]
_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_ID_RE = re.compile(r"^[a-z0-9_]{1,24}$")

DEFAULT_CONFIG = {
    "version": 2,
    "theme": "aurora",
    "accent": "",  # vacío = el del tema
    "tile_shape": "rounded",
    "show_clock": True,
    "clock_24h": True,
    "show_date": True,
    "idle_minutes": 5,  # 0 = sin modo reposo
    "greeting": "",
    "rows": [
        {"id": "fav", "title": "Favoritas", "type": "apps", "apps": []},
        {"id": "all", "title": "Todas las apps", "type": "all", "apps": []},
    ],
    "hidden": [],
    "quick": ["settings", "wifi", "bluetooth"],
    # --- v2: inicio nuevo
    "dock": [],  # apps de la barra inferior (hasta 8)
    "wallpaper": {"mode": "photos", "interval": 90, "dim": 30},  # dim = % de oscurecido
    "art": {"interval": 45, "show_caption": True},  # presentación en reposo / salvapantallas
    "weather": {"enabled": False, "city": "", "lat": 0.0, "lon": 0.0, "unit": "c", "now_temp": 0, "now_code": -1, "now_ts": 0},
    "music": {"mode": "auto", "seconds": 6},  # tarjeta "ahora suena" (Spotify y otros reproductores)
    "messages": {"enabled": False, "pin": "", "port": 8765},  # página de mensajes que corre en la propia tele
    "recents": True,
    "players": ["Yo", "Pareja"],
    "movies": {"platforms": [], "region": "ES"},
}


_PLATFORM_RE = re.compile(r"^[A-Za-z0-9 +.\-]{1,30}$")


def _int_range(value, lo, hi, default):
    if isinstance(value, bool) or not isinstance(value, int):
        return default
    return value if lo <= value <= hi else default


def _float_range(value, lo, hi, default):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return float(value) if lo <= value <= hi else default


def _bool(value, default):
    return value if isinstance(value, bool) else default


def _pkgs(values, limit):
    out = []
    for p in values if isinstance(values, list) else []:
        if isinstance(p, str) and valid_package(p) and p not in out:
            out.append(p)
        if len(out) >= limit:
            break
    return out


def validate_config(data):
    """Devuelve una copia saneada: valores desconocidos o inválidos vuelven al valor por defecto."""
    base = copy.deepcopy(DEFAULT_CONFIG)
    if not isinstance(data, dict):
        return base
    if data.get("theme") in THEME_IDS:
        base["theme"] = data["theme"]
    if isinstance(data.get("accent"), str) and (data["accent"] == "" or _HEX_RE.match(data["accent"])):
        base["accent"] = data["accent"].upper()
    if data.get("tile_shape") in TILE_SHAPES:
        base["tile_shape"] = data["tile_shape"]
    for key in ("show_clock", "clock_24h", "show_date"):
        base[key] = _bool(data.get(key), base[key])
    idle = data.get("idle_minutes")
    if isinstance(idle, int) and not isinstance(idle, bool) and 0 <= idle <= 120:
        base["idle_minutes"] = idle
    if isinstance(data.get("greeting"), str):
        base["greeting"] = data["greeting"].strip()[:40]

    rows, seen = [], set()
    for row in data.get("rows", []) if isinstance(data.get("rows"), list) else []:
        if not isinstance(row, dict):
            continue
        rid = row.get("id")
        if not isinstance(rid, str) or not _ID_RE.match(rid) or rid in seen:
            continue
        rtype = row.get("type") if row.get("type") in ("apps", "all") else "apps"
        title = row.get("title") if isinstance(row.get("title"), str) else rid
        rows.append(
            {
                "id": rid,
                "title": title.strip()[:40] or rid,
                "type": rtype,
                "apps": _pkgs(row.get("apps"), MAX_APPS_PER_ROW) if rtype == "apps" else [],
            }
        )
        seen.add(rid)
        if len(rows) >= MAX_ROWS:
            break
    if isinstance(data.get("rows"), list):
        base["rows"] = rows
    base["hidden"] = _pkgs(data.get("hidden"), 200)
    if isinstance(data.get("quick"), list):
        base["quick"] = [q for q in dict.fromkeys(data["quick"]) if q in QUICK_ITEMS]

    # --- v2
    base["dock"] = _pkgs(data.get("dock"), MAX_DOCK)
    wp = data.get("wallpaper") if isinstance(data.get("wallpaper"), dict) else {}
    if wp.get("mode") in WALLPAPER_MODES:
        base["wallpaper"]["mode"] = wp["mode"]
    base["wallpaper"]["interval"] = _int_range(wp.get("interval"), 10, 3600, base["wallpaper"]["interval"])
    base["wallpaper"]["dim"] = _int_range(wp.get("dim"), 0, 80, base["wallpaper"]["dim"])
    art = data.get("art") if isinstance(data.get("art"), dict) else {}
    base["art"]["interval"] = _int_range(art.get("interval"), 10, 3600, base["art"]["interval"])
    base["art"]["show_caption"] = _bool(art.get("show_caption"), base["art"]["show_caption"])
    we = data.get("weather") if isinstance(data.get("weather"), dict) else {}
    base["weather"]["enabled"] = _bool(we.get("enabled"), False)
    if isinstance(we.get("city"), str):
        base["weather"]["city"] = we["city"].strip()[:60]
    base["weather"]["lat"] = _float_range(we.get("lat"), -90.0, 90.0, 0.0)
    base["weather"]["lon"] = _float_range(we.get("lon"), -180.0, 180.0, 0.0)
    mu = data.get("music") if isinstance(data.get("music"), dict) else {}
    if mu.get("mode") in MUSIC_MODES:
        base["music"]["mode"] = mu["mode"]
    base["music"]["seconds"] = _int_range(mu.get("seconds"), 3, 30, base["music"]["seconds"])
    ms = data.get("messages") if isinstance(data.get("messages"), dict) else {}
    pin = ms.get("pin") if isinstance(ms.get("pin"), str) else ""
    base["messages"]["pin"] = pin if re.fullmatch(r"\d{4,8}", pin) else ""
    base["messages"]["port"] = _int_range(ms.get("port"), 1024, 65535, 8765)
    base["messages"]["enabled"] = _bool(ms.get("enabled"), False) and bool(base["messages"]["pin"])
    base["weather"]["now_temp"] = _int_range(we.get("now_temp"), -90, 150, 0)
    base["weather"]["now_code"] = _int_range(we.get("now_code"), -1, 999, -1)
    base["weather"]["now_ts"] = _int_range(we.get("now_ts"), 0, 4102444800, 0)
    if we.get("unit") in WEATHER_UNITS:
        base["weather"]["unit"] = we["unit"]
    base["recents"] = _bool(data.get("recents"), True)
    players = data.get("players")
    if isinstance(players, list):
        names = [p.strip()[:16] if isinstance(p, str) and p.strip() else d for p, d in zip(players, DEFAULT_CONFIG["players"])]
        base["players"] = names + DEFAULT_CONFIG["players"][len(names):]
    mv = data.get("movies") if isinstance(data.get("movies"), dict) else {}
    plats = mv.get("platforms") if isinstance(mv.get("platforms"), list) else []
    base["movies"]["platforms"] = [
        p.strip() for p in dict.fromkeys(plats) if isinstance(p, str) and _PLATFORM_RE.match(p.strip())
    ][:12]
    if isinstance(mv.get("region"), str) and re.fullmatch(r"[A-Z]{2}", mv["region"]):
        base["movies"]["region"] = mv["region"]
    return base


def encode_payload(obj):
    """JSON -> base64 (solo caracteres seguros para la línea de comandos de la tele)."""
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.b64encode(raw).decode("ascii")


def decode_payload(text):
    return json.loads(base64.b64decode(text.encode("ascii")).decode("utf-8"))
