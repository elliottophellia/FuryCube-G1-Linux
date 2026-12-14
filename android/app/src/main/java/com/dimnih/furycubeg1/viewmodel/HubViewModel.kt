package com.dimnih.furycubeg1.viewmodel

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.dimnih.furycubeg1.data.ProfileRepository
import com.dimnih.furycubeg1.protocol.G1Encoding
import com.dimnih.furycubeg1.protocol.G1Tables
import com.dimnih.furycubeg1.protocol.G1Settings
import com.dimnih.furycubeg1.protocol.G1Tables
import com.dimnih.furycubeg1.protocol.MacroDef
import com.dimnih.furycubeg1.protocol.MacroStep
import com.dimnih.furycubeg1.transport.BleMouseCandidate
import com.dimnih.furycubeg1.transport.BluetoothMouseTransport
import com.dimnih.furycubeg1.transport.ConnectionStatus
import com.dimnih.furycubeg1.transport.DiscoveredBridge
import com.dimnih.furycubeg1.transport.LanBridgeTransport
import com.dimnih.furycubeg1.transport.MouseTransport
import com.dimnih.furycubeg1.transport.PacketLogEntry
import com.dimnih.furycubeg1.transport.SimulatorTransport
import com.dimnih.furycubeg1.transport.TransportKind
import com.dimnih.furycubeg1.transport.UsbOtgTransport
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import org.json.JSONObject

data class HubUiState(
    val settings: G1Settings = G1Settings(),
    val status: ConnectionStatus = ConnectionStatus(),
    val transportKind: TransportKind = TransportKind.LAN_BRIDGE,
    val bridgeHost: String = "10.0.2.2",
    val bridgePort: Int = 8765,
    val bridgePin: String = "",
    val discoveredBridges: List<DiscoveredBridge> = emptyList(),
    val bleHasPermission: Boolean = false,
    val bleScanning: Boolean = false,
    val bleCandidates: List<BleMouseCandidate> = emptyList(),
    val profiles: List<String> = listOf("Default"),
    val activeProfile: String = "Default",
    val macros: List<MacroDef> = emptyList(),
    val selectedMacroSlot: Int = 0,
    val selectedButtonSlot: Int = 0,
    val dirty: Boolean = false,
    val busyLabel: String? = null,
    val message: String? = null,
    val error: String? = null,
    val packetLogs: List<PacketLogEntry> = emptyList(),
)

class HubViewModel(app: Application) : AndroidViewModel(app) {
    private val repo = ProfileRepository(app)

    private val appendLog: (PacketLogEntry) -> Unit = { entry ->
        _ui.update { st -> st.copy(packetLogs = (listOf(entry) + st.packetLogs).take(80)) }
    }

    private val bleTransport = BluetoothMouseTransport(app, appendLog)
    private val lanTransport = LanBridgeTransport(repo.bridgeHost, repo.bridgePort, repo.bridgePin, appendLog)
    private val usbTransport = UsbOtgTransport(app, appendLog)
    private val simTransport = SimulatorTransport(appendLog)

    private val _ui = MutableStateFlow(
        HubUiState(
            settings = repo.loadProfile(repo.listProfiles().first()),
            bridgeHost = repo.bridgeHost,
            bridgePort = repo.bridgePort,
            bridgePin = repo.bridgePin,
            bleHasPermission = bleTransport.hasPermissions(),
            bleCandidates = bleTransport.bondedCandidates(),
            profiles = repo.listProfiles(),
            activeProfile = repo.listProfiles().first(),
            macros = repo.loadMacros().ifEmpty { List(8) { MacroDef(name = "Macro ${it + 1}") } },
        ),
    )
    val ui: StateFlow<HubUiState> = _ui.asStateFlow()

    init {
        viewModelScope.launch {
            detectAndMaybeSync()
        }
        viewModelScope.launch {
            while (isActive) {
                delay(1500)
                if (_ui.value.busyLabel == null && _ui.value.status.connected) {
                    pollTelemetryOnce()
                }
            }
        }
    }

