package dev.computerremote

import org.json.JSONObject
import java.net.URL
import java.security.MessageDigest
import java.security.SecureRandom
import java.security.cert.CertificateException
import java.security.cert.X509Certificate
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.SSLContext
import javax.net.ssl.X509TrustManager

class RemoteFailure(val status:Int,message:String):IllegalStateException(message)

/** Self-signed TLS uses a user-verified certificate pin, never a global trust override. */
class RemoteApi(val address: String, private val pin: String) {
    @Volatile var token = ""
    internal val streamTrust = object : X509TrustManager {
        override fun getAcceptedIssuers(): Array<X509Certificate> = emptyArray()
        override fun checkClientTrusted(chain: Array<X509Certificate>, type: String) = throw CertificateException("Not a server")
        override fun checkServerTrusted(chain: Array<X509Certificate>, type: String) {
            if(chain.isEmpty()) throw CertificateException("Missing certificate")
            chain[0].checkValidity()
            if(fingerprint(chain[0])!=pin) throw CertificateException("Desktop certificate changed. Pair again.")
        }
    }
    internal val factory = SSLContext.getInstance("TLS").apply {
        init(null,arrayOf(streamTrust),SecureRandom())
    }.socketFactory
    private val streamLock=Any()
    private var streamEpoch=0
    @Volatile private var inputStream: InputStream? = null
    @Volatile private var legacyStatus=false
    fun openInput(readyTimeoutMillis: Long = 3000, onFailure: (String)->Unit) {
        val epoch=synchronized(streamLock){++streamEpoch}
        val candidate=InputStream(this,onFailure).also { it.awaitReady(readyTimeoutMillis) }
        val previous=synchronized(streamLock){
            if(epoch!=streamEpoch){candidate.close();return}
            val old=inputStream;inputStream=candidate;old
        }
        previous?.close()
    }
    fun stream(command: JSONObject, result: (JSONObject)->Unit = {}): Boolean = inputStream?.send(command,result) ?: false
    fun closeInput() {
        val old=synchronized(streamLock){++streamEpoch;val old=inputStream;inputStream=null;old}
        old?.close()
    }
    fun permissionStatus(): JSONObject {
        if(legacyStatus)return json("/info")
        return try { json("/status") } catch(error: RemoteFailure) {
            if(error.status!=404)throw error
            legacyStatus=true
            json("/info")
        }
    }

    private val verifier = javax.net.ssl.HostnameVerifier { _: String?, _: javax.net.ssl.SSLSession? -> true }

    fun bytes(path: String, body: JSONObject? = null): ByteArray {
        val connection = URL("https://$address$path").openConnection() as HttpsURLConnection
        connection.sslSocketFactory = factory
        // Identity is verified by the exact SHA-256 certificate pin above, not DNS.
        connection.hostnameVerifier = verifier
        connection.connectTimeout = 3500
        connection.readTimeout = 5000
        connection.setRequestProperty("Accept", "application/json, image/jpeg")
        if (token.isNotEmpty()) connection.setRequestProperty("Authorization", "Bearer $token")
        var reusable = false
        try {
            if (body != null) {
                connection.requestMethod = "POST"
                connection.doOutput = true
                connection.setRequestProperty("Content-Type", "application/json")
                connection.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
            }
            val status = connection.responseCode
            val payload = (if (status in 200..299) connection.inputStream else connection.errorStream)
                ?.use { it.readBytes() } ?: byteArrayOf()
            reusable = true // Fully consumed and closed response can return to the TLS pool.
            if (status !in 200..299) {
                val message = runCatching { JSONObject(String(payload)).getString("error") }
                    .getOrDefault("Connection failed ($status)")
                throw RemoteFailure(status,message)
            }
            return payload
        } finally { if (!reusable) connection.disconnect() }
    }

    fun json(path: String, body: JSONObject? = null) = JSONObject(String(bytes(path, body), Charsets.UTF_8))

    companion object {
        fun normalizeAddress(raw: String): String {
            val address = raw.trim().removePrefix("https://").trimEnd('/')
            require(address.matches(Regex("[a-zA-Z0-9.-]+(?::[0-9]{1,5})?"))) { "Enter a computer IP address, such as 192.168.1.20:8765" }
            val result = if (':' in address) address else "$address:8765"
            require(result.substringAfterLast(':').toInt() in 1..65535) { "Invalid port" }
            return result
        }

        fun fingerprint(cert: X509Certificate): String = MessageDigest.getInstance("SHA-256")
            .digest(cert.encoded).joinToString("") { "%02X".format(it) }

        private fun context(check: (X509Certificate) -> Unit): SSLContext = SSLContext.getInstance("TLS").apply {
            init(null, arrayOf(object : X509TrustManager {
                override fun getAcceptedIssuers(): Array<X509Certificate> = emptyArray()
                override fun checkClientTrusted(chain: Array<X509Certificate>, authType: String) = throw CertificateException("Not a server")
                override fun checkServerTrusted(chain: Array<X509Certificate>, authType: String) {
                    if (chain.isEmpty()) throw CertificateException("Missing certificate")
                    chain[0].checkValidity()
                    check(chain[0])
                }
            }), SecureRandom())
        }

        /** Probe only the TLS handshake; no code, token, HTTP request or personal data is sent. */
        fun probe(address: String): String {
            var result = ""
            val factory = context { result = fingerprint(it) }.socketFactory
            val host = address.substringBefore(':')
            val port = address.substringAfter(':').toInt()
            val raw = java.net.Socket()
            try {
                raw.connect(java.net.InetSocketAddress(host, port), 3500)
                (factory.createSocket(raw, host, port, true) as javax.net.ssl.SSLSocket).use {
                    it.soTimeout = 3500
                    it.startHandshake()
                }
            } finally { raw.close() }
            return result
        }
    }
}
