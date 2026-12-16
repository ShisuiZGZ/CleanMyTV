package app.tvcleaner.home

import android.content.Context
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.State
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.graphics.drawable.toBitmap
import kotlinx.coroutines.delay

val TextPrimary = Color(0xFFE6EAF5)
val TextSecondary = Color(0xFFCCD3E6)
val GlassFill = Color(0x30FFFFFF)
val GlassRim = Color(0x55FFFFFF)

fun parseAccent(hex: String): Color? =
    try {
        if (hex.isEmpty()) null else Color(android.graphics.Color.parseColor(hex))
    } catch (e: IllegalArgumentException) {
        null
    }

fun shapeFor(config: HomeConfig): Shape =
    when (config.tileShape) {
        "square" -> RoundedCornerShape(4.dp)
        "pill" -> RoundedCornerShape(40.dp)
        else -> RoundedCornerShape(18.dp)
    }

/** Efecto "cristal": relleno translúcido y borde claro (sin desenfoque, que no funciona bien en todas las teles). */
fun Modifier.glass(shape: Shape, fill: Color = GlassFill): Modifier =
    this.clip(shape).background(fill, shape).border(1.dp, GlassRim, shape)

@Composable
fun rememberNow(stepMs: Long): State<Long> =
    produceState(initialValue = System.currentTimeMillis(), key1 = stepMs) {
        while (true) {
            value = System.currentTimeMillis()
            delay(stepMs)
        }
    }

data class TileImage(val bitmap: ImageBitmap?, val isBanner: Boolean)

fun loadTileImage(context: Context, app: AppEntry): TileImage {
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

/** Botón enfocable con el mando: cristal normalmente, color de acento al enfocarlo. */
@Composable
fun FocusButton(
    label: String,
    accent: Color,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    selected: Boolean = false,
    fontSize: Int = 18,
) {
    var focused by remember { mutableStateOf(false) }
    val shape = RoundedCornerShape(50)
    val fill = when {
        focused -> accent
        selected -> accent.copy(alpha = 0.40f)
        else -> GlassFill
    }
    Box(
        modifier
            .onFocusChanged { focused = it.isFocused }
            .clip(shape)
            .background(fill, shape)
            .border(1.dp, if (selected && !focused) accent else GlassRim, shape)
            .clickable(onClick = onClick)
            .padding(horizontal = 22.dp, vertical = 11.dp),
        contentAlignment = Alignment.Center,
    ) {
        BasicText(
            label,
            style = TextStyle(
                color = if (focused) Color(0xFF0B0F1A) else Color.White,
                fontSize = fontSize.sp,
                fontWeight = FontWeight.Medium,
            ),
        )
    }
}

/** Baldosa de app (banner o icono) con nombre debajo. */
@Composable
fun AppTile(
    app: AppEntry,
    shape: Shape,
    accent: Color,
    modifier: Modifier,
    onClick: () -> Unit,
    width: Int = 196,
    height: Int = 110,
) {
    val context = LocalContext.current
    var focused by remember { mutableStateOf(false) }
    val scale by animateFloatAsState(if (focused) 1.08f else 1f, label = "tileScale")
    val image = remember(app.pkg) { loadTileImage(context, app) }

    Column(Modifier.width(width.dp)) {
        Box(
            modifier
                .fillMaxWidth()
                .height(height.dp)
                .graphicsLayer {
                    scaleX = scale
                    scaleY = scale
                }
                .onFocusChanged { focused = it.isFocused }
                .clip(shape)
                .background(GlassFill)
                .border(if (focused) 3.dp else 1.dp, if (focused) accent else GlassRim, shape)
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
