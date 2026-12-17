"""Instalar y controlar el launcher propio (TV Cleaner Home) en la tele."""
import json
import re

from .adb import AdbError, shell_quote, valid_package
from .apkinstall import install_apk
from .launcher_config import encode_payload, validate_config

LAUNCHER_PACKAGE = "app.tvcleaner.home"
AUTHORITY = LAUNCHER_PACKAGE + ".config"
MAIN_ACTIVITY = LAUNCHER_PACKAGE + "/.MainActivity"
APK_NAME = "tvcleaner-home.apk"
HOME_ROLE = "android.app.role.HOME"


def is_installed(dev):
    out = dev.shell(f"pm list packages {LAUNCHER_PACKAGE}").out
    return f"package:{LAUNCHER_PACKAGE}" in out.split()


def install(dev, apk_path):
    ok, out, hint = install_apk(dev, apk_path)
    if ok:
        prepare_permissions(dev)
    return ok, out, hint


def prepare_permissions(dev):
    """Permisos para poder mostrar mensajes encima de otras apps."""
    dev.shell(f"appops set {LAUNCHER_PACKAGE} SYSTEM_ALERT_WINDOW allow")
    dev.shell(f"pm grant {LAUNCHER_PACKAGE} android.permission.POST_NOTIFICATIONS")  # puede fallar en Android < 13
    dev.shell(f"appops set {LAUNCHER_PACKAGE} GET_USAGE_STATS allow")  # fila de "usadas recientemente"
    allow_music(dev)


def allow_music(dev):
    """Deja que el launcher lea qué suena (Spotify, etc.) para la tarjeta «Ahora suena»."""
    return dev.shell(f"cmd notification allow_listener {LAUNCHER_PACKAGE}/{LAUNCHER_PACKAGE}.MediaListener")


def open_launcher(dev):
    """Abre TV Cleaner Home en la pantalla de la tele (sin cambiar la pantalla de inicio)."""
    if not is_installed(dev):
        raise AdbError("El launcher no está instalado en la tele.")
    res = dev.shell(f"am start -n {MAIN_ACTIVITY}")
    if "error" in res.out.lower() or "exception" in res.out.lower():
        raise AdbError(f"No se pudo abrir el launcher: {res.out}")


def get_home_holder(dev):
    """Paquete que hace de pantalla de inicio ahora mismo ('' si no se sabe)."""
    out = dev.shell(f"cmd role get-role-holders --user 0 {HOME_ROLE}").out.strip()
    for token in out.replace(",", " ").split():
        if valid_package(token):
            return token
    out = dev.shell(
        "cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME"
    ).out
    for line in reversed(out.splitlines()):
        m = re.match(r"^\s*([A-Za-z0-9_.]+)/", line)
        if m and valid_package(m.group(1)):
            return m.group(1)
    return ""


def set_as_home(dev, cfg):
    """Hace de TV Cleaner Home la pantalla de inicio. Si no queda activa, deja todo como estaba."""
    if not is_installed(dev):
        raise AdbError("El launcher no está instalado en la tele.")
    prev = get_home_holder(dev)
    if prev and prev != LAUNCHER_PACKAGE:
        cfg.data["launcher_state"]["previous_home"] = prev
        cfg.save()
    dev.shell(f"cmd role add-role-holder --user 0 {HOME_ROLE} {LAUNCHER_PACKAGE}")
    if get_home_holder(dev) != LAUNCHER_PACKAGE:
        dev.shell(f"cmd package set-home-activity --user 0 {MAIN_ACTIVITY}")
    if get_home_holder(dev) != LAUNCHER_PACKAGE:
        restore_home(dev, cfg, quiet=True)
        raise AdbError(
            "La tele no ha aceptado el nuevo launcher como pantalla de inicio. "
            "Se ha dejado el original como estaba."
        )
    return prev


def restore_home(dev, cfg, quiet=False):
    """Vuelve al launcher que había antes."""
    prev = cfg.data["launcher_state"].get("previous_home", "")
    if prev and valid_package(prev) and prev != LAUNCHER_PACKAGE:
        dev.shell(f"cmd role add-role-holder --user 0 {HOME_ROLE} {prev}")
    else:
        dev.shell(f"cmd role remove-role-holder --user 0 {HOME_ROLE} {LAUNCHER_PACKAGE}")
    holder = get_home_holder(dev)
    if holder == LAUNCHER_PACKAGE and not quiet:
        raise AdbError("No se pudo restaurar el launcher original. Hazlo desde Ajustes → Aplicaciones → Aplicaciones predeterminadas.")
    return holder


