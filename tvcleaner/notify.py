"""Enviar un mensaje a la pantalla de la tele."""
from . import launcher
from .adb import AdbError, shell_quote


def clean_text(value, limit):
    value = " ".join(str(value or "").split())  # quita saltos de línea y espacios repetidos
    return value[:limit]


def send_message(dev, title, text, seconds=8, sender=""):
    """Devuelve 'launcher' o 'notification' según cómo se mostró."""
    title = clean_text(title, 60) or "Mensaje"
    text = clean_text(text, 300)
    sender = clean_text(sender, 24)
    if not text:
        raise AdbError("El mensaje está vacío.")
    try:
        seconds = max(3, min(30, int(seconds)))
    except (TypeError, ValueError):
        seconds = 8

    if launcher.is_installed(dev) and launcher.show_message(dev, title, text, seconds, sender):
        return "launcher"

    if sender:
        title = f"{sender}: {title}" if title != "Mensaje" else sender
    res = dev.shell(f"cmd notification post -S bigtext -t {shell_quote(title)} tvcleaner {shell_quote(text)}")
    low = res.out.lower()
    if res.rc != 0 or "error" in low or "exception" in low:
        raise AdbError(f"La tele no mostró el mensaje: {res.out}")
    return "notification"
