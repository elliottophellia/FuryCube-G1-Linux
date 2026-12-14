package com.dimnih.furycubeg11.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Bluetooth
import androidx.compose.material.icons.outlined.Bolt
import androidx.compose.material.icons.outlined.Lan
import androidx.compose.material.icons.outlined.LightMode
import androidx.compose.material.icons.outlined.Memory
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.material.icons.outlined.Speed
import androidx.compose.material.icons.outlined.Usb
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.dimnih.furycubeg11.protocol.ActionCategory
import com.dimnih.furycubeg11.protocol.G11Encoding
import com.dimnih.furycubeg11.protocol.G11Packets
import com.dimnih.furycubeg11.protocol.G11Tables
import com.dimnih.furycubeg11.protocol.RgbColor
import com.dimnih.furycubeg11.transport.TransportKind
import com.dimnih.furycubeg11.viewmodel.HubUiState
import com.dimnih.furycubeg11.viewmodel.HubViewModel
import kotlin.math.roundToInt

// -----------------------------------------------------------------------------
// 1. Home Screen — Visual Hero + Quick Toggles + Bluetooth / Bridge / USB / Sim
// -----------------------------------------------------------------------------
@Composable
fun HomeScreen(
    state: HubUiState,
    vm: HubViewModel,
    onRequestBlePermissions: () -> Unit,
    onOpenInspector: () -> Unit,
) {
    val activeDpi = state.settings.dpiStages.getOrElse(state.settings.activeDpiStage - 1) { 1600 }
    val lightInfo = G11Tables.LIGHT_MODES.getOrNull(state.settings.lightMode)

    BoxWithConstraints(modifier = Modifier.fillMaxSize()) {
        val wide = maxWidth >= 640.dp
        Column(
            modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            if (wide) {
                Row(horizontalArrangement = Arrangement.spacedBy(14.dp), verticalAlignment = Alignment.Top) {
                    Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        MouseHeroVisual(
                            lightMode = state.settings.lightMode,
                            lightColor = state.settings.lightColor,
                            lightSpeed = state.settings.lightSpeed,
                            lightBrightness = state.settings.lightBrightness,
                            activeDpi = activeDpi,
                            batteryPercent = state.status.batteryPercent,
                        )
                        QuickControlsRow(state, vm, activeDpi, lightInfo?.label ?: "Rainbow Wave")
                    }
                    Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        ConnectionPanel(state, vm, onRequestBlePermissions, onOpenInspector)
                    }
                }
            } else {
                MouseHeroVisual(
                    lightMode = state.settings.lightMode,
                    lightColor = state.settings.lightColor,
                    lightSpeed = state.settings.lightSpeed,
                    lightBrightness = state.settings.lightBrightness,
                    activeDpi = activeDpi,
                    batteryPercent = state.status.batteryPercent,
                )
                QuickControlsRow(state, vm, activeDpi, lightInfo?.label ?: "Rainbow Wave")
                ConnectionPanel(state, vm, onRequestBlePermissions, onOpenInspector)
            }
            Spacer(Modifier.height(12.dp))
        }
    }
}

@Composable
private fun QuickControlsRow(state: HubUiState, vm: HubViewModel, activeDpi: Int, lightName: String) {
    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        QuickTile(
            icon = Icons.Outlined.Speed,
            title = "$activeDpi DPI",
            sub = "Stage ${state.settings.activeDpiStage} • Tap",
            modifier = Modifier.weight(1f),
            onClick = { vm.cycleDpiStage() },
        )
        QuickTile(
            icon = Icons.Outlined.Bolt,
            title = "${state.settings.pollingRateHz} Hz",
            sub = "Rate • Tap",
            modifier = Modifier.weight(1f),
            onClick = {
                val rates = listOf(125, 250, 500, 1000)
                val next = rates[(rates.indexOf(state.settings.pollingRateHz) + 1) % rates.size]
                vm.updateSettings { it.copy(pollingRateHz = next) }
            },
        )
        QuickTile(
            icon = Icons.Outlined.LightMode,
            title = lightName,
            sub = "RGB • Tap",
            modifier = Modifier.weight(1f),
            onClick = {
                val next = if (state.settings.lightMode == 0) 7 else 0
                vm.updateSettings { it.copy(lightMode = next) }
            },
        )
    }
}

@Composable
private fun QuickTile(icon: ImageVector, title: String, sub: String, modifier: Modifier, onClick: () -> Unit) {
    Surface(
        modifier = modifier.clip(RoundedCornerShape(12.dp)).clickable(onClick = onClick),
        color = HubColors.Surface,
        shape = RoundedCornerShape(12.dp),
        border = BorderStroke(1.dp, HubColors.Border),
    ) {
        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Icon(icon, contentDescription = null, tint = HubColors.Accent, modifier = Modifier.size(18.dp))
            Text(title, color = HubColors.Text, fontWeight = FontWeight.SemiBold, fontSize = 13.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Text(sub, color = HubColors.Muted, fontSize = 11.sp, maxLines = 1)
        }
    }
}

