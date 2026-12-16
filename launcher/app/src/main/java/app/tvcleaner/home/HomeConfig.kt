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

data class WallpaperConfig(val mode: String = "photos", val interval: Int = 90, val dim: Int = 30)

data class ArtConfig(val interval: Int = 45, val showCaption: Boolean = true)

data class WeatherConfig(
    val enabled: Boolean = false,
    val city: String = "",
    val lat: Double = 0.0,
    val lon: Double = 0.0,
    val unit: String = "c",
    val nowTemp: Int = 0,
    val nowCode: Int = -1,
    val nowTs: Long = 0L,
)

data class MusicConfig(val mode: String = "auto", val seconds: Int = 6)

data class MessagesConfig(val enabled: Boolean = false, val pin: String = "", val port: Int = 8765)

data class MoviesConfig(val platforms: List<String> = emptyList(), val region: String = "ES")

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
    val dock: List<String> = emptyList(),
    val wallpaper: WallpaperConfig = WallpaperConfig(),
    val art: ArtConfig = ArtConfig(),
    val weather: WeatherConfig = WeatherConfig(),
    val music: MusicConfig = MusicConfig(),
    val messages: MessagesConfig = MessagesConfig(),
    val recents: Boolean = true,
    val players: List<String> = listOf("Yo", "Pareja"),
    val movies: MoviesConfig = MoviesConfig(),
) {
    fun toJson(): JSONObject = JSONObject().apply {
        put("version", 2)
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
        put("dock", JSONArray(dock))
        put(
            "wallpaper",
            JSONObject().apply {
                put("mode", wallpaper.mode)
                put("interval", wallpaper.interval)
                put("dim", wallpaper.dim)
            },
        )
        put(
            "art",
            JSONObject().apply {
                put("interval", art.interval)
                put("show_caption", art.showCaption)
            },
        )
        put(
            "weather",
            JSONObject().apply {
                put("enabled", weather.enabled)
                put("city", weather.city)
                put("lat", weather.lat)
                put("lon", weather.lon)
                put("unit", weather.unit)
                put("now_temp", weather.nowTemp)
                put("now_code", weather.nowCode)
                put("now_ts", weather.nowTs)
            },
        )
        put(
            "music",
            JSONObject().apply {
                put("mode", music.mode)
                put("seconds", music.seconds)
            },
        )
        put(
            "messages",
            JSONObject().apply {
                put("enabled", messages.enabled)
                put("pin", messages.pin)
                put("port", messages.port)
            },
        )
        put("recents", recents)
        put("players", JSONArray(players))
        put(
            "movies",
            JSONObject().apply {
                put("platforms", JSONArray(movies.platforms))
                put("region", movies.region)
            },
        )
    }

    companion object {
        const val MAX_ROWS = 12
        const val MAX_APPS_PER_ROW = 40
        const val MAX_DOCK = 8
        val WALLPAPER_MODES = setOf("photos", "theme")
        val WEATHER_UNITS = setOf("c", "f")
        val MUSIC_MODES = setOf("off", "home", "auto", "always")
        val SHAPES = setOf("rounded", "square", "pill")
        val QUICK_ITEMS = listOf("settings", "wifi", "bluetooth", "display", "sound")

        private val PIN = Regex("^[0-9]{4,8}$")
        private val HEX = Regex("^#[0-9A-Fa-f]{6}$")
        private val PKG = Regex("^[A-Za-z][A-Za-z0-9_]*(\\.[A-Za-z0-9_]+)+$")
        private val ID = Regex("^[a-z0-9_]{1,24}$")
        private val PLATFORM = Regex("^[A-Za-z0-9 +.\\-]{1,30}$")
        private val REGION = Regex("^[A-Z]{2}$")

        private fun intIn(o: JSONObject?, key: String, lo: Int, hi: Int, def: Int): Int {
            if (o == null || !o.has(key)) return def
            val v = o.opt(key)
            return if (v is Int && v in lo..hi) v else def
        }

        private fun dblIn(o: JSONObject?, key: String, lo: Double, hi: Double, def: Double): Double {
            if (o == null || !o.has(key)) return def
            val v = o.opt(key)
            val d = (v as? Number)?.toDouble() ?: return def
            return if (d in lo..hi) d else def
        }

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

            val dock = o.optJSONArray("dock")?.let { parsePackages(it, MAX_DOCK) } ?: emptyList()
            val wp = o.optJSONObject("wallpaper")
            val wallpaper = WallpaperConfig(
                mode = wp?.optString("mode", "")?.takeIf { it in WALLPAPER_MODES } ?: d.wallpaper.mode,
                interval = intIn(wp, "interval", 10, 3600, d.wallpaper.interval),
                dim = intIn(wp, "dim", 0, 80, d.wallpaper.dim),
            )
            val ar = o.optJSONObject("art")
            val art = ArtConfig(
                interval = intIn(ar, "interval", 10, 3600, d.art.interval),
                showCaption = ar?.optBoolean("show_caption", d.art.showCaption) ?: d.art.showCaption,
            )
            val we = o.optJSONObject("weather")
            val weather = WeatherConfig(
                enabled = we?.optBoolean("enabled", false) ?: false,
                city = we?.optString("city", "")?.trim()?.take(60) ?: "",
                lat = dblIn(we, "lat", -90.0, 90.0, 0.0),
                lon = dblIn(we, "lon", -180.0, 180.0, 0.0),
                unit = we?.optString("unit", "")?.takeIf { it in WEATHER_UNITS } ?: "c",
                nowTemp = (we?.optInt("now_temp", 0) ?: 0).coerceIn(-90, 150),
                nowCode = (we?.optInt("now_code", -1) ?: -1).coerceIn(-1, 999),
                nowTs = (we?.optLong("now_ts", 0L) ?: 0L).coerceIn(0L, 4102444800L),
            )
            val mu = o.optJSONObject("music")
            val music = MusicConfig(
                mode = mu?.optString("mode", "")?.takeIf { it in MUSIC_MODES } ?: "auto",
                seconds = (mu?.optInt("seconds", 6) ?: 6).coerceIn(3, 30),
            )
            val mg = o.optJSONObject("messages")
            val msgPin = mg?.optString("pin", "")?.takeIf { PIN.matches(it) } ?: ""
            val messages = MessagesConfig(
                enabled = (mg?.optBoolean("enabled", false) ?: false) && msgPin.isNotEmpty(),
                pin = msgPin,
                port = (mg?.optInt("port", 8765) ?: 8765).let { if (it in 1024..65535) it else 8765 },
            )
            val defPlayers = d.players
            val players = o.optJSONArray("players")?.let { arr ->
                defPlayers.mapIndexed { i, def ->
                    val n = arr.optString(i, "").trim().take(16)
                    if (n.isEmpty()) def else n
                }
            } ?: defPlayers
            val mv = o.optJSONObject("movies")
            val platforms = mv?.optJSONArray("platforms")?.let { arr ->
                (0 until arr.length()).mapNotNull { arr.optString(it, null)?.trim() }
                    .filter { PLATFORM.matches(it) }.distinct().take(12)
            } ?: emptyList()
            val movies = MoviesConfig(
                platforms = platforms,
                region = mv?.optString("region", "")?.takeIf { REGION.matches(it) } ?: "ES",
            )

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
                dock = dock,
                wallpaper = wallpaper,
                art = art,
                weather = weather,
                music = music,
                messages = messages,
                recents = o.optBoolean("recents", true),
                players = players,
                movies = movies,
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
