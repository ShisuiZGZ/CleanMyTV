"""Buscar la tele en la red local."""
import concurrent.futures
import socket


def local_ip():
    """IP del PC en la red local (sin enviar nada realmente)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def subnet_hosts(ip):
    """Las 254 direcciones de la red /24 de 'ip' (excluyendo la propia)."""
    parts = ip.split(".")
    if len(parts) != 4:
        return []
    base = ".".join(parts[:3])
    return [f"{base}.{i}" for i in range(1, 255) if f"{base}.{i}" != ip]


def _open(host, port, timeout):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return host
    except OSError:
        return None


def scan_hosts(hosts, port=5555, timeout=0.5, workers=64):
    """Devuelve los hosts que tienen el puerto abierto."""
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        return sorted(h for h in pool.map(lambda h: _open(h, port, timeout), hosts) if h)


def scan_network(port=5555, timeout=0.5):
    return scan_hosts(subnet_hosts(local_ip()), port, timeout)
