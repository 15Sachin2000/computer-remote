package dev.computerremote

import android.test.InstrumentationTestCase
import org.json.JSONObject
import java.util.Collections
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

@Suppress("DEPRECATION")
class CommandQueueTests : InstrumentationTestCase() {
    fun testSlowNetworkMergesMotionButKeepsDragAndReleaseOrder() {
        val queue = CommandQueue()
        val entered = CountDownLatch(1); val unblock = CountDownLatch(1); val done = CountDownLatch(1)
        val output = Collections.synchronizedList(mutableListOf<JSONObject>())
        val session = Any()
        try {
            queue.submit(session, JSONObject().put("type", "heartbeat")) { entered.countDown(); unblock.await(3, TimeUnit.SECONDS) }
            assertTrue(entered.await(2, TimeUnit.SECONDS))
            val record: (JSONObject) -> Unit = { output.add(JSONObject(it.toString())); Unit }
            repeat(300) { queue.submit(session, JSONObject().put("type", "move").put("dx", 1).put("dy", .5), record) }
            queue.submit(session, JSONObject().put("type", "button").put("state", "down"), record)
            repeat(40) { queue.submit(session, JSONObject().put("type", "scroll").put("dx", 0).put("dy", 1), record) }
            queue.submit(session, JSONObject().put("type", "button").put("state", "up")) { record(it); done.countDown() }
            unblock.countDown(); assertTrue(done.await(3, TimeUnit.SECONDS))
            assertEquals(4, output.size)
            assertEquals(300.0, output[0].getDouble("dx"))
            assertEquals(150.0, output[0].getDouble("dy"))
            assertEquals("down", output[1].getString("state"))
            assertEquals(40.0, output[2].getDouble("dy"))
            assertEquals("up", output[3].getString("state"))
        } finally { unblock.countDown(); queue.shutdown() }
    }

    fun testPreviewUsesLatestPositionAndClearDropsOldSessionWork() {
        val queue = CommandQueue()
        val entered = CountDownLatch(1); val unblock = CountDownLatch(1); val done = CountDownLatch(1)
        val output = Collections.synchronizedList(mutableListOf<JSONObject>())
        val session = Any()
        try {
            queue.submit(session, JSONObject().put("type", "heartbeat")) { entered.countDown(); unblock.await(3, TimeUnit.SECONDS) }
            assertTrue(entered.await(2, TimeUnit.SECONDS))
            queue.submit(session, JSONObject().put("type", "move").put("dx", 9).put("dy", 0)) { fail("Cleared session motion was sent") }
            queue.clear()
            repeat(100) { n -> queue.submit(session, JSONObject().put("type", "absolute").put("display", 1).put("x", n / 100.0).put("y", .5)) { output.add(it) } }
            queue.submit(session, JSONObject().put("type", "release")) { done.countDown() }
            unblock.countDown(); assertTrue(done.await(3, TimeUnit.SECONDS))
            assertEquals(1, output.size); assertEquals(.99, output[0].getDouble("x"), .0001)
        } finally { unblock.countDown(); queue.shutdown() }
    }
    fun testReleaseSurvivesSaturatedSenderWithoutReplayingQueuedPresses() {
        val queue = CommandQueue(); val session=Any()
        val entered=CountDownLatch(1);val unblock=CountDownLatch(1);val released=CountDownLatch(1)
        val output=Collections.synchronizedList(mutableListOf<String>())
        try {
            queue.submit(session,JSONObject().put("type","heartbeat")){entered.countDown();unblock.await(3,TimeUnit.SECONDS)}
            assertTrue(entered.await(2,TimeUnit.SECONDS))
            repeat(96){queue.submit(session,JSONObject().put("type","button").put("state","down")){output.add("down")}}
            queue.submit(session,JSONObject().put("type","release")){output.add("release");released.countDown()}
            unblock.countDown();assertTrue(released.await(3,TimeUnit.SECONDS))
            assertEquals(listOf("release"),output.toList())
        }finally{unblock.countDown();queue.shutdown()}
    }

}
