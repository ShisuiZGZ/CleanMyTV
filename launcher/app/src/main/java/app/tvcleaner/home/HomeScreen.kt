package app.tvcleaner.home

import android.content.Context
import androidx.compose.animation.core.animateFloatAsState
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
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.State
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
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.graphics.drawable.toBitmap
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlinx.coroutines.delay

private data class RowData(val id: String, val title: String, val apps: List<AppEntry>)

private data class TileImage(val bitmap: ImageBitmap?, val isBanner: Boolean)

private val TextPrimary = Color(0xFFE6EAF5)
private val TextSecondary = Color(0xFFCCD3E6)

private fun parseAccent(hex: String): Color? =
    try {
        if (hex.isEmpty()) null else Color(android.graphics.Color.parseColor(hex))
    } catch (e: IllegalArgumentException) {
        null
    }

private fun buildRows(apps: List<AppEntry>, config: HomeConfig): List<RowData> {
    val byPkg = apps.associateBy { it.pkg }
    val visible = apps.filter { it.pkg !in config.hidden }
    val rows = config.rows.mapNotNull { r ->
        val list = if (r.type == "all") visible else r.apps.mapNotNull { byPkg[it] }
        if (list.isEmpty()) null else RowData(r.id, r.title, list)
    }
    return if (rows.isEmpty() && visible.isNotEmpty()) listOf(RowData("all", "Todas las apps", visible)) else rows
}

private fun quickLabel(id: String): String =
    when (id) {
        "settings" -> "Ajustes"
        "wifi" -> "Wi-Fi"
        "bluetooth" -> "Bluetooth"
        "display" -> "Pantalla"
        "sound" -> "Sonido"
        else -> id
    }

private fun loadTileImage(context: Context, app: AppEntry): TileImage {
    val pm = context.packageManager
    return try {
        val banner = app.info.activityInfo.loadBanner(pm)
        if (banner != null) {
            TileImage(banner.toBitmap(320, 180).asImageBitmap(), true)
        } else {
            TileImage(app.info.loadIcon(pm).toBitmap(128, 128).asImageBitmap(), false)
        }
    } catch (e: Throwable) {
        TileImage(null, false)
    }
}

@Composable
private fun rememberNow(stepMs: Long): State<Long> =
    produceState(initialValue = System.currentTimeMillis(), key1 = stepMs) {
        while (true) {
            value = System.currentTimeMillis()
            delay(stepMs)
        }
    }

