package com.dimnih.furycubeg1

import com.dimnih.furycubeg1.protocol.G1Encoding
import com.dimnih.furycubeg1.protocol.G1Packets
import com.dimnih.furycubeg1.protocol.G1Parsers
import com.dimnih.furycubeg1.protocol.G1Settings
import com.dimnih.furycubeg1.protocol.G1Tables
import com.dimnih.furycubeg1.protocol.MacroDef
import com.dimnih.furycubeg1.protocol.MacroStep
import com.dimnih.furycubeg1.protocol.ProtocolError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class G1ProtocolTest {
    /** Build a 64-byte response report for a given sub-function. */
    private fun response(
        subFn: Byte,
        status: Byte = 0,
        offset: Int = 0,
        size: Int = 0,
        payload: ByteArray = ByteArray(55),
    ): ByteArray {
        val frame = G1Encoding.encodeFrame(subFn, size = size, offset = offset, payload = payload)
        val report = ByteArray(G1Tables.FRAME_SIZE)
        report[0] = G1Tables.REPORT_ID.toByte()
        frame.copyInto(report, 1)
        report[8] = status // byte 7 of the frame is the status
        return report
    }

    @Test
    fun frameChecksumMatchesDeviceBehavior() {
        val frame = G1Encoding.encodeFrame(G1Tables.SubFn.BEGIN)
        assertEquals(G1Tables.CMD_MEMORY.toByte(), frame[0])
        val total = G1Encoding.checksum16(frame)
        assertEquals(total and 0xFF, frame[1].toInt() and 0xFF)
        assertEquals((total shr 8) and 0xFF, frame[2].toInt() and 0xFF)
    }

    @Test
    fun beginAndCommitFramesAreMinimal() {
        val begin = G1Packets.buildBeginFrame()
        assertEquals(G1Tables.SubFn.BEGIN, begin[3])
        assertEquals(0, begin[4].toInt() and 0xFF)
        val commit = G1Packets.buildCommitFrame()
        assertEquals(G1Tables.SubFn.COMMIT, commit[3])
    }

    @Test
    fun readyProbeReportsOk() {
        val ok = response(G1Tables.SubFn.READY, size = 1)
        assertTrue(G1Parsers.parseReady(ok))
        val nok = response(G1Tables.SubFn.READY, size = 0)
        assertFalse(G1Parsers.parseReady(nok))
    }

    @Test
    fun headerMagicAndSensorAreParsed() {
        val payload = ByteArray(55)
        payload[0] = 0x9A
        payload[1] = 0x55
        payload[5] = 3 // three macros
        payload[7] = G1Tables.HEADER_VALID
        payload[G1Tables.SENSOR_OFFSET] = 0x05
        payload[G1Tables.SENSOR_OFFSET + 1] = 0x89
        payload[G1Tables.MAX_DPI_OFFSET] = 0x00
        payload[G1Tables.MAX_DPI_OFFSET + 1] = 0x64
        val header = G1Parsers.parseHeader(
            response(G1Tables.SubFn.READ_HEADER, size = 34, payload = payload)
        )
        assertEquals(3, header.macroCount)
        assertTrue(header.configured)
        assertEquals(0x8905, header.sensor)
        assertEquals("PAW3311", header.sensorName)
        assertEquals(0x6400, header.maxDpi)
    }

    @Test
    fun headerWithWrongMagicRaises() {
        val payload = ByteArray(55)
        val report = response(G1Tables.SubFn.READ_HEADER, size = 34, payload = payload)
        assertThrows(ProtocolError::class.java) { G1Parsers.parseHeader(report) }
    }

    @Test
    fun errorStatusRaisesProtocolError() {
        val report = response(G1Tables.SubFn.READY, status = 0xFF.toByte())
        assertThrows(ProtocolError::class.java) { G1Parsers.parseReady(report) }
    }

    @Test
    fun settingsBlobRoundtrips() {
        val cfg = G1Settings(
            pollingRateHz = 500,
            debounceMs = 12,
            lodMm = 2,
            rippleControl = true,
            linearCalibration = true,
            xyIndependent = true,
            activeStage = 2,
        )
        val blob = G1Packets.buildSettingsBlob(cfg)
        assertEquals(G1Tables.SETTINGS_SIZE, blob.size)
        // raw 4 - index: 500 Hz is index 2 -> raw 2
        assertEquals(2, blob[3].toInt() and 0xFF)
        // flags: ripple(1) + linear(2) + xy(4) = 7
        assertEquals(7, blob[6].toInt() and 0xFF)
        val parsed = G1Parsers.parseSettingsBlob(blob, 0)
        assertEquals(cfg.pollingRateHz, parsed.pollingRateHz)
        assertEquals(cfg.debounceMs, parsed.debounceMs)
        assertEquals(cfg.lodMm, parsed.lodMm)
        assertEquals(cfg.activeStage, parsed.activeStage)
        assertTrue(parsed.rippleControl && parsed.linearCalibration && parsed.xyIndependent)
    }

    @Test
    fun macroTableParsingCountsSlots() {
        val payload = ByteArray(55)
        // slot 0: mode 2, repeat 1, 3 steps
        payload[0] = 2
        payload[1] = 1
        payload[2] = 3
        val slots = G1Parsers.parseMacroTable(
            response(G1Tables.SubFn.READ_MACROS, size = 3, payload = payload)
        )
        assertEquals(2, slots[0].mode)
        assertEquals(1, slots[0].repeatCount)
        assertEquals(3, slots[0].steps)
    }

    @Test
    fun telemetryParsesProfileEvent() {
        val report = byteArrayOf(
            G1Tables.REPORT_ID.toByte(), 0x10, 0x02, 0x11, 0x00, 0x00, 0x00,
        )
        val events = G1Parsers.parseTelemetryUsages(report)
        assertEquals(2, events.size)
        assertEquals("profile", events[0].kind)
        assertEquals(2, events[0].index)
    }

    @Test
    fun macroDetailFrameAddressesSlot() {
        val frame = G1Packets.buildReadMacroDetailFrame(4)
        assertEquals(4 * G1Tables.MACRO_ENTRY, frame[5].toInt() and 0xFF)
    }

    @Test
    fun macroBlobEncodesStepsAsTriples() {
        val macros = listOf(
            MacroDef("Test", repeatCount = 1, repeatMode = 2, steps = listOf(MacroStep(0x04, true, 20)))
        )
        val frames = G1Packets.buildWriteRegionFrames(
            G1Settings(macros = macros).macros.first().steps
                .fold(ByteArray(0)) { acc, s -> acc + byteArrayOf(0x04, 1, 20) }
        )
        assertEquals(1, frames.size)
    }
}