@Composable
private fun ConnectionPanel(
    state: HubUiState,
    vm: HubViewModel,
    onRequestBlePermissions: () -> Unit,
    onOpenInspector: () -> Unit,
) {
    var hostInput by remember(state.bridgeHost) { mutableStateOf(state.bridgeHost) }
    var portInput by remember(state.bridgePort) { mutableStateOf(state.bridgePort.toString()) }
    var showAllBle by remember { mutableStateOf(false) }

    HubCard(
        title = "Connect Your Mouse",
        subtitle = "Pick Bluetooth LE for wireless direct control, Bridge via Linux, or USB-OTG.",
    ) {
        // 4 clean visual transport pills
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            listOf(
                TransportKind.BLUETOOTH_LE to Icons.Outlined.Bluetooth,
                TransportKind.LAN_BRIDGE to Icons.Outlined.Lan,
                TransportKind.USB_OTG to Icons.Outlined.Usb,
                TransportKind.SIMULATOR to Icons.Outlined.Memory,
            ).forEach { (kind, icon) ->
                val sel = state.transportKind == kind
                Surface(
                    modifier = Modifier.weight(1f).clip(RoundedCornerShape(10.dp)).clickable { vm.selectTransport(kind) },
                    color = if (sel) HubColors.AccentSoft else HubColors.Background,
                    shape = RoundedCornerShape(10.dp),
                    border = BorderStroke(1.dp, if (sel) HubColors.Accent else HubColors.BorderStrong),
                ) {
                    Column(
                        modifier = Modifier.padding(vertical = 10.dp, horizontal = 4.dp),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(4.dp),
                    ) {
                        Icon(icon, contentDescription = kind.shortLabel, tint = if (sel) HubColors.Accent else HubColors.Muted, modifier = Modifier.size(18.dp))
                        Text(kind.shortLabel, color = if (sel) Color.White else HubColors.Muted, fontSize = 11.sp, fontWeight = FontWeight.Medium, maxLines = 1)
                    }
                }
            }
        }

        when (state.transportKind) {
            TransportKind.BLUETOOTH_LE -> {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    BleRadarPulse(scanning = state.bleScanning)
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            if (state.bleScanning) "Scanning nearby G11 mice..." else "Bluetooth LE Scanner",
                            color = HubColors.Text,
                            fontWeight = FontWeight.SemiBold,
                            fontSize = 14.sp,
                        )
                        Text(
                            state.status.detail.ifBlank { "Switch mouse to BT mode (hold pair 3s)" },
                            color = HubColors.Muted,
                            fontSize = 11.sp,
                        )
                    }
                }

                if (!state.bleHasPermission) {
                    Button(
                        onClick = onRequestBlePermissions,
                        colors = ButtonDefaults.buttonColors(containerColor = HubColors.Accent),
                        modifier = Modifier.fillMaxWidth(),
                    ) { Text("Grant Bluetooth Permission") }
                } else {
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        Button(
                            onClick = { vm.scanBle(includeAll = showAllBle) },
                            enabled = !state.bleScanning,
                            colors = ButtonDefaults.buttonColors(containerColor = HubColors.Accent),
                            modifier = Modifier.weight(1f),
                        ) { Text(if (state.bleScanning) "Scanning..." else "Scan G11 Bluetooth") }
                        if (state.status.connected) {
                            OutlinedButton(onClick = { vm.disconnectBle() }) { Text("Disconnect", color = HubColors.Danger) }
                        }
                    }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Checkbox(checked = showAllBle, onCheckedChange = { showAllBle = it })
                        Text("Show all nearby BLE devices (not only G11*)", color = HubColors.Muted, fontSize = 12.sp)
                    }
                    state.bleCandidates.forEach { dev ->
                        Surface(
                            modifier = Modifier.fillMaxWidth().clip(RoundedCornerShape(8.dp)).clickable { vm.connectBle(dev.address) },
                            color = HubColors.Background,
                            shape = RoundedCornerShape(8.dp),
                            border = BorderStroke(1.dp, if (dev.isG11Match) HubColors.Accent else HubColors.Border),
                        ) {
                            Row(modifier = Modifier.padding(10.dp), verticalAlignment = Alignment.CenterVertically) {
                                Column(modifier = Modifier.weight(1f)) {
                                    Text(
                                        "${dev.name}${if (dev.bonded) "  • Paired" else ""}",
                                        color = HubColors.Text,
                                        fontWeight = FontWeight.Medium,
                                        fontSize = 13.sp,
                                    )
                                    Text("${dev.address} • ${dev.rssi} dBm", color = HubColors.Muted, fontSize = 11.sp)
                                }
                                Text("Connect", color = HubColors.Accent, fontWeight = FontWeight.SemiBold, fontSize = 12.sp)
                            }
                        }
                    }
                }
            }

            TransportKind.LAN_BRIDGE -> {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(
                        value = hostInput,
                        onValueChange = { hostInput = it },
                        label = { Text("Host (Emulator: 10.0.2.2)") },
                        singleLine = true,
                        colors = textFieldColors(),
                        modifier = Modifier.weight(2f),
                    )
                    OutlinedTextField(
                        value = portInput,
                        onValueChange = { portInput = it.filter { c -> c.isDigit() } },
                        label = { Text("Port") },
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                        colors = textFieldColors(),
                        modifier = Modifier.weight(1f),
                    )
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(
                        onClick = {
                            vm.updateBridgeConfig(hostInput, portInput.toIntOrNull() ?: 8765, state.bridgePin)
                            vm.syncFromMouse()
                        },
                        colors = ButtonDefaults.buttonColors(containerColor = HubColors.Accent),
                        modifier = Modifier.weight(1f),
                    ) { Text("Connect & Sync") }
                    OutlinedButton(onClick = { vm.discoverBridges() }, modifier = Modifier.weight(1f)) {
                        Text("Auto Discover", color = HubColors.Text)
                    }
                }
            }

            TransportKind.USB_OTG -> {
                Text(state.status.detail.ifBlank { "Plug 2.4 GHz dongle into USB-OTG." }, color = HubColors.Muted, fontSize = 12.sp)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(
                        onClick = { vm.detect() },
                        colors = ButtonDefaults.buttonColors(containerColor = HubColors.Accent),
                        modifier = Modifier.weight(1f),
                    ) { Text("Detect USB Mouse") }
                    OutlinedButton(onClick = { vm.syncFromMouse() }, modifier = Modifier.weight(1f)) {
                        Text("Read Mouse", color = HubColors.Text)
                    }
                }
            }

            TransportKind.SIMULATOR -> {
                Text("Offline G11 register simulator active (`0x04–0x09`). Great for trying layouts without hardware.", color = HubColors.Muted, fontSize = 12.sp)
            }
        }

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedButton(onClick = { vm.syncFromMouse() }, modifier = Modifier.weight(1f)) {
                Icon(Icons.Outlined.Refresh, contentDescription = null, tint = HubColors.Text, modifier = Modifier.size(16.dp))
                Spacer(Modifier.width(6.dp))
                Text("Read Mouse", color = HubColors.Text, fontSize = 12.sp)
            }
            OutlinedButton(onClick = onOpenInspector, modifier = Modifier.weight(1f)) {
                Text("Packet Log (${state.packetLogs.size})", color = HubColors.Text, fontSize = 12.sp)
            }
        }
    }
}

