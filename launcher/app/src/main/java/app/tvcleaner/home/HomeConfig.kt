package app.tvcleaner.home

import android.content.Context
import android.os.Handler
import android.os.Looper
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import org.json.JSONArray
import org.json.JSONObject

/**
 * Configuración enviada desde el programa de PC. Mismo contrato que tvcleaner/launcher_config.py:
 * todo valor desconocido o inválido vuelve al valor por defecto.
 */
data class RowConfig(val id: String, val title: String, val type: String, val apps: List<String>)

data class HomeConfig(
    val theme: String = "aurora",
    val accent: String = "",
    val tileShape: String = "rounded",
    val showClock: Boolean = true,
    val clock24h: Boolean = true,
    val showDate: Boolean = true,
    val idleMinutes: Int = 5,
    val greeting: String = "",
    val rows: List<RowConfig> = listOf(
        RowConfig("fav", "Favoritas", "apps", emptyList()),
        RowConfig("all", "Todas las apps", "all", emptyList()),
    ),
    val hidden: Set<String> = emptySet(),
    val quick: List<String> = listOf("settings", "wifi", "bluetooth"),
) {
    fun toJson(): JSONObject = JSONObject().apply {
        put("version", 1)
        put("theme", theme)
        put("accent", accent)
        put("tile_shape", tileShape)
        put("show_clock", showClock)
        put("clock_24h", clock24h)
        put("show_date", showDate)
        put("idle_minutes", idleMinutes)
        put("greeting", greeting)
        put(
            "rows",
            JSONArray().also { arr ->
                rows.forEach { r ->
                    arr.put(
                        JSONObject().apply {
                            put("id", r.id)
                            put("title", r.title)
                            put("type", r.type)
                            put("apps", JSONArray(r.apps))
                        },
                    )
                }
            },
        )
        put("hidden", JSONArray(hidden.toList()))
        put("quick", JSONArray(quick))
    }

    companion object {
        const val MAX_ROWS = 12
        const val MAX_APPS_PER_ROW = 40
        val SHAPES = setOf("rounded", "square", "pill")
        val QUICK_ITEMS = listOf("settings", "wifi", "bluetooth", "display", "sound")

        private val HEX = Regex("^#[0-9A-Fa-f]{6}$")
        private val PKG = Regex("^[A-Za-z][A-Za-z0-9_]*(\\.[A-Za-z0-9_]+)+$")
        private val ID = Regex("^[a-z0-9_]{1,24}$")

        fun isValidPackage(name: String): Boolean = PKG.matches(name)

        fun parse(json: String): HomeConfig =
            try {
                fromJson(JSONObject(json))
            } catch (e: Exception) {
                HomeConfig()
            }

        fun fromJson(o: JSONObject): HomeConfig {
            val d = HomeConfig()

            val theme = o.optString("theme", d.theme).let { if (it in Themes.ids) it else d.theme }
            val accent = o.optString("accent", "").let { if (HEX.matches(it)) it.uppercase() else "" }
            val shape = o.optString("tile_shape", d.tileShape).let { if (it in SHAPES) it else d.tileShape }
            val idleRaw = o.optInt("idle_minutes", d.idleMinutes)
            val idle = if (idleRaw in 0..120) idleRaw else d.idleMinutes
            val greeting = if (o.has("greeting") && !o.isNull("greeting")) o.optString("greeting", "").trim().take(40) else ""

            val rows = o.optJSONArray("rows")?.let { parseRows(it) } ?: d.rows
            val hidden = o.optJSONArray("hidden")?.let { parsePackages(it, 200) }?.toSet() ?: emptySet()
            val quick = o.optJSONArray("quick")?.let { arr ->
                (0 until arr.length()).mapNotNull { arr.optString(it, null) }.filter { it in QUICK_ITEMS }.distinct()
            } ?: d.quick

            return HomeConfig(
                theme = theme,
                accent = accent,
                tileShape = shape,
                showClock = o.optBoolean("show_clock", d.showClock),
                clock24h = o.optBoolean("clock_24h", d.clock24h),
                showDate = o.optBoolean("show_date", d.showDate),
                idleMinutes = idle,
                greeting = greeting,
                rows = rows,
                hidden = hidden,
                quick = quick,
            )
        }

        private fun parsePackages(arr: JSONArray, limit: Int): List<String> {
            val out = ArrayList<String>()
            for (i in 0 until arr.length()) {
                val p = arr.optString(i, "")
                if (isValidPackage(p) && p !in out) out.add(p)
                if (out.size >= limit) break
            }
            return out
        }

        private fun parseRows(arr: JSONArray): List<RowConfig> {
            val rows = ArrayList<RowConfig>()
            val seen = HashSet<String>()
            for (i in 0 until arr.length()) {
                val r = arr.optJSONObject(i) ?: continue
                val id = r.optString("id", "")
                if (!ID.matches(id) || id in seen) continue
                val type = r.optString("type", "apps").let { if (it == "all") "all" else "apps" }
                val title = r.optString("title", id).trim().take(40).ifEmpty { id }
                val apps = if (type == "apps") {
                    r.optJSONArray("apps")?.let { parsePackages(it, MAX_APPS_PER_ROW) } ?: emptyList()
                } else {
                    emptyList()
                }
                rows.add(RowConfig(id, title, type, apps))
                seen.add(id)
                if (rows.size >= MAX_ROWS) break
            }
            return rows
        }
    }
}

/** Guarda la configuración en SharedPreferences y la expone como estado observable por Compose. */
object ConfigStore {
    private const val PREFS = "home_config"
    private const val KEY = "json"
    private var inited = false
    private val main = Handler(Looper.getMainLooper())

    var config by mutableStateOf(HomeConfig())
        private set

    @Synchronized
    fun init(context: Context) {
        if (inited) return
        inited = true
        val saved = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(KEY, null)
        if (saved != null) config = HomeConfig.parse(saved)
    }

    fun update(context: Context, newConfig: HomeConfig) {
        context.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .edit().putString(KEY, newConfig.toJson().toString()).apply()
        main.post { config = newConfig }
    }
}
