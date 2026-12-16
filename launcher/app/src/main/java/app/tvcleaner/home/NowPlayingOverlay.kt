package app.tvcleaner.home

import android.content.Context
import android.graphics.Color
import android.graphics.Outline
import android.graphics.PixelFormat
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.text.TextUtils
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.ViewOutlineProvider
import android.view.WindowManager
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView

/**
 * Píldora de cristal arriba al centro con lo que suena, encima de cualquier app (como la isla dinámica del iPhone).
 * Modos: "auto" = aparece unos segundos al cambiar de canción; "always" = fija mientras suena;
 * "home"/"off" = no pinta nada encima (el inicio ya tiene su propia tarjeta).
 * No se puede enfocar ni tocar: nunca roba el mando a la app que estés usando.
 */
object NowPlayingOverlay {
    private val handler = Handler(Looper.getMainLooper())
    private var view: View? = null
    private var titleView: TextView? = null
    private var artistView: TextView? = null
    private var artView: ImageView? = null
    private var hideTask: Runnable? = null

    /** El inicio pone esto a true mientras se ve: ahí no hace falta la píldora. */
    @Volatile
    var homeVisible = false
        set(value) {
            field = value
            if (value) hide() else NowPlaying.republish()
        }

    private fun dp(ctx: Context, v: Float) =
        TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, ctx.resources.displayMetrics).toInt()

    fun update(app: Context, t: Track, changed: Boolean) {
        handler.post {
            val cfg = ConfigStore.config.music
            val wantOverlay = (cfg.mode == "auto" || cfg.mode == "always") && !homeVisible && t.playing
            if (!wantOverlay) {
                if (!t.playing || cfg.mode == "off" || cfg.mode == "home") hideNow()
                return@post
            }
            if (!Settings.canDrawOverlays(app)) return@post
            if (view == null) {
                if (cfg.mode == "auto" && !changed) return@post
                try {
                    add(app)
                } catch (e: Exception) {
                    view = null
                    return@post
                }
            } else if (!changed && cfg.mode == "auto") {
                return@post
            }
            fill(t)
            hideTask?.let { handler.removeCallbacks(it) }
            hideTask = null
            if (cfg.mode == "auto") {
                val task = Runnable { hideNow() }
                hideTask = task
                handler.postDelayed(task, cfg.seconds * 1000L)
            }
        }
    }

    fun hide() {
        handler.post { hideNow() }
    }

    private fun fill(t: Track) {
        titleView?.text = t.title
        artistView?.text = t.artist
        artistView?.visibility = if (t.artist.isEmpty()) View.GONE else View.VISIBLE
        val img = artView
        if (img != null) {
            if (t.art != null) img.setImageBitmap(t.art) else img.setImageDrawable(null)
        }
    }

    private fun add(app: Context) {
        val pill = LinearLayout(app).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(app, 10f), dp(app, 10f), dp(app, 26f), dp(app, 10f))
            background = GradientDrawable().apply {
                setColor(0xCC141B2E.toInt())
                cornerRadius = dp(app, 40f).toFloat()
                setStroke(dp(app, 1f), 0x40FFFFFF)
            }
        }
        val art = ImageView(app).apply {
            scaleType = ImageView.ScaleType.CENTER_CROP
            setBackgroundColor(0x33FFFFFF)
            clipToOutline = true
            outlineProvider = object : ViewOutlineProvider() {
                override fun getOutline(v: View, outline: Outline) {
                    outline.setRoundRect(0, 0, v.width, v.height, dp(app, 14f).toFloat())
                }
            }
        }
        pill.addView(art, LinearLayout.LayoutParams(dp(app, 52f), dp(app, 52f)))
        val texts = LinearLayout(app).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(app, 14f), 0, 0, 0)
        }
        val title = TextView(app).apply {
            setTextColor(Color.WHITE)
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 18f)
            setTypeface(typeface, Typeface.BOLD)
            maxLines = 1
            ellipsize = TextUtils.TruncateAt.END
        }
        val artist = TextView(app).apply {
            setTextColor(0xB3FFFFFF.toInt())
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 14f)
            maxLines = 1
            ellipsize = TextUtils.TruncateAt.END
        }
        texts.addView(title)
        texts.addView(artist)
        pill.addView(texts, LinearLayout.LayoutParams(dp(app, 280f), ViewGroup.LayoutParams.WRAP_CONTENT))

        val params = WindowManager.LayoutParams(
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.TRANSLUCENT,
        ).apply {
            gravity = Gravity.TOP or Gravity.CENTER_HORIZONTAL
            y = dp(app, 28f)
        }
        pill.alpha = 0f
        pill.translationY = -dp(app, 30f).toFloat()
        (app.getSystemService(Context.WINDOW_SERVICE) as WindowManager).addView(pill, params)
        pill.animate().alpha(1f).translationY(0f).setDuration(350).start()
        view = pill
        titleView = title
        artistView = artist
        artView = art
    }

    private fun hideNow() {
        hideTask?.let { handler.removeCallbacks(it) }
        hideTask = null
        val v = view ?: return
        view = null
        v.animate().cancel()
        v.animate().alpha(0f).translationY(-v.height / 2f).setDuration(250).withEndAction {
            try {
                (v.context.getSystemService(Context.WINDOW_SERVICE) as WindowManager).removeView(v)
            } catch (e: Exception) {
                // ya no estaba
            }
        }.start()
    }
}
