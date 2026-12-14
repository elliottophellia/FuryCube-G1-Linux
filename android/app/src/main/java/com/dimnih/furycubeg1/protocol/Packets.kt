package com.dimnih.furycubeg11.protocol

import kotlin.math.roundToInt

object G11Packets {
    fun buildSyncPacket(): ByteArray = byteArrayOf(
        0x0C, 0x0A, 0x01, 0xFE.toByte(), 0x01, 0xFE.toByte(), 0x00, 0x00, 0x00, 0x00,
    )

    fun buildQueryPacket(reportId: Int, length: Int, sub: Int = 1): ByteArray = byteArrayOf(
        0xA0.toByte(),
        (reportId and 0xFF).toByte(),
        (length and 0xFF).toByte(),
        (sub and 0xFF).toByte(),
        0x00, 0x00, 0x00, 0x00,
    )

    fun buildDpiSensorPacket(cfg: G11Settings): ByteArray {
        val buf = ByteArray(56)
        buf[0] = 0x04
        buf[1] = 0x38
        buf[2] = 0x01
        val lodNibble = if (cfg.lodMm <= 1) 0 else 1
        buf[3] = ((lodNibble shl 4) or (if (cfg.rippleControl) 1 else 0)).toByte()
        buf[4] = (((if (cfg.angleSnap) 1 else 0) shl 4) or (if (cfg.motionSync) 1 else 0)).toByte()

        var enableMask = 0
        var highMask = 0
        for (i in 0 until 8) {
            if (cfg.dpiEnabled[i]) enableMask = enableMask or (1 shl i)
            val idx = G11Encoding.dpiToIndex(cfg.dpiStages[i])
            val enc = G11Encoding.encodeDpiIndex(idx)
            if (enc.highBit != 0) highMask = highMask or (1 shl i)
            buf[8 + i] = enc.regByte.toByte()
            buf[16 + i] = enc.rangeFlag.toByte()
        }
        if (enableMask == 0) enableMask = 0x01
        buf[5] = enableMask.toByte()
        buf[6] = highMask.toByte()
        buf[7] = highMask.toByte()
        buf[24] = cfg.activeDpiStage.coerceIn(1, 8).toByte()

        for (i in 0 until 8) {
            val c = cfg.dpiColors[i]
            buf[25 + i * 3] = (c.r and 0xFF).toByte()
            buf[26 + i * 3] = (c.g and 0xFF).toByte()
            buf[27 + i * 3] = (c.b and 0xFF).toByte()
        }

        buf[49] = 0x01
        val (hi, lo) = G11Encoding.checksum16Be(buf, start = 3, endExclusive = 50)
        buf[50] = hi.toByte()
        buf[51] = lo.toByte()
        return buf
    }

    fun buildLightDebouncePacket(cfg: G11Settings): ByteArray {
        val buf = ByteArray(15)
        buf[0] = 0x05
        buf[1] = 0x0F
        buf[2] = 0x01

        val mode = cfg.lightMode.coerceIn(0, 11)
        val deepSleep = cfg.sleepTimerMin.coerceIn(1, 60)
        val speedNibble = (9 - cfg.lightSpeed.coerceIn(4, 8)) and 0x0F
        val brightNibble = cfg.lightBrightness.coerceIn(1, 8) and 0x0F

        buf[3] = ((mode and 0x0F) shl 4).toByte()
        buf[4] = ((deepSleep and 0xF0) or speedNibble).toByte()
        buf[5] = if (mode == 1 || mode == 9) {
            (((deepSleep and 0x0F) shl 4) or brightNibble).toByte()
        } else {
            (((deepSleep and 0x0F) shl 4) or 0x08).toByte()
        }

        buf[6] = (cfg.lightColor.r and 0xFF).toByte()
        buf[7] = (cfg.lightColor.g and 0xFF).toByte()
        buf[8] = (cfg.lightColor.b and 0xFF).toByte()
        buf[9] = cfg.sleepTimeHalfMin.coerceIn(1, 60).toByte()
        buf[10] = (cfg.debounceMs / 2).coerceIn(2, 25).toByte()

        val (hi, lo) = G11Encoding.checksum16Be(buf, start = 3, endExclusive = 11)
        buf[11] = hi.toByte()
        buf[12] = lo.toByte()
        return buf
    }

    fun buildPollingRatePacket(rateHz: Int): ByteArray {
        val (code, inv) = G11Tables.POLLING_RATE_CODES[rateHz]
            ?: throw IllegalArgumentException("Unsupported polling rate: $rateHz")
        return byteArrayOf(0x06, 0x09, 0x01, code.toByte(), inv.toByte(), 0, 0, 0, 0)
    }

