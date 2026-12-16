package app.tvcleaner.home

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.focusable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

private enum class Stage { MENU, QUIZ, HANDOFF, RESULTS, SWIPE, SWIPE_HANDOFF, CHOSEN, HISTORY }

/** Estado de las respuestas de una persona (se rellena durante su turno). */
private class AnswerState {
    var moods by mutableStateOf<Set<String>>(emptySet())
    var avoid by mutableStateOf<Set<Int>>(emptySet())
    var maxRuntime by mutableStateOf(999)
    var era by mutableStateOf("any")
    var minRating by mutableStateOf(0.0)
    fun toPrefs() = Prefs(moods, avoid, maxRuntime, era, minRating)
}

private const val QUIZ_STEPS = 5

private val POSTER_COLORS = listOf(
    listOf(Color(0xFF4A00E0), Color(0xFF8E2DE2)),
    listOf(Color(0xFF0F2027), Color(0xFF2C5364)),
    listOf(Color(0xFFB24592), Color(0xFFF15F79)),
    listOf(Color(0xFF134E5E), Color(0xFF71B280)),
    listOf(Color(0xFFCB2D3E), Color(0xFFEF473A)),
    listOf(Color(0xFF283048), Color(0xFF859398)),
)

@Composable
fun MovieNightScreen(config: HomeConfig, accent: Color, onClose: () -> Unit) {
    val ctx = LocalContext.current
    val catalog = remember { MovieCatalog.load(ctx) }
    val players = config.players
    var stage by remember { mutableStateOf(Stage.MENU) }

    // Cuestionario por turnos
    val answers = remember { arrayOf(AnswerState(), AnswerState()) }
    var quizPlayer by remember { mutableStateOf(0) }
    var quizStep by remember { mutableStateOf(0) }

    // Resultados (lista que se va vaciando al descartar)
    val results = remember { mutableStateListOf<Movie>() }
    var resultsNote by remember { mutableStateOf("") }
    var chosen by remember { mutableStateOf<Movie?>(null) }

    // Deslizar
    var deck by remember { mutableStateOf<List<Movie>>(emptyList()) }
    var swipePlayer by remember { mutableStateOf(0) }
    var swipeIdx by remember { mutableStateOf(0) }
    val likesA = remember { mutableStateListOf<Int>() }
    val likesB = remember { mutableStateListOf<Int>() }

    BackHandler(enabled = stage != Stage.MENU) { stage = Stage.MENU }

    Box(Modifier.fillMaxSize().background(Color(0xCC000000))) {
        when (stage) {
            Stage.MENU -> MenuView(catalog, accent, onClose,
                onQuiz = {
                    answers[0] = AnswerState(); answers[1] = AnswerState()
                    quizPlayer = 0; quizStep = 0; stage = Stage.QUIZ
                },
                onSwipe = {
                    deck = MovieEngine.deck(catalog.movies, MovieHistory.excluded(ctx))
                    swipePlayer = 0; swipeIdx = 0; likesA.clear(); likesB.clear()
                    stage = if (deck.isEmpty()) Stage.MENU else Stage.SWIPE
                },
                onHistory = { stage = Stage.HISTORY },
            )

            Stage.QUIZ -> QuizStepView(
                playerName = players[quizPlayer],
                step = quizStep,
                state = answers[quizPlayer],
                accent = accent,
                onNext = {
                    if (quizStep < QUIZ_STEPS - 1) {
                        quizStep++
                    } else if (quizPlayer == 0) {
                        stage = Stage.HANDOFF
                    } else {
                        val ranked = MovieEngine.rank(catalog.movies, answers[0].toPrefs(), answers[1].toPrefs(), MovieHistory.excluded(ctx))
                        results.clear(); results.addAll(ranked)
                        resultsNote = ""
                        stage = Stage.RESULTS
                    }
                },
            )

            Stage.HANDOFF -> HandoffView(
                text = "¡Listo, ${players[0]}! Ahora le toca a ${players[1]}.",
                hint = "Que ${players[0]} no mire las respuestas 🙈",
                button = "Empezar turno de ${players[1]}",
                accent = accent,
                onContinue = { quizPlayer = 1; quizStep = 0; stage = Stage.QUIZ },
            )

            Stage.RESULTS -> ResultsView(
                title = if (resultsNote.isEmpty()) "Lo que más os pega esta noche" else resultsNote,
                movies = results,
                accent = accent,
                onChoose = { m -> MovieHistory.add(ctx, m, MovieHistory.CHOSEN); chosen = m; stage = Stage.CHOSEN },
                onWatched = { m -> MovieHistory.add(ctx, m, MovieHistory.WATCHED); results.remove(m) },
                onDiscard = { m -> MovieHistory.add(ctx, m, MovieHistory.DISCARDED); results.remove(m) },
                onBack = { stage = Stage.MENU },
            )

            Stage.SWIPE -> SwipeView(
                playerName = players[swipePlayer],
                movie = deck.getOrNull(swipeIdx),
                position = swipeIdx + 1,
                total = deck.size,
                accent = accent,
                onAnswer = { like, seen ->
                    val m = deck[swipeIdx]
                    if (seen) MovieHistory.add(ctx, m, MovieHistory.WATCHED)
                    if (like) (if (swipePlayer == 0) likesA else likesB).add(m.id)
                    swipeIdx++
                    if (swipeIdx >= deck.size) {
                        if (swipePlayer == 0) {
                            stage = Stage.SWIPE_HANDOFF
                        } else {
                            val matches = deck.filter { it.id in likesA && it.id in likesB }
                            results.clear()
                            if (matches.isNotEmpty()) {
                                results.addAll(matches.sortedByDescending { it.rating }.take(8))
                                resultsNote = "¡Os gustan las dos! ${matches.size} coincidencia(s)"
                            } else {
                                results.addAll(deck.filter { it.id in likesB || it.id in likesA }.sortedByDescending { it.rating }.take(5))
                                resultsNote = "Ninguna coincidencia exacta… estas son las que más se acercan"
                            }
                            stage = Stage.RESULTS
                        }
                    }
                },
            )

            Stage.SWIPE_HANDOFF -> HandoffView(
                text = "${players[0]} ya eligió (${likesA.size} 👍). Ahora ${players[1]} ve solo esas.",
                hint = "Que ${players[0]} no mire 🙈",
                button = "Empezar turno de ${players[1]}",
                accent = accent,
                onContinue = {
                    val liked = deck.filter { it.id in likesA }
                    deck = if (liked.size >= 2) liked else deck
                    swipePlayer = 1; swipeIdx = 0; stage = Stage.SWIPE
                },
            )

            Stage.CHOSEN -> {
                val m = chosen
                if (m != null) {
                    Column(
                        Modifier.fillMaxSize().padding(40.dp),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.Center,
                    ) {
                        MoviePoster(m, 150, 225)
                        Spacer(Modifier.height(16.dp))
                        BasicText("¡Pues a verla!", style = TextStyle(color = accent, fontSize = 22.sp, fontWeight = FontWeight.SemiBold))
                        BasicText(m.title, style = TextStyle(color = Color.White, fontSize = 34.sp, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center))
                        if (m.providers.isNotEmpty()) {
                            BasicText("Disponible en: ${m.providers.joinToString(", ")}", style = TextStyle(color = TextSecondary, fontSize = 16.sp))
                        }
                        Spacer(Modifier.height(20.dp))
                        Row(horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                            FocusButton("🍿 Ir al inicio", accent, onClose)
                            FocusButton("Elegir otra", accent, { stage = Stage.MENU })
                        }
                    }
                }
            }

            Stage.HISTORY -> HistoryView(accent) { stage = Stage.MENU }
        }
    }
}

