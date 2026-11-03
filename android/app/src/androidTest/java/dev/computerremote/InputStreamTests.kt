package dev.computerremote

import android.test.AndroidTestCase
import org.json.JSONObject

/** Run with the isolated demo companion fixture on host port 18766. */
class InputStreamTests : AndroidTestCase() {
    fun testPinnedStreamAuthenticatesAndSendsInput() {
        val address="10.0.2.2:18766"
        val api=RemoteApi(address,RemoteApi.probe(address))
        api.token=api.json("/pair",JSONObject().put("code","314159").put("device","emulator-test")).getString("token")
        val errors=java.util.concurrent.CopyOnWriteArrayList<String>()
        try {
            api.openInput { errors.add(it) }
            assertTrue("Stream was not ready",api.stream(JSONObject().put("type","move").put("dx",1).put("dy",2)))
            assertTrue(api.stream(JSONObject().put("type","heartbeat").put("buttons",org.json.JSONArray())))
            Thread.sleep(200)
            assertTrue(errors.toString(),errors.isEmpty())
        } finally {api.closeInput();api.json("/disconnect",JSONObject())}
    }
}
