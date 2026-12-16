"""Localizar una ciudad (Open-Meteo, sin clave) para que la tele muestre el tiempo."""
import time
import urllib.parse

from .netutil import NetError, fetch_json

FORECAST = "https://api.open-meteo.com/v1/forecast"
GEOCODE = "https://geocoding-api.open-meteo.com/v1/search"


def geocode(city, fetch=fetch_json):
    """Devuelve {'city','lat','lon'} o lanza NetError si no se encuentra."""
    city = " ".join(str(city or "").split())[:60]
    if not city:
        raise NetError("Escribe una ciudad.")
    q = urllib.parse.urlencode({"name": city, "count": 1, "language": "es", "format": "json"})
    data = fetch(f"{GEOCODE}?{q}")
    results = data.get("results") if isinstance(data, dict) else None
    if not results:
        raise NetError(f"No encuentro «{city}».")
    r = results[0]
    try:
        lat, lon = float(r["latitude"]), float(r["longitude"])
    except (KeyError, TypeError, ValueError) as exc:
        raise NetError("Respuesta de ubicación no válida.") from exc
    name = str(r.get("name") or city)[:60]
    return {"city": name, "lat": round(lat, 4), "lon": round(lon, 4)}


def fetch_now(lat, lon, unit="c", fetch=fetch_json):
    """Tiempo actual desde el PC (Open-Meteo). Devuelve {'now_temp','now_code','now_ts'}."""
    q = urllib.parse.urlencode({
        "latitude": f"{float(lat):.4f}", "longitude": f"{float(lon):.4f}",
        "current": "temperature_2m,weather_code",
        "temperature_unit": "fahrenheit" if unit == "f" else "celsius",
    })
    data = fetch(f"{FORECAST}?{q}")
    try:
        cur = data["current"]
        return {"now_temp": int(round(float(cur["temperature_2m"]))), "now_code": int(cur.get("weather_code", -1)), "now_ts": int(time.time())}
    except (KeyError, TypeError, ValueError) as exc:
        raise NetError("Respuesta del tiempo no válida.") from exc


def check_tv_network(dev):
    """Comprueba desde la tele si hay internet y si resuelve los servidores del tiempo. Devuelve texto legible."""
    lines = []
    for host, label in (("8.8.8.8", "Internet (IP directa)"), ("api.open-meteo.com", "Open-Meteo"), ("api.met.no", "MET Norway")):
        res = dev.shell(f"ping -c 1 -W 3 {host}")
        out = res.out.lower()
        if res.rc == 0 and "1 received" in out.replace(" packets", ""):
            lines.append(f"✔ {label}: responde")
        elif "unknown host" in out or "bad address" in out:
            lines.append(f"✘ {label}: la tele no sabe resolver el nombre (problema de DNS o de red)")
        else:
            lines.append(f"✘ {label}: sin respuesta")
    perm = dev.shell("dumpsys package app.tvcleaner.home | grep 'android.permission.INTERNET'").out.strip()
    lines.append("\nPermiso INTERNET del launcher: " + ("; ".join(perm.split("\n")[:2]) if perm else "no aparece"))
    ver = dev.shell("dumpsys package app.tvcleaner.home | grep versionName").out.strip()
    if "versionName=" in ver:
        v = ver.split("versionName=")[1].split()[0]
        lines.append(f"\nLauncher instalado en la tele: versión {v}")
    else:
        lines.append("\nLauncher instalado en la tele: no encontrado")
    return "\n".join(lines)


def repair_internet(dev):
    """Intenta devolverle internet al launcher (permiso concedido + proceso parado). Devuelve texto."""
    out = []
    r = dev.shell("pm grant app.tvcleaner.home android.permission.INTERNET")
    out.append("Permiso INTERNET: " + ("concedido" if r.rc == 0 else "Android lo gestiona solo (normal)"))
    dev.shell("am force-stop app.tvcleaner.home")
    out.append("Launcher reiniciado.")
    return "\n".join(out)
