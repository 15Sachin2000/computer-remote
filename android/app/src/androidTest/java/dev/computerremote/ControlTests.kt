package dev.computerremote

import android.graphics.Bitmap
import android.graphics.Canvas
import android.test.InstrumentationTestCase
import android.view.MotionEvent
import org.json.JSONObject

@Suppress("DEPRECATION")
class ControlTests : InstrumentationTestCase() {
    fun testScannerUsesPhoneOrientationInsteadOfLibraryLandscapeDefault() {
        val context = instrumentation.targetContext
        val intent = com.journeyapps.barcodescanner.ScanContract().createIntent(context, QrCaptureActivity.options())
        val info = context.packageManager.getActivityInfo(intent.component!!, 0)
        assertEquals(QrCaptureActivity::class.java.name, info.name)
        assertEquals(android.content.pm.ActivityInfo.SCREEN_ORIENTATION_FULL_USER, info.screenOrientation)
        assertFalse(intent.getBooleanExtra("SCAN_ORIENTATION_LOCKED", true))
    }
    fun testAddressesRejectPathsAndCredentials() {
        assertEquals("192.168.1.4:8765", RemoteApi.normalizeAddress("192.168.1.4"))
        assertEquals("10.0.2.2:9999", RemoteApi.normalizeAddress("https://10.0.2.2:9999/"))
        for (address in listOf("user:pass@host", "host/path", "host:99999", "http://host")) {
            var rejected = false
            try { RemoteApi.normalizeAddress(address) } catch (_: IllegalArgumentException) { rejected = true }
            assertTrue("Invalid address accepted: $address", rejected)
        }
    }

    fun testQrPayloadRequiresLocalPairingSchemeAndValidatedFields() {
        val pin = "a1".repeat(32).uppercase()
        val parsed = PairingQr.parse("computerremote://pair?host=192.168.1.12%3A8765&code=314159&fingerprint=$pin")
        assertEquals("192.168.1.12:8765", parsed.address)
        assertEquals("314159", parsed.code)
        assertEquals(pin, parsed.fingerprint)
        assertEquals(parsed, PairingQr.parse("sofaremote://pair?host=192.168.1.12%3A8765&code=314159&fingerprint=$pin"))
        for (value in listOf(
            "https://pair?host=192.168.1.12:8765&code=314159&fingerprint=$pin",
            "computerremote://pair?host=192.168.1.12&code=31415&fingerprint=$pin",
            "computerremote://pair?host=192.168.1.12&code=314159&fingerprint=bad",
            "computerremote://other?host=192.168.1.12&code=314159&fingerprint=$pin",
            "computerremote://pair?host=attacker.example/path&code=314159&fingerprint=$pin"
        )) {
            var rejected = false
            try { PairingQr.parse(value) } catch (_: IllegalArgumentException) { rejected = true }
            assertTrue("Unsafe QR payload accepted: $value", rejected)
        }
    }

    fun testTrackpadTapClicksWithoutHoldingButton() {
        instrumentation.runOnMainSync {
            val events = mutableListOf<JSONObject>()
            val surface = ControlSurface(instrumentation.targetContext, false) { events.add(it) }
            touch(surface, MotionEvent.ACTION_DOWN, 100f, 100f)
            touch(surface, MotionEvent.ACTION_UP, 100f, 100f)
            assertEquals(1, events.size)
            assertEquals("click", events[0].getString("state"))
        }
    }

    fun testPreviewMapsLetterboxedImageAndReleasesOnCancel() {
        instrumentation.runOnMainSync {
            val events = mutableListOf<JSONObject>()
            val surface = ControlSurface(instrumentation.targetContext, true) { events.add(it) }
            surface.displayId = 2
            surface.bitmap = Bitmap.createBitmap(200, 100, Bitmap.Config.ARGB_8888)
            surface.layout(0, 0, 400, 400)
            surface.draw(Canvas(Bitmap.createBitmap(400, 400, Bitmap.Config.ARGB_8888)))
            assertFalse(surface.onTouchEvent(MotionEvent.obtain(0, 0, MotionEvent.ACTION_DOWN, 50f, 50f, 0)))
            assertEquals(0, events.size)
            touch(surface, MotionEvent.ACTION_DOWN, 200f, 200f)
            assertEquals(0.5, events[0].getDouble("x"), 0.001)
            assertEquals(0.5, events[0].getDouble("y"), 0.001)
            assertEquals(2, events[0].getInt("display"))
            assertEquals("down", events[1].getString("state"))
            touch(surface, MotionEvent.ACTION_CANCEL, 200f, 200f)
            assertEquals("up", events.last().getString("state"))
        }
    }

