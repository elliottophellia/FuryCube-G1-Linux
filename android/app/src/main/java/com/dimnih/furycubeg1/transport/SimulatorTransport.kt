package com.dimnih.furycubeg1.transport

import com.dimnih.furycubeg1.protocol.G1Encoding
import com.dimnih.furycubeg1.protocol.G1Packets
import com.dimnih.furycubeg1.protocol.G1Parsers
import com.dimnih.furycubeg1.protocol.G1Settings
import com.dimnih.furycubeg1.protocol.G1Tables
import com.dimnih.furycubeg1.protocol.MacroDef
import com.dimnih.furycubeg1.protocol.TelemetryEvent
import kotlinx.coroutines.delay

/**
 * Stateful offline G1 firmware simulator.
 *
 * Stores the 21-byte settings blob and the key region the way the mouse's
 * config memory does, parses them back with [G1Parsers], and answers the
 * frame protocol — for UI testing on the Android Emulator without hardware.
 */
class SimulatorTransport(
    private val onPacketLog: (PacketLogEntry) -> Unit,
) : MouseTransport {
    override val kind: TransportKind = TransportKind.SIMULATOR

    private var settings: ByteArray = G1Packets.buildSettingsBlob(G1Settings())
    private var keysRegion: ByteArray = ByteArray(36)
    private var macroTable: ByteArray = ByteArray(G1Tables.MACRO_TABLE_SIZE)
    private var configured = false
    private var batteryPct = 86
    private var tick = 0

    override suspend fun detect(): ConnectionStatus = ConnectionStatus(
        connected = true,
        kind = kind,
        deviceLabel = "G1 Virtual Device (Simulated)",
        detail = if (configured) "Firmware simulator • config written" else "Firmware simulator • factory state",
        batteryPercent = batteryPct,
        charging = false,
    )

    private fun log(direction: String, note: String, bytes: ByteArray) {
        onPacketLog(
            PacketLogEntry(
                System.currentTimeMillis(),
                direction,
                "0x${G1Tables.REPORT_ID.toString(16)}",
                G1Encoding.toHex(bytes),
                note,
            )
        )
    }

    private fun respond(frame: ByteArray): ByteArray {
        val request = G1Packets.toReport(frame)
        log("TX", "Sim request", request)
        val report = ByteArray(G1Tables.FRAME_SIZE)
        report[0] = G1Tables.REPORT_ID.toByte()
        // the device echoes cmd, subfn, size and offset, with status 0
        report[1] = frame[0]
        report[4] = frame[3]
        report[5] = frame[4]
        report[6] = frame[5]
        report[7] = frame[6]
        when (frame[3]) {
            G1Tables.SubFn.READY -> report[5] = 1 // status OK (0), size 1
            G1Tables.SubFn.READ_HEADER -> {
                val payload = report.copyOfRange(9, report.size)
                payload[0] = 0x9A
                payload[1] = 0x55
                payload[5] = 2
                payload[7] = if (configured) G1Tables.HEADER_VALID else 0
            }
            G1Tables.SubFn.READ_REGION -> {
                val off = (frame[5].toInt() and 0xFF) or ((frame[6].toInt() and 0xFF) shl 8)
                val source = if (off < 128) settings else keysRegion
                source.copyInto(report, 9, 0, minOf(source.size, G1Tables.PAYLOAD_MAX))
            }
        }
        log("RX", "Sim response", report)
        return report
    }

    override suspend fun readSettings(base: G1Settings): G1Settings {
        delay(120)
        G1Parsers.parseReady(respond(G1Packets.buildReadyProbeFrame()))
        val header = G1Parsers.parseHeader(respond(G1Packets.buildReadHeaderFrame()))
        if (!header.configured) {
            log("RX", "Sim reports factory state (zero config)", ByteArray(0))
            return base
        }
        val region = ByteArray(G1Tables.PROFILE_SIZE)
        var off = 0
        while (off < region.size) {
            val len = minOf(G1Tables.PAYLOAD_MAX, region.size - off)
            val chunk = G1Parsers.parseRegionChunk(
                respond(G1Packets.buildReadRegionFrame(off, len)), off
            )
            chunk.copyInto(region, off, 0, minOf(chunk.size, region.size - off))
            off += G1Tables.PAYLOAD_MAX
        }
        return G1Parsers.parseSettingsBlob(region.copyOfRange(0, G1Tables.SETTINGS_SIZE), 0)
    }

    override suspend fun writeSettings(cfg: G1Settings, includeButtons: Boolean) {
        delay(160)
        respond(G1Packets.buildBeginFrame())
        G1Packets.buildWriteSettingsFrame(cfg.profile, G1Packets.buildSettingsBlob(cfg))
            .forEach { respond(it) }
        if (includeButtons) {
            cfg.keys.take(12).forEach { (key, action) ->
                val pos = key.coerceIn(0, 11) * 3
                keysRegion[pos] = (action and 0xFF).toByte()
                keysRegion[pos + 1] = ((action shr 8) and 0xFF).toByte()
                keysRegion[pos + 2] = ((action shr 16) and 0xFF).toByte()
            }
            G1Packets.buildWriteRegionFrames(keysRegion, G1Tables.PROFILE_STRIDE + 32)
                .forEach { respond(it) }
        }
        settings = G1Packets.buildSettingsBlob(cfg)
        configured = true
        respond(G1Packets.buildCommitFrame())
    }

    override suspend fun factoryReset(): G1Settings {
        val def = G1Settings()
        writeSettings(def, includeButtons = true)
        configured = false
        settings = G1Packets.buildSettingsBlob(def)
        return def
    }

    override suspend fun uploadMacro(slot: Int, macro: MacroDef) {
        delay(120)
        val pos = slot * G1Tables.MACRO_ENTRY
        macroTable[pos] = macro.repeatMode.toByte()
        macroTable[pos + 1] = macro.repeatCount.toByte()
        macroTable[pos + 2] = macro.steps.size.toByte()
        G1Packets.buildWriteRegionFrames(macroTable).forEach { respond(it) }
    }

    override suspend fun pollTelemetry(): List<TelemetryEvent> {
        tick++
        if (tick % 20 == 0 && batteryPct > 15) batteryPct--
        return listOf(TelemetryEvent(batteryPercent = batteryPct))
    }
}
