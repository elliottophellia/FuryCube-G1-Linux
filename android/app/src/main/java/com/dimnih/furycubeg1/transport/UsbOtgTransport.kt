package com.dimnih.furycubeg11.transport

import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.hardware.usb.UsbConstants
import android.hardware.usb.UsbDevice
import android.hardware.usb.UsbDeviceConnection
import android.hardware.usb.UsbEndpoint
import android.hardware.usb.UsbInterface
import android.hardware.usb.UsbManager
import android.os.Build
import com.dimnih.furycubeg11.protocol.G11Encoding
import com.dimnih.furycubeg11.protocol.G11Ids
import com.dimnih.furycubeg11.protocol.G11Packets
import com.dimnih.furycubeg11.protocol.G11Parsers
import com.dimnih.furycubeg11.protocol.G11Settings
import com.dimnih.furycubeg11.protocol.MacroDef
import com.dimnih.furycubeg11.protocol.TelemetryEvent
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext

/**
 * Direct USB-OTG HID transport for FuryCube G11 (`1d57:fa60 / fa65 / 2047`).
 *
 * Uses USB HID class control transfers (`SET_REPORT` / `GET_REPORT`, Feature type `0x03`)
 * on the vendor configuration interface (typically interface 2 on the 2.4 GHz dongle).
 */
