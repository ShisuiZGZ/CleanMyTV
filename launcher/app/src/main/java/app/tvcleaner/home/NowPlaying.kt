package app.tvcleaner.home

import android.content.ComponentName
import android.content.Context
import android.graphics.Bitmap
import android.media.MediaMetadata
import android.media.session.MediaController
import android.media.session.MediaSessionManager
import android.media.session.PlaybackState
import android.os.Handler
import android.os.Looper
import android.service.notification.NotificationListenerService
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue

data class Track(val title: String, val artist: String, val art: Bitmap?, val playing: Boolean, val pkg: String)

/**
 * Servicio vacío: solo sirve para que Android nos deje leer qué suena (permiso "acceso a notificaciones",
 * que el programa del PC concede con adb). Mientras está activo, mantiene vivo el lector de música.
 */
class MediaListener : NotificationListenerService() {
    override fun onListenerConnected() {
        TvMessageServer.sync(applicationContext)
        NowPlaying.start(applicationContext, ComponentName(this, MediaListener::class.java))
    }

    override fun onListenerDisconnected() {
        NowPlaying.stop()
    }
}

/** Lee la sesión de música activa (Spotify, etc.) y ofrece controles. No toca nada fuera del teléfono/tele. */
object NowPlaying {
    var track by mutableStateOf<Track?>(null)
        private set

    private var controller: MediaController? = null
    private var manager: MediaSessionManager? = null
    private var appCtx: Context? = null
    private var component: ComponentName? = null
    private var lastKey = ""
    private var lastPlaying = false
    private var expired = false
    private var scheduled = false
    private val handler = Handler(Looper.getMainLooper())
    private val expireTask = Runnable {
        scheduled = false
        expired = true
        track = null
        NowPlayingOverlay.hide()
    }

    /** Minutos en pausa antes de quitar la tarjeta. */
    private const val PAUSE_LIMIT_MS = 3 * 60_000L

    private val sessionsListener = MediaSessionManager.OnActiveSessionsChangedListener { list -> pick(list) }

    private val callback = object : MediaController.Callback() {
        override fun onMetadataChanged(metadata: MediaMetadata?) = refresh()
        override fun onPlaybackStateChanged(state: PlaybackState?) = refresh()
        override fun onSessionDestroyed() {
            detach()
            track = null
            NowPlayingOverlay.hide()
        }
    }

    fun start(ctx: Context, listener: ComponentName) {
        try {
            appCtx = ctx.applicationContext
            component = listener
            val m = ctx.getSystemService(Context.MEDIA_SESSION_SERVICE) as MediaSessionManager
            manager = m
            m.addOnActiveSessionsChangedListener(sessionsListener, listener)
            pick(m.getActiveSessions(listener))
        } catch (e: SecurityException) {
            // sin permiso de acceso a notificaciones: no hacemos nada
        } catch (e: Exception) {
            // algún Android raro: sin música, pero sin romper el inicio
        }
    }

    fun stop() {
        try {
            manager?.removeOnActiveSessionsChangedListener(sessionsListener)
        } catch (e: Exception) {
            // ya estaba quitado
        }
        handler.removeCallbacks(expireTask)
        detach()
        track = null
        NowPlayingOverlay.hide()
    }

    private fun detach() {
        try {
            controller?.unregisterCallback(callback)
        } catch (e: Exception) {
            // ya estaba quitado
        }
        controller = null
    }

    private fun pick(list: List<MediaController>?) {
        val sessions = list ?: emptyList()
        fun isPlaying(c: MediaController) = c.playbackState?.state == PlaybackState.STATE_PLAYING
        val chosen = sessions.firstOrNull { it.packageName.contains("spotify") }
        if (chosen?.sessionToken == controller?.sessionToken && chosen != null) {
            refresh()
            return
        }
        detach()
        controller = chosen
        if (chosen == null) {
            track = null
            NowPlayingOverlay.hide()
            return
        }
        chosen.registerCallback(callback)
        refresh()
    }

    private fun refresh() {
        val c = controller ?: return
        val md = c.metadata
        val title = md?.getString(MediaMetadata.METADATA_KEY_TITLE)?.trim().orEmpty()
        if (title.isEmpty()) {
            track = null
            NowPlayingOverlay.hide()
            return
        }
        val artist = (md?.getString(MediaMetadata.METADATA_KEY_ARTIST) ?: md?.getString(MediaMetadata.METADATA_KEY_ALBUM_ARTIST) ?: "").trim()
        val art = md?.getBitmap(MediaMetadata.METADATA_KEY_ALBUM_ART)
            ?: md?.getBitmap(MediaMetadata.METADATA_KEY_ART)
            ?: md?.getBitmap(MediaMetadata.METADATA_KEY_DISPLAY_ICON)
        val playing = c.playbackState?.state == PlaybackState.STATE_PLAYING
        if (playing) {
            handler.removeCallbacks(expireTask)
            scheduled = false
            expired = false
        } else {
            if (expired) return // ya pasaron 3 min en pausa: sigue oculta hasta que vuelva a sonar
            if (lastPlaying || !scheduled) {
                handler.removeCallbacks(expireTask)
                handler.postDelayed(expireTask, PAUSE_LIMIT_MS)
                scheduled = true
            }
        }
        val t = Track(title.take(80), artist.take(80), art, playing, c.packageName)
        track = t
        val key = "$title|$artist"
        val changed = key != lastKey || (playing && !lastPlaying)
        lastKey = key
        lastPlaying = playing
        appCtx?.let { NowPlayingOverlay.update(it, t, changed) }
    }

    /** Al salir del inicio: si hay algo sonando, que la píldora vuelva a salir según el modo. */
    fun republish() {
        val t = track ?: return
        appCtx?.let { NowPlayingOverlay.update(it, t, false) }
    }

    fun playPause() {
        val c = controller ?: return
        if (c.playbackState?.state == PlaybackState.STATE_PLAYING) c.transportControls.pause() else c.transportControls.play()
    }

    fun next() {
        controller?.transportControls?.skipToNext()
    }

    fun previous() {
        controller?.transportControls?.skipToPrevious()
    }
}
