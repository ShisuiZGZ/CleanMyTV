package app.tvcleaner.home

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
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
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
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
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.graphics.drawable.toBitmap
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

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
    val shape = shapeFor(config)
    val now by rememberNow(10_000L)
    val weather by rememberWeather(config.weather)
    val timeFmt = remember(config.clock24h) {
        SimpleDateFormat(if (config.clock24h) "HH:mm" else "h:mm a", Locale.getDefault())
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

    // Barra inferior: la elegida en el PC, o las favoritas, o las primeras apps.
    val dockApps = remember(apps, config) {
        config.dock.mapNotNull { byPkg[it] }
            .ifEmpty { favorites.take(6) }
            .ifEmpty { visible.take(6) }
    }

    // Fila de "usadas recientemente" (si no hay permiso o historial, se enseñan las favoritas).
    val recent by produceState(initialValue = emptyList<AppEntry>(), apps, refreshTick, config.recents) {
        value = if (!config.recents) {
            emptyList()
        } else {
            withContext(Dispatchers.IO) {
                Recents.recentPackages(ctx).mapNotNull { byPkg[it] }.filter { it.pkg !in config.hidden }.take(8)
            }
        }
    }
    val suggestions = recent.ifEmpty { favorites.ifEmpty { visible } }.take(8)
    val suggestionsTitle = if (recent.isNotEmpty()) "Usadas recientemente" else "Tus favoritas"

    val firstFocus = remember { FocusRequester() }
    LaunchedEffect(dockApps.isEmpty()) {
        try {
            firstFocus.requestFocus()
        } catch (e: Exception) {
            // todavía no hay nada enfocable
        }
    }

    Box(Modifier.fillMaxSize()) {
        // Arriba a la izquierda: saludo, tiempo y fecha
        Column(Modifier.align(Alignment.TopStart).padding(start = 40.dp, top = 28.dp)) {
            if (config.greeting.isNotBlank()) {
                BasicText(
                    config.greeting,
                    style = TextStyle(color = accent, fontSize = 18.sp, fontWeight = FontWeight.SemiBold),
                )
            }
            val w = weather
            if (w != null) {
                BasicText(
                    "${w.emoji} ${w.temp}°",
                    style = TextStyle(color = Color.White, fontSize = 38.sp, fontWeight = FontWeight.Light),
                )
            }
            if (config.showDate) {
                BasicText(
                    dateFmt.format(Date(now)).replaceFirstChar { it.uppercase() },
                    style = TextStyle(color = Color.White.copy(alpha = 0.85f), fontSize = 16.sp),
                )
            }
        }

        // Arriba en el centro: reloj gigante translúcido
        if (config.showClock) {
            BasicText(
                timeFmt.format(Date(now)),
                modifier = Modifier.align(Alignment.TopCenter).padding(top = 6.dp),
                style = TextStyle(color = Color.White.copy(alpha = 0.55f), fontSize = 92.sp, fontWeight = FontWeight.Light),
            )
        }

        // Arriba a la derecha: último mensaje en tarjeta de cristal
        val msg = MessageStore.last
        if (msg != null && now - msg.at < 6 * 3600_000L) {
            MessageCard(msg, now, accent, Modifier.align(Alignment.TopEnd).padding(end = 40.dp, top = 28.dp))
        }

        // Abajo: sugerencias + barra de cristal
        Column(Modifier.align(Alignment.BottomCenter).padding(bottom = 26.dp)) {
            BasicText(
                suggestionsTitle,
                modifier = Modifier.padding(start = 40.dp, bottom = 4.dp),
                style = TextStyle(color = Color.White.copy(alpha = 0.9f), fontSize = 16.sp, fontWeight = FontWeight.SemiBold),
            )
            LazyRow(
                contentPadding = PaddingValues(horizontal = 40.dp, vertical = 8.dp),
                horizontalArrangement = Arrangement.spacedBy(14.dp),
            ) {
                item(key = "movie_night") {
                    MovieSuggestionCard(accent = accent, shape = shape, onClick = onMovies)
                }
                items(suggestions, key = { it.pkg }) { app ->
                    AppTile(
                        app = app,
                        shape = shape,
                        accent = accent,
                        modifier = Modifier,
                        onClick = { onLaunch(app) },
                        width = 168,
                        height = 94,
                    )
                }
            }
            Spacer(Modifier.height(10.dp))
            Box(Modifier.fillMaxWidth().height(86.dp), contentAlignment = Alignment.Center) {
                Row(
                    Modifier
                        .glass(RoundedCornerShape(50), Color(0x40FFFFFF))
                        .padding(horizontal = 22.dp, vertical = 8.dp),
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                    verticalAlignment = Alignment.Bottom,
                ) {
                    dockApps.forEachIndexed { i, app ->
                        DockItem(
                            label = app.label,
                            accent = accent,
                            onClick = { onLaunch(app) },
                            modifier = if (i == 0) Modifier.focusRequester(firstFocus) else Modifier,
                        ) {
                            val icon = remember(app.pkg) { iconOf(ctx, app) }
                            if (icon != null) {
                                Image(bitmap = icon, contentDescription = null, modifier = Modifier.size(44.dp))
                            } else {
                                BasicText(app.label.take(1).uppercase(), style = TextStyle(color = Color.White, fontSize = 24.sp))
                            }
                        }
                    }
                    DockItem(
                        label = "Todas las apps",
                        accent = accent,
                        onClick = onAllApps,
                        modifier = if (dockApps.isEmpty()) Modifier.focusRequester(firstFocus) else Modifier,
                    ) { DockGlyph("⋯") }
                    DockItem(label = "Noche de cine", accent = accent, onClick = onMovies) { DockGlyph("🎬") }
                    DockItem(label = "Ajustes", accent = accent, onClick = { onQuick("settings") }) { DockGlyph("⚙") }
                }
            }
        }
    }
}

