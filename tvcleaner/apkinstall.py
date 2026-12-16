"""Instalar un APK en la tele."""
from pathlib import Path

from .adb import AdbError

MAX_APK_BYTES = 600 * 1024 * 1024

_EXPLAIN = {
    "INSTALL_FAILED_ALREADY_EXISTS": "La app ya está instalada.",
    "INSTALL_FAILED_INSUFFICIENT_STORAGE": "No hay espacio suficiente en la tele. Libera almacenamiento.",
    "INSTALL_FAILED_VERSION_DOWNGRADE": "Ya hay instalada una versión más nueva.",
    "INSTALL_FAILED_UPDATE_INCOMPATIBLE": "La firma no coincide con la app instalada. Desinstala la anterior primero.",
    "INSTALL_FAILED_OLDER_SDK": "Esta app necesita una versión de Android más nueva que la de tu tele.",
    "INSTALL_FAILED_NO_MATCHING_ABIS": "Esta app no es compatible con el procesador de tu tele.",
    "INSTALL_FAILED_USER_RESTRICTED": "La tele bloquea instalar por ADB. Activa 'Instalar vía USB/ADB' en Opciones de desarrollador.",
    "INSTALL_PARSE_FAILED": "El archivo APK está dañado o no es un APK válido.",
}


def explain(output):
    for code, text in _EXPLAIN.items():
        if code in output:
            return text
    return ""


def check_apk(path):
    p = Path(path)
    if p.suffix.lower() != ".apk":
        raise AdbError("El archivo debe terminar en .apk")
    if not p.is_file():
        raise AdbError("No se encuentra el archivo.")
    size = p.stat().st_size
    if size == 0 or size > MAX_APK_BYTES:
        raise AdbError("El tamaño del APK no es razonable.")
    with open(p, "rb") as fh:
        if fh.read(2) != b"PK":
            raise AdbError("Eso no parece un APK (no es un archivo ZIP).")
    return p, size


def install_apk(dev, path):
    """Devuelve (ok, salida_de_adb, explicación en español)."""
    p, _ = check_apk(path)
    res = dev.install(p)
    ok = "success" in res.out.lower()
    return ok, res.out, "" if ok else explain(res.out)
