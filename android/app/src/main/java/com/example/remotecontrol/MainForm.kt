package com.example.remotecontrol

/** First bad field for Connect, in screen order. */
enum class MainError { NONE, HOST, PORT, CODE, HOST_ID }

/** How a saved laptop row shows its place. */
enum class PlaceKind { TAILSCALE, HOST_PORT, HOST_ID }

/** Pure form checks for the main screen. No Android framework, so JVM tests cover it. */
object MainForm {
    const val CODE_MIN = 6
    const val CODE_MAX = 64

    /** Pairing code or token length is in range. */
    fun codeOk(code: String): Boolean = code.trim().length in CODE_MIN..CODE_MAX

    /** Host id is 16 hex characters, with or without dashes. */
    fun hostIdOk(hostId: String): Boolean {
        val id = hostId.trim().replace("-", "")
        return id.length == 16 && id.all { it in "0123456789abcdefABCDEF" }
    }

    /** UDP port is in range. */
    fun portOk(port: Int): Boolean = port in 1..65535

    /** First bad field for Connect: host, port, code, host id, else NONE. */
    fun connectError(host: String, port: Int, code: String, hostId: String): MainError = when {
        host.trim().isEmpty() -> MainError.HOST
        !portOk(port) -> MainError.PORT
        !codeOk(code) -> MainError.CODE
        !hostIdOk(hostId) -> MainError.HOST_ID
        else -> MainError.NONE
    }

    /** Which place line a saved laptop row shows. */
    fun savedPlace(saved: Saved): PlaceKind = when {
        saved.tailscale.isNotBlank() -> PlaceKind.TAILSCALE
        saved.host.isNotBlank() -> PlaceKind.HOST_PORT
        else -> PlaceKind.HOST_ID
    }
}