// -----------------------------------------------------------------------------
// 2. Buttons Screen — Tap Mouse Photo -> Edit in Bottom Sheet + Fire Tester
// -----------------------------------------------------------------------------
@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun ButtonsScreen(state: HubUiState, vm: HubViewModel) {
    val slot = state.selectedButtonSlot
    var sheetOpen by remember { mutableStateOf(false) }

    BoxWithConstraints(modifier = Modifier.fillMaxSize()) {
        val wide = maxWidth >= 640.dp
        Column(
            modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            Text("Buttons", color = HubColors.Text, fontSize = 20.sp, fontWeight = FontWeight.SemiBold)
            Text("Tap any numbered hotspot on the G11 photo to remap it.", color = HubColors.Muted, fontSize = 13.sp)

            if (wide) {
                Row(horizontalArrangement = Arrangement.spacedBy(14.dp), verticalAlignment = Alignment.Top) {
                    HubCard(title = "Tap a Button", modifier = Modifier.weight(1.2f)) {
                        InteractiveMouseDiagram(
                            selectedSlot = slot,
                            buttonIds = state.settings.buttons,
                            onSelectSlot = { s -> vm.selectButtonSlot(s) },
                        )
                    }
                    Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        ButtonSlotEditorCard(state, vm, slot)
                    }
                }
            } else {
                HubCard(title = "Tap a Button to Customize") {
                    InteractiveMouseDiagram(
                        selectedSlot = slot,
                        buttonIds = state.settings.buttons,
                        onSelectSlot = { s ->
                            vm.selectButtonSlot(s)
                            sheetOpen = true
                        },
                    )
                    // Clean chip list for quick glance & tap
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        G11Tables.PHYSICAL_CONTROLS.forEach { ctrl ->
                            val actName = G11Tables.BUTTON_ACTIONS[state.settings.buttons.getOrElse(ctrl.slot) { 0 }]?.label ?: "?"
                            FilterChip(
                                selected = ctrl.slot == slot,
                                onClick = {
                                    vm.selectButtonSlot(ctrl.slot)
                                    sheetOpen = true
                                },
                                label = { Text("${ctrl.number}. ${ctrl.label}: $actName", fontSize = 11.sp, maxLines = 1, overflow = TextOverflow.Ellipsis) },
                                colors = FilterChipDefaults.filterChipColors(
                                    selectedContainerColor = HubColors.AccentSoft,
                                    selectedLabelColor = Color.White,
                                ),
                            )
                        }
                    }
                }
            }

            HubCard(
                title = "Fire Button (Auto-Click)",
                subtitle = "Hold the physical Fire button to rapid-click at your chosen speed.",
            ) {
                val ms = state.settings.fireDelayMs
                Slider(
                    value = (ms / 10).toFloat(),
                    onValueChange = { v -> vm.updateSettings { it.copy(fireDelayMs = (v.roundToInt().coerceIn(1, 25)) * 10) } },
                    valueRange = 1f..25f,
                    steps = 23,
                    colors = SliderDefaults.colors(thumbColor = HubColors.Text, activeTrackColor = HubColors.Accent),
                )
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    listOf(10 to "10ms Max", 20 to "20ms Fast", 50 to "50ms Med", 100 to "100ms Slow").forEach { (v, lbl) ->
                        FilterChip(
                            selected = ms == v,
                            onClick = { vm.updateSettings { it.copy(fireDelayMs = v) } },
                            label = { Text(lbl, fontSize = 11.sp) },
                        )
                    }
                }
                FireAutoClickTestPad(intervalMs = ms)
            }

            HubCard(title = "Scroll Wheel Speed (${state.settings.scrollMultiplier}x)") {
                Slider(
                    value = state.settings.scrollMultiplier.toFloat(),
                    onValueChange = { v -> vm.updateSettings { it.copy(scrollMultiplier = v.roundToInt().coerceIn(1, 10)) } },
                    valueRange = 1f..10f,
                    steps = 8,
                    colors = SliderDefaults.colors(thumbColor = HubColors.Text, activeTrackColor = HubColors.Accent),
                )
                OutlinedButton(onClick = { vm.restoreDefaultButtons() }, modifier = Modifier.fillMaxWidth()) {
                    Text("Reset All 9 Buttons to Default", color = HubColors.Text)
                }
            }
            Spacer(Modifier.height(12.dp))
        }
    }

    if (sheetOpen) {
        ModalBottomSheet(onDismissRequest = { sheetOpen = false }, containerColor = HubColors.Surface) {
            Column(modifier = Modifier.padding(horizontal = 16.dp).padding(bottom = 24.dp)) {
                ButtonSlotEditorCard(state, vm, slot, onDone = { sheetOpen = false })
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ButtonSlotEditorCard(
    state: HubUiState,
    vm: HubViewModel,
    slot: Int,
    onDone: (() -> Unit)? = null,
) {
    val ctrl = G11Tables.PHYSICAL_CONTROLS.firstOrNull { it.slot == slot }
    val currentBid = state.settings.buttons.getOrElse(slot) { 0 }
    val currentAction = G11Tables.BUTTON_ACTIONS[currentBid]
    var categoryFilter by remember { mutableStateOf<ActionCategory?>(null) }
    var actionMenuOpen by remember { mutableStateOf(false) }
    var shortcutDialogOpen by remember { mutableStateOf(false) }
    var macroMenuOpen by remember { mutableStateOf(false) }

    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Text(
            "${ctrl?.number ?: ""}. ${ctrl?.label ?: "Slot $slot"}",
            color = HubColors.Text, fontWeight = FontWeight.Bold, fontSize = 16.sp,
        )
        Text(
            "Current: ${currentAction?.label ?: "Disabled"} • Slot $slot (${currentAction?.let { "%02X %02X %02X".format(it.b0, it.b1, it.b2) } ?: "--"})",
            color = HubColors.Muted, fontSize = 12.sp,
        )

        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            FilterChip(selected = categoryFilter == null, onClick = { categoryFilter = null }, label = { Text("All", fontSize = 11.sp) })
            ActionCategory.entries.forEach { cat ->
                FilterChip(selected = categoryFilter == cat, onClick = { categoryFilter = cat }, label = { Text(cat.label, fontSize = 11.sp) })
            }
        }

        Box {
            Button(
                onClick = { actionMenuOpen = true },
                colors = ButtonDefaults.buttonColors(containerColor = HubColors.SurfaceRaised),
                border = BorderStroke(1.dp, HubColors.BorderStrong),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Text("Action: ${currentAction?.label ?: "Pick"}", color = HubColors.Text)
            }
            val filtered = G11Tables.BUTTON_ACTIONS_LIST.filter { categoryFilter == null || it.category == categoryFilter }
            DropdownMenu(
                expanded = actionMenuOpen,
                onDismissRequest = { actionMenuOpen = false },
                modifier = Modifier.background(HubColors.SurfaceRaised).height(300.dp),
            ) {
                filtered.forEach { act ->
                    DropdownMenuItem(
                        text = { Text("${act.label} (${act.category.label})", color = HubColors.Text) },
                        onClick = {
                            actionMenuOpen = false
                            vm.assignButtonAction(slot, act.id)
                        },
                    )
                }
            }
        }

        if (currentBid == 16) {
            val (modMask, hidKey) = state.settings.shortcuts[slot] ?: (0x01 to 0x06)
            Button(
                onClick = { shortcutDialogOpen = true },
                colors = ButtonDefaults.buttonColors(containerColor = HubColors.Accent),
                modifier = Modifier.fillMaxWidth(),
            ) { Text("Shortcut: ${G11Tables.formatShortcut(modMask, hidKey)}") }
        }

        if (currentBid == 17) {
            val mSlot = state.settings.buttonMacros[slot] ?: 0
            Box {
                OutlinedButton(onClick = { macroMenuOpen = true }, modifier = Modifier.fillMaxWidth()) {
                    val mName = state.macros.getOrNull(mSlot)?.name ?: "Macro ${mSlot + 1}"
                    Text("Trigger Macro Slot ${mSlot + 1}: $mName", color = HubColors.Text)
                }
                DropdownMenu(
                    expanded = macroMenuOpen,
                    onDismissRequest = { macroMenuOpen = false },
                    modifier = Modifier.background(HubColors.SurfaceRaised),
                ) {
                    state.macros.forEachIndexed { idx, macro ->
                        DropdownMenuItem(
                            text = { Text("Slot ${idx + 1}: ${macro.name}", color = HubColors.Text) },
                            onClick = { macroMenuOpen = false; vm.setSlotMacro(slot, idx) },
                        )
                    }
                }
            }
        }

        if (onDone != null) {
            TextButton(onClick = onDone, modifier = Modifier.align(Alignment.End)) {
                Text("Done", color = HubColors.Accent, fontWeight = FontWeight.SemiBold)
            }
        }
    }

    if (shortcutDialogOpen) {
        val (curMod, curKey) = state.settings.shortcuts[slot] ?: (0x01 to 0x06)
        ShortcutComposerDialog(
            initialModMask = curMod,
            initialHidKey = curKey,
            onDismiss = { shortcutDialogOpen = false },
            onConfirm = { m, k ->
                vm.setSlotShortcut(slot, m, k)
                shortcutDialogOpen = false
            },
        )
    }
}

// -----------------------------------------------------------------------------
// 3. Tune Screen — Segmented DPI & Sensor / RGB Studio & Power
// -----------------------------------------------------------------------------
@Composable
fun TuneScreen(state: HubUiState, vm: HubViewModel) {
    var subTab by rememberSaveable { mutableIntStateOf(0) }

    Column(modifier = Modifier.fillMaxSize().padding(horizontal = 16.dp, vertical = 12.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        SegmentedToggle(
            options = listOf("DPI & Sensor", "RGB & Power"),
            selectedIndex = subTab,
            onSelect = { subTab = it },
        )
        if (subTab == 0) DpiAndSensorContent(state, vm) else LightingContent(state, vm)
    }
}

@Composable
private fun DpiAndSensorContent(state: HubUiState, vm: HubViewModel) {
    val cfg = state.settings
    var colorDialogStage by remember { mutableStateOf<Int?>(null) }
    val activeIdx = (cfg.activeDpiStage - 1).coerceIn(0, 7)
    val activeDpi = cfg.dpiStages[activeIdx]

    Column(modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        HubCard(title = "Active DPI Stage (${cfg.activeDpiStage}/8 • $activeDpi DPI)") {
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                for (i in 0 until 4) {
                    StageChip(i + 1, cfg.dpiStages[i], cfg.activeDpiStage == i + 1, cfg.dpiColors[i], Modifier.weight(1f)) {
                        vm.setActiveDpiStage(i + 1)
                    }
                }
            }
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                for (i in 4 until 8) {
                    StageChip(i + 1, cfg.dpiStages[i], cfg.activeDpiStage == i + 1, cfg.dpiColors[i], Modifier.weight(1f)) {
                        vm.setActiveDpiStage(i + 1)
                    }
                }
            }

            // Edit active stage directly (clean single-stage focus!)
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Checkbox(checked = cfg.dpiEnabled[activeIdx], onCheckedChange = { vm.toggleDpiStage(activeIdx, it) })
                Text("Enable Stage ${activeIdx + 1}", color = HubColors.Text, modifier = Modifier.weight(1f))
                val c = cfg.dpiColors[activeIdx]
                Box(
                    modifier = Modifier.size(26.dp).clip(CircleShape).background(Color(c.r, c.g, c.b))
                        .border(1.dp, HubColors.BorderStrong, CircleShape).clickable { colorDialogStage = activeIdx },
                )
            }
            Slider(
                value = activeDpi.toFloat(),
                onValueChange = { vm.setDpiValue(activeIdx, it.roundToInt()) },
                valueRange = 50f..22000f,
                colors = SliderDefaults.colors(thumbColor = HubColors.Text, activeTrackColor = HubColors.Accent),
            )
            val step = if (activeDpi <= 10000) 50 else 100
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedButton(onClick = { vm.setDpiValue(activeIdx, activeDpi - step) }, modifier = Modifier.weight(1f)) { Text("- $step", color = HubColors.Text) }
                OutlinedButton(onClick = { vm.setDpiValue(activeIdx, activeDpi + step) }, modifier = Modifier.weight(1f)) { Text("+ $step", color = HubColors.Text) }
            }
            InteractiveDpiPad(activeDpi = activeDpi)
        }

        HubCard(title = "Report Rate & LOD") {
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                listOf(125 to "Saver", 250 to "Office", 500 to "Gaming", 1000 to "Esports").forEach { (hz, tag) ->
                    val sel = cfg.pollingRateHz == hz
                    Surface(
                        modifier = Modifier.weight(1f).clip(RoundedCornerShape(8.dp)).clickable { vm.updateSettings { it.copy(pollingRateHz = hz) } },
                        color = if (sel) HubColors.AccentSoft else HubColors.Background,
                        shape = RoundedCornerShape(8.dp),
                        border = BorderStroke(1.dp, if (sel) HubColors.Accent else HubColors.BorderStrong),
                    ) {
                        Column(modifier = Modifier.padding(vertical = 8.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                            Text("$hz Hz", color = HubColors.Text, fontWeight = FontWeight.Bold, fontSize = 12.sp)
                            Text(tag, color = if (sel) Color.White else HubColors.Muted, fontSize = 10.sp)
                        }
                    }
                }
            }
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                listOf(1, 2).forEach { mm ->
                    val sel = cfg.lodMm == mm
                    Surface(
                        modifier = Modifier.weight(1f).clip(RoundedCornerShape(8.dp)).clickable { vm.updateSettings { it.copy(lodMm = mm) } },
                        color = if (sel) HubColors.AccentSoft else HubColors.Background,
                        shape = RoundedCornerShape(8.dp),
                        border = BorderStroke(1.dp, if (sel) HubColors.Accent else HubColors.BorderStrong),
                    ) {
                        Text("LOD $mm mm", color = HubColors.Text, fontWeight = FontWeight.SemiBold, textAlign = TextAlign.Center, modifier = Modifier.padding(vertical = 10.dp))
                    }
                }
            }
            Text("Debounce: ${cfg.debounceMs} ms", color = HubColors.Text, fontSize = 13.sp)
            Slider(
                value = (cfg.debounceMs / 2).toFloat(),
                onValueChange = { v -> vm.updateSettings { it.copy(debounceMs = (v.roundToInt().coerceIn(2, 25)) * 2) } },
                valueRange = 2f..25f,
                steps = 22,
                colors = SliderDefaults.colors(thumbColor = HubColors.Text, activeTrackColor = HubColors.Accent),
            )
            ToggleRow("Motion Sync", "Aligns sensor frames with USB polling", cfg.motionSync) { v -> vm.updateSettings { it.copy(motionSync = v) } }
            ToggleRow("Angle Snap", "Straightens strokes", cfg.angleSnap) { v -> vm.updateSettings { it.copy(angleSnap = v) } }
            ToggleRow("Ripple Control", "High-DPI smoothing", cfg.rippleControl) { v -> vm.updateSettings { it.copy(rippleControl = v) } }
            ToggleRow("Keys 2+4 Light Hotkey", "Cycle RGB modes on the mouse", cfg.moveWake) { v -> vm.updateSettings { it.copy(moveWake = v) } }
        }
        Spacer(Modifier.height(12.dp))
    }

    colorDialogStage?.let { idx ->
        ColorPickerDialog(
            title = "Stage ${idx + 1} LED Color",
            initial = cfg.dpiColors[idx],
            onDismiss = { colorDialogStage = null },
            onConfirm = { rgb -> vm.setDpiColor(idx, rgb); colorDialogStage = null },
        )
    }
}

