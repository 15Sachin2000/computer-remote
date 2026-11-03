package dev.computerremote
import android.test.InstrumentationTestCase
import org.json.JSONObject

@Suppress("DEPRECATION")
class FrameInputTests : InstrumentationTestCase() {
    fun testMotionTotalsButtonsAndClear() {
        val events = mutableListOf<JSONObject>()
        instrumentation.runOnMainSync {
            val input = FrameInput { events.add(it) }
            repeat(20) { input.offer(JSONObject().put("type","scroll_pixels").put("dx",.25).put("dy",.5)) }
            assertEquals("First motion must not wait for vsync",1,events.size)
            assertEquals(.25,events[0].getDouble("dx"))
            input.offer(JSONObject().put("type","button").put("state","up"))
            assertEquals(3,events.size)
            assertEquals(4.75,events[1].getDouble("dx"));assertEquals(9.5,events[1].getDouble("dy"))
            assertEquals("up",events[2].getString("state"))
            input.offer(JSONObject().put("type","move").put("dx",5).put("dy",0))
            input.offer(JSONObject().put("type","move").put("dx",6).put("dy",0))
            input.clear();input.flush()
            assertEquals(4,events.size)
        }
    }
    fun testAbsoluteKeepsLatestAndDoesNotCrossDisplays() {
        val events = mutableListOf<JSONObject>()
        instrumentation.runOnMainSync {
            val input = FrameInput { events.add(it) }
            repeat(5) { input.offer(JSONObject().put("type","absolute").put("display",1).put("x",it*.1).put("y",.5)) }
            input.offer(JSONObject().put("type","absolute").put("display",2).put("x",.7).put("y",.5))
            input.flush();input.clear()
            assertEquals(3,events.size);assertEquals(.4,events[1].getDouble("x"),.001)
            assertEquals(2,events[2].getInt("display"))
        }
    }
    fun testVsyncDeliversPendingMotionAndClearCancelsLaterDelivery() {
        val events=java.util.Collections.synchronizedList(mutableListOf<JSONObject>())
        val delivered=java.util.concurrent.CountDownLatch(1)
        instrumentation.runOnMainSync {
            val input=FrameInput{events.add(it);if(events.size==2)delivered.countDown()}
            input.offer(JSONObject().put("type","move").put("dx",1).put("dy",0))
            input.offer(JSONObject().put("type","move").put("dx",2).put("dy",0))
        }
        assertTrue("Vsync never delivered pending movement",delivered.await(2,java.util.concurrent.TimeUnit.SECONDS))
        assertEquals(2.0,events[1].getDouble("dx"))
        instrumentation.runOnMainSync {
            val input=FrameInput{events.add(it)}
            input.offer(JSONObject().put("type","move").put("dx",3).put("dy",0))
            input.offer(JSONObject().put("type","move").put("dx",4).put("dy",0))
            input.clear()
        }
        Thread.sleep(100)
        assertEquals("Cancelled movement arrived after clear",3,events.size)
    }

}