// ---------------------------------------------------------------- vistas

@Composable
private fun MenuView(
    catalog: Catalog,
    accent: Color,
    onClose: () -> Unit,
    onQuiz: () -> Unit,
    onSwipe: () -> Unit,
    onHistory: () -> Unit,
) {
    val first = remember { FocusRequester() }
    LaunchedEffect(Unit) { try { first.requestFocus() } catch (e: Exception) { } }
    Column(
        Modifier.fillMaxSize().padding(40.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        BasicText("🍿 Noche de cine", style = TextStyle(color = Color.White, fontSize = 40.sp, fontWeight = FontWeight.Bold))
        BasicText(
            "${catalog.movies.size} películas para elegir" + if (catalog.source == "tmdb") " · datos de TMDB" else " · lista básica integrada",
            modifier = Modifier.padding(top = 4.dp, bottom = 24.dp),
            style = TextStyle(color = TextSecondary, fontSize = 16.sp),
        )
        Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(12.dp)) {
            FocusButton("🗣 Preguntas por turnos", accent, onQuiz, Modifier.focusRequester(first), fontSize = 22)
            FocusButton("👉 Deslizar tipo Tinder", accent, onSwipe, fontSize = 22)
            FocusButton("📜 Historial", accent, onHistory, fontSize = 22)
            FocusButton("← Volver al inicio", accent, onClose, fontSize = 18)
        }
        if (catalog.source == "tmdb") {
            BasicText(
                "Este producto usa la API de TMDB pero no está respaldado ni certificado por TMDB.",
                modifier = Modifier.padding(top = 22.dp),
                style = TextStyle(color = Color.White.copy(alpha = 0.45f), fontSize = 11.sp),
            )
        }
    }
}

