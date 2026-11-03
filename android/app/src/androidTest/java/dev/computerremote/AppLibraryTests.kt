package dev.computerremote
import android.test.InstrumentationTestCase
import org.json.JSONArray
import org.json.JSONObject

@Suppress("DEPRECATION")
class AppLibraryTests:InstrumentationTestCase(){
    fun testSearchAndOpenUseDiscoveredAppId(){
        val opened=mutableListOf<String>()
        instrumentation.runOnMainSync{
            val panel=AppLibraryPanel(Ui(instrumentation.targetContext),{opened.add(it)},{})
            panel.showApps(JSONArray().put(JSONObject().put("id","a".repeat(32)).put("name","Calculator"))
                .put(JSONObject().put("id","b".repeat(32)).put("name","Notes")))
            panel.search.setText("calc")
            assertEquals(1,panel.list.adapter.count)
            panel.list.performItemClick(null,0,0)
        }
        assertEquals(listOf("a".repeat(32)),opened)
    }
}
