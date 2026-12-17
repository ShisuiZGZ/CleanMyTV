package app.tvcleaner.home

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import java.io.File
import org.json.JSONObject

/** Fotos de arte y datos de películas que el programa de PC deja en la carpeta propia de la app. */
object Media {
    private val EXT = setOf("jpg", "jpeg", "png", "webp")

    /** /sdcard/Android/data/app.tvcleaner.home/files (el PC copia aquí con adb push). */
    fun baseDir(ctx: Context): File = ctx.getExternalFilesDir(null) ?: ctx.filesDir

    fun artDir(ctx: Context): File = File(baseDir(ctx), "art")

    fun moviesDir(ctx: Context): File = File(baseDir(ctx), "movies")

    fun artFiles(ctx: Context): List<File> =
        artDir(ctx).listFiles { f -> f.isFile && f.extension.lowercase() in EXT }
            ?.sortedBy { it.name } ?: emptyList()

    /** Título y autor de cada foto: archivo -> (título, autor). */
    fun artMeta(ctx: Context): Map<String, Pair<String, String>> =
        try {
            val o = JSONObject(File(artDir(ctx), "index.json").readText())
            val out = HashMap<String, Pair<String, String>>()
            for (k in o.keys()) {
                val m = o.optJSONObject(k) ?: continue
                out[k] = Pair(m.optString("title", "").take(80), m.optString("artist", "").take(60))
            }
            out
        } catch (e: Exception) {
            emptyMap()
        }

    private val recycleHandler = android.os.Handler(android.os.Looper.getMainLooper())

    /** Libera la memoria de una imagen un poco después (cuando ya no se está dibujando). */
    fun recycleLater(b: Bitmap?, delayMs: Long = 6000L) {
        if (b == null) return
        recycleHandler.postDelayed({
            try {
                if (!b.isRecycled) b.recycle()
            } catch (e: Throwable) {
                // ya liberada
            }
        }, delayMs)
    }

    /** Carga una imagen reduciéndola para no gastar memoria (la tele no necesita más de ~1920x1080). */
    fun decode(file: File, maxW: Int, maxH: Int, light: Boolean = false): Bitmap? =
        try {
            val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
            BitmapFactory.decodeFile(file.path, bounds)
            var sample = 1
            while (bounds.outWidth / (sample * 2) >= maxW && bounds.outHeight / (sample * 2) >= maxH) sample *= 2
            val opts = BitmapFactory.Options().apply {
                inSampleSize = sample
                if (light) inPreferredConfig = Bitmap.Config.RGB_565 // la mitad de memoria; en cuadros no se nota
            }
            BitmapFactory.decodeFile(file.path, opts)
        } catch (e: Throwable) {
            null
        }
}