    fun blePermissions(): Array<String> = bleTransport.requiredPermissions()

    fun refreshBleState() {
        _ui.update {
            it.copy(
                bleHasPermission = bleTransport.hasPermissions(),
                bleCandidates = bleTransport.bondedCandidates(),
            )
        }
        detect()
    }

    fun scanBle(includeAll: Boolean = false) {
        if (_ui.value.bleScanning) return
        viewModelScope.launch {
            _ui.update {
                it.copy(
                    bleScanning = true,
                    bleHasPermission = bleTransport.hasPermissions(),
                    error = null,
                )
            }
            runCatching { bleTransport.scanNearby(durationMs = 3500L, includeAll = includeAll) }
                .onSuccess { list ->
                    _ui.update {
                        it.copy(
                            bleScanning = false,
                            bleCandidates = list,
                            message = if (list.isEmpty()) "No Bluetooth mice found nearby" else "Found ${list.size} Bluetooth device(s)",
                        )
                    }
                }
                .onFailure { exc ->
                    _ui.update { it.copy(bleScanning = false, error = exc.message ?: "Bluetooth scan failed") }
                }
        }
    }

    fun connectBle(address: String) {
        if (_ui.value.busyLabel != null) return
        viewModelScope.launch {
            _ui.update { it.copy(transportKind = TransportKind.BLUETOOTH_LE, busyLabel = "Connecting Bluetooth...", error = null) }
            runCatching { bleTransport.connectToAddress(address) }
                .onSuccess { st ->
                    _ui.update { it.copy(status = st, busyLabel = null, message = "Connected to ${st.deviceLabel} via BLE") }
                }
                .onFailure { exc ->
                    _ui.update { it.copy(busyLabel = null, error = exc.message ?: "BLE connection failed") }
                }
        }
    }

    fun disconnectBle() {
        bleTransport.disconnect()
        detect()
    }

    private fun activeTransport(): MouseTransport = when (_ui.value.transportKind) {
        TransportKind.BLUETOOTH_LE -> bleTransport
        TransportKind.LAN_BRIDGE -> lanTransport
        TransportKind.USB_OTG -> usbTransport
        TransportKind.SIMULATOR -> simTransport
    }

    fun selectTransport(kind: TransportKind) {
        _ui.update { it.copy(transportKind = kind, error = null) }
        detect()
    }

    fun updateBridgeConfig(host: String, port: Int, pin: String) {
        val cleanHost = host.trim().ifEmpty { "10.0.2.2" }
        val cleanPort = port.coerceIn(1, 65535)
        repo.bridgeHost = cleanHost
        repo.bridgePort = cleanPort
        repo.bridgePin = pin
        lanTransport.host = cleanHost
        lanTransport.port = cleanPort
        lanTransport.pin = pin
        _ui.update { it.copy(bridgeHost = cleanHost, bridgePort = cleanPort, bridgePin = pin) }
    }

    fun discoverBridges() {
        viewModelScope.launch {
            _ui.update { it.copy(busyLabel = "Scanning LAN & Emulator...", error = null) }
            val found = runCatching { lanTransport.discoverBridges() }.getOrDefault(emptyList())
            _ui.update {
                it.copy(
                    discoveredBridges = found,
                    busyLabel = null,
                    message = if (found.isEmpty()) "No Linux bridges found on LAN or 10.0.2.2." else "Found ${found.size} bridge(s).",
                )
            }
            if (found.isNotEmpty() && found.first().connected) {
                val first = found.first()
                updateBridgeConfig(first.host, first.port, _ui.value.bridgePin)
                detectAndMaybeSync()
            }
        }
    }

    fun detect() {
        viewModelScope.launch {
            val st = runCatching { activeTransport().detect() }
                .getOrElse { exc ->
                    ConnectionStatus(
                        connected = false,
                        kind = _ui.value.transportKind,
                        deviceLabel = "Offline",
                        detail = exc.message ?: "Connection failed",
                    )
                }
            _ui.update { it.copy(status = st) }
        }
    }

