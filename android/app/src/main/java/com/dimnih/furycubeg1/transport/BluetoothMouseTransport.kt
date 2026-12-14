package com.dimnih.furycubeg1.transport

import android.Manifest
import android.annotation.SuppressLint
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattDescriptor
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothProfile
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanResult
import android.bluetooth.le.ScanSettings
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.content.ContextCompat
import com.dimnih.furycubeg1.protocol.G1Encoding
import com.dimnih.furycubeg1.protocol.G1Packets
import com.dimnih.furycubeg1.protocol.G1Tables
import com.dimnih.furycubeg1.protocol.G1Settings
import com.dimnih.furycubeg1.protocol.MacroDef
import com.dimnih.furycubeg1.protocol.TelemetryEvent
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import java.util.UUID

data class BleMouseCandidate(
    val name: String,
    val address: String,
    val rssi: Int,
    val bonded: Boolean,
    val isG1Match: Boolean,
)

/**
 * Direct Bluetooth Low Energy (BLE) transport for FuryCube G1 in BLE mode (`G1*`).
 *
 * Scans for nearby BLE HID mice (plus already-bonded Bluetooth devices), connects via
 * [BluetoothGatt], reads standard Battery Service (`0x180F`), and discovers HID Service
 * (`0x1812`) or BK3633 vendor GATT characteristics for writing feature packets.
 */
