package dev.computerremote

import android.test.InstrumentationTestCase

@Suppress("DEPRECATION")
class LiveTypingTests : InstrumentationTestCase() {
    fun testAppendBackspaceAutocorrectAndMiddleEdit() {
        val append = LiveTyping.edit("hel", "hello")!!
        assertEquals("lo", append.getString("text")); assertEquals(0, append.getInt("delete"))
        val erase = LiveTyping.edit("hello", "hell")!!
        assertEquals(1, erase.getInt("delete")); assertEquals("", erase.getString("text"))
        val corrected = LiveTyping.edit("teh", "the ")!!
        assertEquals(2, corrected.getInt("delete")); assertEquals("he ", corrected.getString("text"))
        val middle = LiveTyping.edit("cat!", "cot!")!!
        assertEquals(2, middle.getInt("left")); assertEquals(2, middle.getInt("right"))
        assertEquals(1, middle.getInt("delete")); assertEquals("o", middle.getString("text"))
        assertNull(LiveTyping.edit("same", "same"))
    }
    fun testEditorSendsImmediatelyAndClearDoesNotEraseComputer() {
        val events = mutableListOf<org.json.JSONObject>()
        instrumentation.runOnMainSync {
            val field = android.widget.EditText(instrumentation.targetContext)
            val editor = LiveTypingEditor(field) { events.add(it) }
            field.setText("hi")
            editor.clear()
            editor.live = false
            field.setText("manual")
        }
        assertEquals(1, events.size)
        assertEquals("hi", events[0].getString("text"))
    }
    fun testPhoneEnterSendsMessageThenClearsField() {
        val events = mutableListOf<org.json.JSONObject>()
        lateinit var field: android.widget.EditText
        instrumentation.runOnMainSync {
            field = android.widget.EditText(instrumentation.targetContext)
            LiveTypingEditor(field) { events.add(it) }
            field.setText("hello")
            field.append("\n")
            field.append("again")
        }
        assertEquals(listOf("hello", "\n", "again"), events.map { it.getString("text") })
        assertEquals(0, events[2].getInt("delete"))
        assertEquals("again", field.text.toString())
        assertFalse(LiveTyping.submits("a", "a\nb"))
        assertFalse(LiveTyping.submits("", "x"))
    }
    fun testSurrogatePairIsOneBackspace() {
        assertEquals(1, LiveTyping.edit("hi😀", "hi")!!.getInt("delete"))
    }
}
