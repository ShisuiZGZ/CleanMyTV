package app.tvcleaner.home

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
import android.view.WindowManager
import android.widget.LinearLayout
import android.widget.TextView
import androidx.compose.ui.graphics.toArgb

/** Muestra un mensaje grande encima de cualquier app. Si no hay permiso, usa una notificación. */
object MessageOverlay {
    private val handler = Handler(Looper.getMainLooper())
    private var current: View? = null
    private var hideTask: Runnable? = null

    fun show(context: Context, title: String, text: String, seconds: Int) {
        val app = context.applicationContext
        handler.post {
            removeNow(app)
            val shown = try {
                if (Settings.canDrawOverlays(app)) {
                    addOverlay(app, title, text, seconds)
                    true
                } else {
                    false
                }
            } catch (e: Exception) {
                false
            }
            if (!shown) postNotification(app, title, text)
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

    private fun addOverlay(app: Context, title: String, text: String, seconds: Int) {
        val accent = accentArgb()
        val box = LinearLayout(app).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(app, 28f), dp(app, 20f), dp(app, 28f), dp(app, 24f))
            background = GradientDrawable().apply {
                setColor(0xF0101828.toInt())
                cornerRadius = dp(app, 20f).toFloat()
                setStroke(dp(app, 3f), accent)
            }
        }
        box.addView(
            TextView(app).apply {
                this.text = title
                setTextColor(accent)
                setTextSize(TypedValue.COMPLEX_UNIT_SP, 18f)
                setTypeface(typeface, Typeface.BOLD)
            },
        )
        box.addView(
            TextView(app).apply {
                this.text = text
                setTextColor(Color.WHITE)
                setTextSize(TypedValue.COMPLEX_UNIT_SP, 28f)
                maxWidth = dp(app, 640f)
                setPadding(0, dp(app, 8f), 0, 0)
            },
        )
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
            y = dp(app, 36f)
        }
        val wm = app.getSystemService(Context.WINDOW_SERVICE) as WindowManager
        wm.addView(box, params)
        current = box
        val task = Runnable { removeNow(app) }
        hideTask = task
        handler.postDelayed(task, seconds.coerceIn(3, 30) * 1000L)
    }

    private fun removeNow(app: Context) {
        hideTask?.let { handler.removeCallbacks(it) }
        hideTask = null
        current?.let {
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
