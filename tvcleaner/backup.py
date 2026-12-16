"""Copias de seguridad del estado de la tele y de tus ajustes."""
import copy
import json
from datetime import datetime
from pathlib import Path

from . import debloat
from .adb import AdbError, valid_package
from .parsers import parse_packages

VERSION = 1


def export_backup(dev, cfg):
    disabled_now = parse_packages(dev.shell("pm list packages -d").out)
    return {
        "version": VERSION,
        "created": datetime.now().isoformat(timespec="seconds"),
        "device": getattr(dev, "serial", ""),
        "disabled_packages": sorted(disabled_now),
        "disabled_by_tool": copy.deepcopy(cfg.data["disabled_by_tool"]),
        "settings": {
            "clean": copy.deepcopy(cfg.data["clean"]),
            "extra_protected": list(cfg.data["extra_protected"]),
            "extra_safe": list(cfg.data["extra_safe"]),
            "launcher": copy.deepcopy(cfg.data["launcher"]),
        },
    }


def save_backup(data, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"copia-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def load_backup(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise AdbError(f"No se pudo leer la copia: {exc}")
    if not isinstance(data, dict) or data.get("version") != VERSION:
        raise AdbError("Este archivo no es una copia de TV Cleaner compatible.")
    pkgs = data.get("disabled_packages")
    if not isinstance(pkgs, list) or not all(isinstance(p, str) for p in pkgs):
        raise AdbError("La copia está dañada (lista de apps no válida).")
    return data


def restore_backup(dev, cfg, data, log=print):
    """Deja la tele con las mismas apps desactivadas que en la copia y restaura tus ajustes.

    Solo reactiva apps que desactivó este programa; nunca toca las que ya vinieron desactivadas.
    Devuelve (desactivadas, reactivadas, omitidas, fallidas).
    """
    wanted = {p for p in data["disabled_packages"] if valid_package(p)}
    now = parse_packages(dev.shell("pm list packages -d").out)
    installed = parse_packages(dev.shell("pm list packages").out)
    to_disable = sorted((wanted - now) & installed)
    to_enable = sorted((now - wanted) & set(cfg.data["disabled_by_tool"]))

    disabled = enabled = skipped = failed = 0
    for pkg in to_disable:
        ok, out = debloat.disable(dev, pkg, cfg)
        if ok:
            disabled += 1
        elif "protegido" in out.lower():
            skipped += 1
            log(f"Omitida (protegida): {pkg}")
        else:
            failed += 1
            log(f"ERROR desactivando {pkg}: {out}")
    for pkg in to_enable:
        ok, out = debloat.enable(dev, pkg, cfg)
        if ok:
            enabled += 1
        else:
            failed += 1
            log(f"ERROR reactivando {pkg}: {out}")
    skipped += len(wanted - installed)  # apps de la copia que esta tele no tiene

    st = data.get("settings", {})
    if isinstance(st.get("clean"), dict):
        for key in ("trim_caches", "kill_background"):
            if isinstance(st["clean"].get(key), bool):
                cfg.data["clean"][key] = st["clean"][key]
        fs = st["clean"].get("force_stop")
        if isinstance(fs, list):
            cfg.data["clean"]["force_stop"] = [p for p in fs if isinstance(p, str) and valid_package(p)]
    for key in ("extra_protected", "extra_safe"):
        val = st.get(key)
        if isinstance(val, list):
            cfg.data[key] = [p for p in val if isinstance(p, str) and valid_package(p)]
    if isinstance(st.get("launcher"), dict):
        from .launcher_config import validate_config

        cfg.data["launcher"] = validate_config(st["launcher"])
    cfg.save()
    return disabled, enabled, skipped, failed
