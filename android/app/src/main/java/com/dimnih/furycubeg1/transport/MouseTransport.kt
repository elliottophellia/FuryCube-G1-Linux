package com.dimnih.furycubeg11.transport

import com.dimnih.furycubeg11.protocol.G11Settings
import com.dimnih.furycubeg11.protocol.MacroDef
import com.dimnih.furycubeg11.protocol.TelemetryEvent

enum class TransportKind(val label: String, val shortLabel: String, val subtitle: String) {
    BLUETOOTH_LE(
        "Bluetooth LE (Direct)",
        "Bluetooth",
        "Pair and scan directly for your G11 mouse over Bluetooth Low Energy",
    ),
    LAN_BRIDGE(
        "Linux Wi-Fi / Emulator Bridge",
        "Bridge",
        "Control the G11 plugged into your Linux PC (Wi-Fi or 10.0.2.2)",
    ),
    USB_OTG(
        "USB-OTG Cable / Dongle",
        "USB-OTG",
        "Plug the 2.4 GHz dongle directly into this phone via OTG adapter",
    ),
    SIMULATOR(
        "Offline Simulator",
        "Simulator",
        "Test all mouse features safely without hardware connected",
    ),
}

data class ConnectionStatus(
    val connected: Boolean = false,
    val kind: TransportKind = TransportKind.LAN_BRIDGE,
    val deviceLabel: String = "Not connected",
    val detail: String = "",
    val batteryPercent: Int? = null,
    val charging: Boolean = false,
)

data class PacketLogEntry(
    val timestampMs: Long,
    val direction: String, // "TX" or "RX"
    val reportId: String,
    val hex: String,
    val note: String,
)

interface MouseTransport {
    val kind: TransportKind
    suspend fun detect(): ConnectionStatus
    suspend fun readSettings(base: G11Settings): G11Settings
    suspend fun writeSettings(cfg: G11Settings, includeButtons: Boolean = true)
    suspend fun factoryReset(): G11Settings
    suspend fun uploadMacro(slot: Int, macro: MacroDef)
    suspend fun pollTelemetry(): List<TelemetryEvent>
}
