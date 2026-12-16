"""Catálogo de películas para la 'noche de cine': TMDB (clave gratuita) con lista offline de reserva.

Los datos y pósters los proporciona TMDB (https://www.themoviedb.org). Este producto usa la API de TMDB
pero no está respaldado ni certificado por TMDB.
"""
import json
import re
import urllib.parse
from pathlib import Path

from . import launcher
from .netutil import NetError, fetch_bytes, fetch_json

API = "https://api.themoviedb.org/3"
POSTER = "https://image.tmdb.org/t/p/w342{path}"
REMOTE_DIR = f"/sdcard/Android/data/{launcher.LAUNCHER_PACKAGE}/files/movies"
OFFLINE_ASSET = Path(__file__).resolve().parent.parent / "launcher" / "app" / "src" / "main" / "assets" / "movies_offline.json"
MAX_MOVIES = 150
_KEY_RE = re.compile(r"^[A-Za-z0-9._-]{16,}$")
_SAFE_POSTER = re.compile(r"^/[A-Za-z0-9_-]+\.jpg$")

GENRES = {
    28: "Acción", 12: "Aventura", 16: "Animación", 35: "Comedia", 80: "Crimen", 99: "Documental", 18: "Drama",
    10751: "Familiar", 14: "Fantasía", 36: "Historia", 27: "Terror", 10402: "Música", 9648: "Misterio",
    10749: "Romance", 878: "Ciencia ficción", 53: "Suspense", 10752: "Bélica", 37: "Western",
}


def valid_key(key):
    return bool(_KEY_RE.match(str(key or "").strip()))


def _auth(key):
    key = key.strip()
    if key.startswith("eyJ"):  # token v4 (Bearer)
        return "", {"Authorization": f"Bearer {key}"}
    return f"api_key={urllib.parse.quote(key)}", {}


def _get(path, key, params, fetch):
    q, headers = _auth(key)
    qs = urllib.parse.urlencode(params)
    url = f"{API}{path}?{qs}" + (f"&{q}" if q else "")
    return fetch(url, headers=headers) if headers else fetch(url)


def load_offline():
    try:
        data = json.loads(OFFLINE_ASSET.read_text(encoding="utf-8"))
        return data.get("movies", [])
    except (OSError, ValueError):
        return []


def provider_ids(key, wanted_names, region="ES", fetch=fetch_json):
    """Traduce nombres de plataformas ('Netflix') a ids de proveedor TMDB."""
    if not wanted_names:
        return []
    data = _get("/watch/providers/movie", key, {"watch_region": region, "language": "es-ES"}, fetch)
    wanted = {re.sub(r"\W", "", n).lower() for n in wanted_names}
    ids = []
    for p in data.get("results", []):
        name = re.sub(r"\W", "", str(p.get("provider_name", ""))).lower()
        if name in wanted and isinstance(p.get("provider_id"), int):
            ids.append(p["provider_id"])
    return ids


def _movie_from(d, providers_es):
    year = str(d.get("release_date") or "")[:4]
    genres = [g["id"] for g in d.get("genres", []) if isinstance(g, dict) and g.get("id") in GENRES]
    if not genres:
        genres = [g for g in d.get("genre_ids", []) if g in GENRES]
    poster = d.get("poster_path") or ""
    return {
        "id": int(d["id"]),
        "title": str(d.get("title") or d.get("original_title") or "?")[:80],
        "year": int(year) if year.isdigit() else 0,
        "runtime": int(d.get("runtime") or 0),
        "rating": round(float(d.get("vote_average") or 0), 1),
        "genres": genres,
        "overview": str(d.get("overview") or "")[:400],
        "providers": providers_es,
        "poster": poster if _SAFE_POSTER.match(poster) else None,
    }


