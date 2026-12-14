package com.dimnih.furycubeg11.protocol

/** Hardware USB identifiers recovered from FURYCUBE.exe (`CMS_2_Page`). */
object G11Ids {
    const val VENDOR_ID = 0x1D57
    val PRODUCT_IDS = setOf(0xFA60, 0xFA65, 0x2047)
    const val BLE_PLACEHOLDER_VID = 0x045E
    const val BLE_PLACEHOLDER_PID = 0x0077
    const val SCHEMA_VERSION = 2
    const val SOFT_FIRE_KEY = 0x73 // HID F24
}

enum class ActionCategory(val label: String) {
    MOUSE("Mouse"),
    DPI("DPI & Mode"),
    MACRO_FIRE("Fire & Macro"),
    SHORTCUT("Shortcuts"),
    MEDIA("Media"),
    BROWSER("Browser & Apps"),
    DISABLED("Disabled"),
}

data class ButtonActionDef(
    val id: Int,
    val label: String,
    val b0: Int,
    val b1: Int,
    val b2: Int,
    val category: ActionCategory,
)

data class PhysicalControl(
    val slot: Int,
    val number: Int,
    val label: String,
    val normalizedX: Float, // relative to 400x240 image
    val normalizedY: Float,
)

data class LightModeDef(
    val id: Int,
    val label: String,
    val supportsColor: Boolean,
    val supportsSpeed: Boolean,
    val supportsBrightness: Boolean,
)

object G11Tables {
    val DPI_1_TO_300: IntArray = intArrayOf(
        1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 14, 15, 16, 17, 18, 19, 21, 22, 23,
        24, 25, 27, 28, 29, 30, 31, 32, 34, 35, 36, 37, 38, 39, 41, 42, 43, 44, 45, 47,
        48, 49, 50, 51, 52, 54, 55, 56, 57, 58, 59, 61, 62, 63, 64, 65, 67, 68, 69, 70,
        71, 72, 74, 75, 76, 77, 78, 79, 81, 82, 83, 84, 85, 87, 88, 89, 90, 91, 92, 94,
        95, 96, 97, 98, 99, 101, 102, 103, 104, 105, 107, 108, 109, 110, 111, 112, 114, 115, 116, 117,
        118, 119, 121, 122, 123, 124, 125, 127, 128, 129, 130, 131, 132, 134, 135, 136, 137, 138, 139, 141,
        142, 143, 144, 145, 147, 148, 149, 150, 151, 152, 154, 155, 156, 157, 158, 159, 161, 162, 163, 164,
        165, 167, 168, 169, 170, 171, 172, 174, 175, 176, 177, 178, 179, 181, 182, 183, 184, 185, 187, 188,
        189, 190, 191, 192, 194, 195, 196, 197, 198, 199, 201, 202, 203, 204, 205, 207, 208, 209, 210, 211,
        212, 214, 215, 216, 217, 218, 219, 221, 222, 223, 224, 225, 227, 228, 229, 230, 231, 232, 234, 235,
        118, 119, 121, 122, 123, 124, 125, 127, 128, 129, 130, 131, 132, 134, 135, 136, 137, 138, 139, 141,
        142, 143, 144, 145, 147, 148, 149, 150, 151, 152, 154, 155, 156, 157, 158, 159, 161, 162, 163, 164,
        165, 167, 168, 169, 170, 171, 172, 174, 175, 176, 177, 178, 179, 181, 182, 183, 184, 185, 187, 188,
        189, 190, 191, 192, 194, 195, 196, 197, 198, 199, 201, 202, 203, 204, 205, 207, 208, 209, 210, 211,
        212, 214, 215, 216, 217, 218, 219, 221, 222, 223, 224, 225, 227, 228, 229, 230, 231, 232, 234, 235,
    )

    val DPI_301_TO_320: IntArray = intArrayOf(
        235, 118, 118, 119, 119, 121, 121, 122, 122, 123,
        123, 124, 124, 125, 125, 127, 127, 128, 128, 129,
    )

    val POLLING_RATES_HZ: Map<Int, Int> = mapOf(
        0 to 125,
        1 to 250,
        2 to 500,
        3 to 1000,
    )

