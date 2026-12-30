package com.example.remotecontrol

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** JVM tests for Phase 2: Android HEVC codec choice and video loss repair (FEC). */
class HevcFecTest {
    @Test
    fun pickCodecUsesHevcOnlyWhenHostOffersIt() {
        assertEquals(CODEC_H264, pickCodec(null))
        assertEquals(CODEC_H264, pickCodec(Caps(0, listOf(CODEC_H264))))
        assertEquals(CODEC_HEVC, pickCodec(Caps(0, listOf(CODEC_H264, CODEC_HEVC))))
    }

    @Test
    fun clientCodecsFollowDecoderSupport() {
        assertEquals(listOf(CODEC_H264), clientCodecs(false))
        assertEquals(listOf(CODEC_H264, CODEC_HEVC), clientCodecs(true))
    }

    @Test
    fun videoMimeMapsCodecIdsAndFlagsIncludeFec() {
        assertEquals("video/hevc", videoMime(CODEC_HEVC))
        assertEquals("video/avc", videoMime(CODEC_H264))
        assertTrue(CLIENT_CAPS_FLAGS and CAP_FEC != 0)
        assertTrue(CLIENT_CAPS_FLAGS and CAP_FEEDBACK != 0)
    }

    private fun meta(key: Boolean = true): ByteArray {
        val m = ByteArray(META_SIZE)
        putU64(m, 0, 111L)
        putU64(m, 8, 222L)
        putU16(m, 16, 640)
        putU16(m, 18, 360)
        if (key) m[20] = FRAME_FLAG_KEY.toByte()
        return m
    }

    private fun videoPkt(frameId: Int, seq: Int, index: Int, count: Int, type: Int = T_VIDEO) =
        Packet(type = type, flags = 0, session = 1, seq = seq, frameId = frameId, fragIndex = index, fragCount = count)

    private fun parity(chunks: List<ByteArray>): ByteArray {
        val out = ByteArray(chunks.maxOf { it.size })
        for (c in chunks) for (i in c.indices) out[i] = (out[i].toInt() xor c[i].toInt()).toByte()
        return out
    }

    private fun le32(v: Int): ByteArray {
        val b = ByteArray(4)
        putU32(b, 0, v)
        return b
    }

    private fun split(data: ByteArray, size: Int): List<ByteArray> =
        (0 until data.size step size).map { data.copyOfRange(it, minOf(it + size, data.size)) }

    private fun feedParityLast(missing: Int): CompletedFrame? {
        val data = ByteArray(2500) { (it * 31 + 7).toByte() }
        val chunks = split(data, 1000)
        val reasm = FrameReassembler()
        var seq = 1
        var done: CompletedFrame? = null
        for (i in chunks.indices) {
            if (i == missing) continue
            done = reasm.add(videoPkt(7, seq++, i, chunks.size), meta() + chunks[i]) ?: done
        }
        val par = parity(chunks)
        val p = videoPkt(7, seq, 0, chunks.size, T_VIDEO_FEC)
        done = reasm.add(p, meta() + le32(data.size) + par) ?: done
        if (done != null) {
            assertArrayEquals(data, done.data)
            assertEquals(7, done.frameId)
            assertTrue(done.keyframe)
            assertEquals(1, reasm.recovered)
        }
        return done
    }

    @Test
    fun parityRebuildsOneLostFragment() {
        assertNotNull(feedParityLast(missing = 1))  // a middle fragment
        assertNotNull(feedParityLast(missing = 2))  // the short last fragment
        assertNotNull(feedParityLast(missing = 0))  // the first fragment
    }

    @Test
    fun parityBeforeFragmentsStillRebuilds() {
        val data = ByteArray(2500) { (it * 13 + 3).toByte() }
        val chunks = split(data, 1000)
        val reasm = FrameReassembler()
        val par = parity(chunks)
        assertNull(reasm.add(videoPkt(4, 1, 0, 3, T_VIDEO_FEC), meta() + le32(data.size) + par))
        assertNull(reasm.add(videoPkt(4, 2, 0, 3), meta() + chunks[0]))
        val done = reasm.add(videoPkt(4, 3, 2, 3), meta() + chunks[2])
        assertNotNull(done)
        assertArrayEquals(data, done!!.data)
        assertEquals(1, reasm.recovered)
    }

    @Test
    fun repeatFragmentIsHarmless() {
        val data = ByteArray(2200) { it.toByte() }
        val chunks = split(data, 1000)
        val reasm = FrameReassembler()
        var done: CompletedFrame? = null
        for (i in chunks.indices) done = reasm.add(videoPkt(5, i + 1, i, 3), meta() + chunks[i]) ?: done
        // The host repeats the last fragment with a new seq.
        assertNull(reasm.add(videoPkt(5, 9, 2, 3), meta() + chunks[2]))
        assertNotNull(done)
        assertArrayEquals(data, done!!.data)
        assertEquals(0, reasm.recovered)
    }

    @Test
    fun withoutParityLostFragmentIsNotRecovered() {
        val data = ByteArray(2500) { it.toByte() }
        val chunks = split(data, 1000)
        val reasm = FrameReassembler()
        assertNull(reasm.add(videoPkt(6, 1, 0, 3), meta() + chunks[0]))
        assertNull(reasm.add(videoPkt(6, 2, 2, 3), meta() + chunks[2]))
        assertEquals(0, reasm.recovered)
    }

    @Test
    fun twoLostFragmentsAreNotRecovered() {
        val data = ByteArray(2500) { it.toByte() }
        val chunks = split(data, 1000)
        val reasm = FrameReassembler()
        assertNull(reasm.add(videoPkt(8, 1, 0, 3), meta() + chunks[0]))
        assertNull(reasm.add(videoPkt(8, 2, 0, 3, T_VIDEO_FEC), meta() + le32(data.size) + parity(chunks)))
        assertEquals(0, reasm.recovered)
    }
}
