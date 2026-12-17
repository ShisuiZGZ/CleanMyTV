package app.tvcleaner.home

import androidx.compose.animation.Crossfade
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.State
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.withContext

/** Foto actual de una lista que rota sola. Devuelve (archivo, imagen). */
@Composable
fun rememberRotatingPhoto(files: List<File>, intervalSec: Int): State<Pair<File, ImageBitmap>?> {
    var index by remember(files) { mutableStateOf(if (files.isEmpty()) 0 else (System.currentTimeMillis() % files.size).toInt()) }
    LaunchedEffect(files, intervalSec) {
        while (files.size > 1) {
            delay(intervalSec.coerceAtLeast(10) * 1000L)
            index = (index + 1) % files.size
        }
    }
    // Android no libera sola la memoria de las fotos viejas a tiempo (en esta tele llegó a 900 MB):
    // guardamos la actual y liberamos la anterior cuando el fundido ya terminó.
    val keeper = remember { arrayOfNulls<android.graphics.Bitmap>(1) }
    DisposableEffect(keeper) {
        onDispose {
            Media.recycleLater(keeper[0], 1500L)
            keeper[0] = null
        }
    }
    return produceState<Pair<File, ImageBitmap>?>(initialValue = null, files, index) {
        val f = files.getOrNull(index)
        if (f != null) {
            val bmp = withContext(Dispatchers.IO) { Media.decode(f, 1280, 720, light = true) }
            if (bmp != null) {
                if (!isActive) {
                    bmp.recycle()
                    return@produceState
                }
                Media.recycleLater(keeper[0])
                keeper[0] = bmp
                value = Pair(f, bmp.asImageBitmap())
            }
        } else {
            value = null
        }
    }
}

/** Fondo de pantalla de fotos con fundido suave. Sin fotos, usa el degradado del tema. */
@Composable
fun PhotoBackground(files: List<File>, intervalSec: Int, dimPercent: Int, fallback: Brush, modifier: Modifier = Modifier) {
    val photo by rememberRotatingPhoto(files, intervalSec)
    Box(modifier.fillMaxSize()) {
        Crossfade(targetState = photo, animationSpec = tween(1600), label = "wallpaper") { p ->
            if (p == null) {
                Box(Modifier.fillMaxSize().background(fallback))
            } else {
                Image(
                    bitmap = p.second,
                    contentDescription = null,
                    contentScale = ContentScale.Crop,
                    modifier = Modifier.fillMaxSize(),
                )
            }
        }
        Box(Modifier.fillMaxSize().background(Color.Black.copy(alpha = dimPercent / 100f)))
    }
}

/** Presentación de arte en reposo: foto a pantalla completa con zoom lento, hora y título de la obra. */
@Composable
fun ArtSlideshow(config: HomeConfig, accent: Color) {
    val ctx = LocalContext.current
    val files = remember { Media.artFiles(ctx) }
    val meta = remember { Media.artMeta(ctx) }
    val photo by rememberRotatingPhoto(files, config.art.interval)
    val now by rememberNow(1_000L)
    val timeFmt = remember(config.clock24h) {
        SimpleDateFormat(if (config.clock24h) "HH:mm" else "h:mm a", Locale.getDefault())
    }
    val zoom = rememberInfiniteTransition(label = "kenburns")
        .animateFloat(
            initialValue = 1f,
            targetValue = 1.08f,
            animationSpec = infiniteRepeatable(tween(config.art.interval.coerceAtLeast(10) * 1000, easing = LinearEasing), RepeatMode.Reverse),
            label = "zoom",
        )

    Box(Modifier.fillMaxSize().background(Color.Black)) {
        Crossfade(targetState = photo, animationSpec = tween(1800), label = "art") { p ->
            if (p != null) {
                Image(
                    bitmap = p.second,
                    contentDescription = null,
                    contentScale = ContentScale.Crop,
                    modifier = Modifier.fillMaxSize().graphicsLayer {
                        scaleX = zoom.value
                        scaleY = zoom.value
                    },
                )
            }
        }
        // Degradado inferior para que se lea el texto
        Box(
            Modifier.fillMaxSize().background(
                Brush.verticalGradient(0.62f to Color.Transparent, 1f to Color(0xB3000000)),
            ),
        )
        Column(Modifier.align(Alignment.BottomStart).padding(start = 56.dp, bottom = 44.dp)) {
            BasicText(
                timeFmt.format(Date(now)),
                style = TextStyle(color = Color.White.copy(alpha = 0.9f), fontSize = 56.sp, fontWeight = FontWeight.Light),
            )
        }
        val current = photo
        if (config.art.showCaption && current != null) {
            val m = meta[current.first.name]
            if (m != null && (m.first.isNotEmpty() || m.second.isNotEmpty())) {
                Column(Modifier.align(Alignment.BottomEnd).padding(end = 56.dp, bottom = 48.dp)) {
                    if (m.first.isNotEmpty()) {
                        BasicText(m.first, style = TextStyle(color = Color.White, fontSize = 22.sp, fontWeight = FontWeight.Medium))
                    }
                    if (m.second.isNotEmpty()) {
                        BasicText(m.second, style = TextStyle(color = accent, fontSize = 16.sp))
                    }
                }
            }
        }
    }
}
