package app.tvcleaner.home

import android.content.Context
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import java.io.File
import org.json.JSONArray
import org.json.JSONObject

data class Movie(
    val id: Int,
    val title: String,
    val year: Int,
    val runtime: Int,
    val rating: Double,
    val genres: List<Int>,
    val overview: String,
    val providers: List<String>,
    val poster: String?,
)

data class Catalog(val movies: List<Movie>, val source: String)

object Genres {
    val names = mapOf(
        28 to "Acción", 12 to "Aventura", 16 to "Animación", 35 to "Comedia", 80 to "Crimen", 99 to "Documental",
        18 to "Drama", 10751 to "Familiar", 14 to "Fantasía", 36 to "Historia", 27 to "Terror", 10402 to "Música",
        9648 to "Misterio", 10749 to "Romance", 878 to "Ciencia ficción", 53 to "Suspense", 10752 to "Bélica", 37 to "Western",
    )
    fun label(ids: List<Int>): String = ids.mapNotNull { names[it] }.take(3).joinToString(" · ")
}

object MovieCatalog {
    /** Catálogo que dejó el PC (TMDB); si no hay, la lista offline que va dentro de la app. */
    fun load(ctx: Context): Catalog {
        val file = File(Media.moviesDir(ctx), "movies.json")
        if (file.isFile) {
            val parsed = parse(file.readText())
            if (parsed.size >= 10) return Catalog(parsed, "tmdb")
        }
        return try {
            val text = ctx.assets.open("movies_offline.json").bufferedReader().use { it.readText() }
            Catalog(parse(text), "offline")
        } catch (e: Exception) {
            Catalog(emptyList(), "offline")
        }
    }

    private fun parse(text: String): List<Movie> =
        try {
            val arr = JSONObject(text).optJSONArray("movies") ?: JSONArray()
            (0 until arr.length()).mapNotNull { i ->
                val o = arr.optJSONObject(i) ?: return@mapNotNull null
                val title = o.optString("title", "").trim()
                if (title.isEmpty()) return@mapNotNull null
                val genres = o.optJSONArray("genres")?.let { g -> (0 until g.length()).map { g.optInt(it) } } ?: emptyList()
                val providers = o.optJSONArray("providers")?.let { p -> (0 until p.length()).map { p.optString(it) } } ?: emptyList()
                Movie(
                    id = o.optInt("id"),
                    title = title.take(80),
                    year = o.optInt("year"),
                    runtime = o.optInt("runtime"),
                    rating = o.optDouble("rating", 0.0),
                    genres = genres,
                    overview = o.optString("overview", "").take(400),
                    providers = providers,
                    poster = if (o.isNull("poster")) null else o.optString("poster", "").takeIf { it.matches(Regex("^-?[0-9]+\\.jpg$")) },
                )
            }
        } catch (e: Exception) {
            emptyList()
        }

    fun posterFile(ctx: Context, m: Movie): File? =
        m.poster?.let { File(File(Media.moviesDir(ctx), "posters"), it) }?.takeIf { it.isFile }
}

// ---------------------------------------------------------------- historial

data class HistoryEntry(val id: Int, val title: String, val kind: String, val at: Long)

/** Lo que ya habéis visto, descartado o elegido. Se guarda en la tele. */
object MovieHistory {
    const val WATCHED = "watched"
    const val DISCARDED = "discarded"
    const val CHOSEN = "chosen"

    private const val PREFS = "movie_history"
    private const val KEY = "entries"
    private const val MAX = 300

    /** Se incrementa en cada cambio para que las pantallas se refresquen. */
    var version by mutableStateOf(0)
        private set

    fun load(ctx: Context): List<HistoryEntry> =
        try {
            val arr = JSONArray(ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(KEY, "[]"))
            (0 until arr.length()).mapNotNull { i ->
                val o = arr.optJSONObject(i) ?: return@mapNotNull null
                HistoryEntry(o.optInt("id"), o.optString("title"), o.optString("kind"), o.optLong("at"))
            }
        } catch (e: Exception) {
            emptyList()
        }

    private fun save(ctx: Context, list: List<HistoryEntry>) {
        val arr = JSONArray()
        list.takeLast(MAX).forEach {
            arr.put(JSONObject().put("id", it.id).put("title", it.title).put("kind", it.kind).put("at", it.at))
        }
        ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putString(KEY, arr.toString()).apply()
        version++
    }