@Composable
private fun QuizStepView(playerName: String, step: Int, state: AnswerState, accent: Color, onNext: () -> Unit) {
    val first = remember(step, playerName) { FocusRequester() }
    LaunchedEffect(step, playerName) { try { first.requestFocus() } catch (e: Exception) { } }

    Column(
        Modifier.fillMaxSize().padding(horizontal = 48.dp, vertical = 28.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        BasicText("Turno de $playerName · pregunta ${step + 1}/$QUIZ_STEPS", style = TextStyle(color = accent, fontSize = 16.sp, fontWeight = FontWeight.SemiBold))
        val title = when (step) {
            0 -> "¿Qué te apetece ver? (puedes marcar varias)"
            1 -> "¿Algo que NO quieras ver?"
            2 -> "¿Cuánto rato tienes?"
            3 -> "¿De qué época?"
            else -> "¿Qué nivel de calidad?"
        }
        BasicText(
            title,
            modifier = Modifier.padding(top = 6.dp, bottom = 20.dp),
            style = TextStyle(color = Color.White, fontSize = 28.sp, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center),
        )

        // Opciones (etiqueta, seleccionada, acción)
        val options: List<Triple<String, Boolean, () -> Unit>> = when (step) {
            0 -> MovieEngine.MOODS.map { m ->
                Triple(m.label, m.id in state.moods, { state.moods = if (m.id in state.moods) state.moods - m.id else state.moods + m.id })
            }
            1 -> MovieEngine.AVOIDABLE.map { g ->
                Triple(Genres.names[g] ?: "?", g in state.avoid, { state.avoid = if (g in state.avoid) state.avoid - g else state.avoid + g })
            }
            2 -> MovieEngine.DURATIONS.map { (label, v) -> Triple(label, state.maxRuntime == v, { state.maxRuntime = v }) }
            3 -> MovieEngine.ERAS.map { (label, v) -> Triple(label, state.era == v, { state.era = v }) }
            else -> MovieEngine.RATINGS.map { (label, v) -> Triple(label, state.minRating == v, { state.minRating = v }) }
        }
        val perRow = if (step == 1) 4 else 3
        Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(10.dp)) {
            options.chunked(perRow).forEachIndexed { r, rowItems ->
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    rowItems.forEachIndexed { c, (label, selected, action) ->
                        FocusButton(
                            label = label,
                            accent = accent,
                            onClick = action,
                            modifier = if (r == 0 && c == 0) Modifier.focusRequester(first) else Modifier,
                            selected = selected,
                            fontSize = 17,
                        )
                    }
                }
            }
        }
        Spacer(Modifier.height(22.dp))
        FocusButton(if (step == QUIZ_STEPS - 1) "✔ Terminar" else "Siguiente →", accent, onNext, fontSize = 20)
    }
}