class UsbOtgTransport(
    private val context: Context,
    private val onPacketLog: (PacketLogEntry) -> Unit,
) : MouseTransport {
    override val kind: TransportKind = TransportKind.USB_OTG

    companion object {
        const val ACTION_USB_PERMISSION = "com.dimnih.furycubeg11.USB_PERMISSION"
        private const val USB_DIR_OUT_CLASS_IFACE = 0x21
        private const val USB_DIR_IN_CLASS_IFACE = 0xA1
        private const val HID_REQ_GET_REPORT = 0x01
        private const val HID_REQ_SET_REPORT = 0x09
        private const val HID_REPORT_TYPE_FEATURE = 0x0300
    }

    private fun usbManager(): UsbManager =
        context.getSystemService(Context.USB_SERVICE) as UsbManager

    fun findG11Device(): UsbDevice? =
        usbManager().deviceList.values.firstOrNull { dev ->
            dev.vendorId == G11Ids.VENDOR_ID && dev.productId in G11Ids.PRODUCT_IDS
        }

    fun hasPermission(device: UsbDevice): Boolean = usbManager().hasPermission(device)

    fun requestPermission(device: UsbDevice) {
        val flags = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            PendingIntent.FLAG_MUTABLE
        } else {
            0
        }
        val intent = PendingIntent.getBroadcast(context, 0, Intent(ACTION_USB_PERMISSION), flags)
        usbManager().requestPermission(device, intent)
    }

    private fun pickConfigInterface(device: UsbDevice): UsbInterface? {
        val hidIfaces = (0 until device.interfaceCount)
            .map { device.getInterface(it) }
            .filter { it.interfaceClass == UsbConstants.USB_CLASS_HID }
        // On G11 2.4 GHz dongle: iface 0 = mouse, iface 1 = keyboard/consumer, iface 2 = vendor config
        return hidIfaces.firstOrNull { it.interfaceProtocol == 0 && it.id >= 2 }
            ?: hidIfaces.lastOrNull()
    }

    private suspend fun <T> withConfigInterface(block: suspend (UsbDeviceConnection, UsbInterface) -> T): T =
        withContext(Dispatchers.IO) {
            val device = findG11Device()
                ?: error("FuryCube G11 USB device not found. Attach the 2.4 GHz dongle via USB-OTG.")
            val mgr = usbManager()
            if (!mgr.hasPermission(device)) {
                requestPermission(device)
                error("Waiting for Android USB permission prompt. Approve it and tap Detect again.")
            }
            val iface = pickConfigInterface(device)
                ?: error("No HID vendor configuration interface exposed on ${device.deviceName}.")
            val conn = mgr.openDevice(device)
                ?: error("Failed to open USB device ${device.deviceName}.")
            if (!conn.claimInterface(iface, true)) {
                conn.close()
                error("Could not claim USB HID interface #${iface.id}.")
            }
            try {
                block(conn, iface)
            } finally {
                conn.releaseInterface(iface)
                conn.close()
            }
        }

    private fun setFeature(conn: UsbDeviceConnection, iface: UsbInterface, payload: ByteArray, note: String) {
        val rid = payload[0].toInt() and 0xFF
        val transferred = conn.controlTransfer(
            USB_DIR_OUT_CLASS_IFACE,
            HID_REQ_SET_REPORT,
            HID_REPORT_TYPE_FEATURE or rid,
            iface.id,
            payload,
            payload.size,
            1500,
        )
        if (transferred < 0) {
            error("USB controlTransfer SetFeature(0x%02X) failed ($transferred).".format(rid))
        }
        onPacketLog(PacketLogEntry(System.currentTimeMillis(), "TX", "0x%02X".format(rid), G11Encoding.toHex(payload), note))
    }

    private fun getFeature(conn: UsbDeviceConnection, iface: UsbInterface, rid: Int, length: Int, note: String): ByteArray {
        val buf = ByteArray(length)
        buf[0] = (rid and 0xFF).toByte()
        val n = conn.controlTransfer(
            USB_DIR_IN_CLASS_IFACE,
            HID_REQ_GET_REPORT,
            HID_REPORT_TYPE_FEATURE or (rid and 0xFF),
            iface.id,
            buf,
            buf.size,
            1500,
        )
        if (n < 0) {
            error("USB controlTransfer GetFeature(0x%02X) failed ($n).".format(rid))
        }
        val slice = buf.copyOfRange(0, n)
        onPacketLog(PacketLogEntry(System.currentTimeMillis(), "RX", "0x%02X".format(rid), G11Encoding.toHex(slice), note))
        return slice
    }

    override suspend fun detect(): ConnectionStatus = withContext(Dispatchers.IO) {
        val dev = findG11Device()
        if (dev == null) {
            ConnectionStatus(
                connected = false,
                kind = kind,
                deviceLabel = "No USB-OTG mouse",
                detail = "Plug in the 2.4 GHz dongle (1d57:fa60) via an OTG adapter",
            )
        } else {
            val perm = if (hasPermission(dev)) "ready" else "permission required"
            ConnectionStatus(
                connected = hasPermission(dev),
                kind = kind,
                deviceLabel = dev.productName ?: "FuryCube G11",
                detail = "%04x:%04x • USB %s (%s)".format(dev.vendorId, dev.productId, dev.deviceName, perm),
            )
        }
    }

    override suspend fun readSettings(base: G11Settings): G11Settings = withConfigInterface { conn, iface ->
        suspend fun query(rid: Int, len: Int, label: String): ByteArray {
            repeat(6) {
                setFeature(conn, iface, G11Packets.buildQueryPacket(rid, len, 1), "Query $label")
                delay(140)
                val raw = getFeature(conn, iface, rid, len, "Read $label")
                if (raw.isNotEmpty() && (raw[0].toInt() and 0xFF) == rid) return raw
                delay(80)
            }
            error("The mouse did not answer query 0x%02X. Move the mouse to wake it and retry.".format(rid))
        }

        var cfg = base
        val (rateHz, _) = G11Parsers.parsePollingRateResponse(query(0x06, 9, "Polling Rate"))
        cfg = cfg.copy(pollingRateHz = rateHz)
        cfg = G11Parsers.parseDpiSensorResponse(query(0x04, 0x38, "DPI & Sensor"), cfg)
        cfg = G11Parsers.parseLightResponse(query(0x05, 0x0F, "Lighting & Debounce"), cfg)
        runCatching {
            setFeature(conn, iface, G11Packets.buildQueryPacket(0x08, 0x3B, 1), "Query Button Map")
            delay(150)
            val raw8 = getFeature(conn, iface, 0x08, 0x3B, "Read Button Map")
            if (raw8.isNotEmpty() && (raw8[0].toInt() and 0xFF) == 0x08) {
                cfg = G11Parsers.parseButtonMapResponse(raw8, cfg)
            }
        }
        cfg
    }

    override suspend fun writeSettings(cfg: G11Settings, includeButtons: Boolean) =
        withConfigInterface { conn, iface ->
            val safeButtons = cfg.buttons.toMutableList()
            if (1 !in safeButtons) safeButtons[0] = 1
            val packets = mutableListOf(
                G11Packets.buildSyncPacket() to "Sync",
                G11Packets.buildDpiSensorPacket(cfg) to "DPI & Sensor",
                G11Packets.buildLightDebouncePacket(cfg) to "Lighting & Debounce",
                G11Packets.buildPollingRatePacket(cfg.pollingRateHz) to "Polling Rate",
                G11Packets.buildMoveWakePacket(cfg.moveWake) to "Keys 2+4 Hotkey",
            )
            if (includeButtons) {
                packets.add(
                    G11Packets.buildButtonMapPacket(
                        safeButtons,
                        fireDelayMs = cfg.fireDelayMs,
                        shortcuts = cfg.shortcuts,
                        buttonMacros = cfg.buttonMacros,
                        softFire = false, // Hardware USB OTG uses native firmware mode
                    ) to "Button Map",
                )
            }
            for ((pkt, note) in packets) {
                setFeature(conn, iface, pkt, note)
                delay(300)
            }
        }

    override suspend fun factoryReset(): G11Settings {
        val factory = G11Settings(softFire = false)
        writeSettings(factory, includeButtons = true)
        return factory
    }

    override suspend fun uploadMacro(slot: Int, macro: MacroDef) = withConfigInterface { conn, iface ->
        setFeature(conn, iface, G11Packets.buildSyncPacket(), "Sync before macro")
        delay(250)
        G11Packets.buildMacroPackets(slot, macro).forEachIndexed { i, chunk ->
            setFeature(conn, iface, chunk, "Macro slot ${slot + 1} chunk ${i + 1}/3")
            delay(300)
        }
    }

    override suspend fun pollTelemetry(): List<TelemetryEvent> = withContext(Dispatchers.IO) {
        val dev = findG11Device() ?: return@withContext emptyList()
        if (!hasPermission(dev)) return@withContext emptyList()
        val iface = pickConfigInterface(dev) ?: return@withContext emptyList()
        var epIn: UsbEndpoint? = null
        for (i in 0 until iface.endpointCount) {
            val ep = iface.getEndpoint(i)
            if (ep.direction == UsbConstants.USB_DIR_IN && ep.type == UsbConstants.USB_ENDPOINT_XFER_INT) {
                epIn = ep
                break
            }
        }
        val endpoint = epIn ?: return@withContext emptyList()
        val conn = usbManager().openDevice(dev) ?: return@withContext emptyList()
        if (!conn.claimInterface(iface, true)) {
            conn.close()
            return@withContext emptyList()
        }
        val events = mutableListOf<TelemetryEvent>()
        try {
            val buf = ByteArray(64)
            val n = conn.bulkTransfer(endpoint, buf, buf.size, 60)
            if (n > 0) {
                val slice = buf.copyOfRange(0, n)
                G11Parsers.parseTelemetryReport(slice)?.let {
                    events.add(it)
                    onPacketLog(PacketLogEntry(System.currentTimeMillis(), "RX", "0x03", G11Encoding.toHex(slice), "Telemetry"))
                }
            }
        } finally {
            conn.releaseInterface(iface)
            conn.close()
        }
        events
    }
}

