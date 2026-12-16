package app.tvcleaner.home

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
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
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.graphics.drawable.toBitmap
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

/**
 * Las pantallas nuevas se diseñan para una pantalla de 540 dp de alto y se escalan a la tele real,
 * así se ven igual en una tele de 720p, 1080p o 4K sin importar la densidad que declare.
 */
@Composable
fun ScaledToTv(content: @Composable () -> Unit) {
    val dm = LocalContext.current.resources.displayMetrics
    val density = Density(density = dm.heightPixels / 540f, fontScale = 1f)
    CompositionLocalProvider(LocalDensity provides density) { content() }
}

private fun iconOf(context: android.content.Context, app: AppEntry): ImageBitmap? =
    try {
        app.info.loadIcon(context.packageManager).toBitmap(128, 128).asImageBitmap()
    } catch (e: Throwable) {
        null
    }

private fun timeAgo(ms: Long): String {
    val min = (ms / 60_000L).toInt()
    return when {
        min < 1 -> "ahora"
        min < 60 -> "hace $min min"
        else -> "hace ${min / 60} h"
    }
}

@Composable
fun HomeScreen(
    apps: List<AppEntry>,
    config: HomeConfig,
    idle: Boolean,
    refreshTick: Int,
    onLaunch: (AppEntry) -> Unit,
    onQuick: (String) -> Unit,
    onAllApps: () -> Unit,
    onMovies: () -> Unit,
    showContent: Boolean = true,
) {
    val ctx = LocalContext.current
    val theme = Themes.byId(config.theme)
    val accent = parseAccent(config.accent) ?: theme.accent
    val photos = remember(refreshTick, config.wallpaper.mode) {
        if (config.wallpaper.mode == "photos") Media.artFiles(ctx) else emptyList()
    }

    ScaledToTv {
        Box(Modifier.fillMaxSize()) {
            PhotoBackground(
                files = photos,
                intervalSec = config.wallpaper.interval,
                dimPercent = config.wallpaper.dim,
                fallback = Brush.linearGradient(theme.colors),
            )
            if (idle) {
                ArtSlideshow(config, accent)
            } else if (showContent) {
                HomeContent(apps, config, accent, refreshTick, onLaunch, onQuick, onAllApps, onMovies)
            }
        }
    }
}

