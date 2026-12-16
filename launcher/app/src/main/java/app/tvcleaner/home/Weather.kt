package app.tvcleaner.home

import androidx.compose.runtime.Composable
import androidx.compose.runtime.State
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.runtime.produceState
import java.net.HttpURLConnection
import java.net.URL
import java.util.Locale
import kotlin.math.roundToInt
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import org.json.JSONObject

data class WeatherNow(val temp: Int, val code: Int) {
    val emoji: String
        get() = when (code) {
            0 -> "☀️"
            1, 2 -> "⛅"
            3 -> "☁️"
            45, 48 -> "🌫️"
            in 51..57 -> "🌦️"
            in 61..67, in 80..82 -> "🌧️"
            in 71..77, 85, 86 -> "❄️"
            in 95..99 -> "⛈️"
            else -> "🌡️"
        }
}

/** Tiempo actual con Open-Meteo (gratis, sin clave). Se consulta cada 30 minutos. */
object Weather {
    private fun metSymbolToCode(sym: String): Int =
        when {
            sym.startsWith("clearsky") -> 0
            sym.startsWith("fair") || sym.startsWith("partlycloudy") -> 2
            sym.startsWith("cloudy") -> 3
            sym.startsWith("fog") -> 45
            sym.contains("thunder") -> 95
            sym.contains("snow") || sym.contains("sleet") -> 71
            sym.contains("rain") || sym.contains("drizzle") -> 61
            else -> 3
        }

    /** Plan B si Open-Meteo no responde: MET Norway (servicio meteorológico noruego, gratis). */
    private fun fetchMet(cfg: WeatherConfig): WeatherNow? =
        try {
            val url = String.format(
                Locale.US,
                "https://api.met.no/weatherapi/locationforecast/2.0/compact?lat=%.4f&lon=%.4f",
                cfg.lat,
                cfg.lon,
            )
            val conn = URL(url).openConnection() as HttpURLConnection
            conn.connectTimeout = 8000
            conn.readTimeout = 10000
            conn.setRequestProperty("User-Agent", "TVCleanerHome/0.3 github.com/ShisuiZGZ/CleanMyTV")
            try {
                if (conn.responseCode != 200) {
                    lastError += " · MET HTTP ${conn.responseCode}"
                    null
                } else {
                    val body = conn.inputStream.bufferedReader().use { it.readText() }
                    val first = JSONObject(body).getJSONObject("properties").getJSONArray("timeseries").getJSONObject(0).getJSONObject("data")
                    var c = first.getJSONObject("instant").getJSONObject("details").getDouble("air_temperature")
                    if (cfg.unit == "f") c = c * 9.0 / 5.0 + 32.0
                    val sym = first.optJSONObject("next_1_hours")?.optJSONObject("summary")?.optString("symbol_code", "") ?: ""
                    lastError = ""
                    WeatherNow(c.roundToInt(), metSymbolToCode(sym))
                }
            } finally {
                conn.disconnect()
            }
        } catch (e: Exception) {
            lastError += " · MET " + e.javaClass.simpleName
            null
        }

    /** Primero Open-Meteo; si falla, MET Norway. */
    fun fetchAny(cfg: WeatherConfig): WeatherNow? = fetch(cfg) ?: fetchMet(cfg)

    /** Último motivo por el que falló la consulta (se enseña en pantalla para poder diagnosticarlo). */
    var lastError by mutableStateOf("")

    fun fetch(cfg: WeatherConfig): WeatherNow? =
        try {
            val unit = if (cfg.unit == "f") "fahrenheit" else "celsius"
            val url = String.format(
                Locale.US,
                "https://api.open-meteo.com/v1/forecast?latitude=%.4f&longitude=%.4f&current=temperature_2m,weather_code&temperature_unit=%s",
                cfg.lat,
                cfg.lon,
                unit,
            )
            val conn = URL(url).openConnection() as HttpURLConnection
            conn.connectTimeout = 8000
            conn.readTimeout = 8000
            conn.setRequestProperty("User-Agent", "TVCleanerHome/0.3")
            try {
                if (conn.responseCode != 200) {
                    lastError = "HTTP ${conn.responseCode}"
                    null
                } else {
                    val body = conn.inputStream.bufferedReader().use { it.readText() }
                    val cur = JSONObject(body).getJSONObject("current")
                    lastError = ""
                    WeatherNow(cur.getDouble("temperature_2m").roundToInt(), cur.optInt("weather_code", -1))
                }
            } finally {
                conn.disconnect()
            }
        } catch (e: Exception) {
            lastError = (e.javaClass.simpleName + ": " + (e.message ?: "")).take(60)
            null
        }
}

/** Tiempo que el PC dejó guardado en la config (sirve si la tele no puede salir a internet). Vale 24 h. */
private fun pushedWeather(cfg: WeatherConfig): WeatherNow? {
    val ageSec = System.currentTimeMillis() / 1000 - cfg.nowTs
    return if (cfg.nowTs > 0 && ageSec in -3600..86_400) WeatherNow(cfg.nowTemp, cfg.nowCode) else null
}

@Composable
fun rememberWeather(cfg: WeatherConfig): State<WeatherNow?> =
    produceState<WeatherNow?>(initialValue = pushedWeather(cfg), cfg) {
        if (!cfg.enabled || (cfg.lat == 0.0 && cfg.lon == 0.0)) {
            value = null
        } else {
            while (true) {
                val result = withContext(Dispatchers.IO) { Weather.fetchAny(cfg) }
                if (result != null) {
                    value = result
                } else if (value == null) {
                    value = pushedWeather(cfg)
                }
                delay(if (result != null) 30 * 60_000L else 2 * 60_000L)
            }
        }
    }
