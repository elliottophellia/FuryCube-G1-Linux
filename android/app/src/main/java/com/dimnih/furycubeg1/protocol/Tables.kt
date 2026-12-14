package com.dimnih.furycubeg1.protocol

/**
 * Constant lookup tables of the FuryCube G1 HID protocol.
 *
 * Recovered from the vendor application (G1 MOUSE.exe, the Evision/acrox
 * configuration suite) and cross-checked against live hardware.
 */
object G1Tables {
    const val VENDOR_ID = 0x320F
    const val PRODUCT_ID_WIRED = 0x226E
    const val PRODUCT_ID_DONGLE = 0x226F

    val PRODUCT_IDS = intArrayOf(PRODUCT_ID_WIRED, PRODUCT_ID_DONGLE)

    const val LEGACY_VENDOR_ID = 0x0C45

    /** Usage (page, id) of the vendor collection carrying the config channel. */
    const val CONFIG_USAGE_PAGE = 0xFF1C
    const val CONFIG_USAGE = 0x92

    const val REPORT_ID = 0x04
    const val CMD_MEMORY = 0x04

    const val FRAME_SIZE = 64
    const val PAYLOAD_MAX = 55

    const val HEADER_SIZE = 34
    const val HEADER_MAGIC = 0x559A
    const val HEADER_VALID: Byte = 10
    const val SENSOR_OFFSET = 9
    const val MAX_DPI_OFFSET = 12

    const val PROFILE_SIZE = 86
    const val PROFILE_STRIDE = 128

    const val SETTINGS_SIZE = 21
    const val SETTINGS_STRIDE = 64

    const val MACRO_ENTRY = 3
    const val MACRO_SLOTS = 170
    const val MACRO_TABLE_SIZE = MACRO_ENTRY * MACRO_SLOTS

    const val CHUNK_WIRED = PAYLOAD_MAX
    const val CHUNK_24G = 24

    const val STATUS_OK: Byte = 0
    const val STATUS_ERR_IMAGE: Byte = 0xFE.toByte()
    const val STATUS_ERR: Byte = 0xFF.toByte()

    /** Sub-function ids carried at frame byte 3. */
    object SubFn {
        const val BEGIN: Byte = 0x01
        const val COMMIT: Byte = 0x02
        const val READ_HEADER: Byte = 0x03
        const val WRITE_HEADER: Byte = 0x04
        const val READ_REGION: Byte = 0x05
        const val WRITE_SETTINGS: Byte = 0x06
        const val READ_MACROS: Byte = 0x07
        const val WRITE_REGION: Byte = 0x09
        const val READ_BLOCK: Byte = 0x1A
        const val READ_MACRO_DETAIL: Byte = 0x1B
        const val READY: Byte = 0xAA.toByte()
    }

    val SENSOR_MODELS = mapOf(0x8905 to "PAW3311", 0x3104 to "PAW3327")

    val POLLING_RATES = intArrayOf(125, 250, 500, 1000)

    /** The device stores 4 - index, so a raw 1 is 1000 Hz and a raw 4 is 125 Hz. */
    val POLLING_FROM_RAW = POLLING_RATES.indices.associateBy { 4 - it }

    val DEBOUNCE_MS = intArrayOf(6, 8, 12)
    val LOD_MM = intArrayOf(1, 2)
    val SLEEP_MINUTES = intArrayOf(1, 2, 3, 5, 10, 15, 30)

    /** Factory key assignments (key index -> assignment). */
    val DEFAULT_KEYS = mapOf(
        0 to 0x100100L, // left
        1 to 0x100200L, // right
        2 to 0x100400L, // wheel
        3 to 0x100C00L, // DPI cycle
        4 to 0x100800L, // DPI shift
        5 to 0x130100L, // forward
        6 to 0x130200L, // backward
        7 to 0x130300L, // middle (side)
        8 to 0xA04000L, // M key
    )

    val KEY_DISABLED = 0xA00000L
    val KEY_LEFT_CLICK = 0x100100L

    /** HID usage id -> label, for shortcut display. */
    val HID_KEYNAMES = mapOf(
        0x04 to "A", 0x05 to "B", 0x06 to "C", 0x07 to "D", 0x08 to "E",
        0x09 to "F", 0x0A to "G", 0x0B to "H", 0x0C to "I", 0x0D to "J",
        0x0E to "K", 0x0F to "L", 0x10 to "M", 0x11 to "N", 0x12 to "O",
        0x13 to "P", 0x14 to "Q", 0x15 to "R", 0x16 to "S", 0x17 to "T",
        0x18 to "U", 0x19 to "V", 0x1A to "W", 0x1B to "X", 0x1C to "Y",
        0x1D to "Z", 0x1E to "1", 0x1F to "2", 0x20 to "3", 0x21 to "4",
        0x22 to "5", 0x23 to "6", 0x24 to "7", 0x25 to "8", 0x26 to "9",
        0x27 to "0", 0x28 to "Enter", 0x29 to "Esc", 0x2A to "Backspace",
        0x2B to "Tab", 0x2C to "Space", 0x2D to "-", 0x2E to "=",
        0x3A to "F1", 0x3B to "F2", 0x3C to "F3", 0x3D to "F4", 0x3E to "F5",
        0x3F to "F6", 0x40 to "F7", 0x41 to "F8", 0x42 to "F9", 0x43 to "F10",
        0x44 to "F11", 0x45 to "F12",
        0x4F to "Right", 0x50 to "Left", 0x51 to "Down", 0x52 to "Up",
    )

