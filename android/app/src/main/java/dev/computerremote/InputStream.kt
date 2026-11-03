package dev.computerremote

import okhttp3.*
import org.json.JSONObject
import java.util.concurrent.TimeUnit

/** One ordered TLS connection. Never replay input after an ambiguous failure. */
class InputStream(private val api: RemoteApi, private val failure: (String)->Unit, private val ackTimeoutMillis: Long = 30000) : WebSocketListener() {
    private val client=OkHttpClient.Builder().sslSocketFactory(api.factory,api.streamTrust)
        .hostnameVerifier { _,_ -> true } // Exact certificate pin is enforced by streamTrust.
        .pingInterval(20,TimeUnit.SECONDS).readTimeout(0,TimeUnit.MILLISECONDS).build()
    private val connected=java.util.concurrent.CountDownLatch(1)
    @Volatile private var ready=false
    private var activated=false
    private var closed=false
    private var sequence=0L
    private val slots=java.util.concurrent.Semaphore(64)
    private data class Pending(val result: (JSONObject)->Unit)
    private var lastProgress=0L
    private val watchdog=java.util.concurrent.Executors.newSingleThreadScheduledExecutor()
    private val pending=mutableMapOf<Long,Pending>()
    private val socket=client.newWebSocket(Request.Builder().url("wss://${api.address}/input").build(),this)
    init {
        val tick=minOf(250L,maxOf(10L,ackTimeoutMillis/4))
        watchdog.scheduleAtFixedRate({checkProgress()},tick,tick,TimeUnit.MILLISECONDS)
    }
    @Synchronized private fun checkProgress(){
        if(ready && pending.isNotEmpty() && android.os.SystemClock.elapsedRealtime()-lastProgress>ackTimeoutMillis)
            fail("Input connection stopped responding. Reconnect.")
    }
    override fun onOpen(webSocket: WebSocket,response: Response) {
        webSocket.send(JSONObject().put("token",api.token).toString())
    }
    @Synchronized override fun onMessage(webSocket: WebSocket,text: String) {
        if(closed)return
        val result=JSONObject(text)
        if(result.optBoolean("ready")){ready=true;activated=true;connected.countDown();return}
        lastProgress=android.os.SystemClock.elapsedRealtime()
        val waiting=pending.remove(result.optLong("id"))
        if(waiting!=null)slots.release()
        if(result.optInt("status")==403){fail(result.optString("error"));return}
        waiting?.result?.invoke(if(result.has("error"))result else result.optJSONObject("result")?:JSONObject())
    }
    fun send(command: JSONObject, result: (JSONObject)->Unit = {}): Boolean {
        synchronized(this){
            if(closed && activated)throw IllegalStateException("Input connection ended. Reconnect.")
            if(!ready)return false
        }
        // Wait on the sender worker, not the UI or WebSocket listener. The
        // command queue can keep coalescing motion while a slow action runs.
        if(!slots.tryAcquire(ackTimeoutMillis+1000,TimeUnit.MILLISECONDS))
            throw IllegalStateException("Input connection stopped responding")
        synchronized(this){
            if(closed){slots.release();throw IllegalStateException("Input connection ended. Reconnect.")}
            val now=android.os.SystemClock.elapsedRealtime()
            if(pending.isEmpty())lastProgress=now
            val id=++sequence;pending[id]=Pending(result)
            if(!socket.send(JSONObject().put("id",id).put("command",command).toString())){
                fail("Input connection ended. Reconnect.");throw IllegalStateException("Input ended")
            }
            return true
        }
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
    fun awaitReady(timeoutMillis: Long = 3000){connected.await(timeoutMillis,TimeUnit.MILLISECONDS);if(!ready)close()}
    private fun fail(message: String){if(!closed){close();failure(message)}}
    @Synchronized fun close(){closed=true;ready=false;slots.release(pending.size);pending.clear();watchdog.shutdownNow();socket.cancel();client.connectionPool.evictAll();client.dispatcher.executorService.shutdown()}
}
