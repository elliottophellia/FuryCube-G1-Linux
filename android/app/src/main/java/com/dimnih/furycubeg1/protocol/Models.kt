package com.dimnih.furycubeg1.protocol

import org.json.JSONArray
import org.json.JSONObject

/**
 * Data models: the full mouse configuration and macro definitions.
 */
data class RgbColor(val r: Int, val g: Int, val b: Int) {
    fun toJsonArray(): JSONArray = JSONArray().apply { put(r); put(g); put(b) }

    companion object {
        fun fromJsonArray(arr: JSONArray?, fallback: RgbColor): RgbColor =
            if (arr != null && arr.length() >= 3)
                RgbColor(arr.optInt(0, 0), arr.optInt(1, 0), arr.optInt(2, 0))
            else fallback
    }
}

data class MacroStep(
    val keycode: Int = 0x04,
    val pressed: Boolean = true,
    val delayMs: Int = 20,
) {
    fun toJson(): JSONObject = JSONObject().apply {
        put("keycode", keycode)
        put("pressed", pressed)
        put("delay_ms", delayMs)
    }

    companion object {
        fun fromJson(obj: JSONObject): MacroStep = MacroStep(
            keycode = obj.optInt("keycode", 0x04) and 0xFF,
            pressed = obj.optBoolean("pressed", true),
            delayMs = obj.optInt("delay_ms", 20).coerceIn(1, 6000),
        )
    }
}

data class MacroDef(
    val name: String = "Macro 1",
    val repeatCount: Int = 1,
    val repeatMode: Int = 1,
    val steps: List<MacroStep> = emptyList(),
) {
    fun toJson(): JSONObject = JSONObject().apply {
        put("name", name)
        put("repeat_count", repeatCount)
        put("repeat_mode", repeatMode)
        put("steps", JSONArray().apply { steps.forEach { put(it.toJson()) } })
    }

    companion object {
        fun fromJson(obj: JSONObject): MacroDef = MacroDef(
            name = obj.optString("name", "Macro 1").take(16),
            repeatCount = obj.optInt("repeat_count", 1).coerceIn(1, 255),
            repeatMode = obj.optInt("repeat_mode", 1).coerceIn(1, 3),
            steps = obj.optJSONArray("steps")?.let { arr ->
                (0 until arr.length()).map { MacroStep.fromJson(arr.optJSONObject(it)) }
            } ?: emptyList(),
        )
    }
}

/**
 * Full configuration of one G1 profile.
 */
data class G1Settings(
    val profile: Int = 0,
    val dpiStages: List<DpiStage> = G1Tables.DEFAULT_DPI_STAGES.map { DpiStage(it.first, it.second) },
    val activeStage: Int = G1Tables.DEFAULT_ACTIVE_STAGE,
    val pollingRateHz: Int = G1Tables.DEFAULT_POLLING_RATE_HZ,
    val debounceMs: Int = G1Tables.DEFAULT_DEBOUNCE_MS,
    val lodMm: Int = G1Tables.DEFAULT_LOD_MM,
    val rippleControl: Boolean = false,
    val linearCalibration: Boolean = false,
    val xyIndependent: Boolean = false,
    val sleep24gIdleMin: Int = 3,
    val sleep24gDeepMin: Int = 10,
    val sleepBleIdleMin: Int = 3,
    val sleepBleDeepMin: Int = 10,
    val keys: Map<Int, Long> = G1Tables.DEFAULT_KEYS,
    val macros: List<MacroDef> = emptyList(),
) {
    fun toJson(): JSONObject = JSONObject().apply {
        put("schema", G1Tables.SCHEMA_VERSION)
        put("profile", profile)
        put("dpi_stages", JSONArray().apply { dpiStages.forEach { put(it.toJson()) } })
        put("active_stage", activeStage)
        put("polling_rate_hz", pollingRateHz)
        put("debounce_ms", debounceMs)
        put("lod_mm", lodMm)
        put("ripple_control", rippleControl)
        put("linear_calibration", linearCalibration)
        put("xy_independent", xyIndependent)
        put("sleep_24g_idle_min", sleep24gIdleMin)
        put("sleep_24g_deep_min", sleep24gDeepMin)
        put("sleep_ble_idle_min", sleepBleIdleMin)
        put("sleep_ble_deep_min", sleepBleDeepMin)
        put("keys", JSONObject().apply { keys.forEach { (k, v) -> put(k.toString(), v) } })
        put("macros", JSONArray().apply { macros.forEach { put(it.toJson()) } })
    }

    companion object {
        fun fromJson(obj: JSONObject): G1Settings {
            val stages = obj.optJSONArray("dpi_stages")?.let { arr ->
                (0 until arr.length()).map { DpiStage.fromJson(arr.optJSONObject(it)) }
            } ?: G1Tables.DEFAULT_DPI_STAGES.map { DpiStage(it.first, it.second) }
            val keys = obj.optJSONObject("keys")?.let { kobj ->
                kobj.keys().asSequence().associate { it.toInt() to kobj.getLong(it) }
            } ?: G1Tables.DEFAULT_KEYS
            val macros = obj.optJSONArray("macros")?.let { arr ->
                (0 until arr.length()).map { MacroDef.fromJson(arr.optJSONObject(it)) }
            } ?: emptyList()
            return G1Settings(
                profile = obj.optInt("profile", 0),
                dpiStages = if (stages.isEmpty())
                    G1Tables.DEFAULT_DPI_STAGES.map { DpiStage(it.first, it.second) }
                else stages,
                activeStage = obj.optInt("active_stage", G1Tables.DEFAULT_ACTIVE_STAGE),
                pollingRateHz = obj.optInt("polling_rate_hz", G1Tables.DEFAULT_POLLING_RATE_HZ),
                debounceMs = obj.optInt("debounce_ms", G1Tables.DEFAULT_DEBOUNCE_MS),
                lodMm = obj.optInt("lod_mm", G1Tables.DEFAULT_LOD_MM),
                rippleControl = obj.optBoolean("ripple_control", false),
                linearCalibration = obj.optBoolean("linear_calibration", false),
                xyIndependent = obj.optBoolean("xy_independent", false),
                sleep24gIdleMin = obj.optInt("sleep_24g_idle_min", 3),
                sleep24gDeepMin = obj.optInt("sleep_24g_deep_min", 10),
                sleepBleIdleMin = obj.optInt("sleep_ble_idle_min", 3),
                sleepBleDeepMin = obj.optInt("sleep_ble_deep_min", 10),
                keys = keys,
                macros = macros,
            )
        }

        fun default(): G1Settings = G1Settings()
    }
}

data class DpiStage(val x: Int = 1600, val y: Int = 1600, val enabled: Boolean = true) {
    fun toJson(): JSONObject = JSONObject().apply {
        put("x", x); put("y", y); put("enabled", enabled)
    }

    companion object {
        fun fromJson(obj: JSONObject): DpiStage = DpiStage(
            x = obj.optInt("x", 1600).coerceIn(50, 26000),
            y = obj.optInt("y", 1600).coerceIn(50, 26000),
            enabled = obj.optBoolean("enabled", true),
        )
    }
}

/** One notification parsed from an input report, or a battery level from GATT. */
data class TelemetryEvent(
    val kind: String = "battery",
    val index: Int = 0,
    val batteryPercent: Int? = null,
) {
    companion object {
        fun fromUsage(usage: Int): TelemetryEvent? = when ((usage shr 8) and 0xFF) {
            0x10 -> TelemetryEvent("profile", usage and 0x0F)
            0x11 -> TelemetryEvent("settings", (usage shr 4) and 0x0F)
            else -> null
        }
    }
}
