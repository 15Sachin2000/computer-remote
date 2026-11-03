package dev.computerremote

import android.test.AndroidTestCase
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.tls.HandshakeCertificates
import okhttp3.tls.HeldCertificate
import org.json.JSONObject
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/** Self-contained loopback TLS server; no host fixture or real desktop input. */
class InputStreamTests : AndroidTestCase() {
    private lateinit var server: MockWebServer
    private lateinit var api: RemoteApi
    override fun setUp() {
        super.setUp()
        val cert=HeldCertificate.Builder().addSubjectAlternativeName("localhost").build()
        val tls=HandshakeCertificates.Builder().heldCertificate(cert).build()
        server=MockWebServer();server.useHttps(tls.sslSocketFactory(),false);server.start()
        api=RemoteApi("localhost:${server.port}",RemoteApi.fingerprint(cert.certificate));api.token="test-token"
    }
    override fun tearDown(){api.closeInput();server.shutdown();super.tearDown()}
    private fun upgrade(command: (WebSocket,JSONObject)->Unit) {
        server.enqueue(MockResponse().withWebSocketUpgrade(object:WebSocketListener(){
            override fun onMessage(socket:WebSocket,text:String){
                val message=JSONObject(text)
                if(message.has("token")){
                    assertEquals("test-token",message.getString("token"));socket.send("{\"ready\":true}")
                }else command(socket,message)
            }
        }))
    }
    fun testPinnedStreamAuthenticatesAndSendsInput() {
        upgrade { socket,message->socket.send(JSONObject().put("id",message.getLong("id")).put("result",JSONObject()).toString()) }
        val errors=mutableListOf<String>();val ack=CountDownLatch(1)
        api.openInput(readyTimeoutMillis=10000) { errors.add(it) }
        assertTrue(api.stream(JSONObject().put("type","release")){ack.countDown()})
        assertTrue(ack.await(5,TimeUnit.SECONDS));assertTrue(errors.toString(),errors.isEmpty())
    }
    fun testMissingAckFailsWithoutAnotherTap() {
        upgrade { _,_-> }
        val failed=CountDownLatch(1)
        val stream=InputStream(api,{failed.countDown()},150)
        try {
            stream.awaitReady(10000);assertTrue(stream.send(JSONObject().put("type","release")))
            assertTrue("Watchdog waited for another command",failed.await(5,TimeUnit.SECONDS))
        }finally{stream.close()}
    }
    fun testSlowCommandCanTakeMoreThanFiveSeconds() {
        upgrade { socket,message->
            Thread.sleep(5200)
            socket.send(JSONObject().put("id",message.getLong("id")).put("result",JSONObject()).toString())
        }
        val errors=java.util.concurrent.CopyOnWriteArrayList<String>();val ack=CountDownLatch(1)
        api.openInput(readyTimeoutMillis=10000) { errors.add(it) }
        assertTrue(api.stream(JSONObject().put("type","release")){ack.countDown()})
        assertTrue(ack.await(12,TimeUnit.SECONDS));assertTrue(errors.toString(),errors.isEmpty())
    }
    fun testLegacyStatusFallbackObservesPermissionGrant() {
        server.enqueue(MockResponse().setResponseCode(404).setBody("{\"error\":\"Unknown endpoint\"}"))
        server.enqueue(MockResponse().setBody("{\"permissions\":{\"input\":false}}"))
        server.enqueue(MockResponse().setBody("{\"permissions\":{\"input\":true}}"))
        assertFalse(api.permissionStatus().getJSONObject("permissions").getBoolean("input"))
        assertTrue(api.permissionStatus().getJSONObject("permissions").getBoolean("input"))
        assertEquals("/status",server.takeRequest().path)
        assertEquals("/info",server.takeRequest().path)
        assertEquals("/info",server.takeRequest().path)
    }
    fun testCloseDuringHandshakeCannotPublishStaleStream() {
        val auth=CountDownLatch(1);val allowReady=CountDownLatch(1)
        server.enqueue(MockResponse().withWebSocketUpgrade(object:WebSocketListener(){
            override fun onMessage(socket:WebSocket,text:String){
                auth.countDown();allowReady.await(10,TimeUnit.SECONDS);socket.send("{\"ready\":true}")
            }
        }))
        val opener=Thread { api.openInput(readyTimeoutMillis=10000) {} };opener.start()
        assertTrue(auth.await(10,TimeUnit.SECONDS));api.closeInput();allowReady.countDown()
        opener.join(10000);assertFalse(opener.isAlive)
        assertFalse(api.stream(JSONObject().put("type","release")))
    }
    fun testFullWindowBackpressuresInsteadOfDisconnecting() {
        val allowAck=CountDownLatch(1);val sent=CountDownLatch(1)
        val errors=java.util.concurrent.CopyOnWriteArrayList<String>()
        upgrade { socket,message->
            allowAck.await(10,TimeUnit.SECONDS)
            socket.send(JSONObject().put("id",message.getLong("id")).put("result",JSONObject()).toString())
        }
        api.openInput(readyTimeoutMillis=10000) { errors.add(it) }
        repeat(64){assertTrue(api.stream(JSONObject().put("type","release")))}
        val sender=Thread { try{api.stream(JSONObject().put("type","release"));sent.countDown()}catch(e:Exception){errors.add(e.toString())} }
        sender.start()
        try {
            assertFalse(sent.await(100,TimeUnit.MILLISECONDS));assertTrue(errors.toString(),errors.isEmpty())
            allowAck.countDown();assertTrue(sent.await(5,TimeUnit.SECONDS));sender.join(5000)
        }finally{allowAck.countDown()}
        assertTrue(errors.toString(),errors.isEmpty())
    }

}
