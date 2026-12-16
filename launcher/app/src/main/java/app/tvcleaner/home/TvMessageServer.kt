package app.tvcleaner.home

import android.content.Context
import java.io.BufferedInputStream
import java.io.ByteArrayOutputStream
import java.net.ServerSocket
import java.net.Socket
import java.security.MessageDigest
import org.json.JSONObject

/**
 * Página de mensajes que corre en la propia tele: así sigue funcionando aunque el programa del PC esté cerrado.
 * Misma protección que la versión del PC: solo JSON, PIN obligatorio, límite de velocidad y bloqueo tras 5 PIN malos.
 */
object TvMessageServer {
    private const val MAX_BODY = 4096
    private const val MIN_INTERVAL_MS = 2000L

    private var server: ServerSocket? = null
    private var runningPort = 0
    private var runningPin = ""
    private var page = ""
    private var lastSend = 0L
    private var badPins = 0
    private var lockedUntil = 0L
    private val lock = Any()

    /** Arranca, para o reinicia el servidor según la configuración. Se puede llamar las veces que haga falta. */
    @Synchronized
    fun sync(ctx: Context) {
        val cfg = ConfigStore.config.messages
        val app = ctx.applicationContext
        if (!cfg.enabled) {
            stop()
            return
        }
        if (runningPort == cfg.port && runningPin == cfg.pin) return
        stop()
        page = try {
            app.assets.open("message_page.html").bufferedReader().use { it.readText() }
        } catch (e: Exception) {
            return
        }
        val port = cfg.port
        val pin = cfg.pin
        runningPort = port
        runningPin = pin
        // El socket se abre en un hilo aparte (en el hilo principal Android no deja usar la red)
        Thread({
            try {
                val ss = ServerSocket(port)
                synchronized(this) {
                    if (runningPort != port || runningPin != pin) {
                        ss.close()
                        return@Thread
                    }
                    server = ss
                }
                acceptLoop(app, ss, pin)
            } catch (e: Exception) {
                // sin permiso de red o puerto ocupado: se reintenta en la siguiente sincronización
                synchronized(this) {
                    if (runningPort == port) {
                        runningPort = 0
                        runningPin = ""
                    }
                }
            }
        }, "tv-message-server").apply { isDaemon = true }.start()
    }

    @Synchronized
    fun stop() {
        try {
            server?.close()
        } catch (e: Exception) {
            // ya estaba cerrado
        }
        server = null
        runningPort = 0
        runningPin = ""
    }

    private fun acceptLoop(app: Context, ss: ServerSocket, pin: String) {
        while (!ss.isClosed) {
            val client = try {
                ss.accept()
            } catch (e: Exception) {
                return
            }
            Thread { handle(app, client, pin) }.apply { isDaemon = true }.start()
        }
    }

    private fun reply(client: Socket, code: Int, body: String, ctype: String) {
        val data = body.toByteArray(Charsets.UTF_8)
        val head = "HTTP/1.0 $code ${if (code == 200) "OK" else "Error"}\r\n" +
            "Content-Type: $ctype\r\nContent-Length: ${data.size}\r\nCache-Control: no-store\r\n" +
            "X-Content-Type-Options: nosniff\r\nX-Frame-Options: DENY\r\nConnection: close\r\n\r\n"
        client.getOutputStream().apply {
            write(head.toByteArray(Charsets.US_ASCII))
            write(data)
            flush()
        }
    }

    private fun json(client: Socket, code: Int, ok: Boolean, message: String) =
        reply(client, code, JSONObject().put("ok", ok).put("message", message).toString(), "application/json; charset=utf-8")

    private fun readLine(input: BufferedInputStream): String? {
        val buf = ByteArrayOutputStream()
        while (buf.size() < 4096) {
            val b = input.read()
            if (b < 0) return if (buf.size() == 0) null else buf.toString("UTF-8")
            if (b == '\n'.code) return buf.toString("UTF-8").trimEnd('\r')
            buf.write(b)
        }
        return null
    }

    private fun handle(app: Context, client: Socket, pin: String) {
        try {
            client.soTimeout = 5000
            val input = BufferedInputStream(client.getInputStream())
            val request = readLine(input) ?: return
            val parts = request.split(" ")
            if (parts.size < 2) return
            var contentType = ""
            var length = -1
            var headers = 0
            while (headers++ < 40) {
                val line = readLine(input) ?: return
                if (line.isEmpty()) break
                val idx = line.indexOf(':')
                if (idx > 0) {
                    val name = line.substring(0, idx).trim().lowercase()
                    val value = line.substring(idx + 1).trim()
                    if (name == "content-type") contentType = value.lowercase()
                    if (name == "content-length") length = value.toIntOrNull() ?: -1
                }
            }
            val method = parts[0]
            val path = parts[1].substringBefore('?')
            if (method == "GET" && path == "/") {
                reply(client, 200, page.replace("__PIN_FIELD__", PIN_FIELD), "text/html; charset=utf-8")
            } else if (method == "POST" && path == "/send") {
                if (!contentType.startsWith("application/json")) return json(client, 415, false, "Tipo de contenido no permitido")
                if (length <= 0 || length > MAX_BODY) return json(client, 400, false, "Petición no válida")
                val bytes = ByteArray(length)
                var read = 0
                while (read < length) {
                    val n = input.read(bytes, read, length - read)
                    if (n < 0) return json(client, 400, false, "Petición no válida")
                    read += n
                }
                val body = try {
                    JSONObject(String(bytes, Charsets.UTF_8))
                } catch (e: Exception) {
                    return json(client, 400, false, "Petición no válida")
                }
                val (code, ok, msg) = process(app, body, pin)
                json(client, code, ok, msg)
            } else {
                reply(client, 404, "No encontrado", "text/plain; charset=utf-8")
            }
        } catch (e: Exception) {
            // conexión rota o lenta: se ignora
        } finally {
            try {
                client.close()
            } catch (e: Exception) {
                // nada
            }
        }
    }

    private const val PIN_FIELD =
        "<label for=\"pin\">PIN</label><input id=\"pin\" type=\"password\" inputmode=\"numeric\" autocomplete=\"off\">"

    private fun process(app: Context, body: JSONObject, pin: String): Triple<Int, Boolean, String> {
        synchronized(lock) {
            val now = System.currentTimeMillis()
            if (now < lockedUntil) return Triple(429, false, "Demasiados intentos. Espera un minuto.")
            val given = body.optString("pin", "")
            if (!MessageDigest.isEqual(given.toByteArray(Charsets.UTF_8), pin.toByteArray(Charsets.UTF_8))) {
                badPins++
                if (badPins >= 5) {
                    lockedUntil = now + 60_000
                    badPins = 0
                }
                return Triple(403, false, "PIN incorrecto")
            }
            badPins = 0
            if (now - lastSend < MIN_INTERVAL_MS) return Triple(429, false, "Demasiado rápido: espera un par de segundos.")
            val text = body.optString("text", "").trim()
            val title = body.optString("title", "").trim().ifEmpty { "Mensaje" }
            val from = body.optString("from", "").trim()
            if (text.isEmpty()) return Triple(400, false, "Escribe un mensaje.")
            if (text.length > 300 || title.length > 60 || from.length > 24) {
                return Triple(400, false, "Mensaje demasiado largo (máx. 300 caracteres).")
            }
            lastSend = now
            MessageOverlay.show(app, title, text, body.optInt("seconds", 8), from)
            return Triple(200, true, "Enviado a la tele ✓")
        }
    }
}