def _call(dev, method, payload):
    arg = shell_quote(encode_payload(payload))
    res = dev.shell(f"content call --uri content://{AUTHORITY} --method {method} --arg {arg}", timeout=30)
    ok = "ok=true" in res.out.lower().replace(" ", "")
    return ok, res.out


def push_config(dev, config):
    ok, out = _call(dev, "set_config", validate_config(config))
    if not ok:
        raise AdbError(f"El launcher no aceptó la configuración: {out}")


def fetch_apps(dev):
    """Apps que el launcher puede abrir: [{'package','label'}]. Vacío si no está instalado."""
    res = dev.shell(f"content query --uri content://{AUTHORITY}/apps", timeout=30)
    for line in res.out.splitlines():
        m = re.match(r"^Row:\s*\d+\s+json=(.*)$", line.strip())
        if m:
            try:
                items = json.loads(m.group(1))
            except ValueError:
                return []
            return [
                {"package": i["package"], "label": str(i.get("label", i["package"]))}
                for i in items
                if isinstance(i, dict) and valid_package(i.get("package", ""))
            ]
    return []


def show_message(dev, title, text, seconds, sender=""):
    ok, out = _call(dev, "show_message", {"title": title, "text": text, "seconds": seconds, "from": sender})
    return ok


def safe_mode(dev, config):
    """Apaga lo que corre en segundo plano (salvapantallas de arte, lector de música, página de mensajes).
    Devuelve la config ya sin esas cosas; el llamador la guarda y la envía."""
    dev.shell("settings put secure screensaver_enabled 0")
    dev.shell("settings delete secure screensaver_components")
    dev.shell(f"cmd notification disallow_listener {LAUNCHER_PACKAGE}/{LAUNCHER_PACKAGE}.MediaListener")
    dev.shell(f"am force-stop {LAUNCHER_PACKAGE}")
    safe = dict(config)
    safe["messages"] = dict(config.get("messages", {}), enabled=False)
    safe["music"] = dict(config.get("music", {}), mode="off")
    return validate_config(safe)


def collect_log(dev, dest):
    """Guarda en un archivo lo que sirve para saber por qué se bloquea la tele (errores, memoria, reinicios)."""
    parts = []
    for title, cmd, tmo in (
        ("VERSION", f"dumpsys package {LAUNCHER_PACKAGE} | grep -E 'versionName|versionCode'", 20),
        ("MEMORIA", "cat /proc/meminfo | head -6", 20),
        ("MEMORIA POR APP (quien más gasta)", "dumpsys meminfo | grep -A25 'Total PSS by process'", 60),
        ("MEMORIA DEL LAUNCHER", f"dumpsys meminfo {LAUNCHER_PACKAGE} | head -30", 40),
        ("CRASH LOG", "logcat -b crash -d -v time -t 400", 40),
        ("EVENTOS (ANR, memoria, arranques)", "logcat -b events -d -v time -t 1500 | grep -E 'am_anr|am_crash|am_kill|am_proc_died|boot_progress|lowmemory' | tail -150", 60),
        ("LOGCAT RELEVANTE", "logcat -d -v time -t 8000 | grep -iE 'tvcleaner|FATAL|ANR|lmkd|watchdog|Out ?Of ?Memory|DreamManager|dreams|E/lowmemorykiller.*Kill' | tail -120", 90),
        ("DESDE CUANDO ESTA ENCENDIDA", "uptime; getprop sys.boot.reason; getprop ro.boot.bootreason; getprop persist.sys.boot.reason", 20),
    ):
        try:
            out = dev.shell(cmd, timeout=tmo).out
        except Exception as exc:  # noqa: BLE001
            out = f"(no se pudo leer: {exc})"
        parts.append(f"===== {title} =====\n{out.strip()}\n")
    text = "\n".join(parts)
    dest.write_text(text, encoding="utf-8")
    return text