    fun add(ctx: Context, movie: Movie, kind: String) {
        val list = load(ctx).filterNot { it.id == movie.id && it.kind == kind }
        save(ctx, list + HistoryEntry(movie.id, movie.title, kind, System.currentTimeMillis()))
    }

    fun remove(ctx: Context, entry: HistoryEntry) {
        save(ctx, load(ctx).filterNot { it.id == entry.id && it.kind == entry.kind })
    }

    /** Películas que no se vuelven a proponer. */
    fun excluded(ctx: Context): Set<Int> =
        load(ctx).filter { it.kind == WATCHED || it.kind == DISCARDED }.map { it.id }.toSet()
}

// ---------------------------------------------------------------- motor de recomendación

data class Mood(val id: String, val label: String, val genres: Set<Int>)

data class Prefs(
    val moods: Set<String> = emptySet(),
    val avoid: Set<Int> = emptySet(),
    val maxRuntime: Int = 999,
    val era: String = "any",
    val minRating: Double = 0.0,
)

object MovieEngine {
    val MOODS = listOf(
        Mood("laugh", "😂 Reír", setOf(35)),
        Mood("thrill", "💥 Emoción y acción", setOf(28, 12, 878, 53)),
        Mood("drama", "🥹 Drama y emoción", setOf(18, 10749, 36)),
        Mood("fear", "😱 Miedo o misterio", setOf(27, 9648, 53)),
        Mood("light", "🧸 Algo ligero o familiar", setOf(16, 10751, 14, 10402)),
        Mood("think", "🧠 Pensar y darle vueltas", setOf(9648, 878, 80, 18)),
    )

    /** Géneros que se pueden vetar. */
    val AVOIDABLE = listOf(27, 10752, 10402, 37, 16, 10749, 99, 36)

    val DURATIONS = listOf("⏱ Corta (hasta 100 min)" to 100, "🎞 Normal (hasta 130 min)" to 130, "🍿 Me da igual" to 999)
    val ERAS = listOf("🎩 Clásicas (antes de 2000)" to "classic", "📼 Desde 2000" to "modern", "✨ Recientes (2015+)" to "recent", "🤷 Me da igual" to "any")
    val RATINGS = listOf("⭐ Solo muy buenas (7,5+)" to 7.5, "👍 Buenas (6,5+)" to 6.5, "🤷 Cualquiera" to 0.0)

    private fun eraMatches(year: Int, era: String): Boolean =
        when (era) {
            "classic" -> year in 1..1999
            "modern" -> year >= 2000
            "recent" -> year >= 2015
            else -> true
        }

    fun vetoed(m: Movie, p: Prefs): Boolean = m.genres.any { it in p.avoid }

    fun score(m: Movie, p: Prefs): Double {
        val wanted = MOODS.filter { it.id in p.moods }.flatMap { it.genres }.toSet()
        val overlap = m.genres.count { it in wanted }
        val mood = if (wanted.isEmpty()) 0.5 else if (overlap >= 2) 1.0 else if (overlap == 1) 0.8 else 0.0
        val dur = if (m.runtime <= 0 || m.runtime <= p.maxRuntime) 1.0 else maxOf(0.0, 1.0 - (m.runtime - p.maxRuntime) / 60.0)
        val era = if (eraMatches(m.year, p.era)) 1.0 else 0.0
        val rat = if (m.rating >= p.minRating) 1.0 else 0.0
        return 0.45 * mood + 0.2 * dur + 0.15 * era + 0.1 * rat + 0.1 * (m.rating / 10.0)
    }

    /** Las mejores para los dos: pesa más lo que le gusta menos a quien menos le gusta (nadie sufre). */
    fun rank(movies: List<Movie>, a: Prefs, b: Prefs, excluded: Set<Int>, limit: Int = 5): List<Movie> =
        movies.asSequence()
            .filter { it.id !in excluded && !vetoed(it, a) && !vetoed(it, b) }
            .map { m ->
                val sa = score(m, a)
                val sb = score(m, b)
                m to (0.6 * minOf(sa, sb) + 0.4 * (sa + sb) / 2.0)
            }
            .sortedByDescending { it.second }
            .take(limit)
            .map { it.first }
            .toList()

    /** Baraja para el modo "deslizar": buenas valoradas, mezcladas, sin las ya vistas. */
    fun deck(movies: List<Movie>, excluded: Set<Int>, size: Int = 20): List<Movie> =
        movies.filter { it.id !in excluded }
            .sortedByDescending { it.rating }
            .take(size * 2)
            .shuffled()
            .take(size)
}
