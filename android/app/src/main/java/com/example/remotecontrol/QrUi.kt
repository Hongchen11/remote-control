package com.example.remotecontrol

/** Kind of message on the QR scan screen. */
enum class QrStatus { HINT, NOT_PAIRING, PERMISSION_DENIED, NO_CAMERA, CAMERA_FAILED, PREVIEW_FAILED }

/** Pure QR scan screen helpers. No Android framework, so JVM tests cover them. */
object QrUi {
    /** True when the message means the scanner cannot work, so it shows in the danger color. */
    fun isProblem(status: QrStatus): Boolean =
        status != QrStatus.HINT && status != QrStatus.NOT_PAIRING

    /** True when the scanner keeps looking for a code. */
    fun keepsScanning(status: QrStatus): Boolean =
        status == QrStatus.HINT || status == QrStatus.NOT_PAIRING
}