@SuppressLint("MissingPermission")
class BluetoothMouseTransport(
    private val context: Context,
    private val onPacketLog: (PacketLogEntry) -> Unit,
) : MouseTransport {
    override val kind: TransportKind = TransportKind.BLUETOOTH_LE

    companion object {
        private val UUID_HID_SERVICE = UUID.fromString("00001812-0000-1000-8000-00805f9b34fb")
        private val UUID_HID_REPORT = UUID.fromString("00002a4d-0000-1000-8000-00805f9b34fb")
        private val UUID_BATTERY_SERVICE = UUID.fromString("0000180f-0000-1000-8000-00805f9b34fb")
        private val UUID_BATTERY_LEVEL = UUID.fromString("00002a19-0000-1000-8000-00805f9b34fb")
        private val UUID_REPORT_REF = UUID.fromString("00002908-0000-1000-8000-00805f9b34fb")
    }

    private var activeGatt: BluetoothGatt? = null
    private var activeAddress: String? = null
    private var activeName: String? = null
    private var isConnected = false
    private var lastBattery: Int? = null
    private var writableFeatureChars: List<BluetoothGattCharacteristic> = emptyList()
    private var batteryChar: BluetoothGattCharacteristic? = null

    private var connectDeferred: CompletableDeferred<Boolean>? = null
    private var readDeferred: CompletableDeferred<ByteArray?>? = null
    private var writeDeferred: CompletableDeferred<Boolean>? = null

    private fun bluetoothManager(): BluetoothManager? =
        context.getSystemService(Context.BLUETOOTH_SERVICE) as? BluetoothManager

    private fun adapter(): BluetoothAdapter? = bluetoothManager()?.adapter

    fun requiredPermissions(): Array<String> = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
        arrayOf(Manifest.permission.BLUETOOTH_SCAN, Manifest.permission.BLUETOOTH_CONNECT)
    } else {
        arrayOf(Manifest.permission.BLUETOOTH, Manifest.permission.BLUETOOTH_ADMIN)
    }

    fun hasPermissions(): Boolean = requiredPermissions().all { perm ->
        ContextCompat.checkSelfPermission(context, perm) == PackageManager.PERMISSION_GRANTED
    }

    fun isBluetoothEnabled(): Boolean = adapter()?.isEnabled == true

    private fun isG1Name(name: String?): Boolean {
        val u = name?.uppercase() ?: return false
        return listOf("G1", "FURYCUBE", "EVISION", "E-YOOSO", "XENTA", "3-MODE").any { it in u }
    }

    fun bondedCandidates(): List<BleMouseCandidate> {
        if (!hasPermissions()) return emptyList()
        val devices = runCatching { adapter()?.bondedDevices.orEmpty() }.getOrDefault(emptySet())
        return devices.map { dev ->
            val nm = dev.name ?: "Bluetooth Device"
            BleMouseCandidate(
                name = nm,
                address = dev.address,
                rssi = -45,
                bonded = true,
                isG1Match = isG1Name(nm),
            )
        }.sortedByDescending { it.isG1Match }
    }

    suspend fun scanNearby(durationMs: Long = 3500L, includeAll: Boolean = false): List<BleMouseCandidate> =
        withContext(Dispatchers.IO) {
            if (!hasPermissions()) error("Grant Bluetooth permissions first.")
            val bt = adapter() ?: error("Bluetooth adapter not available on this device.")
            if (!bt.isEnabled) error("Turn on Bluetooth in Android Settings first.")
            val scanner = bt.bluetoothLeScanner ?: error("BLE scanner unavailable on this device.")

            val found = linkedMapOf<String, BleMouseCandidate>()
            bondedCandidates().forEach { if (includeAll || it.isG1Match) found[it.address] = it }

            val cb = object : ScanCallback() {
                override fun onScanResult(callbackType: Int, result: ScanResult) {
                    val dev = result.device ?: return
                    val nm = dev.name ?: result.scanRecord?.deviceName ?: "BLE Device"
                    val hasHid = result.scanRecord?.serviceUuids?.any { it.uuid == UUID_HID_SERVICE } == true
                    val matched = isG1Name(nm) || hasHid
                    if (includeAll || matched) {
                        found[dev.address] = BleMouseCandidate(
                            name = nm,
                            address = dev.address,
                            rssi = result.rssi,
                            bonded = dev.bondState == BluetoothDevice.BOND_BONDED,
                            isG1Match = matched,
                        )
                    }
                }
            }
            val settings = ScanSettings.Builder().setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY).build()
            scanner.startScan(null, settings, cb)
            delay(durationMs)
            runCatching { scanner.stopScan(cb) }
            found.values.sortedWith(compareByDescending<BleMouseCandidate> { it.isG1Match }.thenByDescending { it.rssi })
        }

    suspend fun connectToAddress(address: String): ConnectionStatus = withContext(Dispatchers.IO) {
        if (!hasPermissions()) error("Bluetooth permissions are missing.")
        val bt = adapter() ?: error("Bluetooth adapter not found.")
        val device = bt.getRemoteDevice(address)
        disconnect()

        val deferred = CompletableDeferred<Boolean>()
        connectDeferred = deferred
        activeAddress = address
        activeName = device.name ?: "FuryCube G1 BLE"

        val gattCallback = object : BluetoothGattCallback() {
            override fun onConnectionStateChange(gatt: BluetoothGatt, status: Int, newState: Int) {
                if (newState == BluetoothProfile.STATE_CONNECTED && status == BluetoothGatt.GATT_SUCCESS) {
                    isConnected = true
                    gatt.discoverServices()
                } else if (newState == BluetoothProfile.STATE_DISCONNECTED) {
                    isConnected = false
                    deferred.complete(false)
                }
            }

            override fun onServicesDiscovered(gatt: BluetoothGatt, status: Int) {
                if (status != BluetoothGatt.GATT_SUCCESS) {
                    deferred.complete(false)
                    return
                }
                batteryChar = gatt.getService(UUID_BATTERY_SERVICE)?.getCharacteristic(UUID_BATTERY_LEVEL)
                val hidChars = gatt.services.flatMap { svc ->
                    svc.characteristics.filter { ch ->
                        val props = ch.properties
                        val canWrite = (props and (BluetoothGattCharacteristic.PROPERTY_WRITE or BluetoothGattCharacteristic.PROPERTY_WRITE_NO_RESPONSE)) != 0
                        val isVendorSvc = svc.uuid.toString().startsWith("0000ff", ignoreCase = true)
                        (svc.uuid == UUID_HID_SERVICE && ch.uuid == UUID_HID_REPORT && canWrite) || (isVendorSvc && canWrite)
                    }
                }
                writableFeatureChars = hidChars
                onPacketLog(
                    PacketLogEntry(
                        System.currentTimeMillis(),
                        "RX",
                        "GATT",
                        "services=${gatt.services.size} writable=${hidChars.size}",
                        "BLE GATT services discovered",
                    ),
                )
                deferred.complete(true)
            }

            @Deprecated("Deprecated in API 33; still called on Android 13 when needed")
            override fun onCharacteristicRead(gatt: BluetoothGatt, ch: BluetoothGattCharacteristic, status: Int) {
                if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {
                    @Suppress("DEPRECATION")
                    readDeferred?.complete(if (status == BluetoothGatt.GATT_SUCCESS) ch.value else null)
                }
            }

            override fun onCharacteristicRead(
                gatt: BluetoothGatt,
                ch: BluetoothGattCharacteristic,
                value: ByteArray,
                status: Int,
            ) {
                readDeferred?.complete(if (status == BluetoothGatt.GATT_SUCCESS) value else null)
            }

            override fun onCharacteristicWrite(gatt: BluetoothGatt, ch: BluetoothGattCharacteristic, status: Int) {
                writeDeferred?.complete(status == BluetoothGatt.GATT_SUCCESS)
            }
        }

        activeGatt = device.connectGatt(context, false, gattCallback, BluetoothDevice.TRANSPORT_LE)
        val ok = withTimeoutOrNull(8000L) { deferred.await() } == true
        if (!ok) {
            disconnect()
            error("Timed out connecting to ${device.name ?: address} over Bluetooth LE.")
        }
        pollTelemetry()
        detect()
    }

    fun disconnect() {
        runCatching { activeGatt?.disconnect(); activeGatt?.close() }
        activeGatt = null
        isConnected = false
        writableFeatureChars = emptyList()
        batteryChar = null
    }

    private suspend fun writePacket(payload: ByteArray, note: String) {
        val gatt = activeGatt ?: error("Connect to a Bluetooth G1 mouse first.")
        val target = writableFeatureChars.firstOrNull { ch ->
            // Prefer Feature report characteristics when descriptor 0x2908 marks type == 3 (Feature)
            val ref = ch.getDescriptor(UUID_REPORT_REF)
            ref != null
        } ?: writableFeatureChars.firstOrNull()
            ?: error("Connected via BLE, but Android HID host restricts direct 0x1812 feature writes. Use 2.4 GHz USB-OTG or Linux Bridge for full flashing.")

        val def = CompletableDeferred<Boolean>()
        writeDeferred = def
        val ok = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            val type = if ((target.properties and BluetoothGattCharacteristic.PROPERTY_WRITE_NO_RESPONSE) != 0) {
                BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE
            } else {
                BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT
            }
            gatt.writeCharacteristic(target, payload, type) == BluetoothGatt.GATT_SUCCESS
        } else {
            @Suppress("DEPRECATION")
            target.value = payload
            @Suppress("DEPRECATION")
            gatt.writeCharacteristic(target)
        }
        if (ok) withTimeoutOrNull(1500L) { def.await() }
        onPacketLog(
            PacketLogEntry(
                System.currentTimeMillis(),
                "TX",
                "0x%02X".format(payload[0].toInt() and 0xFF),
                G1Encoding.toHex(payload),
                "BLE $note",
            ),
        )
    }

    override suspend fun detect(): ConnectionStatus = withContext(Dispatchers.IO) {
        when {
            !hasPermissions() -> ConnectionStatus(
                connected = false,
                kind = kind,
                deviceLabel = "Permission needed",
                detail = "Tap Grant Bluetooth Permission to scan for your G1",
            )
            !isBluetoothEnabled() -> ConnectionStatus(
                connected = false,
                kind = kind,
                deviceLabel = "Bluetooth Off",
                detail = "Enable Bluetooth on your phone to connect wirelessly",
            )
            isConnected && activeGatt != null -> ConnectionStatus(
                connected = true,
                kind = kind,
                deviceLabel = activeName ?: "FuryCube G1 BLE",
                detail = "${activeAddress ?: ""} • GATT (${writableFeatureChars.size} writable)",
                batteryPercent = lastBattery,
            )
            else -> {
                val bonded = bondedCandidates().firstOrNull { it.isG1Match }
                ConnectionStatus(
                    connected = false,
                    kind = kind,
                    deviceLabel = bonded?.name ?: "Ready to scan",
                    detail = bonded?.let { "Paired (${it.address}) — tap Connect" } ?: "Put G1 switch to BT mode and scan",
                )
            }
        }
    }

    override suspend fun readSettings(base: G1Settings): G1Settings {
        if (!isConnected) error("Connect to your Bluetooth G1 mouse first.")
        pollTelemetry()
        return base
    }

    override suspend fun writeSettings(cfg: G1Settings, includeButtons: Boolean) {
        // The G1 uses a session-based memory protocol: open, write, close.
        writePacket(G1Packets.toReport(G1Packets.buildBeginFrame()), "Begin session")
        delay(150)
        G1Packets.buildWriteSettingsFrame(cfg.profile, G1Packets.buildSettingsBlob(cfg)).forEach { frame ->
            writePacket(G1Packets.toReport(frame), "Write settings")
            delay(200)
        }
        if (includeButtons) {
            val blob = ByteArray(36)
            cfg.keys.take(12).forEach { (key, action) ->
                val pos = key.coerceIn(0, 11) * 3
                blob[pos] = (action and 0xFF).toByte()
                blob[pos + 1] = ((action shr 8) and 0xFF).toByte()
                blob[pos + 2] = ((action shr 16) and 0xFF).toByte()
            }
            G1Packets.buildWriteRegionFrames(blob, cfg.profile * G1Tables.PROFILE_STRIDE + 32)
                .forEach { frame ->
                    writePacket(G1Packets.toReport(frame), "Write keys")
                    delay(200)
                }
        }
        writePacket(G1Packets.toReport(G1Packets.buildCommitFrame()), "Commit session")
    }

    override suspend fun factoryReset(): G1Settings {
        val def = G1Settings()
        writeSettings(def, includeButtons = true)
        return def
    }

    override suspend fun uploadMacro(slot: Int, macro: MacroDef) {
        writePacket(G1Packets.toReport(G1Packets.buildBeginFrame()), "Begin session")
        delay(150)
        val table = ByteArray(G1Tables.MACRO_TABLE_SIZE)
        val pos = slot * G1Tables.MACRO_ENTRY
        table[pos] = macro.repeatMode.toByte()
        table[pos + 1] = macro.repeatCount.toByte()
        table[pos + 2] = macro.steps.size.toByte()
        G1Packets.buildWriteRegionFrames(table).forEachIndexed { idx, frame ->
            writePacket(G1Packets.toReport(frame), "Macro table (${idx + 1})")
            delay(250)
        }
        writePacket(G1Packets.toReport(G1Packets.buildCommitFrame()), "Commit session")
    }

    override suspend fun pollTelemetry(): List<TelemetryEvent> = withContext(Dispatchers.IO) {
        val gatt = activeGatt ?: return@withContext emptyList()
        val ch = batteryChar ?: return@withContext emptyList()
        val def = CompletableDeferred<ByteArray?>()
        readDeferred = def
        if (!gatt.readCharacteristic(ch)) return@withContext emptyList()
        val bytes = withTimeoutOrNull(1200L) { def.await() } ?: return@withContext emptyList()
        val pct = bytes.firstOrNull()?.toInt()?.and(0xFF) ?: return@withContext emptyList()
        if (pct in 0..100) {
            lastBattery = pct
            return@withContext listOf(TelemetryEvent(batteryPercent = pct))
        }
        emptyList()
    }
}

