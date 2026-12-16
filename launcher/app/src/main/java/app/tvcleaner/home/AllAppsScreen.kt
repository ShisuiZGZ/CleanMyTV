package app.tvcleaner.home

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

private data class RowData(val id: String, val title: String, val apps: List<AppEntry>)

private fun buildRows(apps: List<AppEntry>, config: HomeConfig): List<RowData> {
    val byPkg = apps.associateBy { it.pkg }
    val visible = apps.filter { it.pkg !in config.hidden }
    val rows = config.rows.mapNotNull { r ->
        val list = if (r.type == "all") visible else r.apps.mapNotNull { byPkg[it] }
        if (list.isEmpty()) null else RowData(r.id, r.title, list)
    }
    return if (rows.isEmpty() && visible.isNotEmpty()) listOf(RowData("all", "Todas las apps", visible)) else rows
}

fun quickLabel(id: String): String =
    when (id) {
        "settings" -> "Ajustes"
        "wifi" -> "Wi-Fi"
        "bluetooth" -> "Bluetooth"
        "display" -> "Pantalla"
        "sound" -> "Sonido"
        else -> id
    }

/** Pantalla con las filas de apps (la "biblioteca"). Se dibuja sobre el fondo de la pantalla de inicio. */
@Composable
fun AllAppsScreen(
    apps: List<AppEntry>,
    config: HomeConfig,
    onLaunch: (AppEntry) -> Unit,
    onQuick: (String) -> Unit,
) {
    val theme = Themes.byId(config.theme)
    val accent = parseAccent(config.accent) ?: theme.accent
    val shape = shapeFor(config)
    val rows = remember(apps, config) { buildRows(apps, config) }
    val firstFocus = remember { FocusRequester() }

    LaunchedEffect(rows.isEmpty()) {
        if (rows.isNotEmpty()) {
            try {
                firstFocus.requestFocus()
            } catch (e: Exception) {
                // todavía no hay nada enfocable
            }
        }
    }

    Column(Modifier.fillMaxSize().background(Color(0xB3000000))) {
        Row(
            Modifier.fillMaxWidth().padding(horizontal = 48.dp, vertical = 22.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            BasicText(
                "Todas tus apps",
                modifier = Modifier.weight(1f),
                style = TextStyle(color = Color.White, fontSize = 34.sp, fontWeight = FontWeight.Bold),
            )
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                config.quick.forEach { id ->
                    FocusButton(label = quickLabel(id), accent = accent, onClick = { onQuick(id) }, fontSize = 15)
                }
            }
        }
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