    /** Named key actions shown in the button editor. */
    val KEY_ACTIONS = mapOf(
        0xA00000L to "Disabled",
        0x100100L to "Left Click",
        0x100200L to "Right Click",
        0x100400L to "Middle Click",
        0x130100L to "Forward",
        0x130200L to "Backward",
        0x130300L to "Middle (side)",
        0x100C00L to "DPI Cycle",
        0x101800L to "DPI+",
        0x101000L to "DPI-",
        0x100800L to "DPI Shift",
    )

    /** Physical keys by index, in display order (see Mouse.json key list). */
    val KEY_NAMES = mapOf(
        0 to "Right Click",
        1 to "Left Click",
        2 to "Middle Click",
        3 to "Forward",
        4 to "Backward",
        5 to "DPI+",
        6 to "DPI-",
        7 to "M8",
        8 to "M",
    )

    val DEFAULT_DPI_STAGES = listOf(
        400 to 400,
        800 to 800,
        1600 to 1600,
        3200 to 3200,
        6400 to 6400,
    )

    const val DEFAULT_ACTIVE_STAGE = 1
    const val DEFAULT_POLLING_RATE_HZ = 1000
    const val DEFAULT_DEBOUNCE_MS = 6
    const val DEFAULT_LOD_MM = 1

    const val SCHEMA_VERSION = 2
}

/** One clickable hotspot on the mouse diagram. */
data class PhysicalControl(
    val number: Int,
    val slot: Int, // key index in the vendor key list
    val label: String,
    val normalizedX: Float,
    val normalizedY: Float,
)

/** Hotspots of the seven primary physical controls (400x240 reference image). */
val PHYSICAL_CONTROLS = listOf(
    PhysicalControl(1, 1, "Left Click", 0.39f, 0.625f),
    PhysicalControl(2, 0, "Right Click", 0.12f, 0.47f),
    PhysicalControl(3, 2, "Middle Click", 0.28f, 0.42f),
    PhysicalControl(4, 3, "Forward", 0.69f, 0.49f),
    PhysicalControl(5, 4, "Backward", 0.79f, 0.38f),
    PhysicalControl(6, 5, "DPI+", 0.60f, 0.25f),
    PhysicalControl(7, 6, "DPI-", 0.60f, 0.78f),
)

enum class ActionCategory(val label: String) {
    MOUSE("Mouse"),
    NAV("Navigation"),
    MEDIA("Media"),
    SYSTEM("System"),
    SHORTCUT("Shortcut"),
    MACRO("Macro"),
}

data class ButtonAction(
    val id: Int,
    val label: String,
    val category: ActionCategory,
)

/** Editable action list shown in the button editor. */
val BUTTON_ACTIONS_LIST = listOf(
    ButtonAction(0xA00000, "Disabled", ActionCategory.SYSTEM),
    ButtonAction(0x100100, "Left Click", ActionCategory.MOUSE),
    ButtonAction(0x100200, "Right Click", ActionCategory.MOUSE),
    ButtonAction(0x100400, "Middle Click", ActionCategory.MOUSE),
    ButtonAction(0x130100, "Forward", ActionCategory.NAV),
    ButtonAction(0x130200, "Backward", ActionCategory.NAV),
    ButtonAction(0x130300, "Middle (side)", ActionCategory.MOUSE),
    ButtonAction(0x100C00, "DPI Cycle", ActionCategory.SYSTEM),
    ButtonAction(0x101800, "DPI+", ActionCategory.SYSTEM),
    ButtonAction(0x101000, "DPI-", ActionCategory.SYSTEM),
    ButtonAction(0x100800, "DPI Shift", ActionCategory.SYSTEM),
    // 16/17 are editor placeholders resolved to an encoded assignment on assign
    ButtonAction(16, "Keyboard Shortcut", ActionCategory.SHORTCUT),
    ButtonAction(17, "Macro", ActionCategory.MACRO),
)

val BUTTON_ACTIONS = BUTTON_ACTIONS_LIST.associateBy { it.id }

/** Human-readable modifier+key label for a shortcut assignment. */
fun formatShortcut(modMask: Int, hidKey: Int): String {
    val parts = mutableListOf<String>()
    if (modMask and 0x01 != 0) parts += "Ctrl"
    if (modMask and 0x02 != 0) parts += "Shift"
    if (modMask and 0x04 != 0) parts += "Alt"
    if (modMask and 0x08 != 0) parts += "Super"
    val key = HID_KEYNAMES[hidKey]
    if (key != null) parts += key
    return if (parts.isEmpty()) "Unset" else parts.joinToString(" + ")
}
