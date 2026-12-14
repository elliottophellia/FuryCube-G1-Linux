package com.dimnih.furycubeg1.transport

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
import com.dimnih.furycubeg1.protocol.G1Encoding
import com.dimnih.furycubeg1.protocol.G1Tables
import com.dimnih.furycubeg1.protocol.G1Encoding
import com.dimnih.furycubeg1.protocol.G1Packets
import com.dimnih.furycubeg1.protocol.G1Parsers
import com.dimnih.furycubeg1.protocol.G1Tables
import com.dimnih.furycubeg1.protocol.G1Settings
import com.dimnih.furycubeg1.protocol.MacroDef
import com.dimnih.furycubeg1.protocol.TelemetryEvent
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext

/**
 * Direct USB-OTG HID transport for FuryCube G1 (`320f:226e` wired, `320f:226f` dongle).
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
        const val ACTION_USB_PERMISSION = "com.dimnih.furycubeg1.USB_PERMISSION"
        private const val USB_DIR_OUT_CLASS_IFACE = 0x21
        private const val USB_DIR_IN_CLASS_IFACE = 0xA1
        private const val HID_REQ_GET_REPORT = 0x01
        private const val HID_REQ_SET_REPORT = 0x09
        private const val HID_REPORT_TYPE_FEATURE = 0x0300
    }

    private fun usbManager(): UsbManager =
        context.getSystemService(Context.USB_SERVICE) as UsbManager

    fun findG1Device(): UsbDevice? =
        usbManager().deviceList.values.firstOrNull { dev ->
            dev.vendorId == G1Tables.VENDOR_ID && dev.productId in G1Tables.PRODUCT_IDS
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
        // G1 dongle: iface 0 = mouse (boot), iface 1 = vendor config (page 0xFF1C usage 0x92).
        return hidIfaces.firstOrNull { it.id == 1 } ?: hidIfaces.lastOrNull()
    }

    private suspend fun <T> withConfigInterface(block: suspend (UsbDeviceConnection, UsbInterface) -> T): T =
        withContext(Dispatchers.IO) {
            val device = findG1Device()
                ?: error("FuryCube G1 USB device not found. Attach the 2.4 GHz dongle via USB-OTG.")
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
        onPacketLog(PacketLogEntry(System.currentTimeMillis(), "TX", "0x%02X".format(rid), G1Encoding.toHex(payload), note))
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
        onPacketLog(PacketLogEntry(System.currentTimeMillis(), "RX", "0x%02X".format(rid), G1Encoding.toHex(slice), note))
        return slice
    }

    override suspend fun detect(): ConnectionStatus = withContext(Dispatchers.IO) {
        val dev = findG1Device()
        if (dev == null) {
            ConnectionStatus(
                connected = false,
                kind = kind,
                deviceLabel = "No USB-OTG mouse",
                detail = "Plug in the G1 or its dongle (320f:226e / 320f:226f) via an OTG adapter",
            )
        } else {
            val perm = if (hasPermission(dev)) "ready" else "permission required"
            ConnectionStatus(
                connected = hasPermission(dev),
                kind = kind,
                deviceLabel = dev.productName ?: "FuryCube G1",
                detail = "%04x:%04x • USB %s (%s)".format(dev.vendorId, dev.productId, dev.deviceName, perm),
            )
        }
    }

    /**
     * One request/response exchange: send a frame, read the 64-byte answer and
     * check its sub-function and status. The G1 echoes the request header in
     * its response, which is how the retries stay ordered.
     */
    private suspend fun xact(
        conn: UsbDeviceConnection,
        iface: UsbInterface,
        frame: ByteArray,
        note: String,
        retries: Int = 4,
    ): ByteArray = withContext(Dispatchers.IO) {
        val request = G1Packets.toReport(frame)
        repeat(retries) { attempt ->
            runCatching { setFeature(conn, iface, request, note) }
            delay(120)
            val raw = getFeature(conn, iface, G1Tables.REPORT_ID, G1Tables.FRAME_SIZE, "Read $note")
            if (raw.size >= G1Tables.FRAME_SIZE) {
                val resp = G1Encoding.decodeFrame(raw)
                if (resp.subFn == frame[3] && resp.status == G1Tables.STATUS_OK) return@withContext raw
            }
            delay(80 + attempt * 60)
        }
        error("The mouse did not answer $note. Move the mouse to wake it and retry.")
    }

    override suspend fun readSettings(base: G1Settings): G1Settings = withConfigInterface { conn, iface ->
        val ready = runCatching {
            G1Parsers.parseReady(xact(conn, iface, G1Packets.buildReadyProbeFrame(), "Ready probe"))
        }.getOrDefault(false)
        if (!ready) return@withConfigInterface base

        var cfg = base
        runCatching {
            val header = G1Parsers.parseHeader(xact(conn, iface, G1Packets.buildReadHeaderFrame(), "Header"))
            cfg = cfg.copy(activeStage = if (header.configured) cfg.activeStage else cfg.activeStage)
        }
        // profile region: read enough chunks to cover profile 0 (86 bytes at stride 128)
        runCatching {
            val region = ByteArray(G1Tables.PROFILE_SIZE)
            var off = 0
            while (off < region.size) {
                val len = minOf(G1Tables.PAYLOAD_MAX, region.size - off)
                val chunk = G1Parsers.parseRegionChunk(
                    xact(conn, iface, G1Packets.buildReadRegionFrame(off, len), "Profile region $off"),
                    off,
                )
                chunk.copyInto(region, off, 0, minOf(chunk.size, region.size - off))
                off += G1Tables.PAYLOAD_MAX
            }
            if (region.any { it.toInt() != 0 }) {
                cfg = G1Parsers.parseSettingsBlob(region.copyOfRange(0, G1Tables.SETTINGS_SIZE), 0)
            }
        }
        cfg
    }

    override suspend fun writeSettings(cfg: G1Settings, includeButtons: Boolean) =
        withConfigInterface { conn, iface ->
            xact(conn, iface, G1Packets.buildBeginFrame(), "Begin session")
            delay(120)
            G1Packets.buildWriteSettingsFrame(cfg.profile, G1Packets.buildSettingsBlob(cfg))
                .forEach { frame ->
                    xact(conn, iface, frame, "Write settings")
                    delay(150)
                }
            if (includeButtons) {
                val blob = keysRegion(cfg)
                G1Packets.buildWriteRegionFrames(blob, cfg.profile * G1Tables.PROFILE_STRIDE + 32)
                    .forEach { frame ->
                        xact(conn, iface, frame, "Write keys")
                        delay(150)
                    }
            }
            xact(conn, iface, G1Packets.buildCommitFrame(), "Commit session")
        }

    /** The key assignments live at offset 32 inside the profile region. */
    private fun keysRegion(cfg: G1Settings): ByteArray {
        val blob = ByteArray(36)
        cfg.keys.take(12).forEach { (key, action) ->
            val pos = key.coerceIn(0, 11) * 3
            blob[pos] = (action and 0xFF).toByte()
            blob[pos + 1] = ((action shr 8) and 0xFF).toByte()
            blob[pos + 2] = ((action shr 16) and 0xFF).toByte()
        }
        return blob
    }

    override suspend fun factoryReset(): G1Settings {
        val factory = G1Settings()
        writeSettings(factory, includeButtons = true)
        return factory
    }

    override suspend fun uploadMacro(slot: Int, macro: MacroDef) = withConfigInterface { conn, iface ->
        xact(conn, iface, G1Packets.buildBeginFrame(), "Begin session")
        delay(150)
        val table = ByteArray(G1Tables.MACRO_TABLE_SIZE)
        val pos = slot * G1Tables.MACRO_ENTRY
        table[pos] = macro.repeatMode.toByte()
        table[pos + 1] = macro.repeatCount.toByte()
        table[pos + 2] = macro.steps.size.toByte()
        G1Packets.buildWriteRegionFrames(table).forEachIndexed { i, frame ->
            xact(conn, iface, frame, "Macro table chunk ${i + 1}")
            delay(200)
        }
        xact(conn, iface, G1Packets.buildCommitFrame(), "Commit session")
    }

    override suspend fun pollTelemetry(): List<TelemetryEvent> = withContext(Dispatchers.IO) {
        val dev = findG1Device() ?: return@withContext emptyList()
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
                events.addAll(G1Parsers.parseTelemetryUsages(slice))
                onPacketLog(PacketLogEntry(System.currentTimeMillis(), "RX", "0x04", G1Encoding.toHex(slice), "Telemetry"))
            }
        } finally {
            conn.releaseInterface(iface)
            conn.close()
        }
        events
    }
}

