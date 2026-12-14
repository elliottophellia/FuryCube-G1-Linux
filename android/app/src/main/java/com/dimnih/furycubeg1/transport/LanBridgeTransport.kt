package com.dimnih.furycubeg11.transport

import com.dimnih.furycubeg11.protocol.G11Settings
import com.dimnih.furycubeg11.protocol.MacroDef
import com.dimnih.furycubeg11.protocol.TelemetryEvent
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.HttpURLConnection
import java.net.InetAddress
import java.net.URL

data class DiscoveredBridge(
    val host: String,
    val port: Int,
    val hostname: String,
    val deviceName: String?,
    val connected: Boolean,
    val pinRequired: Boolean,
)

/**
 * Talks to `furycube-g11 serve` running on the Linux PC.
 *
 * Works seamlessly on both physical Android devices (over Wi-Fi) and the Android
 * Emulator via the host loopback gateway (`10.0.2.2:8765`).
 */
class LanBridgeTransport(
    var host: String = "10.0.2.2",
    var port: Int = 8765,
    var pin: String = "",
    private val onPacketLog: (PacketLogEntry) -> Unit,
) : MouseTransport {
    override val kind: TransportKind = TransportKind.LAN_BRIDGE

    companion object {
        private const val DISCOVERY_MAGIC = "FURYCUBE_G11_DISCOVER_V1"
        private const val DISCOVERY_PORT = 8766
    }

    private fun baseUrl(): String = "http://${host.trim()}:$port"

    private suspend fun request(method: String, path: String, body: JSONObject? = null): JSONObject =
        withContext(Dispatchers.IO) {
            val conn = (URL("${baseUrl()}$path").openConnection() as HttpURLConnection).apply {
                requestMethod = method
                connectTimeout = 2500
                readTimeout = 8000
                setRequestProperty("Accept", "application/json")
                if (pin.isNotBlank()) setRequestProperty("X-Bridge-Pin", pin.trim())
                if (body != null) {
                    doOutput = true
                    setRequestProperty("Content-Type", "application/json; charset=utf-8")
                }
            }
            try {
                if (body != null) {
                    conn.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
                }
                val code = conn.responseCode
                val stream = if (code in 200..299) conn.inputStream else conn.errorStream
                val text = stream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() }.orEmpty()
                val json = if (text.isNotBlank()) JSONObject(text) else JSONObject()
                if (code !in 200..299 || (json.has("ok") && !json.optBoolean("ok", true))) {
                    val msg = json.optString("error", "Bridge HTTP $code")
                    error(msg)
                }
                json.optJSONObject("packets")?.let { logBridgePackets(it, if (path == "/api/v1/sync") "RX" else "TX", path) }
                json
            } finally {
                conn.disconnect()
            }
        }

    private fun logBridgePackets(packets: JSONObject, dir: String, path: String) {
        val now = System.currentTimeMillis()
        packets.keys().forEach { key ->
            val rid = key.removePrefix("report_")
            onPacketLog(PacketLogEntry(now, dir, rid, packets.optString(key), "Bridge $path"))
        }
    }

    suspend fun discoverBridges(): List<DiscoveredBridge> = withContext(Dispatchers.IO) {
        val results = mutableListOf<DiscoveredBridge>()
        // 1. Check emulator host gateway 10.0.2.2 directly
        runCatching {
            val h = probeHost("10.0.2.2", port)
            if (h != null) results.add(h)
        }
        // 2. Broadcast UDP discovery packet on LAN
        runCatching {
            DatagramSocket().use { sock ->
                sock.broadcast = true
                sock.soTimeout = 700
                val bytes = DISCOVERY_MAGIC.toByteArray(Charsets.UTF_8)
                val pkt = DatagramPacket(bytes, bytes.size, InetAddress.getByName("255.255.255.255"), DISCOVERY_PORT)
                sock.send(pkt)
                val rx = ByteArray(1024)
                val deadline = System.currentTimeMillis() + 700
                while (System.currentTimeMillis() < deadline) {
                    val replyPkt = DatagramPacket(rx, rx.size)
                    try {
                        sock.receive(replyPkt)
                    } catch (_: Exception) {
                        break
                    }
                    val txt = String(replyPkt.data, 0, replyPkt.length, Charsets.UTF_8)
                    val obj = JSONObject(txt)
                    val ip = replyPkt.address.hostAddress ?: continue
                    if (results.none { it.host == ip }) {
                        results.add(
                            DiscoveredBridge(
                                host = ip,
                                port = obj.optInt("port", 8765),
                                hostname = obj.optString("hostname", ip),
                                deviceName = obj.optString("device").ifBlank { null },
                                connected = obj.optBoolean("connected", false),
                                pinRequired = obj.optBoolean("pin_required", false),
                            ),
                        )
                    }
                }
            }
        }
        results
    }

    private fun probeHost(targetHost: String, targetPort: Int): DiscoveredBridge? {
        val conn = (URL("http://$targetHost:$targetPort/api/v1/health").openConnection() as HttpURLConnection).apply {
            connectTimeout = 900
            readTimeout = 900
        }
        return try {
            if (conn.responseCode != 200) return null
            val obj = JSONObject(conn.inputStream.bufferedReader().readText())
            val devObj = obj.optJSONObject("device")
            DiscoveredBridge(
                host = targetHost,
                port = targetPort,
                hostname = "Emulator Host ($targetHost)",
                deviceName = devObj?.optString("name"),
                connected = obj.optBoolean("connected", false),
                pinRequired = obj.optBoolean("pin_required", false),
            )
        } finally {
            conn.disconnect()
        }
    }

    override suspend fun detect(): ConnectionStatus {
        val health = request("GET", "/api/v1/health")
        val dev = health.optJSONObject("device")
        val connected = health.optBoolean("connected", false)
        return ConnectionStatus(
            connected = connected,
            kind = kind,
            deviceLabel = if (connected && dev != null) dev.optString("name", "FuryCube G11") else "Bridge online (no mouse)",
            detail = if (connected && dev != null) {
                "${dev.optString("vendor_id")}:${dev.optString("product_id")} via $host:$port (${dev.optString("path")})"
            } else {
                "Connected to $host:$port — plug G11 dongle into Linux host"
            },
            batteryPercent = if (health.isNull("battery_percent")) null else health.optInt("battery_percent"),
            charging = health.optBoolean("charging", false),
        )
    }

    override suspend fun readSettings(base: G11Settings): G11Settings {
        val res = request("POST", "/api/v1/sync", JSONObject())
        return G11Settings.fromJson(res.getJSONObject("settings"))
    }

    override suspend fun writeSettings(cfg: G11Settings, includeButtons: Boolean) {
        val body = JSONObject().apply {
            put("settings", cfg.toJson())
            put("include_buttons", includeButtons)
        }
        request("POST", "/api/v1/apply", body)
    }

    override suspend fun factoryReset(): G11Settings {
        val res = request("POST", "/api/v1/reset", JSONObject())
        return G11Settings.fromJson(res.getJSONObject("settings"))
    }

    override suspend fun uploadMacro(slot: Int, macro: MacroDef) {
        request("POST", "/api/v1/macro/$slot", macro.toJson())
    }

    override suspend fun pollTelemetry(): List<TelemetryEvent> {
        val res = runCatching { request("GET", "/api/v1/telemetry") }.getOrNull() ?: return emptyList()
        val batt = if (res.isNull("battery_percent")) null else res.optInt("battery_percent")
        val chg = res.optBoolean("charging", false)
        val stage = res.optInt("active_dpi_stage", -1).takeIf { it in 1..8 }
        val rate = res.optInt("polling_rate_hz", -1).takeIf { it > 0 }
        val lmode = res.optInt("light_mode", -1).takeIf { it in 0..11 }
        return listOf(TelemetryEvent(batt, chg, stage, rate, lmode))
    }
}