def sync_catalog(key, platforms, region="ES", pages=5, fetch=fetch_json, progress=None):
    """Descarga películas populares y bien valoradas disponibles en tus plataformas (sin pósters)."""
    if not valid_key(key):
        raise NetError("La clave de TMDB no tiene buena pinta (copia la 'clave de API' de tu cuenta TMDB).")
    ids = provider_ids(key, platforms, region, fetch)
    if platforms and not ids:
        raise NetError("TMDB no reconoce ninguna de tus plataformas en esa región.")
    movies, seen = [], set()
    for page in range(1, pages + 1):
        params = {
            "language": "es-ES", "region": region, "sort_by": "popularity.desc", "include_adult": "false",
            "vote_count.gte": 400, "vote_average.gte": 6.3, "page": page,
        }
        if ids:
            params.update({"with_watch_providers": "|".join(map(str, ids)), "watch_region": region,
                           "with_watch_monetization_types": "flatrate"})
        data = _get("/discover/movie", key, params, fetch)
        for d in data.get("results", []):
            if isinstance(d.get("id"), int) and d["id"] not in seen:
                seen.add(d["id"])
                movies.append(d)
        if page >= int(data.get("total_pages") or 1) or len(movies) >= MAX_MOVIES:
            break
    result = []
    for i, d in enumerate(movies[:MAX_MOVIES]):
        try:
            det = _get(f"/movie/{d['id']}", key, {"language": "es-ES", "append_to_response": "watch/providers"}, fetch)
        except NetError:
            det = d
        flat = (((det.get("watch/providers") or {}).get("results") or {}).get(region) or {}).get("flatrate") or []
        names = [str(p.get("provider_name"))[:30] for p in flat if isinstance(p, dict) and p.get("provider_name")]
        result.append(_movie_from({**d, **det}, names))
        if progress:
            progress(i + 1, len(movies[:MAX_MOVIES]))
    if not result:
        raise NetError("TMDB no devolvió películas con esos filtros.")
    return result


def catalog_dir(base):
    d = Path(base) / "catalogo"
    (d / "posters").mkdir(parents=True, exist_ok=True)
    return d


def download_posters(base, movies, fetch=fetch_bytes, progress=None):
    """Descarga los pósters (w342) y rellena movie['poster'] con el nombre de archivo local."""
    posters = catalog_dir(base) / "posters"
    for i, m in enumerate(movies):
        path = m.get("poster")
        if not path or not _SAFE_POSTER.match(str(path)):
            m["poster"] = None
            continue
        name = f"{m['id']}.jpg"
        target = posters / name
        if not target.exists():
            try:
                target.write_bytes(fetch(POSTER.format(path=path), limit=2 * 1024 * 1024))
            except NetError:
                m["poster"] = None
                continue
        m["poster"] = name
        if progress:
            progress(i + 1, len(movies))
    return movies


def save_catalog(base, movies):
    p = catalog_dir(base) / "movies.json"
    p.write_text(json.dumps({"version": 1, "source": "tmdb", "movies": movies}, ensure_ascii=False), encoding="utf-8")
    return p


def load_catalog(base):
    try:
        data = json.loads((catalog_dir(base) / "movies.json").read_text(encoding="utf-8"))
        return data.get("movies", []) if isinstance(data, dict) else []
    except (OSError, ValueError):
        return []


def push_catalog(dev, base, progress=None):
    """Envía movies.json y los pósters a la tele. Devuelve el número de películas."""
    d = catalog_dir(base)
    movies = load_catalog(base)
    if not movies:
        raise NetError("Aún no hay catálogo: pulsa «Actualizar catálogo» primero.")
    dev.shell(f"mkdir -p {REMOTE_DIR}/posters")
    dev.push(d / "movies.json", f"{REMOTE_DIR}/movies.json")
    posters = [m["poster"] for m in movies if m.get("poster")]
    for i, name in enumerate(posters):
        if re.fullmatch(r"-?\d+\.jpg", name) and (d / "posters" / name).exists():
            dev.push(d / "posters" / name, f"{REMOTE_DIR}/posters/{name}")
        if progress:
            progress(i + 1, len(posters))
    return len(movies)


def clear_catalog(dev):
    """Vuelve a la lista offline integrada."""
    dev.shell(f"rm -rf {REMOTE_DIR}")
