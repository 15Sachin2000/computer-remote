package dev.computerremote

import org.json.JSONObject
import kotlin.math.abs
import kotlin.math.hypot
import kotlin.math.ln

/** Coordinates are density-independent pixels, matching the browser trackpad. */
class TwoFingerGesture(private val initialSpan: Float, private var x: Float, private var y: Float) {
    private var zoomSpan = initialSpan.coerceAtLeast(1f)
    private var mode: String? = null
    val recognized: Boolean get() = mode != null
    fun move(span: Float, nextX: Float, nextY: Float): List<JSONObject> {
        val distance = span.coerceAtLeast(1f)
        val translation = hypot(nextX - x, nextY - y)
        val spread = abs(distance - initialSpan)
        if (mode == null) {
            mode = when {
                spread >= 12 && spread > translation * 1.5f -> "zoom"
                translation >= 8 && translation > spread * .75f -> "scroll"
                else -> return emptyList()
            }
        }
        if (mode == "zoom") {
            val steps = (ln(distance / zoomSpan) / ln(1.15)).toInt()
            if (steps != 0) zoomSpan = distance
            return List(abs(steps).coerceAtMost(4)) {
                JSONObject().put("type", "key").put("key", if (steps > 0) "zoom_in" else "zoom_out")
            }
        }
        val dx = nextX - x; val dy = nextY - y
        x = nextX; y = nextY
        return if (dx == 0f && dy == 0f) emptyList() else listOf(
            JSONObject().put("type", "scroll_pixels").put("dx", dx.toDouble()).put("dy", dy.toDouble()))
    }
}
