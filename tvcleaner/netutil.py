"""Pequeñas utilidades de red para el PC (descargas con límite de tamaño y User-Agent propio)."""
import json
import urllib.request

USER_AGENT = "TVCleaner/0.3 (programa personal; https://github.com/ShisuiZGZ/CleanMyTV)"
MAX_JSON = 5 * 1024 * 1024
MAX_IMAGE = 15 * 1024 * 1024


class NetError(Exception):
    pass


def fetch_bytes(url, headers=None, timeout=25, limit=MAX_IMAGE):
    if not url.startswith("https://"):
        raise NetError("Solo se permiten direcciones https.")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read(limit + 1)
    except Exception as exc:  # noqa: BLE001
        raise NetError(f"No se pudo descargar: {exc}") from exc
    if len(data) > limit:
        raise NetError("La respuesta es demasiado grande.")
    return data


def fetch_json(url, headers=None, timeout=25):
    data = fetch_bytes(url, headers, timeout, MAX_JSON)
    try:
        return json.loads(data.decode("utf-8"))
    except ValueError as exc:
        raise NetError("Respuesta no válida del servidor.") from exc