    fun buildMoveWakePacket(enabled: Boolean): ByteArray {
        val v = if (enabled) 1 else 0
        return byteArrayOf(0x07, 0x08, 0x00, 0xFF.toByte(), v.toByte(), (v.inv() and 0xFF).toByte(), 0, 0)
    }

    fun buildButtonMapPacket(
        buttonIds: List<Int>,
        fireDelayMs: Int = 20,
        shortcuts: Map<Int, Pair<Int, Int>> = emptyMap(),
        buttonMacros: Map<Int, Int> = emptyMap(),
        softFire: Boolean = false,
    ): ByteArray {
        val buf = ByteArray(59)
        buf[0] = 0x08
        buf[1] = 0x3B
        buf[2] = 0x01
        val fireTicks = (fireDelayMs / 10.0).roundToInt().coerceIn(1, 25)

        for (i in 0 until 18) {
            val bid = if (i < buttonIds.size) buttonIds[i] else 0
            val act = G11Tables.BUTTON_ACTIONS[bid] ?: G11Tables.BUTTON_ACTIONS[0]!!
            var b0 = act.b0
            var b1 = act.b1
            var b2 = act.b2

            if (bid == 10 && softFire) {
                b0 = 0x11
                b1 = 0x00
                b2 = G11Ids.SOFT_FIRE_KEY
            } else if (bid == 10) {
                b1 = 0x00
                b2 = fireTicks
            } else if (bid == 16 && i in shortcuts) {
                val (modMask, hidKey) = shortcuts[i]!!
                b0 = 0x11
                b1 = modMask and 0x0F
                b2 = hidKey and 0xFF
            } else if (bid == 17) {
                b0 = 0x12
                b1 = 0x00
                b2 = (buttonMacros[i] ?: 0) and 0xFF
            }

            buf[3 + i * 3] = b0.toByte()
            buf[4 + i * 3] = b1.toByte()
            buf[5 + i * 3] = b2.toByte()
        }

        val (hi, lo) = G11Encoding.checksum16Be(buf, start = 3, endExclusive = 57)
        buf[57] = hi.toByte()
        buf[58] = lo.toByte()
        return buf
    }

    fun buildMacroPackets(macroSlot: Int, macro: MacroDef): List<ByteArray> {
        val raw = ByteArray(0x83)
        raw[0] = 0x09
        raw[1] = 0x83.toByte()
        raw[2] = (macroSlot and 0xFF).toByte()
        raw[3] = (macro.repeatMode and 0xFF).toByte()
        raw[7] = macro.repeatCount.coerceIn(1, 255).toByte()

        var pos = 0
        var eventCount = 0
        for (step in macro.steps) {
            val delay = step.delayMs.coerceIn(1, 6000)
            if (delay < 128) {
                if (pos + 2 > 98) break
                val dByte = delay or (if (step.pressed) 0x00 else 0x80)
                raw[29 + pos] = dByte.toByte()
                raw[30 + pos] = (step.keycode and 0xFF).toByte()
                pos += 2
                eventCount += 1
            } else {
                if (pos + 4 > 98) break
                val rem = (delay % 100).let { if (it == 0) 1 else it }
                val dByte = rem or (if (step.pressed) 0x00 else 0x80)
                raw[29 + pos] = dByte.toByte()
                raw[30 + pos] = (step.keycode and 0xFF).toByte()
                raw[31 + pos] = ((delay / 100) and 0xFF).toByte()
                raw[32 + pos] = 0x03
                pos += 4
                eventCount += 2
            }
        }
        raw[28] = (eventCount and 0xFF).toByte()
        val (hi, lo) = G11Encoding.checksum16Be(raw, start = 3, endExclusive = 0x81)
        raw[0x81] = hi.toByte()
        raw[0x82] = lo.toByte()

        val payload = raw.copyOfRange(3, raw.size) // 128 bytes
        return (0 until 3).map { chunkIdx ->
            val pkt = ByteArray(64)
            pkt[0] = 0x09
            pkt[1] = if (chunkIdx == 2) 0x0C else 0x40
            pkt[2] = (macroSlot and 0xFF).toByte()
            pkt[3] = chunkIdx.toByte()
            val start = chunkIdx * 60
            val end = minOf(payload.size, start + 60)
            payload.copyInto(pkt, destinationOffset = 4, startIndex = start, endIndex = end)
            pkt
        }
    }
}