    private suspend fun detectAndMaybeSync() {
        val st = runCatching { activeTransport().detect() }
            .getOrElse { ConnectionStatus(connected = false, kind = _ui.value.transportKind, deviceLabel = "Offline", detail = it.message ?: "") }
        _ui.update { it.copy(status = st) }
        if (st.connected) {
            runCatching { activeTransport().readSettings(_ui.value.settings) }
                .onSuccess { synced ->
                    repo.saveProfile(_ui.value.activeProfile, synced)
                    _ui.update { it.copy(settings = synced, dirty = false, message = "Synced active settings from mouse") }
                }
        }
    }

    fun syncFromMouse() {
        if (_ui.value.busyLabel != null) return
        viewModelScope.launch {
            _ui.update { it.copy(busyLabel = "Reading from mouse...", error = null) }
            runCatching { activeTransport().readSettings(_ui.value.settings) }
                .onSuccess { cfg ->
                    repo.saveProfile(_ui.value.activeProfile, cfg)
                    _ui.update {
                        it.copy(settings = cfg, dirty = false, busyLabel = null, message = "Synced active settings from FuryCube G1")
                    }
                }
                .onFailure { exc ->
                    _ui.update { it.copy(busyLabel = null, error = exc.message ?: "Sync failed") }
                }
        }
    }

    fun applyToMouse() {
        if (_ui.value.busyLabel != null) return
        val snapshot = _ui.value.settings
        viewModelScope.launch {
            _ui.update { it.copy(busyLabel = "Applying to mouse...", error = null) }
            runCatching { activeTransport().writeSettings(snapshot, includeButtons = true) }
                .onSuccess {
                    repo.saveProfile(_ui.value.activeProfile, snapshot)
                    val st = runCatching { activeTransport().detect() }.getOrDefault(_ui.value.status)
                    _ui.update {
                        it.copy(status = st, dirty = false, busyLabel = null, message = "Saved to mouse")
                    }
                }
                .onFailure { exc ->
                    _ui.update { it.copy(busyLabel = null, error = exc.message ?: "Apply failed") }
                }
        }
    }

    fun factoryReset() {
        if (_ui.value.busyLabel != null) return
        viewModelScope.launch {
            _ui.update { it.copy(busyLabel = "Restoring factory defaults...", error = null) }
            runCatching { activeTransport().factoryReset() }
                .onSuccess { def ->
                    repo.saveProfile(_ui.value.activeProfile, def)
                    _ui.update {
                        it.copy(settings = def, dirty = false, busyLabel = null, message = "Factory defaults restored on mouse")
                    }
                }
                .onFailure { exc ->
                    _ui.update { it.copy(busyLabel = null, error = exc.message ?: "Factory reset failed") }
                }
        }
    }

    private suspend fun pollTelemetryOnce() {
        val events = runCatching { activeTransport().pollTelemetry() }.getOrDefault(emptyList())
        if (events.isEmpty()) return
        _ui.update { state ->
            var status = state.status
            var cfg = state.settings
            var changed = false
            for (ev in events) {
                ev.batteryPercent?.let { status = status.copy(batteryPercent = it) }
                when (ev.kind) {
                    "profile" -> if (ev.index != cfg.activeStage) {
                        cfg = cfg.copy(activeStage = ev.index.coerceIn(0, 4))
                        changed = true
                    }
                    "settings" -> changed = true
                }
            }
            if (changed) repo.saveProfile(state.activeProfile, cfg)
            state.copy(status = status, settings = cfg)
        }
    }

    fun updateSettings(transform: (G1Settings) -> G1Settings) {
        _ui.update { st ->
            val updated = transform(st.settings)
            repo.saveProfile(st.activeProfile, updated)
            st.copy(settings = updated, dirty = true, error = null)
        }
    }

    fun selectButtonSlot(slot: Int) {
        _ui.update { it.copy(selectedButtonSlot = slot) }
    }