    fun testTrackpadMovementIsRelativeAndScaled() {
        instrumentation.runOnMainSync {
            val events = mutableListOf<JSONObject>()
            val surface = ControlSurface(instrumentation.targetContext, false) { events.add(it) }
            surface.sensitivity = 2f
            touch(surface, MotionEvent.ACTION_DOWN, 100f, 100f)
            touch(surface, MotionEvent.ACTION_MOVE, 150f, 120f)
            touch(surface, MotionEvent.ACTION_UP, 150f, 120f)
            assertEquals("move", events[0].getString("type"))
            assertEquals(100.0, events[0].getDouble("dx"))
            assertEquals(40.0, events[0].getDouble("dy"))
            assertFalse(events.any { it.optString("state") == "click" })
        }
    }

    fun testMovingOnlySecondFingerScrollsWithoutRightClick() {
        instrumentation.runOnMainSync {
            val events = mutableListOf<JSONObject>()
            val surface = ControlSurface(instrumentation.targetContext, false) { events.add(it) }
            touch(surface, MotionEvent.ACTION_DOWN, 100f, 100f)
            val properties = Array(2) { i -> MotionEvent.PointerProperties().apply { id = i; toolType = MotionEvent.TOOL_TYPE_FINGER } }
            fun two(action: Int, secondY: Float) {
                val coords = arrayOf(MotionEvent.PointerCoords().apply { x = 100f; y = 100f; pressure = 1f; size = 1f },
                    MotionEvent.PointerCoords().apply { x = 200f; y = secondY; pressure = 1f; size = 1f })
                val event = MotionEvent.obtain(0, 100, action, 2, properties, coords, 0, 0, 1f, 1f, 0, 0, 0, 0)
                surface.onTouchEvent(event); event.recycle()
            }
            two(MotionEvent.ACTION_POINTER_DOWN or (1 shl MotionEvent.ACTION_POINTER_INDEX_SHIFT), 100f)
            two(MotionEvent.ACTION_MOVE, 100f + 40f * surface.resources.displayMetrics.density)
            two(MotionEvent.ACTION_POINTER_UP or (1 shl MotionEvent.ACTION_POINTER_INDEX_SHIFT), 500f)
            touch(surface, MotionEvent.ACTION_UP, 100f, 100f)
            assertTrue("A 20 dp scroll must deliver at least 40 fine pixels", events.filter { it.optString("type") == "scroll_pixels" }.sumOf { it.getInt("dy") } >= 40)
            assertFalse(events.any { it.optString("state") == "click" })
        }
    }

    fun testCancelledGestureCannotPressAfterAppPauses() {
        val events=java.util.Collections.synchronizedList(mutableListOf<JSONObject>())
        instrumentation.runOnMainSync {
            val surface=ControlSurface(instrumentation.targetContext,false){events.add(it)}
            touch(surface,MotionEvent.ACTION_DOWN,100f,100f)
            surface.cancelGesture()
        }
        Thread.sleep(550)
        assertTrue("A delayed press survived cancellation",events.isEmpty())
    }

    fun testTrackpadPinchSendsZoomWithoutScrollOrClick() {
        instrumentation.runOnMainSync {
            val events = mutableListOf<JSONObject>()
            val surface = ControlSurface(instrumentation.targetContext, false) { events.add(it) }
            val d = surface.resources.displayMetrics.density
            touch(surface, MotionEvent.ACTION_DOWN, 100*d, 100*d)
            val properties = Array(2) { i -> MotionEvent.PointerProperties().apply { id=i; toolType=MotionEvent.TOOL_TYPE_FINGER } }
            fun two(action: Int, left: Float, right: Float) {
                val coords = arrayOf(left,right).map { value -> MotionEvent.PointerCoords().apply { x=value*d;y=100*d;pressure=1f;size=1f } }.toTypedArray()
                val event=MotionEvent.obtain(0,100,action,2,properties,coords,0,0,1f,1f,0,0,0,0)
                surface.onTouchEvent(event);event.recycle()
            }
            two(MotionEvent.ACTION_POINTER_DOWN or (1 shl MotionEvent.ACTION_POINTER_INDEX_SHIFT),100f,200f)
            two(MotionEvent.ACTION_MOVE,80f,220f)
            two(MotionEvent.ACTION_POINTER_UP or (1 shl MotionEvent.ACTION_POINTER_INDEX_SHIFT),80f,220f)
            touch(surface, MotionEvent.ACTION_UP,80*d,100*d)
            assertTrue(events.any { it.optString("key")=="zoom_in" })
            assertFalse(events.any { it.optString("type") in listOf("scroll_pixels","button") })
        }
    }

    private fun touch(surface: ControlSurface, action: Int, x: Float, y: Float) {
        val event = MotionEvent.obtain(0, 100, action, x, y, 0)
        surface.onTouchEvent(event)
        event.recycle()
    }
}
