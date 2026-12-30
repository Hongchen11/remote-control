package com.example.remotecontrol

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** JVM tests for the video stall watchdog while the phone is idle (T_IDLE). */
class IdleWatchdogTest {
    private val sec = 1_000_000_000L

    @Test
    fun watchdogFiresAfterThreeSecondsWithoutVideoWhenActive() {
        val last = 10 * sec
        assertFalse(videoWatchdogExpired(last + 2 * sec, last, false))
        assertTrue(videoWatchdogExpired(last + 4 * sec, last, false))
    }

    @Test
    fun watchdogIsOffWhileIdleAndOnWhenNoVideoSeenYet() {
        val last = 10 * sec
        // Idle: the host pauses frames, so no video for a long time is fine.
        assertFalse(videoWatchdogExpired(last + 60 * sec, last, true))
        // Wake resets lastVideoNs to 0, then to the wake time: 3 s window again.
        assertFalse(videoWatchdogExpired(last + 1 * sec, 0L, false))
        assertFalse(videoWatchdogExpired(last + 2 * sec, last + 1 * sec, false))
        assertTrue(videoWatchdogExpired(last + 5 * sec, last + 1 * sec, false))
    }
}
