package dev.computerremote

import org.json.JSONObject
import java.util.ArrayDeque
import java.util.concurrent.Executors
import java.util.concurrent.RejectedExecutionException

/** One ordered sender; adjacent motion is combined while the network is busy.
 * Buttons, keys and other commands are barriers, so drag/release order is retained.
 */
class CommandQueue {
    private data class Pending(val session: Any, val command: JSONObject, val action: (JSONObject) -> Unit)
    private val pending = ArrayDeque<Pending>()
    private val executor = Executors.newSingleThreadExecutor()
    private var draining = false
    private var closed = false

    @Synchronized fun submit(session: Any, command: JSONObject, action: (JSONObject) -> Unit) {
        if (closed) throw RejectedExecutionException("Sender closed")
        val copy = JSONObject(command.toString())
        val previous = pending.peekLast()
        if (previous != null && previous.session === session && merge(previous.command, copy)) return
        if (pending.size >= 96) {
            val safety = copy.optString("type") == "release" ||
                (copy.optString("type") == "button" && copy.optString("state") == "up")
            if (!safety) throw RejectedExecutionException("Sender full")
            // Drop stale presses/work and release every button after the active
            // request finishes. Never replay a queued down after this release.
            pending.clear()
            copy.put("type", "release")
        }
        pending.addLast(Pending(session, copy, action))
        if (!draining) {
            draining = true
            executor.execute {
                while (true) {
                    val next = synchronized(this) {
                        if (pending.isEmpty()) { draining = false; null } else pending.removeFirst()
                    } ?: break
                    // A failed request must not strand later releases in the queue.
                    try { next.action(next.command) } catch (_: Exception) { }
                }
            }
        }
    }

    private fun merge(previous: JSONObject, next: JSONObject): Boolean {
        val kind = previous.optString("type")
        if (kind != next.optString("type")) return false
        if (kind == "absolute" && previous.optInt("display", 1) == next.optInt("display", 1)) {
            previous.put("x", next.getDouble("x")).put("y", next.getDouble("y")); return true
        }
        if (kind !in listOf("move", "scroll", "scroll_pixels")) return false
        val dx = previous.getDouble("dx") + next.getDouble("dx")
        val dy = previous.getDouble("dy") + next.getDouble("dy")
        val limit = if (kind == "scroll") 100 else 2000
        if (kotlin.math.abs(dx) > limit || kotlin.math.abs(dy) > limit) return false
        previous.put("dx", dx).put("dy", dy); return true
    }

    @Synchronized fun clear() { pending.clear() }
    @Synchronized fun shutdown() { closed = true; pending.clear(); executor.shutdown() }
}
