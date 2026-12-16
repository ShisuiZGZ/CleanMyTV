package app.tvcleaner.home

import androidx.compose.runtime.Composable
import androidx.compose.runtime.State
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
                    null
                } else {
                    val body = conn.inputStream.bufferedReader().use { it.readText() }
                    val cur = JSONObject(body).getJSONObject("current")
                    WeatherNow(cur.getDouble("temperature_2m").roundToInt(), cur.optInt("weather_code", -1))
                }
            } finally {
                conn.disconnect()
            }
        } catch (e: Exception) {
            null
        }
}

@Composable
fun rememberWeather(cfg: WeatherConfig): State<WeatherNow?> =
    produceState<WeatherNow?>(initialValue = null, cfg) {
        if (!cfg.enabled || (cfg.lat == 0.0 && cfg.lon == 0.0)) {
            value = null
        } else {
            while (true) {
                val result = withContext(Dispatchers.IO) { Weather.fetch(cfg) }
                if (result != null) value = result
                delay(if (result != null) 30 * 60_000L else 2 * 60_000L)
            }
        }
    }
