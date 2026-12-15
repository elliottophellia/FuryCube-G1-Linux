package com.dimnih.furycubeg1.protocol

import G1Tables.CMD_MEMORY
import G1Tables.PAYLOAD_MAX
import G1Tables.SETTINGS_SIZE
import G1Tables.SubFn

/**
 * Frame builders: one function per device sub-function.
 *
 * Every builder returns the 63-byte frame ready to be prefixed with the
 * report id (0x04) and written to the output endpoint.
 */
object G1Packets {
    /** Frame of an open session (sub-function 1). */
    fun buildBeginFrame(): ByteArray = G1Encoding.encodeFrame(SubFn.BEGIN)

    /** Frame that closes a session (sub-function 2). */
    fun buildCommitFrame(): ByteArray = G1Encoding.encodeFrame(SubFn.COMMIT)

    /** Frame asking for the config header (sub-function 3). */
    fun buildReadHeaderFrame(): ByteArray = G1Encoding.encodeFrame(SubFn.READ_HEADER, size = 34)

    /** Frame writing the config header (sub-function 4). */
    fun buildWriteHeaderFrame(offset: Int, data: ByteArray): ByteArray =
        G1Encoding.encodeFrame(SubFn.WRITE_HEADER, size = data.size, offset = offset, payload = data)

    /**
     * Frame asking for a 55-byte region read (sub-function 5).
     *
     * Offsets are multiples of 128 within profile space: profile * 128.
     */
    fun buildReadRegionFrame(offset: Int, size: Int): ByteArray =
        G1Encoding.encodeFrame(SubFn.READ_REGION, size = size, offset = offset)

    /** Settings live at profile * 64 and are written 21 bytes at a time. */
    fun buildWriteSettingsFrame(profile: Int, blob: ByteArray): List<ByteArray> {
        require(blob.size == SETTINGS_SIZE) { "settings blob must be 21 bytes" }
        return listOf(
            G1Encoding.encodeFrame(
                SubFn.WRITE_SETTINGS,
                size = SETTINGS_SIZE,
                offset = profile * G1Tables.SETTINGS_STRIDE,
                payload = blob,
            )
        )
    }

    /** Frame reading the macro slot table (sub-function 7). */
    fun buildReadMacroTableFrame(): ByteArray =
        G1Encoding.encodeFrame(SubFn.READ_MACROS, size = G1Tables.MACRO_TABLE_SIZE, offset = 0)

    /**
     * Frames writing a config region (sub-function 9).
     *
     * The protocol packs 55 payload bytes per frame; larger regions are
     * split into consecutive frames with running offsets.
     */
    fun buildWriteRegionFrames(
        data: ByteArray,
        offset: Int = 0,
        chunkSize: Int = PAYLOAD_MAX,
    ): List<ByteArray> {
        require(chunkSize in 1..PAYLOAD_MAX) { "bad chunk size: $chunkSize" }
        val frames = mutableListOf<ByteArray>()
        var pos = 0
        while (pos < data.size) {
            val end = minOf(pos + chunkSize, data.size)
            val payload = data.copyOfRange(pos, end)
            frames.add(
                G1Encoding.encodeFrame(
                    SubFn.WRITE_REGION,
                    size = payload.size,
                    offset = offset + pos,
                    payload = payload,
                )
            )
            pos += chunkSize
        }
        return frames
    }

    /** Frame requesting one macro slot detail (sub-function 0x1B). */
    fun buildReadMacroDetailFrame(slot: Int): ByteArray =
        G1Encoding.encodeFrame(SubFn.READ_MACRO_DETAIL, size = 4, offset = slot * 3)

    /** Frame probing whether the device is ready (sub-function 0xAA). */
    fun buildReadyProbeFrame(): ByteArray = G1Encoding.encodeFrame(SubFn.READY)

    /** Frame asking for the firmware version (sub-function 0x12). */
    fun buildReadFirmwareFrame(): ByteArray =
        G1Encoding.encodeFrame(0x12, size = 4, offset = 0)

    /** Report bytes actually sent to the device: report id + frame. */
    fun toReport(frame: ByteArray): ByteArray = ByteArray(G1Tables.FRAME_SIZE).apply {
        this[0] = G1Tables.REPORT_ID.toByte()
        frame.copyInto(this, 1)
    }

    /** Build a settings blob from a settings model (sub-function 6 payload). */
    fun buildSettingsBlob(cfg: G1Settings): ByteArray {
        val blob = ByteArray(SETTINGS_SIZE)
        blob[0] = (cfg.pollingRateHz / 125).toByte()
        blob[1] = (cfg.pollingRateHz / 125).toByte()
        blob[3] = (4 - G1Tables.POLLING_RATES.indexOf(cfg.pollingRateHz)).toByte()
        blob[4] = G1Tables.DEBOUNCE_MS.indexOf(cfg.debounceMs).toByte()
        blob[5] = G1Tables.LOD_MM.indexOf(cfg.lodMm).toByte()
        var flags = 0
        if (cfg.rippleControl) flags += 1
        if (cfg.linearCalibration) flags += 2
        if (cfg.xyIndependent) flags += 4
        blob[6] = flags.toByte()
        val stages = cfg.dpiStages.take(5)
        stages.forEachIndexed { i, stage ->
            // 16-bit LE, value = (dpi - 100) / 50
            val raw = ((stage.x - 100) / 50).coerceIn(0, 0xFFFF)
            writeWord(blob, 8 + i * 2, raw)
        }
        blob[18] = cfg.activeStage.toByte()
        blob[19] = G1Tables.SLEEP_MINUTES.indexOf(cfg.sleep24gDeepMin).toByte()
        blob[20] = G1Tables.SLEEP_MINUTES.indexOf(cfg.sleepBleDeepMin).toByte()
        return blob
    }

    private fun writeWord(blob: ByteArray, off: Int, value: Int) {
        blob[off] = (value and 0xFF).toByte()
        blob[off + 1] = ((value shr 8) and 0xFF).toByte()
    }
}