@Composable
fun HomeScreen(
    apps: List<AppEntry>,
    config: HomeConfig,
    idle: Boolean,
    onLaunch: (AppEntry) -> Unit,
    onQuick: (String) -> Unit,
) {
    val theme = Themes.byId(config.theme)
    val accent = parseAccent(config.accent) ?: theme.accent
    val shape: Shape = when (config.tileShape) {
        "square" -> RoundedCornerShape(4.dp)
        "pill" -> RoundedCornerShape(40.dp)
        else -> RoundedCornerShape(18.dp)
    }
    val rows = remember(apps, config) { buildRows(apps, config) }
    val firstFocus = remember { FocusRequester() }

    LaunchedEffect(idle, rows.isEmpty()) {
        if (!idle && rows.isNotEmpty()) {
            try {
                firstFocus.requestFocus()
            } catch (e: Exception) {
                // todavía no hay nada enfocable
            }
        }
    }

    Box(
        Modifier
            .fillMaxSize()
            .background(Brush.linearGradient(theme.colors)),
    ) {
        if (idle) {
            IdleScreen(config, accent)
        } else {
            Column(Modifier.fillMaxSize()) {
                Header(config, accent, onQuick)
                if (rows.isEmpty()) {
                    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                        BasicText(
                            "No hay apps para mostrar",
                            style = TextStyle(color = TextSecondary, fontSize = 20.sp, textAlign = TextAlign.Center),
                        )
                    }
                } else {
                    LazyColumn(
                        Modifier.fillMaxSize(),
                        contentPadding = PaddingValues(bottom = 48.dp),
                        verticalArrangement = Arrangement.spacedBy(14.dp),
                    ) {
                        items(rows, key = { it.id }) { row ->
                            Column {
                                BasicText(
                                    row.title,
                                    modifier = Modifier.padding(start = 48.dp, bottom = 6.dp),
                                    style = TextStyle(color = TextPrimary, fontSize = 20.sp, fontWeight = FontWeight.SemiBold),
                                )
                                LazyRow(
                                    contentPadding = PaddingValues(horizontal = 48.dp, vertical = 10.dp),
                                    horizontalArrangement = Arrangement.spacedBy(18.dp),
                                ) {
                                    itemsIndexed(row.apps, key = { _, a -> a.pkg }) { index, app ->
                                        val isFirst = row.id == rows.first().id && index == 0
                                        AppTile(
                                            app = app,
                                            shape = shape,
                                            accent = accent,
                                            modifier = if (isFirst) Modifier.focusRequester(firstFocus) else Modifier,
                                            onClick = { onLaunch(app) },
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun Header(config: HomeConfig, accent: Color, onQuick: (String) -> Unit) {
    val now by rememberNow(10_000L)
    val timeFmt = remember(config.clock24h) {
        SimpleDateFormat(if (config.clock24h) "HH:mm" else "h:mm a", Locale.getDefault())
    }
    val dateFmt = remember {
        SimpleDateFormat(
            android.text.format.DateFormat.getBestDateTimePattern(Locale.getDefault(), "EEEEdMMMM"),
            Locale.getDefault(),
        )
    }
    Row(
        Modifier
            .fillMaxWidth()
            .padding(horizontal = 48.dp, vertical = 20.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f)) {
            if (config.greeting.isNotBlank()) {
                BasicText(
                    config.greeting,
                    style = TextStyle(color = accent, fontSize = 20.sp, fontWeight = FontWeight.SemiBold),
                )
            }
            if (config.showClock) {
                BasicText(
                    timeFmt.format(Date(now)),
                    style = TextStyle(color = Color.White, fontSize = 44.sp, fontWeight = FontWeight.Bold),
                )
            }
            if (config.showDate) {
                BasicText(
                    dateFmt.format(Date(now)).replaceFirstChar { it.uppercase() },
                    style = TextStyle(color = TextSecondary, fontSize = 16.sp),
                )
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            config.quick.forEach { id ->
                QuickChip(label = quickLabel(id), accent = accent, onClick = { onQuick(id) })
            }
        }
    }
}

@Composable
private fun QuickChip(label: String, accent: Color, onClick: () -> Unit) {
    var focused by remember { mutableStateOf(false) }
    Box(
        Modifier
            .onFocusChanged { focused = it.isFocused }
            .clip(RoundedCornerShape(50))
            .background(if (focused) accent else Color(0x33FFFFFF))
            .clickable(onClick = onClick)
            .padding(horizontal = 18.dp, vertical = 10.dp),
    ) {
        BasicText(
            label,
            style = TextStyle(
                color = if (focused) Color(0xFF0B0F1A) else Color.White,
                fontSize = 15.sp,
                fontWeight = FontWeight.Medium,
            ),
        )
    }
}

@Composable
private fun AppTile(
    app: AppEntry,
    shape: Shape,
    accent: Color,
    modifier: Modifier,
    onClick: () -> Unit,
) {
    val context = LocalContext.current
    var focused by remember { mutableStateOf(false) }
    val scale by animateFloatAsState(if (focused) 1.08f else 1f, label = "tileScale")
    val image = remember(app.pkg) { loadTileImage(context, app) }

    Column(Modifier.width(196.dp)) {
        Box(
            modifier
                .fillMaxWidth()
                .height(110.dp)
                .graphicsLayer {
                    scaleX = scale
                    scaleY = scale
                }
                .onFocusChanged { focused = it.isFocused }
                .clip(shape)
                .background(Color(0x26FFFFFF))
                .then(if (focused) Modifier.border(3.dp, accent, shape) else Modifier)
                .clickable(onClick = onClick),
            contentAlignment = Alignment.Center,
        ) {
            val bmp = image.bitmap
            if (bmp == null) {
                BasicText(
                    app.label.take(1).uppercase(),
                    style = TextStyle(color = Color.White, fontSize = 36.sp, fontWeight = FontWeight.Bold),
                )
            } else if (image.isBanner) {
                Image(
                    bitmap = bmp,
                    contentDescription = null,
                    contentScale = ContentScale.Crop,
                    modifier = Modifier.fillMaxSize(),
                )
            } else {
                Image(bitmap = bmp, contentDescription = null, modifier = Modifier.size(64.dp))
            }
        }
        BasicText(
            app.label,
            modifier = Modifier.padding(top = 8.dp, start = 4.dp),
            style = TextStyle(
                color = if (focused) accent else TextPrimary,
                fontSize = 14.sp,
                fontWeight = FontWeight.Medium,
            ),
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

@Composable
private fun IdleScreen(config: HomeConfig, accent: Color) {
    val now by rememberNow(1_000L)
    val timeFmt = remember(config.clock24h) {
        SimpleDateFormat(if (config.clock24h) "HH:mm" else "h:mm a", Locale.getDefault())
    }
    val dateFmt = remember {
        SimpleDateFormat(
            android.text.format.DateFormat.getBestDateTimePattern(Locale.getDefault(), "EEEEdMMMM"),
            Locale.getDefault(),
        )
    }
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            BasicText(
                timeFmt.format(Date(now)),
                style = TextStyle(color = Color.White, fontSize = 110.sp, fontWeight = FontWeight.Bold),
            )
            BasicText(
                dateFmt.format(Date(now)).replaceFirstChar { it.uppercase() },
                style = TextStyle(color = accent, fontSize = 26.sp, fontWeight = FontWeight.Medium),
            )
        }
    }
}
