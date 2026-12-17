package app.tvcleaner.home

import android.animation.ObjectAnimator
import android.animation.PropertyValuesHolder
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.Typeface
import android.os.Handler
import android.os.Looper
import android.service.dreams.DreamService
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.concurrent.Executors

/** Salvapantallas del sistema: pasa las fotos de arte con fundido y zoom lento (hecho con Views, sin Compose). */
class ArtDream : DreamService() {
    private val main = Handler(Looper.getMainLooper())
    private val worker = Executors.newSingleThreadExecutor()
    private var files: List<File> = emptyList()
    private var meta: Map<String, Pair<String, String>> = emptyMap()
    private var index = 0
    private var running = false
    private var zoom: ObjectAnimator? = null

    private lateinit var front: ImageView
    private lateinit var back: ImageView
    private lateinit var clock: TextView
    private lateinit var title: TextView
    private lateinit var artist: TextView

    private val tick = object : Runnable {
        override fun run() {
            if (!running) return
            clock.text = SimpleDateFormat(if (ConfigStore.config.clock24h) "HH:mm" else "h:mm a", Locale.getDefault()).format(Date())
            main.postDelayed(this, 1000L)
        }
    }

    private val next = object : Runnable {
        override fun run() {
            if (!running) return
            showNext()
            main.postDelayed(this, ConfigStore.config.art.interval.coerceAtLeast(10) * 1000L)
        }
    }

    private fun dp(v: Float): Int = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, resources.displayMetrics).toInt()

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        isInteractive = false
        isFullscreen = true
        ConfigStore.init(applicationContext)

        val root = FrameLayout(this).apply { setBackgroundColor(Color.BLACK) }
        fun image() = ImageView(this).apply {
            scaleType = ImageView.ScaleType.CENTER_CROP
            alpha = 0f
        }
        back = image()
        front = image()
        root.addView(back, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        root.addView(front, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))

        clock = TextView(this).apply {
            setTextColor(0xE6FFFFFF.toInt())
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 48f)
            typeface = Typeface.create("sans-serif-light", Typeface.NORMAL)
            setShadowLayer(12f, 0f, 2f, 0xAA000000.toInt())
        }
        root.addView(
            clock,
            FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                gravity = Gravity.BOTTOM or Gravity.START
                leftMargin = dp(40f)
                bottomMargin = dp(28f)
            },
        )

        val caption = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.END
        }
        title = TextView(this).apply {
            setTextColor(Color.WHITE)
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 18f)
            setShadowLayer(10f, 0f, 2f, 0xAA000000.toInt())
        }
        artist = TextView(this).apply {
            setTextColor(0xCCFFFFFF.toInt())
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 14f)
            setShadowLayer(10f, 0f, 2f, 0xAA000000.toInt())
        }
        caption.addView(title)
        caption.addView(artist)
        root.addView(
            caption,
            FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                gravity = Gravity.BOTTOM or Gravity.END
                rightMargin = dp(40f)
                bottomMargin = dp(32f)
            },
        )
        setContentView(root)
    }

    override fun onDreamingStarted() {
        super.onDreamingStarted()
        running = true
        files = Media.artFiles(this).shuffled()
        meta = Media.artMeta(this)
        index = 0
        main.post(tick)
        main.post(next)
    }

    override fun onDreamingStopped() {
        running = false
        zoom?.cancel()
        main.removeCallbacksAndMessages(null)
        front.setImageDrawable(null)
        back.setImageDrawable(null)
        Media.recycleLater(shownNow, 1000L)
        Media.recycleLater(shownBefore, 1000L)
        shownNow = null
        shownBefore = null
        super.onDreamingStopped()
    }

    override fun onDetachedFromWindow() {
        running = false
        main.removeCallbacksAndMessages(null)
        worker.shutdownNow()
        super.onDetachedFromWindow()
    }

    private fun showNext() {
        val list = files
        if (list.isEmpty()) return
        val file = list[index % list.size]
        index++
        val interval = ConfigStore.config.art.interval.coerceAtLeast(10) * 1000L
        worker.execute {
            val bmp: Bitmap? = Media.decode(file, 1280, 720, light = true)
            main.post {
                if (running && bmp != null) crossfade(bmp, file, interval)
            }
        }
    }

    private var shownNow: Bitmap? = null
    private var shownBefore: Bitmap? = null

    private fun crossfade(bmp: Bitmap, file: File, interval: Long) {
        // La de hace dos fotos ya no se ve: se libera su memoria.
        Media.recycleLater(shownBefore, 3000L)
        shownBefore = shownNow
        shownNow = bmp
        // La imagen que estaba delante pasa detrás y la nueva aparece encima.
        zoom?.cancel()
        back.setImageDrawable(front.drawable)
        back.alpha = if (front.drawable != null) 1f else 0f
        back.scaleX = front.scaleX
        back.scaleY = front.scaleY
        front.setImageBitmap(bmp)
        front.alpha = 0f
        front.scaleX = 1f
        front.scaleY = 1f
        front.animate().alpha(1f).setDuration(1800).start()
        zoom = ObjectAnimator.ofPropertyValuesHolder(
            front,
            PropertyValuesHolder.ofFloat(View.SCALE_X, 1f, 1.08f),
            PropertyValuesHolder.ofFloat(View.SCALE_Y, 1f, 1.08f),
        ).apply {
            duration = interval + 2000
            start()
        }
        back.animate().alpha(0f).setDuration(1800).start()

        val m = meta[file.name]
        val show = ConfigStore.config.art.showCaption && m != null
        title.text = if (show) m?.first.orEmpty() else ""
        artist.text = if (show) m?.second.orEmpty() else ""
    }
}
