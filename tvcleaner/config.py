"""Configuración persistente (config.json junto al programa)."""
import copy
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from .launcher_config import DEFAULT_CONFIG as LAUNCHER_DEFAULTS


def app_dir():
    """Carpeta del programa (o del .exe si está empaquetado)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


DEFAULTS = {
    "adb_path": "",
    "host": "",
    "port": 5555,
    # Opciones de la pestaña Limpieza
    "clean": {
        "trim_caches": True,
        "kill_background": True,
        "force_stop": [],  # paquetes a cerrar siempre en cada limpieza
    },
    # Paquetes que el usuario quiere proteger / marcar como seguros además de los de fábrica
    "extra_protected": [],
    "extra_safe": [],
    # Paquetes desactivados por este programa: paquete -> {"when": ..., "device": ...}
    "disabled_by_tool": {},
    # Configuración del launcher propio (se envía a la tele) y su estado
    "launcher": copy.deepcopy(LAUNCHER_DEFAULTS),
    "launcher_state": {"previous_home": ""},
    # Página web local para mandar mensajes a la tele
    "messages": {"port": 8765, "pin": ""},
    # Clave gratuita de TMDB para el catálogo de películas (solo se guarda en este PC)
    "tmdb_key": "",
    "history": [],
}


def _merge(base, over):
    for key, value in over.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _merge(base[key], value)
        else:
            base[key] = value
    return base


class Config:
    def __init__(self, path):
        self.path = Path(path)
        self.data = copy.deepcopy(DEFAULTS)
        self.load()

    def load(self):
        if not self.path.is_file():
            return
        try:
            loaded = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(loaded, dict):
                raise ValueError("formato inesperado")
            _merge(self.data, loaded)
        except (OSError, ValueError):
            # No perdemos el archivo dañado: lo apartamos y seguimos con valores por defecto.
            try:
                os.replace(self.path, self.path.with_name(self.path.name + ".bad"))
            except OSError:
                pass

    def save(self):
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    def add_history(self, entry, keep=50):
        entry = dict(entry)
        entry["when"] = datetime.now().isoformat(timespec="seconds")
        self.data["history"].append(entry)
        self.data["history"] = self.data["history"][-keep:]
        self.save()
