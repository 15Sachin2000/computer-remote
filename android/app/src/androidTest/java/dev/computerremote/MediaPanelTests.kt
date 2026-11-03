package dev.computerremote
import android.test.InstrumentationTestCase
import android.view.View
import android.view.ViewGroup
import android.widget.Button

@Suppress("DEPRECATION")
class MediaPanelTests : InstrumentationTestCase() {
    fun testSeekAndBackAreVisibleAndDispatchDistinctActions() {
        val actions=mutableListOf<String>()
        instrumentation.runOnMainSync {
            val panel=MediaPanel(Ui(instrumentation.targetContext),"auto",{}, {actions.add(it)}, {actions.add("browser_back")}).create()
            fun find(view:View,label:String):View? {
                if(view.contentDescription?.toString()==label || (view is Button && view.text.toString()==label))return view
                if(view is ViewGroup)for(i in 0 until view.childCount){find(view.getChildAt(i),label)?.let{return it}}
                return null
            }
            find(panel,"Rewind 10 seconds")!!.performClick()
            find(panel,"Forward 10 seconds")!!.performClick()
            find(panel,"Computer Back")!!.performClick()
        }
        assertEquals(listOf("seek_backward","seek_forward","browser_back"),actions)
    }
}
