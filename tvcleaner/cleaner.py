"""Limpieza de caché y procesos en segundo plano."""
import time

from .adb import valid_package
from .debloat import is_protected
from .parsers import fmt_kb, mem_available_kb, parse_df, parse_meminfo


def snapshot(dev):
    mem = parse_meminfo(dev.shell("cat /proc/meminfo").out)
    df = parse_df(dev.shell("df -k /data").out)
    return {
        "mem_total_kb": mem.get("MemTotal"),
        "mem_avail_kb": mem_available_kb(mem),
        "data_total_kb": df["total_kb"] if df else None,
        "data_avail_kb": df["avail_kb"] if df else None,
    }


def _ok(res):
    low = res.out.lower()
    return res.rc == 0 and not any(w in low for w in ("exception", "failure", "error", "denied"))


def run_clean(dev, opts, extra_protected=(), log=print, settle=2.0):
    """Ejecuta la limpieza según 'opts'. Devuelve antes/después y el resultado de cada paso."""
    before = snapshot(dev)
    steps = []

    if opts.get("trim_caches"):
        log("Limpiando la caché de todas las apps…")
        # 'pm trim-caches N' libera caché hasta que haya N bytes libres: con un valor enorme borra toda.
        res = dev.shell("pm trim-caches 999999999999", timeout=180)
        steps.append(("Limpiar caché", _ok(res), res.out))
        log("  caché: " + ("OK" if _ok(res) else f"falló ({res.out})"))

    if opts.get("kill_background"):
        log("Cerrando procesos en segundo plano…")
        res = dev.shell("am kill-all", timeout=60)
        steps.append(("Cerrar procesos en segundo plano", _ok(res), res.out))
        log("  segundo plano: " + ("OK" if _ok(res) else f"falló ({res.out})"))

    for pkg in opts.get("force_stop", []):
        if not valid_package(pkg) or is_protected(pkg, extra_protected):
            log(f"  Omitida (protegida o no válida): {pkg}")
            continue
        res = dev.shell(f"am force-stop {pkg}", timeout=30)
        steps.append((f"Cerrar {pkg}", _ok(res), res.out))
        log(f"  cerrada {pkg}: " + ("OK" if _ok(res) else f"falló ({res.out})"))

    if settle:
        time.sleep(settle)  # dejamos que el sistema se estabilice antes de medir
    after = snapshot(dev)
    return {"before": before, "after": after, "steps": steps}


def _line(name, before, after):
    if before is None or after is None:
        return f"{name}: no se pudo medir"
    delta = after - before
    sign = "+" if delta >= 0 else "-"
    return f"{name}: {fmt_kb(before)} → {fmt_kb(after)} ({sign}{fmt_kb(abs(delta))})"


def summarize(result):
    b, a = result["before"], result["after"]
    failed = [name for name, ok, _ in result["steps"] if not ok]
    lines = [
        _line("Almacenamiento libre", b["data_avail_kb"], a["data_avail_kb"]),
        _line("RAM disponible", b["mem_avail_kb"], a["mem_avail_kb"]),
    ]
    if failed:
        lines.append("Pasos con error: " + ", ".join(failed))
    return "\n".join(lines)
