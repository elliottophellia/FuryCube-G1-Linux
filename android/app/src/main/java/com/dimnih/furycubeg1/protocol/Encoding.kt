package com.dimnih.furycubeg1.protocol

import G1Tables.PAYLOAD_MAX

/**
 * Frame-level codecs for the G1 configuration protocol.
 *
 * The mouse and its 2.4 GHz dongle accept a single 63-byte frame carried by
 * the 64-byte report id 4 in both directions:
 *
 * ```
 * byte 0      command (0x04 — memory/config access)
 * byte 1..2   16-bit little-endian sum of bytes 3..63
 * byte 3      sub-function (echoed by the device)
 * byte 4      chunk length
 * byte 5..6   16-bit little-endian offset
 * byte 7      status (responses only)
 * byte 8..    payload
 * ```
 */
object G1Encoding {
    /** 16-bit little-endian sum of the frame's payload section. */
    fun checksum16(frame: ByteArray): Int {
        var total = 0
        for (i in 3 until frame.size) total += frame[i].toInt() and 0xFF
        return total and 0xFFFF
    }

    /** Build one 63-byte request frame. */
    fun encodeFrame(
        subFn: Byte,
        size: Int = 0,
        offset: Int = 0,
        payload: ByteArray = ByteArray(0),
    ): ByteArray {
        require(size in 0..0xFF) { "size out of range: $size" }
        require(offset in 0..0xFFFF) { "offset out of range: $offset" }
        require(payload.size <= PAYLOAD_MAX) { "payload too long: ${payload.size}" }

        val frame = ByteArray(PAYLOAD_MAX + 8)
        frame[0] = G1Tables.CMD_MEMORY.toByte()
        frame[3] = subFn
        frame[4] = size.toByte()
        frame[5] = (offset and 0xFF).toByte()
        frame[6] = ((offset shr 8) and 0xFF).toByte()
        payload.copyInto(frame, 8)
        val total = checksum16(frame)
        frame[1] = (total and 0xFF).toByte()
        frame[2] = ((total shr 8) and 0xFF).toByte()
        return frame
    }

    /** Parse one device report (report id included) into its fields. */
    fun decodeFrame(report: ByteArray): Frame {
        require(report.size >= G1Tables.FRAME_SIZE) { "report too short: ${report.size}" }
        val frame = report.copyOfRange(1, G1Tables.FRAME_SIZE)
        return Frame(
            cmd = frame[0],
            checksum = (frame[1].toInt() and 0xFF) or ((frame[2].toInt() and 0xFF) shl 8),
            subFn = frame[3],
            size = frame[4].toInt() and 0xFF,
            offset = (frame[5].toInt() and 0xFF) or ((frame[6].toInt() and 0xFF) shl 8),
            status = frame[7],
            payload = frame.copyOfRange(8, frame.size),
        )
    }

    /** Snap a free DPI value onto the sensor's 50 DPI grid. */
    fun snapDpi(dpi: Int): Int = (dpi / 50 * 50).coerceIn(50, 26000)

    data class Frame(
        val cmd: Byte,
        val checksum: Int,
        val subFn: Byte,
        val size: Int,
        val offset: Int,
        val status: Byte,
        val payload: ByteArray,
    )
}