@Composable
private fun HomeContent(
    apps: List<AppEntry>,
    config: HomeConfig,
    accent: Color,
    refreshTick: Int,
    onLaunch: (AppEntry) -> Unit,
    onQuick: (String) -> Unit,
    onAllApps: () -> Unit,
    onMovies: () -> Unit,
) {
    val ctx = LocalContext.current
    val shape = RoundedCornerShape(16.dp)
    val now by rememberNow(10_000L)
    val weather by rememberWeather(config.weather)
    val timeFmt = remember(config.clock24h) {
        SimpleDateFormat(if (config.clock24h) "HH:mm" else "h:mm", Locale.getDefault())
    }
    val dateFmt = remember {
        SimpleDateFormat(
            android.text.format.DateFormat.getBestDateTimePattern(Locale.getDefault(), "EEEEdMMMM"),
            Locale.getDefault(),
        )
    }
    val byPkg = remember(apps) { apps.associateBy { it.pkg } }
    val visible = remember(apps, config.hidden) { apps.filter { it.pkg !in config.hidden } }
    val favorites = remember(apps, config) {
        config.rows.firstOrNull { it.type == "apps" }?.apps?.mapNotNull { byPkg[it] }.orEmpty()
    }
    val dockApps = remember(apps, config) {
        config.dock.mapNotNull { byPkg[it] }
            .ifEmpty { favorites.take(7) }
            .ifEmpty { visible.take(7) }
    }

    val firstFocus = remember { FocusRequester() }
    LaunchedEffect(dockApps.isEmpty()) {
        try {
            firstFocus.requestFocus()
        } catch (e: Exception) {
            // todavía no hay nada enfocable
        }
    }

    Box(Modifier.fillMaxSize()) {
        // Arriba en el centro: tiempo, fecha y reloj gigante (como en el diseño de referencia)
        Column(
            Modifier.align(Alignment.TopCenter).padding(top = 22.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            val w = weather
            val wc = config.weather
            val weatherText = when {
                !wc.enabled -> null
                wc.lat == 0.0 && wc.lon == 0.0 -> "📍 Falta la ciudad (ponla en el PC)"
                w != null -> "${w.emoji} ${w.temp}°"
                else -> "☁ --°"
            }
            if (weatherText != null) {
                BasicText(
                    weatherText,
                    style = TextStyle(color = Color.White, fontSize = 20.sp, fontWeight = FontWeight.Medium),
                )
            }
            if (weatherText != null && w == null && Weather.lastError.isNotEmpty()) {
                BasicText(
                    "Sin datos del tiempo (${Weather.lastError})",
                    style = TextStyle(color = Color.White.copy(alpha = 0.7f), fontSize = 11.sp),
                )
            }
            if (config.showDate) {
                BasicText(
                    dateFmt.format(Date(now)).replaceFirstChar { it.uppercase() },
                    modifier = Modifier.padding(top = 2.dp),
                    style = TextStyle(color = Color.White, fontSize = 20.sp, fontWeight = FontWeight.SemiBold),
                )
            }
            if (config.showClock) {
                BasicText(
                    timeFmt.format(Date(now)),
                    style = TextStyle(color = Color.White.copy(alpha = 0.55f), fontSize = 150.sp, fontWeight = FontWeight.Medium),
                )
            }
        }

        // Arriba a la izquierda: saludo
        if (config.greeting.isNotBlank()) {
            BasicText(
                config.greeting,
                modifier = Modifier.align(Alignment.TopStart).padding(start = 36.dp, top = 28.dp),
                style = TextStyle(color = Color.White, fontSize = 18.sp, fontWeight = FontWeight.SemiBold),
            )
        }

        // Arriba a la izquierda (debajo del saludo): lo que suena ahora, con controles
        val playing = NowPlaying.track
        if (playing != null && config.music.mode != "off") {
            MusicCard(
                playing,
                Modifier.align(Alignment.TopStart).padding(start = 30.dp, top = if (config.greeting.isNotBlank()) 62.dp else 28.dp),
            )
        }

        // Arriba a la derecha: widget de cristal con el último mensaje
        MessageCard(MessageStore.last, now, accent, Modifier.align(Alignment.TopEnd).padding(end = 30.dp, top = 28.dp))

        // Abajo: dock de cristal; el nombre de la app enfocada va FUERA, encima del dock
        var focusedLabel by remember { mutableStateOf("") }
        Column(
            Modifier.align(Alignment.BottomCenter).padding(bottom = 34.dp).fillMaxWidth(),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Box(Modifier.height(30.dp), contentAlignment = Alignment.Center) {
                if (focusedLabel.isNotEmpty()) {
                    BasicText(
                        focusedLabel,
                        style = TextStyle(color = Color.White, fontSize = 17.sp, fontWeight = FontWeight.SemiBold),
                        maxLines = 1,
                    )
                }
            }
            val pill = RoundedCornerShape(50)
            Row(
                Modifier
                    .clip(pill)
                    .background(Brush.verticalGradient(listOf(Color(0x4DFFFFFF), Color(0x1FFFFFFF))), pill)
                    .border(1.dp, Color(0x40FFFFFF), pill)
                    .padding(horizontal = 20.dp, vertical = 9.dp),
                horizontalArrangement = Arrangement.spacedBy(14.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                dockApps.forEachIndexed { i, app ->
                    DockItem(
                        label = app.label,
                        onClick = { onLaunch(app) },
                        onFocusLabel = { focusedLabel = it },
                        modifier = if (i == 0) Modifier.focusRequester(firstFocus) else Modifier,
                    ) {
                        val icon = remember(app.pkg) { iconOf(ctx, app) }
                        if (icon != null) {
                            Image(bitmap = icon, contentDescription = null, modifier = Modifier.size(42.dp))
                        } else {
                            BasicText(app.label.take(1).uppercase(), style = TextStyle(color = Color.White, fontSize = 24.sp))
                        }
                    }
                }
                DockItem(label = "Noche de cine", onClick = onMovies, onFocusLabel = { focusedLabel = it }) { DockGlyph("🎬") }
                DockItem(label = "Todas las apps", onClick = onAllApps, onFocusLabel = { focusedLabel = it }) { DockGlyph("⋯") }
                DockItem(label = "Ajustes", onClick = { onQuick("settings") }, onFocusLabel = { focusedLabel = it }) { DockGlyph("⚙") }
            }
        }
    }
}

@Composable
private fun DockGlyph(text: String) {
    BasicText(text, style = TextStyle(color = Color.White, fontSize = 26.sp, fontWeight = FontWeight.Bold))
}

/** Icono del dock: al enfocarlo crece y se vuelve cristal claro (sin colores fuertes). El nombre lo pinta el dock fuera. */
@Composable
private fun DockItem(
    label: String,
    onClick: () -> Unit,
    onFocusLabel: (String) -> Unit,
    modifier: Modifier = Modifier,
    content: @Composable () -> Unit,
) {
    var focused by remember { mutableStateOf(false) }
    val scale by animateFloatAsState(if (focused) 1.25f else 1f, label = "dockScale")
    val glowAlpha by animateFloatAsState(if (focused) 1f else 0f, label = "dockGlow")
    val tile = RoundedCornerShape(15.dp)
    Box(
        modifier
            .size(54.dp)
            .graphicsLayer {
                scaleX = scale
                scaleY = scale
            }
            .onFocusChanged {
                focused = it.isFocused
                if (it.isFocused) onFocusLabel(label)
            }
            .clip(tile)
            .background(
                Brush.verticalGradient(
                    listOf(Color.White.copy(alpha = 0.06f + 0.22f * glowAlpha), Color.White.copy(alpha = 0.02f + 0.06f * glowAlpha)),
                ),
                tile,
            )
            .border(1.dp, Color.White.copy(alpha = 0.06f + 0.30f * glowAlpha), tile)
            .clickable(onClick = onClick),
        contentAlignment = Alignment.Center,
    ) { content() }
}

/** Widget de cristal de arriba a la derecha: último mensaje (o un aviso de que no hay ninguno). */
@Composable
private fun MessageCard(msg: StoredMessage?, now: Long, accent: Color, modifier: Modifier) {
    val fresh = msg != null && now - msg.at < 6 * 3600_000L
    Column(
        modifier
            .width(210.dp)
            .height(130.dp)
            .glass(RoundedCornerShape(22.dp), Color(0x40FFFFFF))
            .padding(14.dp),
    ) {
        if (msg != null && fresh) {
            val who = msg.from.ifEmpty { "Mensaje" }
            Row(verticalAlignment = Alignment.CenterVertically) {
                Box(
                    Modifier.size(28.dp).clip(CircleShape).background(accent),
                    contentAlignment = Alignment.Center,
                ) {
                    BasicText(who.take(1).uppercase(), style = TextStyle(color = Color(0xFF0B0F1A), fontSize = 14.sp, fontWeight = FontWeight.Bold))
                }
                Column(Modifier.padding(start = 8.dp)) {
                    BasicText(who, style = TextStyle(color = Color.White, fontSize = 14.sp, fontWeight = FontWeight.Bold), maxLines = 1)
                    BasicText(timeAgo(now - msg.at), style = TextStyle(color = Color.White.copy(alpha = 0.7f), fontSize = 11.sp))
                }
            }
            BasicText(
                msg.text,
                modifier = Modifier.padding(top = 8.dp),
                style = TextStyle(color = Color.White, fontSize = 14.sp),
                maxLines = 4,
                overflow = TextOverflow.Ellipsis,
            )
        } else {
            BasicText("💬 Mensajes", style = TextStyle(color = Color.White, fontSize = 15.sp, fontWeight = FontWeight.Bold))
            BasicText(
                "Aquí aparecerá lo que te envíen desde el móvil o el PC.",
                modifier = Modifier.padding(top = 6.dp),
                style = TextStyle(color = Color.White.copy(alpha = 0.75f), fontSize = 12.sp),
            )
        }
    }
}

/** Tarjeta "Ahora suena": carátula, título, artista y controles (anterior / play-pausa / siguiente). */
@Composable
private fun MusicCard(track: Track, modifier: Modifier) {
    val shape = RoundedCornerShape(22.dp)
    Row(
        modifier
            .clip(shape)
            .background(Brush.verticalGradient(listOf(Color(0x4DFFFFFF), Color(0x1FFFFFFF))), shape)
            .border(1.dp, Color(0x40FFFFFF), shape)
            .padding(10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        val art = remember(track.art) { track.art?.asImageBitmap() }
        Box(Modifier.size(56.dp).clip(RoundedCornerShape(12.dp)).background(Color(0x33FFFFFF)), contentAlignment = Alignment.Center) {
            if (art != null) {
                Image(bitmap = art, contentDescription = null, modifier = Modifier.size(56.dp))
            } else {
                BasicText("♫", style = TextStyle(color = Color.White, fontSize = 26.sp))
            }
        }
        Column(Modifier.padding(start = 12.dp).width(170.dp)) {
            BasicText(
                track.title,
                style = TextStyle(color = Color.White, fontSize = 15.sp, fontWeight = FontWeight.Bold),
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            if (track.artist.isNotEmpty()) {
                BasicText(
                    track.artist,
                    style = TextStyle(color = Color.White.copy(alpha = 0.75f), fontSize = 12.sp),
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }
            Row(Modifier.padding(top = 6.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                MusicButton(MusicIcon.PREV) { NowPlaying.previous() }
                MusicButton(if (track.playing) MusicIcon.PAUSE else MusicIcon.PLAY) { NowPlaying.playPause() }
                MusicButton(MusicIcon.NEXT) { NowPlaying.next() }
            }
        }
    }
}

private enum class MusicIcon { PREV, PLAY, PAUSE, NEXT }

/** Botón de música con el icono dibujado (los emoji ⏸ ⏮ salen con fondo de color en algunas teles). */
@Composable
private fun MusicButton(icon: MusicIcon, onClick: () -> Unit) {
    var focused by remember { mutableStateOf(false) }
    val shape = RoundedCornerShape(50)
    Box(
        Modifier
            .size(width = 38.dp, height = 28.dp)
            .onFocusChanged { focused = it.isFocused }
            .clip(shape)
            .background(Color.White.copy(alpha = if (focused) 0.32f else 0.10f), shape)
            .border(1.dp, Color.White.copy(alpha = if (focused) 0.60f else 0.15f), shape)
            .clickable(onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        Canvas(Modifier.size(14.dp)) {
            val w = size.width
            val h = size.height
            val c = Color.White
            fun tri(x0: Float, x1: Float, tip: Float) {
                val path = Path().apply {
                    moveTo(x0, 0f)
                    lineTo(tip, h / 2f)
                    lineTo(x0, h)
                    close()
                }
                drawPath(path, c)
            }
            when (icon) {
                MusicIcon.PLAY -> tri(w * 0.15f, w, w * 0.95f)
                MusicIcon.PAUSE -> {
                    drawRect(c, topLeft = Offset(w * 0.12f, 0f), size = Size(w * 0.28f, h))
                    drawRect(c, topLeft = Offset(w * 0.60f, 0f), size = Size(w * 0.28f, h))
                }
                MusicIcon.NEXT -> {
                    tri(0f, w, w * 0.78f)
                    drawRect(c, topLeft = Offset(w * 0.82f, 0f), size = Size(w * 0.18f, h))
                }
                MusicIcon.PREV -> {
                    val path = Path().apply {
                        moveTo(w, 0f)
                        lineTo(w * 0.22f, h / 2f)
                        lineTo(w, h)
                        close()
                    }
                    drawPath(path, c)
                    drawRect(c, topLeft = Offset(0f, 0f), size = Size(w * 0.18f, h))
                }
            }
        }
    }
}