    val POLLING_RATE_CODES: Map<Int, Pair<Int, Int>> = mapOf(
        125 to (0x08 to 0xF7),
        250 to (0x04 to 0xFB),
        500 to (0x02 to 0xFD),
        1000 to (0x01 to 0xFE),
    )

    val LIGHT_MODES: List<LightModeDef> = listOf(
        LightModeDef(0, "LED Off", supportsColor = false, supportsSpeed = false, supportsBrightness = false),
        LightModeDef(1, "Static", supportsColor = true, supportsSpeed = false, supportsBrightness = true),
        LightModeDef(2, "Breathing", supportsColor = true, supportsSpeed = true, supportsBrightness = false),
        LightModeDef(3, "Neon", supportsColor = true, supportsSpeed = true, supportsBrightness = false),
        LightModeDef(4, "Color Breathing", supportsColor = true, supportsSpeed = true, supportsBrightness = false),
        LightModeDef(5, "Static Cycle", supportsColor = true, supportsSpeed = true, supportsBrightness = false),
        LightModeDef(6, "Mix Breathing", supportsColor = true, supportsSpeed = true, supportsBrightness = false),
        LightModeDef(7, "Rainbow Wave", supportsColor = false, supportsSpeed = true, supportsBrightness = false),
        LightModeDef(8, "Lightning", supportsColor = true, supportsSpeed = true, supportsBrightness = false),
        LightModeDef(9, "Static Mixed Color", supportsColor = true, supportsSpeed = false, supportsBrightness = true),
        LightModeDef(10, "Marquee", supportsColor = true, supportsSpeed = true, supportsBrightness = false),
        LightModeDef(11, "Marquee 2", supportsColor = true, supportsSpeed = true, supportsBrightness = false),
    )

