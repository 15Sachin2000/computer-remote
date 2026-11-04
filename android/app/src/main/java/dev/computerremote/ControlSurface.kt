package dev.computerremote

import android.content.Context
import android.graphics.*
import android.os.Handler
import android.os.Looper
import android.view.HapticFeedbackConstants
import android.view.MotionEvent
import android.view.View
import org.json.JSONObject
import kotlin.math.abs
import kotlin.math.min

/** Shared gesture engine: preview is absolute, trackpad is relative. */
class ControlSurface(context: Context, val preview: Boolean, private val send: (JSONObject) -> Unit) : View(context) {
    var displayId = 1
    var onFrameDrawn: (() -> Unit)? = null
    private var lastDrawn: Bitmap? = null
    var sensitivity = 1.5f
    var scrollSensitivity = 1f
    var unavailableMessage: String? = null
        set(value) { field = value; postInvalidateOnAnimation() }
    var bitmap: Bitmap? = null
        set(value) { field = value; postInvalidateOnAnimation() }
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
    private val target = RectF()
    private var lastX = 0f
    private var lastY = 0f
    private var startX = 0f
    private var startY = 0f
    private var dragging = false
    private var moved = false
    private var multi = false
    private var twoFinger: TwoFingerGesture? = null
    private var active = false
    private val handler = Handler(Looper.getMainLooper())
    private val longPress = Runnable {
        if (active && !moved && !multi && !preview) {
            dragging = true; button("down"); invalidate()
            performHapticFeedback(HapticFeedbackConstants.LONG_PRESS)  // Felt confirmation that drag started.
        }
    }

