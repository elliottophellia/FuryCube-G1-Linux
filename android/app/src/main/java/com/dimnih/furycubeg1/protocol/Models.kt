package com.dimnih.furycubeg11.protocol

import org.json.JSONArray
import org.json.JSONObject

data class RgbColor(val r: Int, val g: Int, val b: Int) {
    fun toJsonArray(): JSONArray = JSONArray().apply {
        put(r.coerceIn(0, 255))
        put(g.coerceIn(0, 255))
        put(b.coerceIn(0, 255))
    }

    companion object {
        fun fromJsonArray(arr: JSONArray?, fallback: RgbColor = RgbColor(255, 255, 255)): RgbColor {
            if (arr == null || arr.length() < 3) return fallback
            return RgbColor(
                arr.optInt(0, fallback.r).coerceIn(0, 255),
                arr.optInt(1, fallback.g).coerceIn(0, 255),
                arr.optInt(2, fallback.b).coerceIn(0, 255),
            )
        }
    }
}

data class MacroStep(
    val keycode: Int,
    val pressed: Boolean = true,
    val delayMs: Int = 25,
) {
    fun toJson(): JSONObject = JSONObject().apply {
        put("keycode", keycode and 0xFF)
        put("pressed", pressed)
        put("delay_ms", delayMs.coerceIn(1, 6000))
    }

    companion object {
        fun fromJson(obj: JSONObject): MacroStep = MacroStep(
            keycode = obj.optInt("keycode", 0x04) and 0xFF,
            pressed = obj.optBoolean("pressed", true),
            delayMs = obj.optInt("delay_ms", 25).coerceIn(1, 6000),
        )
    }
}

data class MacroDef(
    val name: String = "Macro 1",
    val repeatCount: Int = 1,
    val repeatMode: Int = 1, // 1=N times, 2=until released, 3=toggle
    val steps: List<MacroStep> = emptyList(),
) {
    fun toJson(): JSONObject = JSONObject().apply {
        put("name", name)
        put("repeat_count", repeatCount.coerceIn(1, 255))
        put("repeat_mode", repeatMode.coerceIn(1, 3))
        put("steps", JSONArray().apply { steps.forEach { put(it.toJson()) } })
    }

    companion object {
        fun fromJson(obj: JSONObject): MacroDef {
            val arr = obj.optJSONArray("steps") ?: JSONArray()
            val list = (0 until arr.length()).mapNotNull { idx ->
                arr.optJSONObject(idx)?.let { MacroStep.fromJson(it) }
            }
            return MacroDef(
                name = obj.optString("name", "Macro 1").ifBlank { "Macro 1" },
                repeatCount = obj.optInt("repeat_count", 1).coerceIn(1, 255),
                repeatMode = obj.optInt("repeat_mode", 1).coerceIn(1, 3),
                steps = list,
            )
        }
    }
}

data class TelemetryEvent(
    val batteryPercent: Int? = null,
    val charging: Boolean? = null,
    val activeDpiStage: Int? = null,
    val pollingRateHz: Int? = null,
    val lightMode: Int? = null,
)

