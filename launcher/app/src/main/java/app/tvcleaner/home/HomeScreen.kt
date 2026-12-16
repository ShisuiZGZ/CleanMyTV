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
            .ifEmpty { favorites.take(6) }
            .ifEmpty { visible.take(6) }
    }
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

        // Arriba a la derecha: widget de cristal con el último mensaje
        MessageCard(MessageStore.last, now, accent, Modifier.align(Alignment.TopEnd).padding(end = 30.dp, top = 28.dp))

        // Abajo: sugerencias + dock de cristal
        Column(Modifier.align(Alignment.BottomCenter).padding(bottom = 22.dp)) {
            BasicText(
                suggestionsTitle,
                modifier = Modifier.padding(start = 36.dp, bottom = 2.dp),
                style = TextStyle(color = Color.White, fontSize = 16.sp, fontWeight = FontWeight.SemiBold),
            )
            LazyRow(
                contentPadding = PaddingValues(horizontal = 36.dp, vertical = 8.dp),
                horizontalArrangement = Arrangement.spacedBy(14.dp),
            ) {
                item(key = "movie_night") {
                    GlassCard("🎬", "Noche de cine", "¿Qué vemos hoy?", accent, shape, null, onMovies)
                }
                items(suggestions, key = { it.pkg }) { app ->
                    val icon = remember(app.pkg) { iconOf(ctx, app) }
                    GlassCard(null, app.label, "Abrir", accent, shape, icon) { onLaunch(app) }
                }
            }
            Box(Modifier.fillMaxWidth().height(96.dp), contentAlignment = Alignment.BottomCenter) {
                Row(
                    Modifier
                        .glass(RoundedCornerShape(50), Color(0x40FFFFFF))
                        .padding(horizontal = 18.dp, vertical = 8.dp),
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
                                Image(bitmap = icon, contentDescription = null, modifier = Modifier.size(40.dp))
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
    BasicText(text, style = TextStyle(color = Color.White, fontSize = 26.sp, fontWeight = FontWeight.Bold))
}

/** Icono del dock: al enfocarlo crece y muestra su nombre encima. */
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
        Box(Modifier.height(20.dp).width(90.dp), contentAlignment = Alignment.Center) {
            if (focused) {
                BasicText(
                    label,
                    style = TextStyle(color = Color.White, fontSize = 14.sp, fontWeight = FontWeight.SemiBold),
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }
        }
        Box(
            modifier
                .size(54.dp)
                .graphicsLayer {
                    scaleX = scale
                    scaleY = scale
                }
                .onFocusChanged { focused = it.isFocused }
                .clip(RoundedCornerShape(14.dp))
                .background(if (focused) accent.copy(alpha = 0.6f) else Color(0x33000000))
                .clickable(onClick = onClick),
            contentAlignment = Alignment.Center,
        ) { content() }
    }
}

/** Tarjeta de cristal horizontal: icono a la izquierda, nombre y subtítulo a la derecha. */
@Composable
private fun GlassCard(
    emoji: String?,
    title: String,
    subtitle: String,
    accent: Color,
    shape: Shape,
    icon: ImageBitmap?,
    onClick: () -> Unit,
) {
    var focused by remember { mutableStateOf(false) }
    val scale by animateFloatAsState(if (focused) 1.07f else 1f, label = "cardScale")
    Row(
        Modifier
            .width(200.dp)
            .height(62.dp)
            .graphicsLayer {
                scaleX = scale
                scaleY = scale
            }
            .onFocusChanged { focused = it.isFocused }
            .glass(shape, if (focused) accent.copy(alpha = 0.55f) else Color(0x40FFFFFF))
            .clickable(onClick = onClick)
            .padding(horizontal = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(Modifier.size(42.dp), contentAlignment = Alignment.Center) {
            if (icon != null) {
                Image(bitmap = icon, contentDescription = null, modifier = Modifier.size(40.dp))
            } else {
                BasicText(emoji ?: title.take(1), style = TextStyle(fontSize = 28.sp, color = Color.White))
            }
        }
        Column(Modifier.padding(start = 10.dp)) {
            BasicText(
                title,
                style = TextStyle(color = Color.White, fontSize = 15.sp, fontWeight = FontWeight.Bold),
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            BasicText(
                subtitle,
                style = TextStyle(color = Color.White.copy(alpha = 0.7f), fontSize = 12.sp),
                maxLines = 1,
            )
        }
    }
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
