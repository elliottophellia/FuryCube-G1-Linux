package com.dimnih.furycubeg11

import com.dimnih.furycubeg11.protocol.G11Encoding
import com.dimnih.furycubeg11.protocol.G11Ids
import com.dimnih.furycubeg11.protocol.G11Packets
import com.dimnih.furycubeg11.protocol.G11Parsers
import com.dimnih.furycubeg11.protocol.G11Settings
import com.dimnih.furycubeg11.protocol.G11Tables
import com.dimnih.furycubeg11.protocol.MacroDef
import com.dimnih.furycubeg11.protocol.MacroStep
import com.dimnih.furycubeg11.protocol.RgbColor
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test

class G11ProtocolTest {
    private fun getFeatureView(pkt: ByteArray): ByteArray =
        byteArrayOf(pkt[0], pkt[1]) + pkt.copyOfRange(3, pkt.size)

    @Test
    fun dpiIndexConversionRoundtrips() {
        assertEquals(1, G11Encoding.dpiToIndex(50))
        assertEquals(16, G11Encoding.dpiToIndex(800))
        assertEquals(200, G11Encoding.dpiToIndex(10000))
        assertEquals(320, G11Encoding.dpiToIndex(22000))

        for (dpi in listOf(50, 400, 800, 1600, 3200, 10000, 12000, 22000)) {
            val idx = G11Encoding.dpiToIndex(dpi)
            assertEquals(dpi, G11Encoding.indexToDpi(idx))
            val enc = G11Encoding.encodeDpiIndex(idx)
            assertEquals(dpi, G11Encoding.decodeDpiBytes(enc.regByte, enc.rangeFlag, enc.highBit))
        }
    }

    @Test
    fun dpiSensorPacketMatchesHardwareLayout() {
        val cfg = G11Settings(
            dpiStages = listOf(400, 800, 1600, 3200, 6400, 12000, 16000, 22000),
            activeDpiStage = 3,
            lodMm = 2,
            angleSnap = true,
            rippleControl = true,
            motionSync = true,
        )
        val pkt = G11Packets.buildDpiSensorPacket(cfg)
        assertEquals(56, pkt.size)
        assertEquals(0x11, pkt[3].toInt() and 0xFF)
        assertEquals(0x11, pkt[4].toInt() and 0xFF)
        val (hi, lo) = G11Encoding.checksum16Be(pkt, 3, 50)
        assertEquals(hi, pkt[50].toInt() and 0xFF)
        assertEquals(lo, pkt[51].toInt() and 0xFF)

        val parsed = G11Parsers.parseDpiSensorResponse(getFeatureView(pkt), G11Settings())
        assertEquals(2, parsed.lodMm)
        assertTrue(parsed.angleSnap && parsed.rippleControl && parsed.motionSync)
        assertEquals(3, parsed.activeDpiStage)
        assertEquals(cfg.dpiStages, parsed.dpiStages)
    }

    @Test
    fun factoryButtonMapMatchesExactChecksum() {
        val pkt = G11Packets.buildButtonMapPacket(G11Tables.DEFAULT_BUTTON_IDS, fireDelayMs = 20, softFire = false)
        assertEquals(59, pkt.size)
        assertEquals(0x02, pkt[3].toInt() and 0xFF) // Left Click
        assertEquals(0x03, pkt[6].toInt() and 0xFF) // Right Click
        assertEquals(0x08, pkt[15].toInt() and 0xFF) // Fire
        assertEquals(0x09, pkt[51].toInt() and 0xFF) // Scroll Up
        assertEquals(0x0A, pkt[54].toInt() and 0xFF) // Scroll Down
        assertEquals(0x00, pkt[57].toInt() and 0xFF)
        assertEquals(0x47, pkt[58].toInt() and 0xFF)

        val parsed = G11Parsers.parseButtonMapResponse(getFeatureView(pkt), G11Settings(softFire = false))
        assertEquals(G11Tables.DEFAULT_BUTTON_IDS, parsed.buttons)
    }

    @Test
    fun softFireUsesF24AndRoundtrips() {
        val pkt = G11Packets.buildButtonMapPacket(G11Tables.DEFAULT_BUTTON_IDS, fireDelayMs = 10, softFire = true)
        assertEquals(0x11, pkt[15].toInt() and 0xFF)
        assertEquals(G11Ids.SOFT_FIRE_KEY, pkt[17].toInt() and 0xFF)
        val parsed = G11Parsers.parseButtonMapResponse(getFeatureView(pkt), G11Settings())
        assertTrue(parsed.softFire)
    }

    @Test
    fun lightAndTelemetryDecode() {
        val cfg = G11Settings(
            lightMode = 1,
            lightColor = RgbColor(10, 20, 30),
            lightBrightness = 7,
            lightSpeed = 5,
            debounceMs = 12,
            sleepTimeHalfMin = 4,
            sleepTimerMin = 10,
        )
        val pkt = G11Packets.buildLightDebouncePacket(cfg)
        val parsed = G11Parsers.parseLightResponse(getFeatureView(pkt), G11Settings())
        assertEquals(1, parsed.lightMode)
        assertEquals(RgbColor(10, 20, 30), parsed.lightColor)
        assertEquals(7, parsed.lightBrightness)
        assertEquals(5, parsed.lightSpeed)
        assertEquals(12, parsed.debounceMs)

        val tel = G11Parsers.parseTelemetryReport(byteArrayOf(0x03, 0x77, 0x40, 0x00, 77))
        assertNotNull(tel)
        assertEquals(77, tel?.batteryPercent)
        assertFalse(tel?.charging ?: true)
    }

    @Test
    fun macroChunksHaveExactFraming() {
        val macro = MacroDef("Test", repeatCount = 2, repeatMode = 1, steps = listOf(MacroStep(0x04, true, 20), MacroStep(0x04, false, 200)))
        val chunks = G11Packets.buildMacroPackets(0, macro)
        assertEquals(3, chunks.size)
        assertTrue(chunks.all { it.size == 64 && it[0].toInt() == 0x09 })
    }
}