@Composable
private fun LightingContent(state: HubUiState, vm: HubViewModel) {
    val cfg = state.settings
    val modeInfo = G11Tables.LIGHT_MODES.getOrElse(cfg.lightMode) { G11Tables.LIGHT_MODES[7] }
    var colorDialogOpen by remember { mutableStateOf(false) }

    Column(modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        MouseHeroVisual(
            lightMode = cfg.lightMode,
            lightColor = cfg.lightColor,
            lightSpeed = cfg.lightSpeed,
            lightBrightness = cfg.lightBrightness,
            activeDpi = cfg.dpiStages.getOrElse(cfg.activeDpiStage - 1) { 1600 },
            batteryPercent = state.status.batteryPercent,
        )

        HubCard(title = "RGB Lighting (${modeInfo.label})") {
            LiveRgbPreviewBar(cfg.lightMode, cfg.lightColor, cfg.lightSpeed, cfg.lightBrightness)
            Row(modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                G11Tables.LIGHT_MODES.forEach { m ->
                    FilterChip(
                        selected = m.id == cfg.lightMode,
                        onClick = { vm.updateSettings { it.copy(lightMode = m.id) } },
                        label = { Text(m.label, fontSize = 11.sp) },
                        colors = FilterChipDefaults.filterChipColors(selectedContainerColor = HubColors.AccentSoft, selectedLabelColor = Color.White),
                    )
                }
            }
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Text("Color", color = if (modeInfo.supportsColor) HubColors.Text else HubColors.Muted)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                    listOf(RgbColor(0, 210, 255), RgbColor(255, 60, 60), RgbColor(40, 230, 120), RgbColor(94, 106, 210)).forEach { sw ->
                        Box(
                            modifier = Modifier.size(26.dp).clip(CircleShape).background(Color(sw.r, sw.g, sw.b))
                                .border(1.dp, HubColors.BorderStrong, CircleShape)
                                .clickable(enabled = modeInfo.supportsColor) { vm.updateSettings { it.copy(lightColor = sw) } },
                        )
                    }
                    OutlinedButton(onClick = { colorDialogOpen = true }, enabled = modeInfo.supportsColor) { Text("Custom", color = HubColors.Text, fontSize = 12.sp) }
                }
            }
            Text("Brightness (Static): ${cfg.lightBrightness}/8", color = if (modeInfo.supportsBrightness) HubColors.Text else HubColors.Muted, fontSize = 12.sp)
            Slider(value = cfg.lightBrightness.toFloat(), onValueChange = { v -> vm.updateSettings { it.copy(lightBrightness = v.roundToInt().coerceIn(1, 8)) } }, valueRange = 1f..8f, steps = 6, enabled = modeInfo.supportsBrightness)
            Text("Speed: ${cfg.lightSpeed}/8", color = if (modeInfo.supportsSpeed) HubColors.Text else HubColors.Muted, fontSize = 12.sp)
            Slider(value = cfg.lightSpeed.toFloat(), onValueChange = { v -> vm.updateSettings { it.copy(lightSpeed = v.roundToInt().coerceIn(4, 8)) } }, valueRange = 4f..8f, steps = 3, enabled = modeInfo.supportsSpeed)
        }

        HubCard(title = "Power Saving") {
            Text("Dim lights after idle: ${"%.1f".format(cfg.sleepTimeHalfMin * 0.5)} min", color = HubColors.Text, fontSize = 13.sp)
            Slider(value = cfg.sleepTimeHalfMin.toFloat(), onValueChange = { v -> vm.updateSettings { it.copy(sleepTimeHalfMin = v.roundToInt().coerceIn(1, 60)) } }, valueRange = 1f..60f)
            Text("Deep sleep after idle: ${cfg.sleepTimerMin} min", color = HubColors.Text, fontSize = 13.sp)
            Slider(value = cfg.sleepTimerMin.toFloat(), onValueChange = { v -> vm.updateSettings { it.copy(sleepTimerMin = v.roundToInt().coerceIn(1, 60)) } }, valueRange = 1f..60f)
        }
        Spacer(Modifier.height(12.dp))
    }

    if (colorDialogOpen) {
        ColorPickerDialog(
            title = "Effect RGB Color",
            initial = cfg.lightColor,
            onDismiss = { colorDialogOpen = false },
            onConfirm = { rgb -> vm.updateSettings { it.copy(lightColor = rgb) }; colorDialogOpen = false },
        )
    }
}

