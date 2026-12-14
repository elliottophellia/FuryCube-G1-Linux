package com.dimnih.furycubeg1.protocol

import G1Encoding.decodeFrame
import G1Tables.HEADER_MAGIC
import G1Tables.HEADER_SIZE
import G1Tables.PAYLOAD_MAX
import G1Tables.PROFILE_STRIDE
import G1Tables.STATUS_ERR
import G1Tables.STATUS_ERR_IMAGE
import G1Tables.STATUS_OK

/**
 * Response parsers for the G1 protocol.
 *
 * Every parser takes the raw 64-byte report (report id included) and returns
 * a typed value, or throws [ProtocolError] when the device reports an error
 * status or the frame does not match the request.
 */
class ProtocolError(message: String) : Exception(message)

object G1Parsers {
    /** Parse the config header (sub-function 3 response). */
    fun parseHeader(report: ByteArray): Header {
        val frame = checkStatus(report)
        val p = frame.payload
        val magic = (p[0].toInt() and 0xFF) or ((p[1].toInt() and 0xFF) shl 8)
        if (magic != HEADER_MAGIC) throw ProtocolError("bad header magic: 0x${magic.toString(16)}")
        val sensor = readWord(p, G1Tables.SENSOR_OFFSET)
        val maxDpi = readWord(p, G1Tables.MAX_DPI_OFFSET)
        return Header(
            macroCount = p[5].toInt() and 0xFF,
            configured = (p[7].toInt() and 0xFF) == HEADER_SIZE,
            sensor = sensor,
            sensorName = G1Tables.SENSOR_MODELS[sensor] ?: "unknown",
            maxDpi = maxDpi,
        )
    }

    /** Parse one 55-byte region chunk (sub-function 5 response). */
    fun parseRegionChunk(report: ByteArray, expectedOffset: Int): ByteArray {
        val frame = checkStatus(report)
        if (frame.offset != expectedOffset)
            throw ProtocolError("offset mismatch: ${frame.offset} != $expectedOffset")
        return frame.payload.copyOf(frame.size.coerceAtMost(PAYLOAD_MAX))
    }

    /** Parse a settings blob (21 bytes taken from a profile region). */
    fun parseSettingsBlob(blob: ByteArray, profile: Int): G1Settings {
        require(blob.size >= 21) { "settings blob too short: ${blob.size}" }
        val rawPolling = blob[3].toInt() and 0xFF
        val polling = G1Tables.POLLING_FROM_RAW[rawPolling] ?: 1000
        val debounce = G1Tables.DEBOUNCE_MS.getOrNull(blob[4].toInt() and 0xFF) ?: 6
        val lod = G1Tables.LOD_MM.getOrNull(blob[5].toInt() and 0xFF) ?: 1
        val flags = blob[6].toInt() and 0xFF
        val stages = (0 until 5).map { i ->
            val raw = readWord(blob, 8 + i * 2)
            DpiStage(x = raw * 50 + 100, y = raw * 50 + 100)
        }
        val active = (blob[18].toInt() and 0xFF).coerceIn(0, 4)
        val sleep24g = G1Tables.SLEEP_MINUTES.getOrNull(blob[19].toInt() and 0xFF) ?: 10
        val sleepBle = G1Tables.SLEEP_MINUTES.getOrNull(blob[20].toInt() and 0xFF) ?: 10
        return G1Settings(
            profile = profile,
            dpiStages = stages,
            activeStage = active,
            pollingRateHz = polling,
            debounceMs = debounce,
            lodMm = lod,
            rippleControl = flags and 1 != 0,
            linearCalibration = flags and 2 != 0,
            xyIndependent = flags and 4 != 0,
            sleep24gDeepMin = sleep24g,
            sleepBleDeepMin = sleepBle,
        )
    }

    /** Parse the macro slot table (sub-function 7 response). */
    fun parseMacroTable(report: ByteArray): List<MacroSlot> {
        val frame = checkStatus(report)
        val p = frame.payload
        val slots = mutableListOf<MacroSlot>()
        var pos = 0
        while (pos + G1Tables.MACRO_ENTRY <= p.size) {
            val mode = p[pos].toInt() and 0xFF
            val count = p[pos + 1].toInt() and 0xFF
            val steps = p[pos + 2].toInt() and 0xFF
            slots.add(MacroSlot(mode, count, steps))
            pos += G1Tables.MACRO_ENTRY
        }
        return slots
    }

    /** Parse the readiness probe (sub-function 0xAA response). */
    fun parseReady(report: ByteArray): Boolean {
        val frame = decodeFrame(report)
        return frame.status == STATUS_OK && (frame.size and 0xFF) != 0
    }

    /** Parse the firmware version (sub-function 0x12 response). */
    fun parseFirmwareVersion(report: ByteArray): String {
        val frame = checkStatus(report)
        val p = frame.payload
        return "${p[1]}.${p[2]}.${p[3]}"
    }

    /** Extract usage ids from a raw input report (telemetry). */
    fun parseTelemetryUsages(report: ByteArray): List<TelemetryEvent> {
        if (report.isEmpty() || (report[0].toInt() and 0xFF) != G1Tables.REPORT_ID)
            return emptyList()
        val events = mutableListOf<TelemetryEvent>()
        var i = 1
        while (i + 2 < report.size) {
            val usage = readWord(report, i)
            TelemetryEvent.fromUsage(usage)?.let { events.add(it) }
            i += 2
        }
        return events
    }

    /** Validate the device status byte and return the decoded frame. */
    private fun checkStatus(report: ByteArray): G1Encoding.Frame {
        val frame = decodeFrame(report)
        when (frame.status) {
            STATUS_OK -> return frame
            STATUS_ERR_IMAGE ->
                throw ProtocolError("device rejected the frame (image error 0xFE)")
            STATUS_ERR -> throw ProtocolError("device rejected the frame (0xFF)")
            else -> throw ProtocolError("unexpected device status: 0x${frame.status.toInt() and 0xFF}")
        }
    }

    private fun readWord(blob: ByteArray, off: Int): Int =
        (blob[off].toInt() and 0xFF) or ((blob[off + 1].toInt() and 0xFF) shl 8)
}

data class Header(
    val macroCount: Int,
    val configured: Boolean,
    val sensor: Int,
    val sensorName: String,
    val maxDpi: Int,
)

data class MacroSlot(val mode: Int, val repeatCount: Int, val steps: Int)