data class G11Settings(
    val dpiStages: List<Int> = G11Tables.DEFAULT_DPI_VALUES,
    val dpiEnabled: List<Boolean> = G11Tables.DEFAULT_DPI_ENABLED,
    val dpiColors: List<RgbColor> = G11Tables.DEFAULT_DPI_COLORS,
    val activeDpiStage: Int = 2,
    val pollingRateHz: Int = 1000,
    val lodMm: Int = 1,
    val angleSnap: Boolean = false,
    val rippleControl: Boolean = true,
    val motionSync: Boolean = true,
    val moveWake: Boolean = true,
    val debounceMs: Int = 8,
    val lightMode: Int = 7,
    val lightColor: RgbColor = RgbColor(0, 255, 0),
    val lightBrightness: Int = 8,
    val lightSpeed: Int = 6,
    val sleepTimeHalfMin: Int = 2,
    val sleepTimerMin: Int = 10,
    val buttons: List<Int> = G11Tables.DEFAULT_BUTTON_IDS,
    val fireDelayMs: Int = 20,
    val scrollMultiplier: Int = 1,
    val softFire: Boolean = true,
    val shortcuts: Map<Int, Pair<Int, Int>> = emptyMap(),
    val buttonMacros: Map<Int, Int> = emptyMap(),
) {
    fun toJson(): JSONObject = JSONObject().apply {
        put("schema_version", G11Ids.SCHEMA_VERSION)
        put("dpi_stages", JSONArray().apply { dpiStages.take(8).forEach { put(it) } })
        put("dpi_enabled", JSONArray().apply { dpiEnabled.take(8).forEach { put(it) } })
        put("dpi_colors", JSONArray().apply { dpiColors.take(8).forEach { put(it.toJsonArray()) } })
        put("active_dpi_stage", activeDpiStage.coerceIn(1, 8))
        put("polling_rate_hz", pollingRateHz)
        put("lod_mm", if (lodMm <= 1) 1 else 2)
        put("angle_snap", angleSnap)
        put("ripple_control", rippleControl)
        put("motion_sync", motionSync)
        put("move_wake", moveWake)
        put("debounce_ms", debounceMs.coerceIn(4, 50))
        put("light_mode", lightMode.coerceIn(0, 11))
        put("light_color", lightColor.toJsonArray())
        put("light_brightness", lightBrightness.coerceIn(1, 8))
        put("light_speed", lightSpeed.coerceIn(4, 8))
        put("sleep_time_half_min", sleepTimeHalfMin.coerceIn(1, 60))
        put("sleep_timer_min", sleepTimerMin.coerceIn(1, 60))
        put("buttons", JSONArray().apply { buttons.take(18).forEach { put(it) } })
        put("fire_delay_ms", fireDelayMs.coerceIn(10, 250))
        put("scroll_multiplier", scrollMultiplier.coerceIn(1, 10))
        put("soft_fire", softFire)
        put("shortcuts", JSONObject().apply {
            shortcuts.forEach { (slot, pair) ->
                put(slot.toString(), JSONArray().apply { put(pair.first); put(pair.second) })
            }
        })
        put("button_macros", JSONObject().apply {
            buttonMacros.forEach { (slot, mSlot) -> put(slot.toString(), mSlot) }
        })
    }

    companion object {
        fun fromJson(obj: JSONObject): G11Settings {
            val dpis = MutableList(8) { i ->
                val arr = obj.optJSONArray("dpi_stages")
                if (arr != null && i < arr.length()) arr.optInt(i, G11Tables.DEFAULT_DPI_VALUES[i]) else G11Tables.DEFAULT_DPI_VALUES[i]
            }
            val enabled = MutableList(8) { i ->
                val arr = obj.optJSONArray("dpi_enabled")
                if (arr != null && i < arr.length()) arr.optBoolean(i, G11Tables.DEFAULT_DPI_ENABLED[i]) else G11Tables.DEFAULT_DPI_ENABLED[i]
            }
            if (enabled.none { it }) enabled[0] = true

            val colors = MutableList(8) { i ->
                val arr = obj.optJSONArray("dpi_colors")
                RgbColor.fromJsonArray(arr?.optJSONArray(i), G11Tables.DEFAULT_DPI_COLORS[i])
            }

            val schemaVer = obj.optInt("schema_version", 1)
            val rawBtnArr = obj.optJSONArray("buttons")
            val rawButtons = MutableList(18) { i ->
                if (rawBtnArr != null && i < rawBtnArr.length()) rawBtnArr.optInt(i, 0) else G11Tables.DEFAULT_BUTTON_IDS[i]
            }
            val buttons = if (schemaVer < G11Ids.SCHEMA_VERSION || 52 in rawButtons || 1 !in rawButtons || rawButtons[16] == 0) {
                G11Tables.DEFAULT_BUTTON_IDS
            } else {
                rawButtons.map { if (it in G11Tables.BUTTON_ACTIONS) it else 0 }
            }

            val scMap = mutableMapOf<Int, Pair<Int, Int>>()
            obj.optJSONObject("shortcuts")?.let { scObj ->
                scObj.keys().forEach { k ->
                    val pair = scObj.optJSONArray(k)
                    if (pair != null && pair.length() >= 2) {
                        k.toIntOrNull()?.let { slot ->
                            scMap[slot] = (pair.optInt(0, 0) and 0x0F) to (pair.optInt(1, 0) and 0xFF)
                        }
                    }
                }
            }

            val mcMap = mutableMapOf<Int, Int>()
            obj.optJSONObject("button_macros")?.let { mcObj ->
                mcObj.keys().forEach { k ->
                    k.toIntOrNull()?.let { slot -> mcMap[slot] = mcObj.optInt(k, 0) and 0xFF }
                }
            }

            val sleepHalf = obj.optInt("sleep_time_half_min", obj.optInt("light_off_min", 2)).coerceIn(1, 60)
            val rate = obj.optInt("polling_rate_hz", 1000).let { if (it in G11Tables.POLLING_RATE_CODES) it else 1000 }

            return G11Settings(
                dpiStages = dpis,
                dpiEnabled = enabled,
                dpiColors = colors,
                activeDpiStage = obj.optInt("active_dpi_stage", 2).coerceIn(1, 8),
                pollingRateHz = rate,
                lodMm = if (obj.optInt("lod_mm", 1) <= 1) 1 else 2,
                angleSnap = obj.optBoolean("angle_snap", false),
                rippleControl = obj.optBoolean("ripple_control", true),
                motionSync = obj.optBoolean("motion_sync", true),
                moveWake = obj.optBoolean("move_wake", true),
                debounceMs = obj.optInt("debounce_ms", 8).coerceIn(4, 50),
                lightMode = obj.optInt("light_mode", 7).coerceIn(0, 11),
                lightColor = RgbColor.fromJsonArray(obj.optJSONArray("light_color"), RgbColor(0, 255, 0)),
                lightBrightness = obj.optInt("light_brightness", 8).coerceIn(1, 8),
                lightSpeed = obj.optInt("light_speed", 6).coerceIn(4, 8),
                sleepTimeHalfMin = sleepHalf,
                sleepTimerMin = obj.optInt("sleep_timer_min", 10).coerceIn(1, 60),
                buttons = buttons,
                fireDelayMs = obj.optInt("fire_delay_ms", 20).coerceIn(10, 250),
                scrollMultiplier = obj.optInt("scroll_multiplier", 1).coerceIn(1, 10),
                softFire = obj.optBoolean("soft_fire", true),
                shortcuts = scMap,
                buttonMacros = mcMap,
            )
        }
    }
}

