package dev.computerremote

import android.test.InstrumentationTestCase

class PinchTests : InstrumentationTestCase() {
    fun testPinchZoomAndParallelScrollRemainDistinct() {
        val pinch = TwoFingerGesture(100f, 150f, 100f)
        assertEquals("zoom_in", pinch.move(140f, 150f, 100f).first().getString("key"))
        assertEquals("zoom_out", pinch.move(80f, 150f, 100f).first().getString("key"))
        val scroll = TwoFingerGesture(100f, 150f, 100f)
        val result = scroll.move(100f, 150f, 120f).single()
        assertEquals("scroll_pixels", result.getString("type"))
        assertEquals(20.0, result.getDouble("dy"))
        assertTrue(scroll.move(105f, 150f, 120f).isEmpty())
    }
    fun testJitterDoesNotZoomOrScrollAndZoomWorkIsBounded() {
        val gesture = TwoFingerGesture(100f, 150f, 100f)
        assertTrue(gesture.move(103f, 151f, 101f).isEmpty())
        assertTrue(gesture.move(2000f, 150f, 100f).size <= 4)
    }
}