    val BUTTON_ACTIONS_LIST: List<ButtonActionDef> = listOf(
        ButtonActionDef(0, "Disabled (Button Off)", 0x01, 0x00, 0x00, ActionCategory.DISABLED),
        ButtonActionDef(1, "Left Click", 0x02, 0x00, 0x00, ActionCategory.MOUSE),
        ButtonActionDef(2, "Right Click", 0x03, 0x00, 0x00, ActionCategory.MOUSE),
        ButtonActionDef(3, "Middle Click (Wheel)", 0x04, 0x00, 0x00, ActionCategory.MOUSE),
        ButtonActionDef(4, "Forward", 0x06, 0x00, 0x00, ActionCategory.MOUSE),
        ButtonActionDef(5, "Backward", 0x05, 0x00, 0x00, ActionCategory.MOUSE),
        ButtonActionDef(6, "DPI Cycle", 0x0D, 0x00, 0x00, ActionCategory.DPI),
        ButtonActionDef(7, "DPI +", 0x0E, 0x00, 0x00, ActionCategory.DPI),
        ButtonActionDef(8, "DPI -", 0x0F, 0x00, 0x00, ActionCategory.DPI),
        ButtonActionDef(9, "Double Click", 0x07, 0x00, 0x00, ActionCategory.MOUSE),
        ButtonActionDef(10, "Fire Button (Rapid Click)", 0x08, 0x00, 0x02, ActionCategory.MACRO_FIRE),
        ButtonActionDef(11, "Scroll Up", 0x09, 0x00, 0x00, ActionCategory.MOUSE),
        ButtonActionDef(12, "Scroll Down", 0x0A, 0x00, 0x00, ActionCategory.MOUSE),
        ButtonActionDef(13, "Tilt Left", 0x0B, 0x00, 0x00, ActionCategory.MOUSE),
        ButtonActionDef(14, "Tilt Right", 0x0C, 0x00, 0x00, ActionCategory.MOUSE),
        ButtonActionDef(16, "Custom Keyboard Shortcut", 0x11, 0x00, 0x04, ActionCategory.SHORTCUT),
        ButtonActionDef(17, "Macro", 0x12, 0x00, 0x00, ActionCategory.MACRO_FIRE),
        ButtonActionDef(22, "Easy Aim (Sniper DPI)", 0x10, 0x00, 0x03, ActionCategory.DPI),
        ButtonActionDef(23, "LED Loop", 0x29, 0x00, 0x03, ActionCategory.DPI),
        ButtonActionDef(32, "Cut (Ctrl+X)", 0x11, 0x01, 0x1B, ActionCategory.SHORTCUT),
        ButtonActionDef(33, "Copy (Ctrl+C)", 0x11, 0x01, 0x06, ActionCategory.SHORTCUT),
        ButtonActionDef(34, "Paste (Ctrl+V)", 0x11, 0x01, 0x19, ActionCategory.SHORTCUT),
        ButtonActionDef(35, "Open (Ctrl+O)", 0x11, 0x01, 0x12, ActionCategory.SHORTCUT),
        ButtonActionDef(36, "Save (Ctrl+S)", 0x11, 0x01, 0x16, ActionCategory.SHORTCUT),
        ButtonActionDef(37, "Find (Ctrl+F)", 0x11, 0x01, 0x09, ActionCategory.SHORTCUT),
        ButtonActionDef(38, "Redo (Ctrl+Y)", 0x11, 0x01, 0x1C, ActionCategory.SHORTCUT),
        ButtonActionDef(39, "Undo (Ctrl+Z)", 0x11, 0x01, 0x1D, ActionCategory.SHORTCUT),
        ButtonActionDef(40, "Select All (Ctrl+A)", 0x11, 0x01, 0x04, ActionCategory.SHORTCUT),
        ButtonActionDef(41, "Print (Ctrl+P)", 0x11, 0x01, 0x13, ActionCategory.SHORTCUT),
        ButtonActionDef(42, "Close Window (Alt+F4)", 0x11, 0x04, 0x3D, ActionCategory.SHORTCUT),
        ButtonActionDef(43, "Swap Windows (Alt+Tab)", 0x11, 0x04, 0x2B, ActionCategory.SHORTCUT),
        ButtonActionDef(44, "Show Desktop (Win+D)", 0x11, 0x08, 0x07, ActionCategory.SHORTCUT),
        ButtonActionDef(45, "Run Dialog (Win+R)", 0x11, 0x08, 0x15, ActionCategory.SHORTCUT),
        ButtonActionDef(46, "Lock Screen (Win+L)", 0x11, 0x08, 0x0F, ActionCategory.SHORTCUT),
        ButtonActionDef(48, "Zoom In (Ctrl++)", 0x11, 0x01, 0x2E, ActionCategory.SHORTCUT),
        ButtonActionDef(49, "Zoom Out (Ctrl+-)", 0x11, 0x01, 0x2D, ActionCategory.SHORTCUT),
        ButtonActionDef(64, "Media Player", 0x15, 0x00, 0x00, ActionCategory.MEDIA),
        ButtonActionDef(65, "Play / Pause", 0x18, 0x00, 0x00, ActionCategory.MEDIA),
        ButtonActionDef(66, "Media Stop", 0x19, 0x00, 0x00, ActionCategory.MEDIA),
        ButtonActionDef(67, "Previous Track", 0x16, 0x00, 0x00, ActionCategory.MEDIA),
        ButtonActionDef(68, "Next Track", 0x17, 0x00, 0x00, ActionCategory.MEDIA),
        ButtonActionDef(69, "Volume Up", 0x1B, 0x00, 0x00, ActionCategory.MEDIA),
        ButtonActionDef(70, "Volume Down", 0x1C, 0x00, 0x00, ActionCategory.MEDIA),
        ButtonActionDef(71, "Mute", 0x1A, 0x00, 0x00, ActionCategory.MEDIA),
        ButtonActionDef(80, "Browser Home", 0x25, 0x00, 0x00, ActionCategory.BROWSER),
        ButtonActionDef(81, "Browser Favorites", 0x11, 0x03, 0x12, ActionCategory.BROWSER),
        ButtonActionDef(82, "Browser Forward", 0x20, 0x00, 0x00, ActionCategory.BROWSER),
        ButtonActionDef(83, "Browser Backward", 0x21, 0x00, 0x00, ActionCategory.BROWSER),
        ButtonActionDef(84, "Browser Stop", 0x22, 0x00, 0x00, ActionCategory.BROWSER),
        ButtonActionDef(85, "Browser Refresh", 0x24, 0x00, 0x00, ActionCategory.BROWSER),
        ButtonActionDef(86, "Browser Search", 0x26, 0x00, 0x00, ActionCategory.BROWSER),
        ButtonActionDef(87, "Email", 0x1E, 0x00, 0x00, ActionCategory.BROWSER),
        ButtonActionDef(88, "Calculator", 0x1D, 0x00, 0x00, ActionCategory.BROWSER),
        ButtonActionDef(89, "My Computer", 0x23, 0x00, 0x00, ActionCategory.BROWSER),
    )

