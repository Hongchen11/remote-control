package com.example.remotecontrol

import org.junit.Assert.assertEquals
import org.junit.Test

/** JVM tests for the T_STATS feedback packet (Phase 1b). */
class FeedbackTest {
    @Test
    fun statsPackAndUnpackRoundtrip() {
        val raw = packStats(30, 2, 1500, 4000, 12000, 2_000_000)
        assertEquals(STATS_SIZE, raw.size)
        assertEquals(
            StatsFeedback(30, 2, 1500, 4000, 12000, 2_000_000),
            unpackStats(raw),
        )
    }

    @Test
    fun negativeStatsAreClampedToZero() {
        val f = unpackStats(packStats(-1, -2, -3, -4, -5, -6))
        assertEquals(StatsFeedback(0, 0, 0, 0, 0, 0), f)
    }

    @Test(expected = ProtocolException::class)
    fun shortStatsPayloadFails() {
        unpackStats(ByteArray(STATS_SIZE - 1))
    }
}
