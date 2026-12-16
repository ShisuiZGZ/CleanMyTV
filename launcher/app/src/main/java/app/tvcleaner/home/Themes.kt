package app.tvcleaner.home

import androidx.compose.ui.graphics.Color

/** Los temas deben coincidir con tvcleaner/launcher_config.py (hay un test que lo comprueba). */
data class AppTheme(val id: String, val colors: List<Color>, val accent: Color)

object Themes {
    val all = listOf(
        AppTheme("aurora", listOf(Color(0xFF0F2027), Color(0xFF203A43), Color(0xFF2C5364)), Color(0xFF4FC3F7)),
        AppTheme("midnight", listOf(Color(0xFF0B0F1A), Color(0xFF141B33), Color(0xFF1B2440)), Color(0xFF7C9CFF)),
        AppTheme("sunset", listOf(Color(0xFF2B1055), Color(0xFF7B2C6F), Color(0xFFD8456B)), Color(0xFFFFB86B)),
        AppTheme("forest", listOf(Color(0xFF07150F), Color(0xFF12362A), Color(0xFF1E4D3A)), Color(0xFF6EE7B7)),
        AppTheme("ember", listOf(Color(0xFF1A0707), Color(0xFF3D130C), Color(0xFF5A1E12)), Color(0xFFFF8A50)),
        AppTheme("ocean", listOf(Color(0xFF001B33), Color(0xFF003F73), Color(0xFF0A6FA8)), Color(0xFF5EEAD4)),
        AppTheme("mono", listOf(Color(0xFF0A0A0A), Color(0xFF161616), Color(0xFF2A2A2A)), Color(0xFFFFFFFF)),
    )

    val ids: Set<String> = all.map { it.id }.toSet()

    fun byId(id: String): AppTheme = all.firstOrNull { it.id == id } ?: all[0]
}
