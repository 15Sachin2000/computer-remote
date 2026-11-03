package dev.computerremote

import android.test.InstrumentationTestCase
import android.test.InstrumentationTestRunner
import android.util.Log
import org.json.JSONObject

@Suppress("DEPRECATION")
class PerformanceTests : InstrumentationTestCase() {
    fun testConnectionReuse() {
        val address = (instrumentation as InstrumentationTestRunner).arguments.getString("performanceAddress") ?: return
        val api = RemoteApi(address, RemoteApi.probe(address))
        val first = api.json("/health").getInt("connection_id")
        repeat(8) { assertEquals("Commands must reuse their TLS connection", first, api.json("/health").getInt("connection_id")) }
    }

    fun testCommandRoundTripLatency() {
        // Opt in with a demo fixture; never sends host input.
        val address = (instrumentation as InstrumentationTestRunner).arguments.getString("performanceAddress") ?: return
        val api = RemoteApi(address, RemoteApi.probe(address))
        api.token = api.json("/pair", JSONObject().put("code", "314159").put("device", "Performance fixture")).getString("token")
        val samples = mutableListOf<Double>()
        repeat(80) { i ->
            val start = System.nanoTime()
            api.json("/command", JSONObject().put("type", "scroll").put("dx", 0).put("dy", 1))
            if (i >= 5) samples.add((System.nanoTime() - start) / 1e6)
        }
        samples.sort()
        Log.i("ComputerRemotePerformance", "Command RTT ms median=${samples[samples.size / 2]} p95=${samples[(samples.size * .95).toInt()]}")
        api.json("/disconnect", JSONObject())
    }
}
