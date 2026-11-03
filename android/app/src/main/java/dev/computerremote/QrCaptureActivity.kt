package dev.computerremote

import com.journeyapps.barcodescanner.CaptureActivity
import com.journeyapps.barcodescanner.ScanOptions

/** Own activity removes ZXing's landscape-only manifest default. */
class QrCaptureActivity : CaptureActivity() {
    companion object {
        fun options() = ScanOptions().apply {
            setCaptureActivity(QrCaptureActivity::class.java)
            setDesiredBarcodeFormats(ScanOptions.QR_CODE)
            setPrompt("Scan the Computer Remote QR code on your computer")
            setBeepEnabled(false)
            setOrientationLocked(false)
        }
    }
}