@Composable
private fun StageChip(stage: Int, dpi: Int, selected: Boolean, dot: RgbColor, modifier: Modifier, onClick: () -> Unit) {
    Surface(
        modifier = modifier.clip(RoundedCornerShape(8.dp)).clickable(onClick = onClick),
        color = if (selected) HubColors.AccentSoft else HubColors.Background,
        shape = RoundedCornerShape(8.dp),
        border = BorderStroke(1.dp, if (selected) HubColors.Accent else HubColors.BorderStrong),
    ) {
        Column(modifier = Modifier.padding(vertical = 8.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                Box(modifier = Modifier.size(6.dp).clip(CircleShape).background(Color(dot.r, dot.g, dot.b)))
                Text("S$stage", color = if (selected) Color.White else HubColors.Muted, fontSize = 11.sp, fontWeight = FontWeight.SemiBold)
            }
            Text(dpi.toString(), color = HubColors.Text, fontSize = 12.sp, fontWeight = FontWeight.Bold)
        }
    }
}

// -----------------------------------------------------------------------------
// 4. More Screen — Segmented Macros & Profiles / Tools
// -----------------------------------------------------------------------------
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun MoreScreen(state: HubUiState, vm: HubViewModel, onOpenInspector: () -> Unit) {
    var subTab by rememberSaveable { mutableIntStateOf(0) }
    Column(modifier = Modifier.fillMaxSize().padding(horizontal = 16.dp, vertical = 12.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        SegmentedToggle(options = listOf("Onboard Macros", "Profiles & Reset"), selectedIndex = subTab, onSelect = { subTab = it })
        if (subTab == 0) MacroEditorTab(state, vm) else ProfilesTab(state, vm, onOpenInspector)
    }
}

@Composable
private fun MacroEditorTab(state: HubUiState, vm: HubViewModel) {
    val slot = state.selectedMacroSlot
    val macro = state.macros.getOrNull(slot) ?: return
    var selectedKeyCode by remember { mutableIntStateOf(0x04) }
    var stepDelayText by remember { mutableStateOf("25") }
    var keyMenuOpen by remember { mutableStateOf(false) }

    Column(modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        HubCard(title = "Macro Slot ${slot + 1} (${macro.steps.size}/49 steps)") {
            Row(modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                for (i in 0 until 8) {
                    FilterChip(selected = i == slot, onClick = { vm.selectMacroSlot(i) }, label = { Text("M${i + 1}") })
                }
            }
            OutlinedTextField(
                value = macro.name,
                onValueChange = { n -> vm.updateCurrentMacro { it.copy(name = n) } },
                label = { Text("Macro Name") },
                singleLine = true,
                colors = textFieldColors(),
                modifier = Modifier.fillMaxWidth(),
            )
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
                listOf(1 to "N Times", 2 to "Hold", 3 to "Toggle").forEach { (m, lbl) ->
                    FilterChip(selected = macro.repeatMode == m, onClick = { vm.updateCurrentMacro { it.copy(repeatMode = m) } }, label = { Text(lbl, fontSize = 11.sp) })
                }
                Spacer(Modifier.weight(1f))
                Text("x${macro.repeatCount}", color = HubColors.Accent, fontWeight = FontWeight.Bold)
                OutlinedButton(onClick = { vm.updateCurrentMacro { it.copy(repeatCount = (it.repeatCount % 10) + 1) } }) { Text("+1", color = HubColors.Text) }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                Box(modifier = Modifier.weight(1f)) {
                    OutlinedButton(onClick = { keyMenuOpen = true }, modifier = Modifier.fillMaxWidth()) {
                        Text("Key: ${G11Tables.HID_KEYNAMES[selectedKeyCode] ?: "A"}", color = HubColors.Text)
                    }
                    DropdownMenu(expanded = keyMenuOpen, onDismissRequest = { keyMenuOpen = false }, modifier = Modifier.background(HubColors.SurfaceRaised).height(300.dp)) {
                        G11Tables.HID_KEYCODES.forEach { (name, code) ->
                            DropdownMenuItem(text = { Text(name, color = HubColors.Text) }, onClick = { selectedKeyCode = code; keyMenuOpen = false })
                        }
                    }
                }
                OutlinedTextField(
                    value = stepDelayText,
                    onValueChange = { stepDelayText = it.filter { c -> c.isDigit() } },
                    label = { Text("ms") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                    colors = textFieldColors(),
                    modifier = Modifier.width(85.dp),
                )
            }
            val delayMs = (stepDelayText.toIntOrNull() ?: 25).coerceIn(1, 6000)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(onClick = { vm.addMacroTap(selectedKeyCode, delayMs) }, colors = ButtonDefaults.buttonColors(containerColor = HubColors.Accent), modifier = Modifier.weight(1f)) { Text("+ Tap") }
                OutlinedButton(onClick = { vm.addMacroSingleStep(selectedKeyCode, true, delayMs) }) { Text("+ Down", color = HubColors.Text) }
                OutlinedButton(onClick = { vm.addMacroSingleStep(selectedKeyCode, false, delayMs) }) { Text("+ Up", color = HubColors.Text) }
            }
            macro.steps.forEachIndexed { idx, step ->
                Surface(color = HubColors.Background, shape = RoundedCornerShape(6.dp), border = BorderStroke(1.dp, HubColors.Border)) {
                    Row(modifier = Modifier.fillMaxWidth().padding(horizontal = 10.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                        Text("${idx + 1}. ${if (step.pressed) "DOWN" else "UP  "} ${G11Tables.HID_KEYNAMES[step.keycode] ?: step.keycode} (${step.delayMs} ms)", color = HubColors.Text, fontFamily = FontFamily.Monospace, fontSize = 12.sp, modifier = Modifier.weight(1f))
                        TextButton(onClick = { vm.removeMacroStep(idx) }) { Text("Remove", color = HubColors.Danger, fontSize = 12.sp) }
                    }
                }
            }
            val previewHex = G11Encoding.toHex(G11Packets.buildMacroPackets(slot, macro).first().copyOfRange(0, 14))
            Text("Report 0x09: $previewHex ...", color = HubColors.Muted, fontFamily = FontFamily.Monospace, fontSize = 11.sp)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(onClick = { vm.uploadCurrentMacro() }, colors = ButtonDefaults.buttonColors(containerColor = HubColors.Accent), modifier = Modifier.weight(1f)) {
                    Text("Upload Slot ${slot + 1}")
                }
                OutlinedButton(onClick = { vm.updateCurrentMacro { it.copy(steps = emptyList()) } }) { Text("Clear", color = HubColors.Muted) }
            }
        }
        Spacer(Modifier.height(12.dp))
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ProfilesTab(state: HubUiState, vm: HubViewModel, onOpenInspector: () -> Unit) {
    val clipboard = LocalClipboardManager.current
    var newProfileDialog by remember { mutableStateOf(false) }
    var importDialog by remember { mutableStateOf(false) }
    var resetConfirm by remember { mutableStateOf(false) }

    Column(modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        HubCard(title = "Profiles (Desktop Compatible JSON)") {
            Row(modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                state.profiles.forEach { p ->
                    FilterChip(
                        selected = p == state.activeProfile,
                        onClick = { vm.selectProfile(p) },
                        label = { Text(p) },
                        colors = FilterChipDefaults.filterChipColors(selectedContainerColor = HubColors.AccentSoft, selectedLabelColor = Color.White),
                    )
                }
            }
            FlowRow(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                OutlinedButton(onClick = { newProfileDialog = true }) { Text("+ New", color = HubColors.Text, maxLines = 1) }
                OutlinedButton(onClick = { vm.deleteActiveProfile() }) { Text("Delete", color = HubColors.Danger, maxLines = 1) }
                OutlinedButton(onClick = { clipboard.setText(AnnotatedString(vm.exportProfileJson())) }) { Text("Copy JSON", color = HubColors.Text, maxLines = 1) }
                OutlinedButton(onClick = { importDialog = true }) { Text("Import JSON", color = HubColors.Text, maxLines = 1) }
            }
        }

        HubCard(title = "Diagnostics & Reset") {
            OutlinedButton(onClick = onOpenInspector, modifier = Modifier.fillMaxWidth()) {
                Text("Open HID Packet Inspector (${state.packetLogs.size})", color = HubColors.Text)
            }
            Button(
                onClick = { resetConfirm = true },
                colors = ButtonDefaults.buttonColors(containerColor = HubColors.DangerSoft),
                border = BorderStroke(1.dp, HubColors.Danger),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Text("Factory Reset Mouse", color = HubColors.Danger, fontWeight = FontWeight.SemiBold)
            }
        }
        Spacer(Modifier.height(12.dp))
    }

    if (newProfileDialog) {
        var name by remember { mutableStateOf("") }
        AlertDialog(
            onDismissRequest = { newProfileDialog = false },
            containerColor = HubColors.Surface,
            title = { Text("New Profile", color = HubColors.Text) },
            text = { OutlinedTextField(value = name, onValueChange = { name = it }, label = { Text("Profile Name") }, singleLine = true, colors = textFieldColors()) },
            confirmButton = { Button(onClick = { vm.createProfile(name); newProfileDialog = false }) { Text("Create") } },
            dismissButton = { TextButton(onClick = { newProfileDialog = false }) { Text("Cancel", color = HubColors.Muted) } },
        )
    }

    if (importDialog) {
        var text by remember { mutableStateOf("") }
        AlertDialog(
            onDismissRequest = { importDialog = false },
            containerColor = HubColors.Surface,
            title = { Text("Import Profile JSON", color = HubColors.Text) },
            text = { OutlinedTextField(value = text, onValueChange = { text = it }, label = { Text("Paste schema v2 JSON") }, maxLines = 8, colors = textFieldColors()) },
            confirmButton = { Button(onClick = { vm.importProfileJson(text); importDialog = false }) { Text("Import") } },
            dismissButton = { TextButton(onClick = { importDialog = false }) { Text("Cancel", color = HubColors.Muted) } },
        )
    }

    if (resetConfirm) {
        AlertDialog(
            onDismissRequest = { resetConfirm = false },
            containerColor = HubColors.Surface,
            title = { Text("Factory Reset FuryCube G11?", color = HubColors.Text) },
            text = { Text("Restores all 9 buttons, DPI stages, sensor options, and lighting to factory defaults.", color = HubColors.Muted) },
            confirmButton = {
                Button(onClick = { resetConfirm = false; vm.factoryReset() }, colors = ButtonDefaults.buttonColors(containerColor = HubColors.Danger)) {
                    Text("Reset Mouse")
                }
            },
            dismissButton = { TextButton(onClick = { resetConfirm = false }) { Text("Cancel", color = HubColors.Muted) } },
        )
    }
}

@Composable
private fun ToggleRow(title: String, desc: String, checked: Boolean, onChange: (Boolean) -> Unit) {
    Row(
        modifier = Modifier.fillMaxWidth().padding(vertical = 3.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceBetween,
    ) {
        Column(modifier = Modifier.weight(1f).padding(end = 12.dp)) {
            Text(title, color = HubColors.Text, fontWeight = FontWeight.Medium, fontSize = 13.sp)
            Text(desc, color = HubColors.Muted, fontSize = 11.sp)
        }
        Switch(
            checked = checked,
            onCheckedChange = onChange,
            colors = SwitchDefaults.colors(checkedThumbColor = Color.White, checkedTrackColor = HubColors.Accent),
        )
    }
}

@Composable
private fun textFieldColors() = OutlinedTextFieldDefaults.colors(
    focusedTextColor = HubColors.Text,
    unfocusedTextColor = HubColors.Text,
    focusedBorderColor = HubColors.Accent,
    unfocusedBorderColor = HubColors.BorderStrong,
    focusedLabelColor = HubColors.Accent,
    unfocusedLabelColor = HubColors.Muted,
)