    val BUTTON_ACTIONS: Map<Int, ButtonActionDef> = BUTTON_ACTIONS_LIST.associateBy { it.id }

    val PHYSICAL_CONTROLS: List<PhysicalControl> = listOf(
        PhysicalControl(0, 1, "Left Click", 156f / 400f, 150f / 240f),
        PhysicalControl(1, 2, "Right Click", 48f / 400f, 113f / 240f),
        PhysicalControl(2, 3, "Middle Click", 112f / 400f, 100f / 240f),
        PhysicalControl(7, 4, "Forward (Side 1)", 275f / 400f, 118f / 240f),
        PhysicalControl(6, 5, "Backward (Side 2)", 315f / 400f, 92f / 240f),
        PhysicalControl(3, 6, "DPI Button", 240f / 400f, 188f / 240f),
        PhysicalControl(4, 7, "Fire Button", 205f / 400f, 62f / 240f),
        PhysicalControl(16, 8, "Scroll Up", 150f / 400f, 78f / 240f),
        PhysicalControl(17, 9, "Scroll Down", 86f / 400f, 128f / 240f),
    )

    val HID_KEYCODES: Map<String, Int> = linkedMapOf<String, Int>().apply {
        for (i in 0 until 26) put(('A' + i).toString(), 0x04 + i)
        put("1", 0x1E); put("2", 0x1F); put("3", 0x20); put("4", 0x21); put("5", 0x22)
        put("6", 0x23); put("7", 0x24); put("8", 0x25); put("9", 0x26); put("0", 0x27)
        put("Enter", 0x28); put("Escape", 0x29); put("Backspace", 0x2A); put("Tab", 0x2B); put("Space", 0x2C)
        put("-", 0x2D); put("=", 0x2E); put("[", 0x2F); put("]", 0x30); put("\\", 0x31)
        put(";", 0x33); put("'", 0x34); put("`", 0x35); put(",", 0x36); put(".", 0x37); put("/", 0x38)
        for (i in 1..12) put("F$i", 0x39 + i)
        for (i in 13..24) put("F$i", 0x68 + i - 13)
        put("PrintScreen", 0x46); put("Insert", 0x49); put("Home", 0x4A); put("PageUp", 0x4B)
        put("Delete", 0x4C); put("End", 0x4D); put("PageDown", 0x4E)
        put("Right", 0x4F); put("Left", 0x50); put("Down", 0x51); put("Up", 0x52)
    }

    val HID_KEYNAMES: Map<Int, String> = HID_KEYCODES.entries.associate { (k, v) -> v to k }

    val DEFAULT_BUTTON_IDS: List<Int> = listOf(
        1, 2, 3, 6, 10, 0, 5, 4, 0, 0, 0, 0, 0, 0, 0, 0, 11, 12,
    )

    val DEFAULT_DPI_VALUES: List<Int> = listOf(800, 1600, 3200, 4800, 8000, 22000, 16000, 22000)
    val DEFAULT_DPI_ENABLED: List<Boolean> = listOf(true, true, true, true, true, true, false, false)
    val DEFAULT_DPI_COLORS: List<RgbColor> = listOf(
        RgbColor(255, 0, 0),
        RgbColor(0, 255, 0),
        RgbColor(0, 0, 255),
        RgbColor(255, 255, 0),
        RgbColor(0, 255, 255),
        RgbColor(255, 0, 255),
        RgbColor(255, 64, 0),
        RgbColor(255, 255, 255),
    )

    fun formatShortcut(modMask: Int, hidKey: Int): String {
        val parts = mutableListOf<String>()
        if ((modMask and 0x01) != 0) parts.add("Ctrl")
        if ((modMask and 0x02) != 0) parts.add("Shift")
        if ((modMask and 0x04) != 0) parts.add("Alt")
        if ((modMask and 0x08) != 0) parts.add("Super")
        parts.add(HID_KEYNAMES[hidKey] ?: "0x%02X".format(hidKey))
        return parts.joinToString("+")
    }
}