@Composable
private fun DockGlyph(text: String) {
    BasicText(text, style = TextStyle(color = Color.White, fontSize = 28.sp, fontWeight = FontWeight.Bold))
}

/** Icono del dock: al enfocarlo crece y muestra su nombre encima, como en iOS/tvOS. */
@Composable
private fun DockItem(
    label: String,
    accent: Color,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    content: @Composable () -> Unit,
) {
    var focused by remember { mutableStateOf(false) }
    val scale by animateFloatAsState(if (focused) 1.3f else 1f, label = "dockScale")
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        Box(Modifier.height(20.dp).width(70.dp), contentAlignment = Alignment.Center) {
            if (focused) {
                BasicText(
                    label,
                    style = TextStyle(color = Color.White, fontSize = 13.sp, fontWeight = FontWeight.Medium),
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }
        }
        Box(
            modifier
                .size(52.dp)
                .graphicsLayer {
                    scaleX = scale
                    scaleY = scale
                }
                .onFocusChanged { focused = it.isFocused }
                .clip(RoundedCornerShape(14.dp))
                .background(if (focused) accent.copy(alpha = 0.55f) else Color.Transparent)
                .clickable(onClick = onClick),
            contentAlignment = Alignment.Center,
        ) { content() }
    }
}

@Composable
private fun MovieSuggestionCard(accent: Color, shape: androidx.compose.ui.graphics.Shape, onClick: () -> Unit) {
    var focused by remember { mutableStateOf(false) }
    val scale by animateFloatAsState(if (focused) 1.08f else 1f, label = "movieCardScale")
    Column(Modifier.width(168.dp)) {
        Box(
            Modifier
                .fillMaxWidth()
                .height(94.dp)
                .graphicsLayer {
                    scaleX = scale
                    scaleY = scale
                }
                .onFocusChanged { focused = it.isFocused }
                .glass(shape, accent.copy(alpha = if (focused) 0.55f else 0.28f))
                .clickable(onClick = onClick),
            contentAlignment = Alignment.Center,
        ) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                BasicText("🎬", style = TextStyle(fontSize = 30.sp))
                BasicText(
                    "¿Qué vemos hoy?",
                    style = TextStyle(color = Color.White, fontSize = 14.sp, fontWeight = FontWeight.SemiBold),
                )
            }
        }
        BasicText(
            "Noche de cine",
            modifier = Modifier.padding(top = 8.dp, start = 4.dp),
            style = TextStyle(color = if (focused) accent else TextPrimary, fontSize = 14.sp, fontWeight = FontWeight.Medium),
        )
    }
}

@Composable
private fun MessageCard(msg: StoredMessage, now: Long, accent: Color, modifier: Modifier) {
    val who = msg.from.ifEmpty { "Mensaje" }
    Column(
        modifier
            .width(290.dp)
            .glass(RoundedCornerShape(22.dp), Color(0x4D101828))
            .padding(16.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(
                Modifier.size(34.dp).clip(CircleShape).background(accent),
                contentAlignment = Alignment.Center,
            ) {
                BasicText(who.take(1).uppercase(), style = TextStyle(color = Color(0xFF0B0F1A), fontSize = 16.sp, fontWeight = FontWeight.Bold))
            }
            Column(Modifier.padding(start = 10.dp)) {
                BasicText(who, style = TextStyle(color = accent, fontSize = 15.sp, fontWeight = FontWeight.Bold))
                BasicText(timeAgo(now - msg.at), style = TextStyle(color = Color.White.copy(alpha = 0.7f), fontSize = 11.sp))
            }
        }
        BasicText(
            msg.text,
            modifier = Modifier.padding(top = 10.dp),
            style = TextStyle(color = Color.White, fontSize = 16.sp),
            maxLines = 5,
            overflow = TextOverflow.Ellipsis,
        )
    }
}
