"""Funciones puras para interpretar la salida de comandos de Android."""
import re


def parse_meminfo(text):
    """'/proc/meminfo' -> {'MemTotal': kB, ...}"""
    info = {}
    for line in text.splitlines():
        m = re.match(r"^([\w()]+):\s+(\d+)\s*kB", line.strip())
        if m:
            info[m.group(1)] = int(m.group(2))
    return info


def mem_available_kb(info):
    if "MemAvailable" in info:
        return info["MemAvailable"]
    if not info:
        return None
    return info.get("MemFree", 0) + info.get("Cached", 0) + info.get("Buffers", 0)


def parse_df(text):
    """Salida de 'df -k /data' -> dict con total/usado/libre en kB, o None.

    Tolera que el nombre del sistema de archivos ocupe una línea y los números
    otra (pasa en algunos dispositivos).
    """
    lines = [ln for ln in text.strip().splitlines() if ln.strip()]
    if len(lines) < 2:
        return None
    tokens = " ".join(lines[1:]).split()
    if len(tokens) < 6:
        return None
    _fs, blocks, used, avail, _pct, mount = tokens[-6:]
    try:
        return {
            "total_kb": int(blocks),
            "used_kb": int(used),
            "avail_kb": int(avail),
            "mount": mount,
        }
    except ValueError:
        return None


def parse_packages(text):
    """Salida de 'pm list packages [-f]' -> conjunto de nombres de paquete."""
    result = set()
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("package:"):
            continue
        body = line[len("package:"):]
        if "=" in body:  # formato -f: /ruta/base.apk=com.paquete
            body = body.rsplit("=", 1)[1]
        if body:
            result.add(body)
    return result


def fmt_kb(kb):
    if kb is None:
        return "?"
    value = float(kb)
    for unit in ("KB", "MB", "GB", "TB"):
        if abs(value) < 1024 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "KB" else f"{value:.1f} {unit}"
        value /= 1024
