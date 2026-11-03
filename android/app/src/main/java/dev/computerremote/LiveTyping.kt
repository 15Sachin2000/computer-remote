package dev.computerremote

import android.text.Editable
import android.text.InputFilter
import android.text.TextWatcher
import android.widget.EditText
import org.json.JSONObject

/** Translate local edits, including IME corrections, assuming remote caret at buffer end. */
object LiveTyping {
    fun edit(before: String, after: String): JSONObject? {
        if (before == after) return null
        val old = before.codePoints().toArray(); val new = after.codePoints().toArray()
        var prefix = 0
        while (prefix < old.size && prefix < new.size && old[prefix] == new[prefix]) prefix++
        var suffix = 0
        while (suffix < old.size - prefix && suffix < new.size - prefix && old[old.size - 1 - suffix] == new[new.size - 1 - suffix]) suffix++
        return JSONObject().put("type", "text_edit").put("left", suffix)
            .put("delete", old.size - prefix - suffix)
            .put("text", String(new, prefix, new.size - prefix - suffix)).put("right", suffix)
    }

    /** The phone keyboard's Enter at the end of the text sends the message on the computer. */
    fun submits(before: String, after: String): Boolean =
        after.length == before.length + 1 && after.endsWith("\n") && after.startsWith(before)
}

class LiveTypingEditor(private val field: EditText, private val send: (JSONObject) -> Unit) {
    var live = true
    private var muted = false
    private var previous = ""
    init {
        field.filters = arrayOf(InputFilter.LengthFilter(4096))
        field.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) { }
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) { }
            override fun afterTextChanged(value: Editable?) {
                val next = value.toString()
                if (live && !muted) {
                    LiveTyping.edit(previous, next)?.let(send)
                    // The message is already on the computer; start the next one from an empty field.
                    if (LiveTyping.submits(previous, next)) { clear(); return }
                }
                previous = next
            }
        })
    }
    fun clear() {
        muted = true
        try { field.text.clear(); previous = "" } finally { muted = false }
    }
}
