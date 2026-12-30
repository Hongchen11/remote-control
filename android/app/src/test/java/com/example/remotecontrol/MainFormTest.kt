package com.example.remotecontrol

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** JVM tests for the main screen form checks. No Android framework. */
class MainFormTest {
    @Test
    fun codeLengthIsInRange() {
        assertFalse(MainForm.codeOk(""))
        assertFalse(MainForm.codeOk("12345"))
        assertTrue(MainForm.codeOk("123456"))
        assertTrue(MainForm.codeOk("  abcdef  "))
        assertTrue(MainForm.codeOk("a".repeat(64)))
        assertFalse(MainForm.codeOk("a".repeat(65)))
    }

    @Test
    fun hostIdNeeds16HexCharacters() {
        assertTrue(MainForm.hostIdOk("0123456789abcdef"))
        assertTrue(MainForm.hostIdOk("0123-4567-89ab-cdef"))
        assertTrue(MainForm.hostIdOk("0123456789ABCDEF"))
        assertFalse(MainForm.hostIdOk("0123456789abcde"))
        assertFalse(MainForm.hostIdOk("0123456789abcdeg"))
        assertFalse(MainForm.hostIdOk(""))
    }

    @Test
    fun portIsInRange() {
        assertFalse(MainForm.portOk(0))
        assertFalse(MainForm.portOk(-1))
        assertFalse(MainForm.portOk(65536))
        assertTrue(MainForm.portOk(1))
        assertTrue(MainForm.portOk(47800))
        assertTrue(MainForm.portOk(65535))
    }

    @Test
    fun connectReportsFirstBadFieldInOrder() {
        val code = "abcdef"
        val id = "0123456789abcdef"
        assertEquals(MainError.HOST, MainForm.connectError("", 47800, code, id))
        assertEquals(MainError.PORT, MainForm.connectError("192.168.1.20", 0, code, id))
        assertEquals(MainError.CODE, MainForm.connectError("192.168.1.20", 47800, "abc", id))
        assertEquals(MainError.HOST_ID, MainForm.connectError("192.168.1.20", 47800, code, "xyz"))
        assertEquals(MainError.NONE, MainForm.connectError("192.168.1.20", 47800, code, id))
    }

    @Test
    fun savedPlacePrefersTailscaleThenHostThenHostId() {
        val base = Saved(host = "192.168.1.20", port = 47800, code = "abcdef", hostId = "0123456789abcdef")
        assertEquals(PlaceKind.HOST_PORT, MainForm.savedPlace(base))
        assertEquals(PlaceKind.TAILSCALE, MainForm.savedPlace(base.copy(tailscale = "100.64.0.12")))
        assertEquals(PlaceKind.HOST_ID, MainForm.savedPlace(base.copy(host = "")))
        assertEquals(PlaceKind.HOST_ID, MainForm.savedPlace(base.copy(host = "  ", tailscale = " ")))
    }
}
