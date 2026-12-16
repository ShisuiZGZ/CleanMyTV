"""Localizar una ciudad (Open-Meteo, sin clave) para que la tele muestre el tiempo."""
import urllib.parse

from .netutil import NetError, fetch_json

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
