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
_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_ID_RE = re.compile(r"^[a-z0-9_]{1,24}$")

DEFAULT_CONFIG = {
    "version": 1,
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
}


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
    return base


def encode_payload(obj):
    """JSON -> base64 (solo caracteres seguros para la línea de comandos de la tele)."""
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.b64encode(raw).decode("ascii")


def decode_payload(text):
    return json.loads(base64.b64decode(text.encode("ascii")).decode("utf-8"))
