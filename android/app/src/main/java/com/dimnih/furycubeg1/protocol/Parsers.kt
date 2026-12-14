package com.dimnih.furycubeg11.protocol

object G11Parsers {
    private val BYTES_TO_BUTTON_ID: Map<Triple<Int, Int, Int>, Int> = G11Tables.BUTTON_ACTIONS_LIST
        .filter { it.id != 16 && it.id != 17 }
        .associate { Triple(it.b0, it.b1, it.b2) to it.id }

    fun parsePollingRateResponse(buf: ByteArray): Pair<Int, Int> {
        require(buf.size >= 4) { "Polling rate response too short: ${buf.size} bytes" }
        val code = buf[2].toInt() and 0xFF
        val codeToHz = mapOf(0x08 to 125, 0x04 to 250, 0x02 to 500, 0x01 to 1000)
        codeToHz[code]?.let { return it to 0 }
        val b3 = buf[3].toInt() and 0xFF
        val idx = b3 and 0x0F
        val hs = (b3 ushr 4) and 0x0F
        return (G11Tables.POLLING_RATES_HZ[idx] ?: 1000) to hs
    }

    fun parseDpiSensorResponse(buf: ByteArray, cfg: G11Settings): G11Settings {
        require(buf.size >= 48) { "DPI/sensor response too short: ${buf.size} bytes" }
        fun u(i: Int) = buf[i + 2].toInt() and 0xFF

        val lodMm = if (((u(0) ushr 4) and 0x0F) == 0) 1 else 2
        val ripple = (u(0) and 0x0F) != 0
        val angleSnap = ((u(1) ushr 4) and 0x0F) != 0
        val motionSync = (u(1) and 0x0F) != 0
        val enableMask = u(2)
        val highMask = u(3)

        val enabled = cfg.dpiEnabled.toMutableList()
        val stages = cfg.dpiStages.toMutableList()
        val colors = cfg.dpiColors.toMutableList()

        for (i in 0 until 8) {
            enabled[i] = (enableMask and (1 shl i)) != 0
            val regByte = u(5 + i)
            val rangeFlag = u(13 + i)
            val highBit = if ((highMask and (1 shl i)) != 0) 1 else 0
            if (regByte != 0 || rangeFlag != 0 || highBit != 0) {
                stages[i] = G11Encoding.decodeDpiBytes(regByte, rangeFlag, highBit)
            }
            val cOff = 22 + i * 3
            if (cOff + 4 < buf.size) {
                colors[i] = RgbColor(u(cOff), u(cOff + 1), u(cOff + 2))
            }
        }
        return cfg.copy(
            lodMm = lodMm,
            rippleControl = ripple,
            angleSnap = angleSnap,
            motionSync = motionSync,
            dpiEnabled = enabled,
            dpiStages = stages,
            dpiColors = colors,
            activeDpiStage = u(21).coerceIn(1, 8),
        )
    }

    fun parseLightResponse(buf: ByteArray, cfg: G11Settings): G11Settings {
        require(buf.size >= 10) { "Lighting response too short: ${buf.size} bytes" }
        fun u(i: Int) = buf[i + 2].toInt() and 0xFF

        val mode = ((u(0) ushr 4) and 0x0F).coerceAtMost(11)
        val speed = (9 - (u(1) and 0x0F)).coerceIn(4, 8)
        val brightness = (u(2) and 0x0F).coerceIn(1, 8)
        val deepSleep = (((u(2) ushr 4) and 0x0F) or (u(1) and 0xF0)).coerceIn(1, 60)
        val color = RgbColor(u(3), u(4), u(5))
        val sleepHalf = u(6).coerceIn(1, 60)
        val debounce = (u(7) * 2).coerceIn(4, 50)

        return cfg.copy(
            lightMode = mode,
            lightSpeed = speed,
            lightBrightness = brightness,
            sleepTimerMin = deepSleep,
            lightColor = color,
            sleepTimeHalfMin = sleepHalf,
            debounceMs = debounce,
        )
    }

    fun parseButtonMapResponse(buf: ByteArray, cfg: G11Settings): G11Settings {
        require(buf.size >= 58 && (buf[0].toInt() and 0xFF) == 0x08) {
            "Invalid report 0x08 response"
        }
        val (hi, lo) = G11Encoding.checksum16Be(buf, start = 2, endExclusive = 56)
        val rHi = buf[56].toInt() and 0xFF
        val rLo = buf[57].toInt() and 0xFF
        require(rHi == hi && rLo == lo) {
            "Report 0x08 checksum mismatch: ($rHi, $rLo) != ($hi, $lo)"
        }

        val buttons = mutableListOf<Int>()
        val shortcuts = cfg.shortcuts.toMutableMap()
        val macros = cfg.buttonMacros.toMutableMap()
        var fireDelay = cfg.fireDelayMs
        var softFire = cfg.softFire

        for (i in 0 until 18) {
            val base = 2 + i * 3
            val b0 = buf[base].toInt() and 0xFF
            val b1 = buf[base + 1].toInt() and 0xFF
            val b2 = buf[base + 2].toInt() and 0xFF
            when {
                b0 == 0x08 && b1 == 0x00 -> {
                    buttons.add(10)
                    if (b2 > 0) fireDelay = (b2 * 10).coerceIn(10, 250)
                }
                Triple(b0, b1, b2) in BYTES_TO_BUTTON_ID -> {
                    buttons.add(BYTES_TO_BUTTON_ID[Triple(b0, b1, b2)]!!)
                }
                b0 == 0x11 && b1 == 0x00 && b2 == G11Ids.SOFT_FIRE_KEY -> {
                    buttons.add(10)
                    softFire = true
                }
                b0 == 0x11 -> {
                    buttons.add(16)
                    shortcuts[i] = (b1 and 0x0F) to b2
                }
                b0 == 0x12 -> {
                    buttons.add(17)
                    macros[i] = b2
                }
                else -> buttons.add(0)
            }
        }
        return cfg.copy(
            buttons = buttons,
            fireDelayMs = fireDelay,
            softFire = softFire,
            shortcuts = shortcuts,
            buttonMacros = macros,
        )
    }

    fun parseTelemetryReport(buf: ByteArray): TelemetryEvent? {
        val payload = when {
            buf.size >= 5 && (buf[0].toInt() and 0xFF) == 0x03 -> buf.copyOfRange(1, 5)
            buf.size == 4 && (buf[0].toInt() and 0xFF) == 0x77 -> buf
            else -> return null
        }
        if ((payload[0].toInt() and 0xFF) != 0x77) return null
        val evType = payload[1].toInt() and 0xFF
        val lo = payload[2].toInt() and 0xFF
        val hi = payload[3].toInt() and 0xFF

        return when {
            evType == 0x10 && lo in 1..8 -> TelemetryEvent(activeDpiStage = lo)
            evType == 0x20 && (lo and 0x0F) in 1..4 ->
                TelemetryEvent(pollingRateHz = G11Tables.POLLING_RATES_HZ[(lo and 0x0F) - 1] ?: 1000)
            evType == 0x70 -> TelemetryEvent(lightMode = ((lo ushr 4) and 0x0F).coerceAtMost(11))
            (evType and 0x40) != 0 -> when {
                lo == 3 -> TelemetryEvent(charging = true)
                lo == 2 -> TelemetryEvent(charging = false, batteryPercent = 100)
                hi in 1..100 -> TelemetryEvent(charging = false, batteryPercent = hi)
                else -> null
            }
            else -> null
        }
    }
}

