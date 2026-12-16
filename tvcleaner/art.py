"""Fotos de arte para el salvapantallas: carpeta local, descarga de arte público y envío a la tele."""
import json
import re
from pathlib import Path

from . import launcher
from .adb import AdbError
from .netutil import BROWSER_UA, NetError, fetch_bytes, fetch_json

REMOTE_DIR = f"/sdcard/Android/data/{launcher.LAUNCHER_PACKAGE}/files/art"
EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_FILE = 12 * 1024 * 1024
MAX_SIDE = 2560  # lado máximo al reducir (la tele es 4K, pero así carga rápido)
AIC_SEARCH = "https://api.artic.edu/api/v1/artworks/search"
AIC_IMAGE = "https://www.artic.edu/iiif/2/{image_id}/full/{width},/0/default.jpg"
# 843 es el tamaño que el museo recomienda (el más fiable); 1686 se prueba antes por calidad
AIC_WIDTHS = (1686, 843)
_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


def art_dir(base):
    d = Path(base) / "arte"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _index_path(base):
    return art_dir(base) / "index.json"


def load_index(base):
    try:
        data = json.loads(_index_path(base).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_index(base, index):
    _index_path(base).write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")


def list_art(base):
    """[{'file','title','artist'}] de la carpeta local, ordenadas por nombre."""
    d = art_dir(base)
    idx = load_index(base)
    out = []
    for f in sorted(d.iterdir()):
        if f.suffix.lower() in EXTENSIONS and f.is_file():
            meta = idx.get(f.name, {}) if isinstance(idx.get(f.name), dict) else {}
            out.append({"file": f.name, "title": meta.get("title", f.stem), "artist": meta.get("artist", "")})
    return out


def safe_filename(name):
    stem = Path(name).stem
    ext = Path(name).suffix.lower()
    stem = _SAFE_NAME.sub("_", stem).strip("._") or "foto"
    return stem[:60] + ext


def _unique(d, name):
    target = d / name
    n = 2
    while target.exists():
        target = d / f"{Path(name).stem}_{n}{Path(name).suffix}"
        n += 1
    return target


def _shrink(path):
    """Reduce la imagen si hay Pillow (opcional). Devuelve True si la tocó."""
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return False
    try:
        with Image.open(path) as im:
            im = ImageOps.exif_transpose(im)
            if max(im.size) <= MAX_SIDE:
                return False
            im.thumbnail((MAX_SIDE, MAX_SIDE))
            if path.suffix.lower() in (".jpg", ".jpeg"):
                im.convert("RGB").save(path, "JPEG", quality=88)
            else:
                im.save(path)
        return True
    except Exception:  # noqa: BLE001
        return False


def add_photos(base, paths, title_from_name=True):
    """Copia fotos de cualquier sitio a la carpeta arte/. Devuelve (añadidas, ignoradas)."""
    d = art_dir(base)
    added, skipped = [], []
    idx = load_index(base)
    for src in paths:
        src = Path(src)
        try:
            if src.suffix.lower() not in EXTENSIONS or not src.is_file() or src.stat().st_size > MAX_FILE:
                skipped.append(src.name)
                continue
            dest = _unique(d, safe_filename(src.name))
            dest.write_bytes(src.read_bytes())
            _shrink(dest)
            if title_from_name:
                idx[dest.name] = {"title": src.stem.replace("_", " ")[:80], "artist": ""}
            added.append(dest.name)
        except OSError:
            skipped.append(src.name)
    save_index(base, idx)
    return added, skipped


def remove_photo(base, filename):
    d = art_dir(base)
    target = (d / Path(filename).name)
    if target.parent.resolve() != d.resolve() or target.suffix.lower() not in EXTENSIONS:
        raise ValueError("Nombre de archivo no válido")
    target.unlink(missing_ok=True)
    idx = load_index(base)
    idx.pop(target.name, None)
    save_index(base, idx)


# ---- arte público (Art Institute of Chicago, dominio público) ----
def search_public_art(query="landscape", limit=12, fetch=fetch_json):
    """Obras de dominio público apaisadas: [{'id','image_id','title','artist'}]."""
    import urllib.parse

    fields = "id,title,artist_title,image_id,thumbnail"
    url = AIC_SEARCH + "?" + urllib.parse.urlencode(
        {"q": query, "query[term][is_public_domain]": "true", "fields": fields, "limit": max(1, min(60, limit * 3))}
    )
    data = fetch(url)
    out = []
    for item in (data.get("data") or []) if isinstance(data, dict) else []:
        thumb = item.get("thumbnail") or {}
        w, h = thumb.get("width"), thumb.get("height")
        if not item.get("image_id") or not isinstance(w, int) or not isinstance(h, int) or h <= 0:
            continue
        if w / h < 1.25:  # solo apaisadas: se ven bien en una tele
            continue
        out.append(
            {
                "id": item.get("id"),
                "image_id": str(item["image_id"]),
                "title": str(item.get("title") or "Sin título")[:80],
                "artist": str(item.get("artist_title") or "")[:60],
            }
        )
        if len(out) >= limit:
            break
    return out


def _image_fetch(referer):
    def fetch(url, **kw):
        return fetch_bytes(url, headers={"User-Agent": BROWSER_UA, "Referer": referer, "Accept": "image/*"}, **kw)

    return fetch


def download_public_art(base, query="landscape", limit=12, search=search_public_art, fetch=None, progress=None):
    """Descarga obras de dominio público a arte/. Devuelve los nombres añadidos."""
    fetch = fetch or _image_fetch("https://www.artic.edu/")
    d = art_dir(base)
    idx = load_index(base)
    works = search(query, limit)
    if not works:
        raise NetError("No encontré obras con esa búsqueda.")
    added, errors = [], []
    for i, w in enumerate(works):
        name = f"aic_{int(w['id']) if str(w['id']).isdigit() else i}.jpg"
        if (d / name).exists():
            continue
        image_id = re.sub(r"[^0-9a-f-]", "", w["image_id"])
        data = None
        for width in AIC_WIDTHS:
            try:
                data = fetch(AIC_IMAGE.format(image_id=image_id, width=width))
                break
            except NetError as exc:
                errors.append(str(exc))
        if data is None:
            continue
        (d / name).write_bytes(data)
        _shrink(d / name)
        idx[name] = {"title": w["title"], "artist": w["artist"]}
        added.append(name)
        if progress:
            progress(i + 1, len(works))
    if not added and errors:
        raise NetError("Encontré obras pero no pude bajar las imágenes. " + errors[-1])
    save_index(base, idx)
    return added


# ---- Metropolitan Museum of Art (dominio público, plan B) ----
MET_SEARCH = "https://collectionapi.metmuseum.org/public/collection/v1/search"
MET_OBJECT = "https://collectionapi.metmuseum.org/public/collection/v1/objects/{id}"


def _is_landscape(path):
    """True si es apaisada. Sin Pillow no se puede comprobar y se acepta."""
    try:
        from PIL import Image
    except ImportError:
        return True
    try:
        with Image.open(path) as im:
            return im.size[0] >= im.size[1] * 1.2
    except Exception:  # noqa: BLE001
        return False


def download_met_art(base, query="landscape", limit=12, fetch_meta=fetch_json, fetch=None, progress=None):
    """Descarga obras de dominio público del Metropolitan Museum. Devuelve los nombres añadidos."""
    import urllib.parse

    fetch = fetch or _image_fetch("https://www.metmuseum.org/")
    q = urllib.parse.urlencode({"hasImages": "true", "isPublicDomain": "true", "q": query})
    ids = (fetch_meta(f"{MET_SEARCH}?{q}") or {}).get("objectIDs") or []
    if not ids:
        raise NetError("El Metropolitan no devolvió obras para esa búsqueda.")
    import random

    ids = [i for i in ids if isinstance(i, int)]
    random.shuffle(ids)
    d = art_dir(base)
    idx = load_index(base)
    added, errors = [], []
    for n, oid in enumerate(ids[: limit * 4]):
        if len(added) >= limit:
            break
        name = f"met_{oid}.jpg"
        if (d / name).exists():
            continue
        try:
            meta = fetch_meta(MET_OBJECT.format(id=oid))
            url = meta.get("primaryImage") or meta.get("primaryImageSmall")
            if not meta.get("isPublicDomain") or not isinstance(url, str) or not url.startswith("https://images.metmuseum.org/"):
                continue
            (d / name).write_bytes(fetch(url))
        except NetError as exc:
            errors.append(str(exc))
            continue
        if not _is_landscape(d / name):
            (d / name).unlink(missing_ok=True)
            continue
        _shrink(d / name)
        idx[name] = {"title": str(meta.get("title") or "Sin título")[:80], "artist": str(meta.get("artistDisplayName") or "")[:60]}
        added.append(name)
        if progress:
            progress(len(added), limit)
    save_index(base, idx)
    if not added:
        raise NetError("No pude bajar imágenes del Metropolitan." + (" " + errors[-1] if errors else ""))
    return added


def download_art(base, query="landscape", limit=12, progress=None, sources=None):
    """Prueba el Art Institute y, si falla, el Metropolitan. Devuelve (nombres, fuente)."""
    sources = sources or [("Art Institute of Chicago", download_public_art), ("Metropolitan Museum", download_met_art)]
    problems = []
    for label, func in sources:
        try:
            return func(base, query, limit, progress=progress), label
        except NetError as exc:
            problems.append(f"{label}: {exc}")
    raise NetError("No se pudo descargar de ninguna fuente.\n" + "\n".join(problems))


# ---- envío a la tele ----
def push_art(dev, base, progress=None):
    """Deja en la tele exactamente las fotos de arte/ (borra las que ya no estén)."""
    items = list_art(base)
    dev.shell(f"mkdir -p {REMOTE_DIR}")
    local_names = {it["file"] for it in items}
    listing = dev.shell(f"ls {REMOTE_DIR}").out.split()
    for old in listing:
        if old not in local_names and old != "index.json" and re.fullmatch(r"[A-Za-z0-9._-]+", old):
            dev.shell(f"rm -f {REMOTE_DIR}/{old}")
    d = art_dir(base)
    for i, it in enumerate(items):
        dev.push(d / it["file"], f"{REMOTE_DIR}/{it['file']}")
        if progress:
            progress(i + 1, len(items))
    meta = {it["file"]: {"title": it["title"], "artist": it["artist"]} for it in items}
    tmp = d / "_index_tv.json"
    tmp.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    try:
        dev.push(tmp, f"{REMOTE_DIR}/index.json")
    finally:
        tmp.unlink(missing_ok=True)
    return len(items)


def screensaver_commands(enable=True):
    comp = f"{launcher.LAUNCHER_PACKAGE}/{launcher.LAUNCHER_PACKAGE}.ArtDream"
    if enable:
        return [
            f"settings put secure screensaver_components {comp}",
            "settings put secure screensaver_enabled 1",
            "settings put secure screensaver_activate_on_sleep 1",
        ]
    return ["settings put secure screensaver_enabled 0"]


def set_screensaver(dev, enable=True):
    for cmd in screensaver_commands(enable):
        res = dev.shell(cmd)
        if res.rc != 0:
            raise AdbError(f"No se pudo cambiar el salvapantallas: {res.out}")


def start_screensaver_preview(dev):
    dev.shell(f"am start -n {launcher.LAUNCHER_PACKAGE}/.MainActivity --ez preview_idle true")
