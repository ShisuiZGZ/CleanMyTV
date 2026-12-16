package app.tvcleaner.home

import android.content.ActivityNotFoundException
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.Bundle
import android.provider.Settings
import android.view.KeyEvent
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.core.content.ContextCompat
import kotlinx.coroutines.delay

private enum class Screen { HOME, ALL_APPS, MOVIES }

class MainActivity : ComponentActivity() {
    private var apps by mutableStateOf<List<AppEntry>>(emptyList())
    private var idle by mutableStateOf(false)
    private var screen by mutableStateOf(Screen.HOME)
    private var refreshTick by mutableStateOf(0)
    private var lastInput = System.currentTimeMillis()
    private var pendingPreview = false

    private val packageReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            reloadApps()
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        ConfigStore.init(applicationContext)
        TvMessageServer.sync(applicationContext)
        Media.artDir(this).mkdirs() // crea la carpeta donde el PC deja las fotos
        pendingPreview = intent?.getBooleanExtra("preview_idle", false) == true
        reloadApps()

        val filter = IntentFilter().apply {
            addAction(Intent.ACTION_PACKAGE_ADDED)
            addAction(Intent.ACTION_PACKAGE_REMOVED)
            addAction(Intent.ACTION_PACKAGE_CHANGED)
            addDataScheme("package")
        }
        ContextCompat.registerReceiver(this, packageReceiver, filter, ContextCompat.RECEIVER_NOT_EXPORTED)

        // "Atrás" vuelve al inicio desde las demás pantallas; en el inicio no hace nada.
        onBackPressedDispatcher.addCallback(
            this,
            object : OnBackPressedCallback(true) {
                override fun handleOnBackPressed() {
                    if (screen != Screen.HOME) screen = Screen.HOME
                }
            },
        )

        setContent {
            val config = ConfigStore.config
            val theme = Themes.byId(config.theme)
            val accent = parseAccent(config.accent) ?: theme.accent
            LaunchedEffect(config.idleMinutes) {
                while (true) {
                    delay(5_000L)
                    if (!pendingPreview) {
                        idle = screen == Screen.HOME && config.idleMinutes > 0 &&
                            System.currentTimeMillis() - lastInput > config.idleMinutes * 60_000L
                    }
                }
            }
            Box(Modifier.fillMaxSize()) {
                // La pantalla de inicio siempre está debajo (así el fondo no parpadea al cambiar de pantalla).
                HomeScreen(
                    apps = apps,
                    config = config,
                    idle = idle,
                    refreshTick = refreshTick,
                    onLaunch = { launchApp(it) },
                    onQuick = { openQuick(it) },
                    onAllApps = { screen = Screen.ALL_APPS },
                    onMovies = { screen = Screen.MOVIES },
                    showContent = screen == Screen.HOME,
                )
                when (screen) {
                    Screen.ALL_APPS -> AllAppsScreen(
                        apps = apps,
                        config = config,
                        onLaunch = { launchApp(it) },
                        onQuick = { openQuick(it) },
                    )
                    Screen.MOVIES -> ScaledToTv { MovieNightScreen(config, accent) { screen = Screen.HOME } }
                    Screen.HOME -> {}
                }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        if (intent.getBooleanExtra("preview_idle", false)) {
            pendingPreview = true
        } else {
            // Al pulsar el botón Inicio se vuelve a la pantalla principal.
            screen = Screen.HOME
        }
    }

    override fun onPause() {
        super.onPause()
        NowPlayingOverlay.homeVisible = false
    }

    override fun onResume() {
        super.onResume()
        NowPlayingOverlay.homeVisible = true
        lastInput = System.currentTimeMillis()
        if (pendingPreview) {
            screen = Screen.HOME
            idle = true
            pendingPreview = false
        } else {
            idle = false
        }
        refreshTick++
        reloadApps()
    }

    override fun onDestroy() {
        unregisterReceiver(packageReceiver)
        super.onDestroy()
    }

    /** Cualquier tecla reinicia el contador; si estaba en reposo, la primera tecla solo despierta. */
    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        lastInput = System.currentTimeMillis()
        if (idle) {
            idle = false
            return true
        }
        return super.dispatchKeyEvent(event)
    }

    private fun reloadApps() {
        apps = AppRepo.load(this)
    }

    private fun launchApp(app: AppEntry) {
        try {
            startActivity(app.intent)
        } catch (e: Exception) {
            Toast.makeText(this, "No se pudo abrir ${app.label}", Toast.LENGTH_SHORT).show()
        }
    }

    private fun openQuick(id: String) {
        val action = when (id) {
            "wifi" -> Settings.ACTION_WIFI_SETTINGS
            "bluetooth" -> Settings.ACTION_BLUETOOTH_SETTINGS
            "display" -> Settings.ACTION_DISPLAY_SETTINGS
            "sound" -> Settings.ACTION_SOUND_SETTINGS
            else -> Settings.ACTION_SETTINGS
        }
        try {
            startActivity(Intent(action).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        } catch (e: ActivityNotFoundException) {
            Toast.makeText(this, "Esta tele no tiene esa pantalla de ajustes", Toast.LENGTH_SHORT).show()
        } catch (e: SecurityException) {
            Toast.makeText(this, "No se pudo abrir los ajustes", Toast.LENGTH_SHORT).show()
        }
    }
}
