"""Gestor de bloatware: listar, desactivar y reactivar apps (siempre reversible)."""
from collections import namedtuple
from datetime import datetime

from .adb import AdbError, valid_package
from .parsers import parse_packages

AppInfo = namedtuple("AppInfo", "package label system disabled risk")

# Nunca se pueden desactivar desde el programa (la tele podría dejar de arrancar bien).
PROTECTED_EXACT = {
    "android",
    "com.google.android.gms",
    "com.google.android.gsf",
    "com.google.android.tvlauncher",
    "com.google.android.apps.tv.launcherx",
    "com.google.android.leanbacklauncher",
    "com.google.android.tvrecommendations",
    "com.google.android.webview",
    "com.google.android.permissioncontroller",
    "com.google.android.packageinstaller",
}
PROTECTED_PREFIXES = (
    "android.",
    "com.android.",
    "com.google.android.tv.",
    "com.google.android.inputmethod.",
    "com.google.android.ext.",
    "com.google.android.overlay.",
    "com.google.android.trichromelibrary",
    "com.mediatek.",
    "com.mtk.",
)

# Apps de catálogo conocidas y seguras de quitar: nombre amistoso.
# Es una lista corta a propósito; amplíala en config.json ("extra_safe").
CATALOG_SAFE = {
    "com.google.android.videos": "Google TV / Películas y TV",
    "com.google.android.play.games": "Google Play Juegos",
    "com.google.android.youtube.tvmusic": "YouTube Music",
    "com.google.android.youtube.tv": "YouTube",
    "com.netflix.ninja": "Netflix",
    "com.amazon.amazonvideo.livingroom": "Prime Video",
    "com.spotify.tv.android": "Spotify",
    "com.disney.disneyplus": "Disney+",
}

_RISK_ORDER = {"safe": 0, "user": 1, "caution": 2, "protected": 3}


def is_protected(pkg, extra=()):
    return (
        pkg in PROTECTED_EXACT
        or pkg in set(extra)
        or pkg.startswith(PROTECTED_PREFIXES)
    )


def classify(pkg, system, extra_protected=(), extra_safe=()):
    """'protected' | 'safe' | 'user' | 'caution'"""
    if is_protected(pkg, extra_protected):
        return "protected"
    if pkg in CATALOG_SAFE or pkg in set(extra_safe):
        return "safe"
    return "caution" if system else "user"


def label_for(pkg):
    return CATALOG_SAFE.get(pkg, pkg)


def list_apps(dev, extra_protected=(), extra_safe=()):
    all_pkgs = parse_packages(dev.shell("pm list packages").out)
    if not all_pkgs:
        raise AdbError("No se pudo obtener la lista de apps de la tele.")
    user_pkgs = parse_packages(dev.shell("pm list packages -3").out)
    disabled = parse_packages(dev.shell("pm list packages -d").out)
    apps = []
    for pkg in all_pkgs:
        system = pkg not in user_pkgs
        apps.append(
            AppInfo(
                package=pkg,
                label=label_for(pkg),
                system=system,
                disabled=pkg in disabled,
                risk=classify(pkg, system, extra_protected, extra_safe),
            )
        )
    apps.sort(key=lambda a: (_RISK_ORDER[a.risk], a.label.lower()))
    return apps


def disable(dev, pkg, config):
    """Desactiva para el usuario 0 (reversible). Devuelve (ok, salida)."""
    if not valid_package(pkg):
        return False, "Nombre de paquete no válido"
    if is_protected(pkg, config.data["extra_protected"]):
        return False, "Paquete protegido: no se puede desactivar desde el programa"
    res = dev.shell(f"pm disable-user --user 0 {pkg}")
    ok = "disabled" in res.out.lower()
    if ok:
        config.data["disabled_by_tool"][pkg] = {
            "when": datetime.now().isoformat(timespec="seconds"),
            "device": getattr(dev, "serial", ""),
        }
        config.save()
    return ok, res.out


def enable(dev, pkg, config):
    if not valid_package(pkg):
        return False, "Nombre de paquete no válido"
    res = dev.shell(f"pm enable {pkg}")
    ok = "enabled" in res.out.lower()
    if ok and pkg in config.data["disabled_by_tool"]:
        del config.data["disabled_by_tool"][pkg]
        config.save()
    return ok, res.out


def restore_all(dev, config, log=print):
    """Reactiva todo lo que desactivó este programa."""
    done, failed = 0, 0
    for pkg in list(config.data["disabled_by_tool"]):
        ok, out = enable(dev, pkg, config)
        log(f"{'Reactivada' if ok else 'ERROR reactivando'} {pkg}" + ("" if ok else f": {out}"))
        done += ok
        failed += not ok
    return done, failed
