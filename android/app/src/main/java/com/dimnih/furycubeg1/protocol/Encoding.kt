package com.dimnih.furycubeg11.protocol

import kotlin.math.abs
import kotlin.math.roundToInt

data class DpiEncoded(val regByte: Int, val rangeFlag: Int, val highBit: Int)

object G11Encoding {
    fun dpiToIndex(dpi: Int): Int {
        val clamped = dpi.coerceIn(50, 22000)
        return if (clamped <= 10000) {
            (clamped / 50.0).roundToInt().coerceIn(1, 200)
        } else {
            ((clamped / 100.0).roundToInt() + 100).coerceIn(201, 320)
        }
    }

    fun indexToDpi(idx: Int): Int {
        val clamped = idx.coerceIn(1, 320)
        return if (clamped < 201) clamped * 50 else (clamped - 100) * 100
    }

    fun encodeDpiIndex(idx: Int): DpiEncoded {
        val clamped = idx.coerceIn(1, 320)
        val regByte = if (clamped <= 300) {
            G11Tables.DPI_1_TO_300[clamped - 1]
        } else {
            G11Tables.DPI_301_TO_320[clamped - 301]
        }
        val rangeFlag = if (clamped in 201..220 || clamped >= 301) 1 else 0
        val highBit = if (clamped >= 221) 1 else 0
        return DpiEncoded(regByte, rangeFlag, highBit)
    }

    fun decodeDpiBytes(regByte: Int, rangeFlag: Int, highBit: Int): Int {
        if (regByte == 0 && rangeFlag == 0 && highBit == 0) return 800
        var bestIdx = 16
        var bestDiff = 999
        for (idx in 1..320) {
            val enc = encodeDpiIndex(idx)
            if (enc.highBit == highBit && enc.rangeFlag == rangeFlag) {
                val diff = abs(enc.regByte - regByte)
                if (diff < bestDiff) {
                    bestDiff = diff
                    bestIdx = idx
                    if (diff == 0) break
                }
            }
        }
        return indexToDpi(bestIdx)
    }

    fun checksum16Be(data: ByteArray, start: Int = 3, endExclusive: Int = data.size): Pair<Int, Int> {
        var total = 0
        for (i in start until endExclusive) {
            total = (total + (data[i].toInt() and 0xFF)) and 0xFFFF
        }
        return ((total ushr 8) and 0xFF) to (total and 0xFF)
    }

    fun toHex(bytes: ByteArray): String =
        bytes.joinToString(" ") { "%02x".format(it.toInt() and 0xFF) }

    fun snapDpi(dpi: Int): Int {
        val clamped = dpi.coerceIn(50, 22000)
        val step = if (clamped <= 10000) 50 else 100
        return ((clamped.toDouble() / step).roundToInt() * step).coerceIn(50, 22000)
    }
}

