package dev.sofaremote

import android.net.Uri

data class PairingDetails(val address: String, val code: String, val fingerprint: String)

object PairingQr {
    fun parse(raw: String): PairingDetails {
        val uri = Uri.parse(raw)
        require(uri.scheme == "sofaremote" && uri.host == "pair" && uri.userInfo == null && uri.port == -1) {
            "This isn't a Computer Remote pairing code."
        }
        val address = RemoteApi.normalizeAddress(uri.getQueryParameter("host") ?: "")
        val code = uri.getQueryParameter("code") ?: ""
        val fingerprint = (uri.getQueryParameter("fingerprint") ?: "").uppercase()
        require(code.matches(Regex("[0-9]{6}"))) { "The pairing QR code has an invalid code." }
        require(fingerprint.matches(Regex("[0-9A-F]{64}"))) { "The pairing QR code has an invalid fingerprint." }
        return PairingDetails(address, code, fingerprint)
    }
}