    /**
     * Assign one of the named key actions (see [G1Tables.BUTTON_ACTIONS]).
     * Editor ids 16 (shortcut) and 17 (macro) resolve to their encodings.
     */
    fun assignButtonAction(key: Int, actionId: Int) {
        val current = _ui.value.settings.keys[key] ?: 0xA00000L
        val resolved: Long = when (actionId) {
            16 -> if (current ushr 16 == 0x16L) current else (0x16L shl 16) or (0x06L shl 8) or 0x01L
            17 -> if (current ushr 16 == 0x12L) current else (0x12L shl 16)
            else -> actionId.toLong() and 0xFFFFFFL
        }
        val candidate = _ui.value.settings.keys.toMutableMap()
        candidate[key] = resolved
        if (candidate.values.none { it == G1Tables.KEY_LEFT_CLICK }) {
            _ui.update {
                it.copy(error = "Left-Click Safety Guard: at least one key must stay Left Click.")
            }
            return
        }
        updateSettings { cfg -> cfg.copy(keys = candidate) }
    }

    fun setKeyShortcut(key: Int, modMask: Int, hidKey: Int) {
        updateSettings { cfg ->
            cfg.copy(keys = cfg.keys + (key to ((0x16L shl 16) or ((hidKey and 0xFF).toLong() shl 8) or (modMask and 0x0F).toLong())))
        }
    }

    fun setKeyMacro(key: Int, macroSlot: Int) {
        updateSettings { cfg ->
            // macro slots are stored as (0x12 << 16) | slot
            cfg.copy(keys = cfg.keys + (key to ((0x12L shl 16) or (macroSlot and 0x0F).toLong())))
        }
    }

    fun restoreDefaultButtons() {
        updateSettings { cfg -> cfg.copy(keys = G1Tables.DEFAULT_KEYS) }
    }

    fun setActiveDpiStage(stage: Int) {
        updateSettings { cfg ->
            val stages = cfg.dpiStages.toMutableList()
            val idx = (stage - 1).coerceIn(0, stages.lastIndex)
            stages[idx] = stages[idx].copy(enabled = true)
            cfg.copy(activeStage = idx, dpiStages = stages)
        }
    }

    fun cycleDpiStage() {
        val cur = _ui.value.settings.activeStage
        val stages = _ui.value.settings.dpiStages
        for (offset in 1..stages.size) {
            val cand = (cur + offset) % stages.size
            if (stages[cand].enabled) {
                setActiveDpiStage(cand + 1)
                return
            }
        }
    }

    fun toggleDpiStage(idx: Int, enabledValue: Boolean) {
        val cur = _ui.value.settings.dpiStages.toMutableList()
        cur[idx] = cur[idx].copy(enabled = enabledValue)
        if (cur.none { it.enabled }) {
            _ui.update { it.copy(error = "At least one DPI stage must stay enabled.") }
            return
        }
        updateSettings { it.copy(dpiStages = cur) }
    }

    fun setDpiValue(idx: Int, dpi: Int) {
        val snapped = G1Encoding.snapDpi(dpi)
        updateSettings { cfg ->
            val stages = cfg.dpiStages.toMutableList()
            stages[idx] = stages[idx].copy(x = snapped, y = snapped)
            cfg.copy(dpiStages = stages)
        }
    }

    fun setDpiXY(idx: Int, x: Int, y: Int) {
        updateSettings { cfg ->
            val stages = cfg.dpiStages.toMutableList()
            stages[idx] = stages[idx].copy(x = G1Encoding.snapDpi(x), y = G1Encoding.snapDpi(y))
            cfg.copy(dpiStages = stages)
        }
    }

    // --- Macro editor ---
    fun selectMacroSlot(slot: Int) {
        _ui.update { it.copy(selectedMacroSlot = slot.coerceIn(0, G1Tables.MACRO_SLOTS - 1)) }
    }

    fun updateCurrentMacro(transform: (MacroDef) -> MacroDef) {
        val slot = _ui.value.selectedMacroSlot
        val list = _ui.value.macros.toMutableList()
        list[slot] = transform(list[slot])
        repo.saveMacros(list)
        _ui.update { it.copy(macros = list) }
    }

