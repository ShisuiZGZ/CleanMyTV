package app.tvcleaner.home

import android.animation.ValueAnimator
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.graphics.Color
import android.graphics.PixelFormat
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.WindowManager
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.graphics.toArgb

data class StoredMessage(val title: String, val text: String, val from: String, val at: Long)

/** Último mensaje recibido; la pantalla de inicio lo enseña en su tarjeta de cristal. */
object MessageStore {
    var last by mutableStateOf<StoredMessage?>(null)
}

/** Muestra el mensaje como una tarjeta de cristal que entra desde la derecha, encima de cualquier app. */
object MessageOverlay {
    private val handler = Handler(Looper.getMainLooper())
    private var current: View? = null
    private var hideTask: Runnable? = null
    private var timer: ValueAnimator? = null

    fun show(context: Context, title: String, text: String, seconds: Int, from: String = "") {
        val app = context.applicationContext
        handler.post {
            MessageStore.last = StoredMessage(title, text, from, System.currentTimeMillis())
            removeNow(app)
            val shown = try {
                if (Settings.canDrawOverlays(app)) {
                    addOverlay(app, title, text, seconds, from)
                    true
                } else {
                    false
                }
            } catch (e: Exception) {
                false
            }
            if (!shown) postNotification(app, if (from.isNotEmpty()) "$from: $title" else title, text)
        }
    }

    private fun accentArgb(): Int {
        val cfg = ConfigStore.config
        val theme = Themes.byId(cfg.theme)
        return try {
            if (cfg.accent.isNotEmpty()) Color.parseColor(cfg.accent) else theme.accent.toArgb()
        } catch (e: IllegalArgumentException) {
            theme.accent.toArgb()
        }
    }

    private fun dp(context: Context, value: Float): Int =
        TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, value, context.resources.displayMetrics).toInt()

    private fun addOverlay(app: Context, title: String, text: String, seconds: Int, from: String) {
        val accent = accentArgb()
        val secs = seconds.coerceIn(3, 30)
        val cardWidth = dp(app, 480f)

        val card = LinearLayout(app).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(app, 24f), dp(app, 20f), dp(app, 24f), dp(app, 16f))
            background = GradientDrawable().apply {
                setColor(0xD9141B2E.toInt())
                cornerRadius = dp(app, 26f).toFloat()
                setStroke(dp(app, 1f), 0x66FFFFFF)
            }
        }

        // Cabecera: círculo con la inicial + quién escribe + título
        val header = LinearLayout(app).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        val who = from.ifEmpty { "TV" }
        val avatar = TextView(app).apply {
            this.text = who.take(1).uppercase()
            gravity = Gravity.CENTER
            setTextColor(0xFF0B0F1A.toInt())
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 20f)
            setTypeface(typeface, Typeface.BOLD)
            background = GradientDrawable().apply {
                shape = GradientDrawable.OVAL
                setColor(accent)
            }
        }
        header.addView(avatar, LinearLayout.LayoutParams(dp(app, 46f), dp(app, 46f)))
        val names = LinearLayout(app).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(app, 14f), 0, 0, 0)
        }
        names.addView(
            TextView(app).apply {
                this.text = if (from.isNotEmpty()) from else "Mensaje"
                setTextColor(accent)
                setTextSize(TypedValue.COMPLEX_UNIT_SP, 17f)
                setTypeface(typeface, Typeface.BOLD)
            },
        )
        if (title.isNotEmpty() && title != "Mensaje" && title != from) {
            names.addView(
                TextView(app).apply {
                    this.text = title
                    setTextColor(0xCCFFFFFF.toInt())
                    setTextSize(TypedValue.COMPLEX_UNIT_SP, 14f)
                },
            )
        }
        header.addView(names, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        card.addView(header)

        card.addView(
            TextView(app).apply {
                this.text = text
                setTextColor(Color.WHITE)
                setTextSize(TypedValue.COMPLEX_UNIT_SP, 24f)
                setLineSpacing(0f, 1.1f)
                setPadding(0, dp(app, 14f), 0, dp(app, 14f))
            },
        )

        // Barra de cuenta atrás
        val track = FrameLayout(app)
        val bar = View(app).apply {
            background = GradientDrawable().apply {
                setColor(accent)
                cornerRadius = dp(app, 2f).toFloat()
            }
            pivotX = 0f
        }
        track.addView(bar, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(app, 4f)))
        card.addView(track, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(app, 4f)))

        val params = WindowManager.LayoutParams(
            cardWidth,
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.TRANSLUCENT,
        ).apply {
            gravity = Gravity.TOP or Gravity.END
            x = dp(app, 48f)
            y = dp(app, 48f)
        }
        val wm = app.getSystemService(Context.WINDOW_SERVICE) as WindowManager
        card.alpha = 0f
        card.translationX = cardWidth.toFloat()
        wm.addView(card, params)
        current = card
        card.animate().alpha(1f).translationX(0f).setDuration(380).start()

        timer = ValueAnimator.ofFloat(1f, 0f).apply {
            duration = secs * 1000L
            interpolator = android.view.animation.LinearInterpolator()
            addUpdateListener { bar.scaleX = it.animatedValue as Float }
            start()
        }
        val task = Runnable {
            card.animate().alpha(0f).translationX(cardWidth.toFloat() / 2).setDuration(300)
                .withEndAction { if (current === card) removeNow(app) }
                .start()
        }
        hideTask = task
        handler.postDelayed(task, secs * 1000L)
    }

    private fun removeNow(app: Context) {
        hideTask?.let { handler.removeCallbacks(it) }
        hideTask = null
        timer?.cancel()
        timer = null
        current?.let {
            it.animate().cancel()
            try {
                (app.getSystemService(Context.WINDOW_SERVICE) as WindowManager).removeView(it)
            } catch (e: Exception) {
                // la vista ya no estaba
            }
        }
        current = null
    }

    private fun postNotification(app: Context, title: String, text: String) {
        val nm = app.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        val channelId = "messages"
        nm.createNotificationChannel(
            NotificationChannel(channelId, "Mensajes", NotificationManager.IMPORTANCE_HIGH),
        )
        val n = Notification.Builder(app, channelId)
            .setSmallIcon(R.drawable.ic_launcher)
            .setContentTitle(title)
            .setContentText(text)
            .setStyle(Notification.BigTextStyle().bigText(text))
            .setAutoCancel(true)
            .build()
        nm.notify(System.currentTimeMillis().toInt(), n)
    }
}