@Composable
private fun HandoffView(text: String, hint: String, button: String, accent: Color, onContinue: () -> Unit) {
    val first = remember { FocusRequester() }
    LaunchedEffect(Unit) { try { first.requestFocus() } catch (e: Exception) { } }
    Column(
        Modifier.fillMaxSize().padding(48.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        BasicText(text, style = TextStyle(color = Color.White, fontSize = 30.sp, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center))
        BasicText(hint, modifier = Modifier.padding(top = 8.dp, bottom = 24.dp), style = TextStyle(color = TextSecondary, fontSize = 18.sp))
        FocusButton(button, accent, onContinue, Modifier.focusRequester(first), fontSize = 22)
    }
}

@Composable
private fun ResultsView(
    title: String,
    movies: List<Movie>,
    accent: Color,
    onChoose: (Movie) -> Unit,
    onWatched: (Movie) -> Unit,
    onDiscard: (Movie) -> Unit,
    onBack: () -> Unit,
) {
    var selected by remember { mutableStateOf(0) }
    if (movies.isEmpty()) {
        Column(
            Modifier.fillMaxSize().padding(48.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center,
        ) {
            BasicText(
                "No queda ninguna que os convenza a los dos 😅",
                style = TextStyle(color = Color.White, fontSize = 26.sp, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center),
            )
            Spacer(Modifier.height(20.dp))
            FocusButton("← Probar de otra forma", accent, onBack, fontSize = 20)
        }
        return
    }
    val idx = selected.coerceIn(0, movies.size - 1)
    val movie = movies[idx]
    val first = remember { FocusRequester() }
    LaunchedEffect(movies.size) { try { first.requestFocus() } catch (e: Exception) { } }

    Column(Modifier.fillMaxSize().padding(top = 22.dp, bottom = 18.dp)) {
        BasicText(
            title,
            modifier = Modifier.padding(horizontal = 40.dp),
            style = TextStyle(color = Color.White, fontSize = 26.sp, fontWeight = FontWeight.Bold),
        )
        LazyRow(
            contentPadding = PaddingValues(horizontal = 40.dp, vertical = 14.dp),
            horizontalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            itemsIndexed(movies, key = { _, m -> m.id }) { i, m ->
                PosterCard(m, i == idx, accent, if (i == 0) Modifier.focusRequester(first) else Modifier) { selected = i }
            }
        }
        Column(Modifier.padding(horizontal = 40.dp).weight(1f)) {
            BasicText(
                "${movie.title}" + if (movie.year > 0) " (${movie.year})" else "",
                style = TextStyle(color = Color.White, fontSize = 24.sp, fontWeight = FontWeight.Bold),
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            val facts = buildList {
                if (movie.runtime > 0) add("${movie.runtime} min")
                if (movie.rating > 0) add("⭐ ${"%.1f".format(movie.rating)}")
                val g = Genres.label(movie.genres)
                if (g.isNotEmpty()) add(g)
                if (movie.providers.isNotEmpty()) add("📺 " + movie.providers.joinToString(", "))
            }
            BasicText(facts.joinToString("  ·  "), style = TextStyle(color = accent, fontSize = 15.sp), maxLines = 2)
            BasicText(
                movie.overview,
                modifier = Modifier.padding(top = 6.dp),
                style = TextStyle(color = TextPrimary, fontSize = 15.sp),
                maxLines = 4,
                overflow = TextOverflow.Ellipsis,
            )
        }
        Row(Modifier.padding(horizontal = 40.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            FocusButton("✅ ¡Esta!", accent, { onChoose(movie) }, fontSize = 19)
            FocusButton("👁 Ya la vi", accent, { onWatched(movie) }, fontSize = 17)
            FocusButton("🗑 Descartar", accent, { onDiscard(movie) }, fontSize = 17)
            FocusButton("← Menú", accent, onBack, fontSize = 17)
        }
    }
}

@Composable
private fun PosterCard(movie: Movie, isSelected: Boolean, accent: Color, modifier: Modifier, onFocus: () -> Unit) {
    var focused by remember { mutableStateOf(false) }
    Box(
        modifier
            .onFocusChanged { focused = it.isFocused; if (it.isFocused) onFocus() }
            .clip(RoundedCornerShape(14.dp))
            .background(if (focused) accent else if (isSelected) accent.copy(alpha = 0.45f) else Color.Transparent)
            .padding(4.dp)
            .focusable(),
    ) {
        MoviePoster(movie, 110, 165)
    }
}

@Composable
private fun SwipeView(
    playerName: String,
    movie: Movie?,
    position: Int,
    total: Int,
    accent: Color,
    onAnswer: (like: Boolean, seen: Boolean) -> Unit,
) {
    if (movie == null) return
    val like = remember { FocusRequester() }
    LaunchedEffect(Unit) { try { like.requestFocus() } catch (e: Exception) { } }
    Row(Modifier.fillMaxSize().padding(40.dp), verticalAlignment = Alignment.CenterVertically) {
        MoviePoster(movie, 180, 270)
        Column(Modifier.padding(start = 32.dp).weight(1f)) {
            BasicText("Turno de $playerName · $position/$total", style = TextStyle(color = accent, fontSize = 16.sp, fontWeight = FontWeight.SemiBold))
            BasicText(
                "${movie.title}" + if (movie.year > 0) " (${movie.year})" else "",
                modifier = Modifier.padding(top = 4.dp),
                style = TextStyle(color = Color.White, fontSize = 28.sp, fontWeight = FontWeight.Bold),
                maxLines = 2,
            )
            BasicText(
                listOfNotNull(
                    if (movie.runtime > 0) "${movie.runtime} min" else null,
                    if (movie.rating > 0) "⭐ ${"%.1f".format(movie.rating)}" else null,
                    Genres.label(movie.genres).ifEmpty { null },
                ).joinToString("  ·  "),
                modifier = Modifier.padding(top = 4.dp),
                style = TextStyle(color = TextSecondary, fontSize = 15.sp),
            )
            BasicText(
                movie.overview,
                modifier = Modifier.padding(top = 10.dp, bottom = 20.dp),
                style = TextStyle(color = TextPrimary, fontSize = 15.sp),
                maxLines = 5,
                overflow = TextOverflow.Ellipsis,
            )
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                FocusButton("👎 Paso", accent, { onAnswer(false, false) }, fontSize = 20)
                FocusButton("👍 Me apetece", accent, { onAnswer(true, false) }, Modifier.focusRequester(like), fontSize = 20)
                FocusButton("👁 Ya la vi", accent, { onAnswer(false, true) }, fontSize = 16)
            }
        }
    }
}

@Composable
private fun HistoryView(accent: Color, onBack: () -> Unit) {
    val ctx = LocalContext.current
    val version = MovieHistory.version
    val entries = remember(version) { MovieHistory.load(ctx).sortedByDescending { it.at } }
    val first = remember { FocusRequester() }
    LaunchedEffect(Unit) { try { first.requestFocus() } catch (e: Exception) { } }
    Column(Modifier.fillMaxSize().padding(horizontal = 48.dp, vertical = 28.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            BasicText("📜 Historial", modifier = Modifier.weight(1f), style = TextStyle(color = Color.White, fontSize = 32.sp, fontWeight = FontWeight.Bold))
            FocusButton("← Menú", accent, onBack, Modifier.focusRequester(first), fontSize = 17)
        }
        if (entries.isEmpty()) {
            BasicText("Aún no habéis elegido ni marcado nada.", modifier = Modifier.padding(top = 24.dp), style = TextStyle(color = TextSecondary, fontSize = 18.sp))
        } else {
            LazyColumn(Modifier.fillMaxSize().padding(top = 12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                itemsIndexed(entries, key = { _, e -> "${e.id}-${e.kind}" }) { _, e ->
                    Row(Modifier.fillMaxWidth().glass(RoundedCornerShape(14.dp)).padding(horizontal = 16.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                        val badge = when (e.kind) {
                            MovieHistory.WATCHED -> "👁 Vista"
                            MovieHistory.CHOSEN -> "🍿 Elegida"
                            else -> "🗑 Descartada"
                        }
                        BasicText(badge, modifier = Modifier.width(130.dp), style = TextStyle(color = accent, fontSize = 15.sp, fontWeight = FontWeight.SemiBold))
                        BasicText(e.title, modifier = Modifier.weight(1f), style = TextStyle(color = Color.White, fontSize = 18.sp), maxLines = 1, overflow = TextOverflow.Ellipsis)
                        FocusButton("Quitar", accent, { MovieHistory.remove(ctx, e) }, fontSize = 14)
                    }
                }
            }
        }
    }
}

// ---------------------------------------------------------------- póster

@Composable
fun MoviePoster(movie: Movie, width: Int, height: Int) {
    val ctx = LocalContext.current
    val bmp by produceState<ImageBitmap?>(initialValue = null, movie.id) {
        value = withContext(Dispatchers.IO) {
            MovieCatalog.posterFile(ctx, movie)?.let { Media.decode(it, width * 2, height * 2)?.asImageBitmap() }
        }
    }
    val colors = POSTER_COLORS[Math.floorMod(movie.id, POSTER_COLORS.size)]
    Box(
        Modifier
            .size(width.dp, height.dp)
            .clip(RoundedCornerShape(10.dp))
            .background(Brush.verticalGradient(colors)),
        contentAlignment = Alignment.Center,
    ) {
        val image = bmp
        if (image != null) {
            Image(bitmap = image, contentDescription = null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
        } else {
            BasicText(
                movie.title,
                modifier = Modifier.padding(8.dp),
                style = TextStyle(color = Color.White, fontSize = (width / 8).coerceIn(11, 20).sp, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center),
                maxLines = 5,
                overflow = TextOverflow.Ellipsis,
            )
        }
    }
}
