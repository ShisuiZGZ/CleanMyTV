package app.tvcleaner.home

import android.content.ContentProvider
import android.content.ContentValues
import android.database.Cursor
import android.database.MatrixCursor
import android.net.Uri
import android.os.Binder
import android.os.Bundle
import android.os.Process
import android.util.Base64
import org.json.JSONObject

/**
 * Puerta de entrada para el programa de PC (vía `adb shell content call/query`).
 * Solo acepta llamadas del usuario shell de adb, de root o de la propia app.
 *
 *   set_config   arg = base64(JSON de configuración)
 *   get_config   devuelve el JSON actual
 *   show_message arg = base64({"title","text","seconds","from"})
 *   ping
 *   query .../apps  -> una fila con la columna json = [{"package","label"}, ...]
 */
class ConfigProvider : ContentProvider() {

    override fun onCreate(): Boolean {
        context?.let {
            ConfigStore.init(it.applicationContext)
            TvMessageServer.sync(it.applicationContext)
        }
        return true
    }

    private fun callerAllowed(): Boolean {
        val uid = Binder.getCallingUid()
        return uid == SHELL_UID || uid == ROOT_UID || uid == Process.myUid()
    }

    private fun result(ok: Boolean, error: String? = null): Bundle = Bundle().apply {
        putBoolean("ok", ok)
        if (error != null) putString("error", error)
    }

    private fun decode(arg: String?): JSONObject {
        val data = arg ?: throw IllegalArgumentException("argumento vacío")
        if (data.isEmpty() || data.length > 64 * 1024) throw IllegalArgumentException("argumento vacío o demasiado grande")
        return JSONObject(String(Base64.decode(data, Base64.DEFAULT), Charsets.UTF_8))
    }

    override fun call(method: String, arg: String?, extras: Bundle?): Bundle? {
        if (!callerAllowed()) return result(false, "denied")
        val ctx = context ?: return result(false, "no context")
        return try {
            when (method) {
                "ping" -> result(true)
                "set_config" -> {
                    ConfigStore.update(ctx, HomeConfig.fromJson(decode(arg)))
                    TvMessageServer.sync(ctx)
                    result(true)
                }
                "get_config" -> result(true).apply { putString("json", ConfigStore.config.toJson().toString()) }
                "show_message" -> {
                    val o = decode(arg)
                    val title = o.optString("title", "Mensaje").trim().take(60).ifEmpty { "Mensaje" }
                    val text = o.optString("text", "").trim().take(300)
                    require(text.isNotEmpty()) { "mensaje vacío" }
                    val from = o.optString("from", "").trim().take(24)
                    MessageOverlay.show(ctx, title, text, o.optInt("seconds", 8), from)
                    result(true)
                }
                else -> result(false, "unknown method")
            }
        } catch (e: Exception) {
            result(false, e.message ?: e.javaClass.simpleName)
        }
    }

    override fun query(
        uri: Uri,
        projection: Array<out String>?,
        selection: String?,
        selectionArgs: Array<out String>?,
        sortOrder: String?,
    ): Cursor? {
        if (!callerAllowed()) return null
        val ctx = context ?: return null
        if (uri.lastPathSegment != "apps") return null
        return MatrixCursor(arrayOf("json")).apply { addRow(arrayOf<Any>(AppRepo.appsJson(ctx))) }
    }

    override fun getType(uri: Uri): String? = null
    override fun insert(uri: Uri, values: ContentValues?): Uri? = null
    override fun delete(uri: Uri, selection: String?, selectionArgs: Array<out String>?): Int = 0
    override fun update(uri: Uri, values: ContentValues?, selection: String?, selectionArgs: Array<out String>?): Int = 0

    companion object {
        private const val SHELL_UID = 2000
        private const val ROOT_UID = 0
    }
}
