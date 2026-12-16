"""Mini servidor web local: una página para mandar mensajes a la tele desde el móvil."""
import hmac
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_BODY = 4096

PAGE = """<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Mensaje a la tele</title>
<style>
 body{margin:0;font-family:system-ui,sans-serif;background:#0f1424;color:#eef;display:flex;justify-content:center}
 main{width:100%;max-width:480px;padding:20px;box-sizing:border-box}
 h1{font-size:1.4rem;margin:.2em 0 1em}
 label{display:block;margin:14px 0 4px;color:#9aa4d6;font-size:.9rem}
 input,textarea,select{width:100%;box-sizing:border-box;padding:12px;border-radius:10px;border:1px solid #2a3560;background:#171e38;color:#fff;font-size:1rem}
 textarea{min-height:110px;resize:vertical}
 button{width:100%;margin-top:18px;padding:14px;border:0;border-radius:12px;background:#4fc3f7;color:#04202b;font-weight:700;font-size:1.05rem}
 button:disabled{opacity:.5}
 #msg{margin-top:14px;min-height:1.4em}
 .ok{color:#6ee7b7}.err{color:#ff8a80}
 small{color:#7d88bd}
</style></head><body><main>
<h1>📺 Mensaje a la tele</h1>
<label for="from">Tu nombre (opcional)</label>
<input id="from" maxlength="24" placeholder="Quién escribe">
<label for="title">Título (opcional)</label>
<input id="title" maxlength="60" placeholder="Mensaje">
<label for="text">Mensaje</label>
<textarea id="text" maxlength="300" placeholder="Escribe lo que quieras que salga en la tele…"></textarea>
<small id="count">0 / 300</small>
<label for="seconds">Duración</label>
<select id="seconds"><option value="5">5 segundos</option><option value="8" selected>8 segundos</option><option value="15">15 segundos</option><option value="30">30 segundos</option></select>
__PIN_FIELD__
<button id="go">Enviar</button>
<div id="msg"></div>
</main>
<script>
const $=id=>document.getElementById(id);
try{$("from").value=localStorage.getItem("tv_from")||""}catch(e){}
$("text").addEventListener("input",()=>{$("count").textContent=$("text").value.length+" / 300"});
$("go").addEventListener("click",async()=>{
  try{localStorage.setItem("tv_from",$("from").value)}catch(e){}
  const b=$("go"),m=$("msg");b.disabled=true;m.className="";m.textContent="Enviando…";
  try{
    const r=await fetch("/send",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({from:$("from").value,title:$("title").value,text:$("text").value,seconds:parseInt($("seconds").value),pin:$("pin")?$("pin").value:""})});
    const j=await r.json();m.className=j.ok?"ok":"err";m.textContent=j.message;
    if(j.ok)$("text").value="",$("count").textContent="0 / 300";
  }catch(e){m.className="err";m.textContent="No se pudo contactar con el programa."}
  b.disabled=false;
});
</script></body></html>
"""

PIN_FIELD = '<label for="pin">PIN</label><input id="pin" type="password" inputmode="numeric" autocomplete="off">'


class MessageServer:
    """send_fn(title, text, seconds, sender) -> (ok, mensaje). Se llama desde un hilo del servidor."""

    def __init__(self, send_fn, pin="", host="0.0.0.0", port=8765, min_interval=2.0, on_log=None):
        self.send_fn = send_fn
        self.pin = str(pin or "")
        self.host = host
        self.port = port
        self.min_interval = min_interval
        self.on_log = on_log or (lambda m: None)
        self._httpd = None
        self._thread = None
        self._lock = threading.Lock()
        self._last_send = float("-inf")
        self._bad_pins = 0
        self._locked_until = 0.0

    @property
    def running(self):
        return self._httpd is not None

    def start(self):
        if self._httpd:
            return
        server = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.0"

            def log_message(self, fmt, *args):
                server.on_log("web: " + fmt % args)

            def _reply(self, code, body, ctype="application/json; charset=utf-8"):
                data = body if isinstance(body, bytes) else body.encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("X-Frame-Options", "DENY")
                self.end_headers()
                self.wfile.write(data)

            def _json(self, code, ok, message):
                self._reply(code, json.dumps({"ok": ok, "message": message}, ensure_ascii=False))

            def do_GET(self):
                if self.path.split("?")[0] != "/":
                    return self._reply(404, "No encontrado", "text/plain; charset=utf-8")
                page = PAGE.replace("__PIN_FIELD__", PIN_FIELD if server.pin else "")
                self._reply(200, page, "text/html; charset=utf-8")

            def do_POST(self):
                if self.path != "/send":
                    return self._json(404, False, "No encontrado")
                # Solo JSON: un formulario de otra web no puede enviar este tipo sin permiso (evita CSRF).
                if not self.headers.get("Content-Type", "").lower().startswith("application/json"):
                    return self._json(415, False, "Tipo de contenido no permitido")
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except ValueError:
                    length = -1
                if length <= 0 or length > MAX_BODY:
                    return self._json(400, False, "Petición no válida")
                try:
                    body = json.loads(self.rfile.read(length).decode("utf-8"))
                    assert isinstance(body, dict)
                except (ValueError, UnicodeDecodeError, AssertionError):
                    return self._json(400, False, "Petición no válida")
                code, ok, msg = server.handle(body)
                self._json(code, ok, msg)

        self._httpd = ThreadingHTTPServer((self.host, self.port), Handler)
        self.port = self._httpd.server_address[1]  # por si se pidió el puerto 0
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    def stop(self):
        if self._httpd:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None

    def handle(self, body):
        """Devuelve (código_http, ok, mensaje)."""
        now = time.monotonic()
        with self._lock:
            if now < self._locked_until:
                return 429, False, "Demasiados intentos. Espera un minuto."
            if self.pin:
                given = str(body.get("pin", ""))
                if not hmac.compare_digest(given.encode("utf-8"), self.pin.encode("utf-8")):
                    self._bad_pins += 1
                    if self._bad_pins >= 5:
                        self._locked_until = now + 60
                        self._bad_pins = 0
                    return 403, False, "PIN incorrecto"
                self._bad_pins = 0
            if now - self._last_send < self.min_interval:
                return 429, False, "Demasiado rápido: espera un par de segundos."
            title, text, seconds = body.get("title", ""), body.get("text", ""), body.get("seconds", 8)
            sender = body.get("from", "")
            if not isinstance(sender, str) or len(sender) > 24:
                sender = ""
            if not isinstance(title, str) or not isinstance(text, str) or not text.strip():
                return 400, False, "Escribe un mensaje."
            if len(text) > 300 or len(title) > 60:
                return 400, False, "Mensaje demasiado largo (máx. 300 caracteres)."
            if not isinstance(seconds, int) or isinstance(seconds, bool):
                seconds = 8
            self._last_send = now
        try:
            ok, msg = self.send_fn(title, text, seconds, sender)
        except Exception as exc:  # noqa: BLE001
            return 502, False, f"No se pudo enviar: {exc}"
        return (200 if ok else 502), ok, msg
