package com.dimnih.furycubeg11.transport

import com.dimnih.furycubeg11.protocol.G11Encoding
import com.dimnih.furycubeg11.protocol.G11Packets
import com.dimnih.furycubeg11.protocol.G11Parsers
import com.dimnih.furycubeg11.protocol.G11Settings
import com.dimnih.furycubeg11.protocol.MacroDef
import com.dimnih.furycubeg11.protocol.TelemetryEvent
import kotlinx.coroutines.delay

/**
 * Stateful offline G11 firmware simulator.
 *
 * Encodes outgoing settings into real 0x04 / 0x05 / 0x06 / 0x08 / 0x09 feature reports,
 * stores the raw binary frames in simulated flash registers, and parses them back using
 * [G11Parsers] — ideal for UI testing on Android Emulator without hardware attached.
 */
class SimulatorTransport(
    private val onPacketLog: (PacketLogEntry) -> Unit,
) : MouseTransport {
    override val kind: TransportKind = TransportKind.SIMULATOR

    private var reg04: ByteArray = setToGetView(G11Packets.buildDpiSensorPacket(G11Settings()))
    private var reg05: ByteArray = setToGetView(G11Packets.buildLightDebouncePacket(G11Settings()))
    private var reg06: ByteArray = setToGetView(G11Packets.buildPollingRatePacket(1000))
    private var reg08: ByteArray = setToGetView(G11Packets.buildButtonMapPacket(G11Settings().buttons, 20, softFire = true))
    private var batteryPct = 86
    private var tick = 0

    private fun setToGetView(pkt: ByteArray): ByteArray =
        byteArrayOf(pkt[0], pkt[1]) + pkt.copyOfRange(3, pkt.size)

    override suspend fun detect(): ConnectionStatus = ConnectionStatus(
        connected = true,
        kind = kind,
        deviceLabel = "G11 Virtual Device (Simulated)",
        detail = "PAW3311 Firmware Simulator • Binary registers 0x04–0x09 active",
        batteryPercent = batteryPct,
        charging = false,
    )

    override suspend fun readSettings(base: G11Settings): G11Settings {
        delay(120)
        val (rate, _) = G11Parsers.parsePollingRateResponse(reg06)
        onPacketLog(PacketLogEntry(System.currentTimeMillis(), "RX", "0x06", G11Encoding.toHex(reg06), "Sim read 0x06"))
        onPacketLog(PacketLogEntry(System.currentTimeMillis(), "RX", "0x04", G11Encoding.toHex(reg04), "Sim read 0x04"))
        onPacketLog(PacketLogEntry(System.currentTimeMillis(), "RX", "0x05", G11Encoding.toHex(reg05), "Sim read 0x05"))
        onPacketLog(PacketLogEntry(System.currentTimeMillis(), "RX", "0x08", G11Encoding.toHex(reg08), "Sim read 0x08"))

        var out = base.copy(pollingRateHz = rate)
        out = G11Parsers.parseDpiSensorResponse(reg04, out)
        out = G11Parsers.parseLightResponse(reg05, out)
        out = G11Parsers.parseButtonMapResponse(reg08, out)
        return out
    }

    override suspend fun writeSettings(cfg: G11Settings, includeButtons: Boolean) {
        delay(160)
        val p04 = G11Packets.buildDpiSensorPacket(cfg)
        val p05 = G11Packets.buildLightDebouncePacket(cfg)
        val p06 = G11Packets.buildPollingRatePacket(cfg.pollingRateHz)
        val p08 = G11Packets.buildButtonMapPacket(
            cfg.buttons, cfg.fireDelayMs, cfg.shortcuts, cfg.buttonMacros, cfg.softFire,
        )
        reg04 = setToGetView(p04)
        reg05 = setToGetView(p05)
        reg06 = setToGetView(p06)
        if (includeButtons) reg08 = setToGetView(p08)

        val now = System.currentTimeMillis()
        onPacketLog(PacketLogEntry(now, "TX", "0x04", G11Encoding.toHex(p04), "Sim write DPI/Sensor"))
        onPacketLog(PacketLogEntry(now, "TX", "0x05", G11Encoding.toHex(p05), "Sim write Lighting/Sleep"))
        onPacketLog(PacketLogEntry(now, "TX", "0x06", G11Encoding.toHex(p06), "Sim write Polling Rate"))
        if (includeButtons) onPacketLog(PacketLogEntry(now, "TX", "0x08", G11Encoding.toHex(p08), "Sim write Button Map"))
    }

    override suspend fun factoryReset(): G11Settings {
        val def = G11Settings(softFire = false)
        writeSettings(def, includeButtons = true)
        return def
    }

    override suspend fun uploadMacro(slot: Int, macro: MacroDef) {
        delay(120)
        val chunks = G11Packets.buildMacroPackets(slot, macro)
        val now = System.currentTimeMillis()
        chunks.forEachIndexed { idx, c ->
            onPacketLog(PacketLogEntry(now, "TX", "0x09", G11Encoding.toHex(c), "Sim macro slot ${slot + 1} chunk ${idx + 1}/3"))
        }
    }

    override suspend fun pollTelemetry(): List<TelemetryEvent> {
        tick++
        if (tick % 20 == 0 && batteryPct > 15) batteryPct--
        val pkt = byteArrayOf(0x03, 0x77, 0x40, 0x00, batteryPct.toByte())
        val ev = G11Parsers.parseTelemetryReport(pkt)
        return listOfNotNull(ev)
    }
}

