"""Capa fina sobre adb.exe. Nunca usa shell=True."""
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from collections import namedtuple
from pathlib import Path

PLATFORM_TOOLS_URL = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"

ShellResult = namedtuple("ShellResult", "rc out")

# Un paquete Android válido: segmentos separados por puntos. Validamos SIEMPRE antes de
# meter un nombre en un comando que se ejecuta en la tele.
_PKG_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+$")
_HOST_RE = re.compile(r"^[A-Za-z0-9.\-]+$")


class AdbError(Exception):
    pass


def valid_package(name):
    return bool(_PKG_RE.match(name or ""))


def _check_endpoint(host, port):
    host = (host or "").strip()
    if not host or not _HOST_RE.match(host):
        raise AdbError("La IP o el nombre de la tele no es válido.")
    try:
        port = int(port)
    except (TypeError, ValueError):
        raise AdbError("El puerto debe ser un número.")
    if not 1 <= port <= 65535:
        raise AdbError("El puerto debe estar entre 1 y 65535.")
    return host, port


class Adb:
    def __init__(self, configured="", base_dir=None):
        self.configured = configured
        self.base_dir = Path(base_dir) if base_dir else Path.cwd()

    def find(self):
        exe = "adb.exe" if os.name == "nt" else "adb"
        candidates = []
        if self.configured:
            candidates.append(Path(self.configured))
        candidates.append(self.base_dir / "platform-tools" / exe)
        for path in candidates:
            if path.is_file():
                return str(path)
        return shutil.which("adb")

    def run(self, args, timeout=30):
        exe = self.find()
        if not exe:
            raise AdbError(
                "No encuentro adb. Usa 'Descargar ADB' en la pestaña Conexión "
                "o indica la ruta de adb.exe."
            )
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        try:
            proc = subprocess.run(
                [exe, *args],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                creationflags=flags,
            )
        except subprocess.TimeoutExpired:
            raise AdbError("adb tardó demasiado en responder (tiempo agotado).")
        except OSError as exc:
            raise AdbError(f"No se pudo ejecutar adb: {exc}")
        return ShellResult(proc.returncode, (proc.stdout + proc.stderr).strip())

    def version(self):
        return self.run(["version"], timeout=10).out.splitlines()[0]

    def connect(self, host, port):
        host, port = _check_endpoint(host, port)
        serial = f"{host}:{port}"
        res = self.run(["connect", serial], timeout=20)
        low = res.out.lower()
        if "connected to" in low or "already connected" in low:
            return serial
        raise AdbError(f"No se pudo conectar a {serial}: {res.out or 'sin respuesta'}")

    def pair(self, host, port, code):
        host, port = _check_endpoint(host, port)
        if not re.fullmatch(r"\d{6}", (code or "").strip()):
            raise AdbError("El código de emparejamiento son 6 dígitos.")
        res = self.run(["pair", f"{host}:{port}", code.strip()], timeout=30)
        if "successfully paired" not in res.out.lower():
            raise AdbError(f"No se pudo emparejar: {res.out or 'sin respuesta'}")
        return res.out

    def disconnect(self, serial):
        return self.run(["disconnect", serial], timeout=10).out

    def mdns_services(self):
        """Teles que anuncian depuración inalámbrica: [(tipo, host, puerto)], tipo 'connect' o 'pair'."""
        out = self.run(["mdns", "services"], timeout=15).out
        found = []
        for line in out.splitlines():
            m = re.match(r"^\S+\s+_adb-tls-(connect|pairing)\._tcp\.?\s+(\d{1,3}(?:\.\d{1,3}){3}):(\d+)", line.strip())
            if m:
                found.append(("pair" if m.group(1) == "pairing" else "connect", m.group(2), int(m.group(3))))
        return found


class Device:
    def __init__(self, adb, serial):
        self.adb = adb
        self.serial = serial

    def shell(self, cmd, timeout=30):
        res = self.adb.run(["-s", self.serial, "shell", cmd], timeout=timeout)
        low = res.out.lower()
        if low.startswith("error:") or "device offline" in low or "unauthorized" in low:
            if "unauthorized" in low:
                raise AdbError(
                    "La tele no ha autorizado este PC. Mira la pantalla de la tele y "
                    "acepta 'Permitir depuración' (marca 'Permitir siempre')."
                )
            raise AdbError(res.out)
        return res

    def install(self, path, timeout=300):
        return self.adb.run(["-s", self.serial, "install", "-r", str(path)], timeout=timeout)

    def push(self, local, remote, timeout=120):
        """Copia un archivo del PC a la tele (adb push)."""
        res = self.adb.run(["-s", self.serial, "push", str(local), remote], timeout=timeout)
        low = res.out.lower()
        if res.rc != 0 or "error" in low or "failed" in low or "no such file" in low:
            raise AdbError(f"No se pudo copiar {Path(str(local)).name}: {res.out.strip()[:200]}")
        return res

    def info(self):
        def prop(name):
            return self.shell(f"getprop {name}").out.strip() or "?"

        return {
            "fabricante": prop("ro.product.manufacturer"),
            "modelo": prop("ro.product.model"),
            "android": prop("ro.build.version.release"),
            "sdk": prop("ro.build.version.sdk"),
        }


def download_platform_tools(dest_dir, progress=None):
    """Descarga platform-tools (oficial de Google) y lo extrae en dest_dir/platform-tools."""
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    zip_path = dest_dir / "platform-tools.zip"
    with urllib.request.urlopen(PLATFORM_TOOLS_URL, timeout=30) as resp, open(zip_path, "wb") as out:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = resp.read(64 * 1024)
            if not chunk:
                break
            out.write(chunk)
            done += len(chunk)
            if progress and total:
                progress(done * 100 // total)
    root = dest_dir.resolve()
    with zipfile.ZipFile(zip_path) as zf:
        for member in zf.namelist():
            target = (dest_dir / member).resolve()
            if root != target and root not in target.parents:
                raise AdbError("El ZIP descargado contiene rutas no válidas; cancelado.")
        zf.extractall(dest_dir)
    zip_path.unlink()
    exe = dest_dir / "platform-tools" / ("adb.exe" if os.name == "nt" else "adb")
    return str(exe)


def shell_quote(text):
    """Entrecomilla un texto para el shell de la tele (sh). Seguro ante comillas y símbolos."""
    clean = "".join(ch if (ch >= " " and ch != "\x7f") else " " for ch in str(text))
    return "'" + clean.replace("'", "'\\''") + "'"