    fun addMacroTap(keycode: Int, delayMs: Int) {
        val slot = _ui.value.selectedMacroSlot
        val cur = _ui.value.macros[slot]
        if (cur.steps.size + 2 > 49) {
            _ui.update { it.copy(error = "Hardware macro limit reached (max 49 events per slot).") }
            return
        }
        updateCurrentMacro { m ->
            m.copy(steps = m.steps + MacroStep(keycode, true, delayMs) + MacroStep(keycode, false, delayMs))
        }
    }

    fun addMacroSingleStep(keycode: Int, pressed: Boolean, delayMs: Int) {
        val slot = _ui.value.selectedMacroSlot
        val cur = _ui.value.macros[slot]
        if (cur.steps.size + 1 > 49) {
            _ui.update { it.copy(error = "Hardware macro limit reached (max 49 events per slot).") }
            return
        }
        updateCurrentMacro { m -> m.copy(steps = m.steps + MacroStep(keycode, pressed, delayMs)) }
    }

    fun removeMacroStep(index: Int) {
        updateCurrentMacro { m -> m.copy(steps = m.steps.filterIndexed { i, _ -> i != index }) }
    }

    fun uploadCurrentMacro() {
        if (_ui.value.busyLabel != null) return
        val slot = _ui.value.selectedMacroSlot
        val macro = _ui.value.macros[slot]
        if (macro.steps.isEmpty()) {
            _ui.update { it.copy(error = "Add at least one key step before uploading to mouse memory.") }
            return
        }
        viewModelScope.launch {
            _ui.update { it.copy(busyLabel = "Uploading Macro ${slot + 1}...", error = null) }
            runCatching { activeTransport().uploadMacro(slot, macro) }
                .onSuccess {
                    _ui.update { it.copy(busyLabel = null, message = "Macro slot ${slot + 1} ('${macro.name}') uploaded") }
                }
                .onFailure { exc ->
                    _ui.update { it.copy(busyLabel = null, error = exc.message ?: "Macro upload failed") }
                }
        }
    }

    // --- Profile management ---
    fun selectProfile(name: String) {
        val cfg = repo.loadProfile(name)
        _ui.update { it.copy(activeProfile = name, settings = cfg, dirty = true) }
    }

    fun createProfile(name: String) {
        val clean = name.trim().ifEmpty { return }
        repo.saveProfile(clean, _ui.value.settings)
        _ui.update { it.copy(profiles = repo.listProfiles(), activeProfile = clean, message = "Created profile '$clean'") }
    }

    fun deleteActiveProfile() {
        val cur = _ui.value.activeProfile
        if (_ui.value.profiles.size <= 1) {
            _ui.update { it.copy(error = "At least one profile must remain.") }
            return
        }
        repo.deleteProfile(cur)
        val names = repo.listProfiles()
        val next = names.first()
        _ui.update {
            it.copy(profiles = names, activeProfile = next, settings = repo.loadProfile(next), dirty = true, message = "Deleted '$cur'")
        }
    }

    fun importProfileJson(jsonText: String) {
        runCatching { G1Settings.fromJson(JSONObject(jsonText)) }
            .onSuccess { imported ->
                repo.saveProfile(_ui.value.activeProfile, imported)
                _ui.update { it.copy(settings = imported, dirty = true, message = "Imported profile JSON (schema v${G1Tables.SCHEMA_VERSION})") }
            }
            .onFailure { exc ->
                _ui.update { it.copy(error = "Invalid profile JSON: ${exc.message}") }
            }
    }

    fun exportProfileJson(): String = _ui.value.settings.toJson().toString(2)

    fun clearLogs() = _ui.update { it.copy(packetLogs = emptyList()) }
    fun clearMessages() = _ui.update { it.copy(message = null, error = null) }

    override fun onCleared() {
        bleTransport.disconnect()
        super.onCleared()
    }
}
