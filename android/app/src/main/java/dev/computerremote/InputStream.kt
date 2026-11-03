package dev.computerremote

import okhttp3.*
import org.json.JSONObject
import java.util.concurrent.TimeUnit

/** One ordered TLS connection. Never replay input after an ambiguous failure. */
class InputStream(private val api: RemoteApi, private val failure: (String)->Unit) : WebSocketListener() {
    private val client=OkHttpClient.Builder().sslSocketFactory(api.factory,api.streamTrust)
        .hostnameVerifier { _,_ -> true } // Exact certificate pin is enforced by streamTrust.
        .pingInterval(2,TimeUnit.SECONDS).readTimeout(0,TimeUnit.MILLISECONDS).build()
    private val connected=java.util.concurrent.CountDownLatch(1)
    @Volatile private var ready=false
    private var activated=false
    private var closed=false
    private var sequence=0L
    private data class Pending(val time: Long,val result: (JSONObject)->Unit)
    private val pending=mutableMapOf<Long,Pending>()
    private val socket=client.newWebSocket(Request.Builder().url("wss://${api.address}/input").build(),this)
    override fun onOpen(webSocket: WebSocket,response: Response) {
        webSocket.send(JSONObject().put("token",api.token).toString())
    }
    @Synchronized override fun onMessage(webSocket: WebSocket,text: String) {
        val result=JSONObject(text)
        if(result.optBoolean("ready")){ready=true;activated=true;connected.countDown();return}
        val waiting=pending.remove(result.optLong("id"))
        if(result.optInt("status")==403){fail(result.optString("error"));return}
        waiting?.result?.invoke(if(result.has("error"))result else result.optJSONObject("result")?:JSONObject())
    }
    @Synchronized fun send(command: JSONObject, result: (JSONObject)->Unit = {}): Boolean {
        if(closed && activated)throw IllegalStateException("Input connection ended. Reconnect.")
        if(!ready)return false
        val now=android.os.SystemClock.elapsedRealtime()
        if(pending.size>=64 || pending.values.any{now-it.time>5000} || socket.queueSize()>65536){
            fail("Input connection is too slow. Reconnect.");throw IllegalStateException("Input stalled")
        }
        val id=++sequence;pending[id]=Pending(now,result)
        if(!socket.send(JSONObject().put("id",id).put("command",command).toString())){
            fail("Input connection ended. Reconnect.");throw IllegalStateException("Input ended")
        }
        return true
    }
    @Synchronized override fun onFailure(webSocket: WebSocket,t: Throwable,response: Response?) {
        // Initial failure retains HTTP compatibility with older companions.
        connected.countDown()
        if(ready)fail("Input connection ended. Reconnect.")
    }
    @Synchronized override fun onClosed(webSocket: WebSocket,code: Int,reason: String) {
        connected.countDown()
        if(ready)fail("Input connection ended. Reconnect.")
    }
    fun awaitReady(){connected.await(3,TimeUnit.SECONDS);if(!ready)close()}
    private fun fail(message: String){if(!closed){close();failure(message)}}
    @Synchronized fun close(){closed=true;ready=false;pending.clear();socket.cancel();client.connectionPool.evictAll();client.dispatcher.executorService.shutdown()}
}
