"""Extras de la tele: mando en pantalla, DNS privado, animaciones, reinicio."""
import re

from .adb import AdbError

KEYS = {
    "Arriba": "KEYCODE_DPAD_UP",
    "Abajo": "KEYCODE_DPAD_DOWN",
    "Izquierda": "KEYCODE_DPAD_LEFT",
    "Derecha": "KEYCODE_DPAD_RIGHT",
    "OK": "KEYCODE_DPAD_CENTER",
    "Atrás": "KEYCODE_BACK",
    "Inicio": "KEYCODE_HOME",
    "Menú": "KEYCODE_MENU",
    "Vol +": "KEYCODE_VOLUME_UP",
    "Vol -": "KEYCODE_VOLUME_DOWN",
    "Silencio": "KEYCODE_VOLUME_MUTE",
    "Play/Pausa": "KEYCODE_MEDIA_PLAY_PAUSE",
}
_ALLOWED_KEYS = set(KEYS.values())

# Servidores DNS privados (DNS-over-TLS) que bloquean anuncios.
DNS_PRESETS = {
    "AdGuard (bloquea anuncios)": "dns.adguard-dns.com",
    "NextDNS (genérico)": "dns.nextdns.io",
}
_HOSTNAME_RE = re.compile(r"^(?=.{4,253}$)([a-z0-9]([a-z0-9\-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$")
ANIMATION_SCALES = {"Sin animaciones": "0", "Rápidas (0.5x)": "0.5", "Normales (1x)": "1"}
_ANIM_SETTINGS = ("window_animation_scale", "transition_animation_scale", "animator_duration_scale")


def send_key(dev, keycode):
    if keycode not in _ALLOWED_KEYS:
        raise AdbError("Tecla no permitida")
    return dev.shell(f"input keyevent {keycode}", timeout=10)


def get_private_dns(dev):
    mode = dev.shell("settings get global private_dns_mode").out.strip()
    host = dev.shell("settings get global private_dns_specifier").out.strip()
    return mode, ("" if host == "null" else host)


def set_private_dns(dev, hostname):
    hostname = (hostname or "").strip().lower()
    if not _HOSTNAME_RE.match(hostname):
        raise AdbError("Nombre de servidor DNS no válido.")
    dev.shell(f"settings put global private_dns_specifier {hostname}")
    dev.shell("settings put global private_dns_mode hostname")
    return get_private_dns(dev)


def reset_private_dns(dev):
    """Vuelve al modo automático de Android."""
    dev.shell("settings put global private_dns_mode opportunistic")
    return get_private_dns(dev)


def set_animation_scale(dev, value):
    if value not in set(ANIMATION_SCALES.values()):
        raise AdbError("Valor de animación no permitido")
    for name in _ANIM_SETTINGS:
        dev.shell(f"settings put global {name} {value}")


def get_animation_scale(dev):
    out = dev.shell("settings get global window_animation_scale").out.strip()
    return "1" if out in ("", "null") else out


def reboot(dev):
    return dev.shell("reboot", timeout=10)