    init {
        contentDescription = if (preview) "Live screen preview. Touch and drag to control the computer." else "Trackpad. Tap to click, hold to drag, two fingers to scroll, pinch to zoom."
        isFocusable = true
        minimumHeight = dp(if(resources.configuration.screenHeightDp<500)60 else 120).toInt()
    }
    private fun dp(value: Int) = value * resources.displayMetrics.density
    private fun button(state: String, name: String = "left") = send(JSONObject().put("type", "button").put("button", name).put("state", state))

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        paint.color = Color.rgb(28, 41, 57)
        canvas.drawRoundRect(0f, 0f, width.toFloat(), height.toFloat(), dp(16), dp(16), paint)
        val frame = bitmap
        if (preview && frame != null) {
            val scale = min(width.toFloat() / frame.width, height.toFloat() / frame.height)
            val w = frame.width * scale; val h = frame.height * scale
            target.set((width - w) / 2, (height - h) / 2, (width + w) / 2, (height + h) / 2)
            canvas.drawBitmap(frame, null, target, paint)
            if(lastDrawn !== frame){lastDrawn=frame;onFrameDrawn?.invoke()}
        } else {
            paint.color = Color.rgb(45, 64, 82)
            for (x in 24 until width step dp(24).toInt()) for (y in 24 until height step dp(24).toInt()) canvas.drawCircle(x.toFloat(), y.toFloat(), dp(1), paint)
            paint.textAlign = Paint.Align.CENTER
            paint.color = Color.rgb(177, 195, 211)
            paint.textSize = dp(15)
            canvas.drawText(if (preview) unavailableMessage ?: "Waiting for screen preview" else if (dragging) "Dragging · lift to release" else "Trackpad", width / 2f, height / 2f, paint)
            paint.textSize = dp(11)
            canvas.drawText(if (preview) {
                if (unavailableMessage != null) "Use Fix permissions on Mac above" else "Select a display and enable preview"
            } else "Tap to click · hold to drag · scroll with two fingers · pinch to zoom", width / 2f, height / 2f + dp(25), paint)
        }
    }

    private fun absolute(x: Float, y: Float) {
        if (target.width() <= 0) return
        send(JSONObject().put("type", "absolute").put("display", displayId)
            .put("x", ((x - target.left) / target.width()).coerceIn(0f, 1f).toDouble())
            .put("y", ((y - target.top) / target.height()).coerceIn(0f, 1f).toDouble()))
    }

    override fun onTouchEvent(event: MotionEvent): Boolean {
        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                if (preview && (bitmap == null || !target.contains(event.x, event.y))) return false
                parent?.requestDisallowInterceptTouchEvent(true)
                active = true; moved = false; multi = false; twoFinger = null
                startX = event.x; startY = event.y; lastX = event.x; lastY = event.y
                if (preview) { absolute(event.x, event.y); button("down"); dragging = true }
                else handler.postDelayed(longPress, 450)
            }
            MotionEvent.ACTION_POINTER_DOWN -> {
                multi = true; handler.removeCallbacks(longPress)
                if (dragging) { button("up"); dragging = false }
                lastX = (event.getX(0) + event.getX(1)) / 2
                lastY = (event.getY(0) + event.getY(1)) / 2
                val density = resources.displayMetrics.density
                twoFinger = if (!preview && event.pointerCount == 2) TwoFingerGesture(
                    kotlin.math.hypot(event.getX(0)-event.getX(1), event.getY(0)-event.getY(1))/density,
                    lastX/density, lastY/density) else null
            }
            MotionEvent.ACTION_MOVE -> {
                if (!active) return true
                if (abs(event.x - startX) + abs(event.y - startY) > dp(7)) { moved = true; handler.removeCallbacks(longPress) }
                if (multi && event.pointerCount >= 2) {
                    val x = (event.getX(0) + event.getX(1)) / 2
                    val y = (event.getY(0) + event.getY(1)) / 2
                    val density = resources.displayMetrics.density
                    if (!preview && event.pointerCount == 2) {
                        val span = kotlin.math.hypot(event.getX(0)-event.getX(1), event.getY(0)-event.getY(1))/density
                        val commands = twoFinger?.move(span, x/density, y/density).orEmpty()
                        if (twoFinger?.recognized == true) moved = true
                        for (command in commands) {
                            moved = true
                            if (command.optString("type") == "scroll_pixels") {
                                for (axis in listOf("dx", "dy")) command.put(axis,
                                    (command.getDouble(axis)*2.2*scrollSensitivity).coerceIn(-2000.0,2000.0))
                            }
                            send(command)
                        }
                    } else if (preview) {
                        val dx = (x-lastX)*2.2f*scrollSensitivity/density
                        val dy = (y-lastY)*2.2f*scrollSensitivity/density
                        if (dx != 0f || dy != 0f) {
                            moved = true
                            send(JSONObject().put("type", "scroll_pixels")
                                .put("dx", dx.coerceIn(-2000f,2000f).toDouble())
                                .put("dy", dy.coerceIn(-2000f,2000f).toDouble()))
                        }
                    }
                    lastX = x; lastY = y
                } else if (!multi) {
                    if (preview) absolute(event.x, event.y)
                    else send(JSONObject().put("type", "move")
                        .put("dx", ((event.x - lastX) * sensitivity).coerceIn(-2000f, 2000f).toDouble())
                        .put("dy", ((event.y - lastY) * sensitivity).coerceIn(-2000f, 2000f).toDouble()))
                    lastX = event.x; lastY = event.y
                }
            }
            MotionEvent.ACTION_POINTER_UP -> { twoFinger = null }
            MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                twoFinger = null
                handler.removeCallbacks(longPress)
                if (dragging) button("up")
                else if (active && !moved && event.actionMasked == MotionEvent.ACTION_UP) {
                    button("click", if (multi) "right" else "left")
                    performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY)
                }
                dragging = false; active = false
                parent?.requestDisallowInterceptTouchEvent(false)
                invalidate()
                if (event.actionMasked == MotionEvent.ACTION_UP) performClick()
            }
        }
        return true
    }
    override fun performClick(): Boolean { super.performClick(); return true }
    fun cancelGesture() {
        twoFinger = null
        handler.removeCallbacks(longPress)
        if (dragging) button("up")
        dragging=false;active=false;multi=false
        parent?.requestDisallowInterceptTouchEvent(false)
        invalidate()
    }
    override fun onDetachedFromWindow() {
        cancelGesture()
        super.onDetachedFromWindow()
    }
}
