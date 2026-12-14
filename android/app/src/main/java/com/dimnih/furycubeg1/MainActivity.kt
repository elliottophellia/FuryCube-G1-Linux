package com.dimnih.furycubeg11

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.hardware.usb.UsbManager
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Code
import androidx.compose.material.icons.outlined.Dashboard
import androidx.compose.material.icons.outlined.Mouse
import androidx.compose.material.icons.outlined.Speed
import androidx.compose.material.icons.outlined.Tune
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.NavigationRail
import androidx.compose.material3.NavigationRailItem
import androidx.compose.material3.NavigationRailItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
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
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.dimnih.furycubeg11.transport.UsbOtgTransport
import com.dimnih.furycubeg11.ui.ButtonsScreen
import com.dimnih.furycubeg11.ui.FuryCubeTheme
import com.dimnih.furycubeg11.ui.HomeScreen
import com.dimnih.furycubeg11.ui.HubColors
import com.dimnih.furycubeg11.ui.MoreScreen
import com.dimnih.furycubeg11.ui.PacketInspectorSheet
import com.dimnih.furycubeg11.ui.TuneScreen
import com.dimnih.furycubeg11.viewmodel.HubViewModel

private data class NavTab(val label: String, val icon: ImageVector)

private val NAV_TABS = listOf(
    NavTab("Home", Icons.Outlined.Dashboard),
    NavTab("Buttons", Icons.Outlined.Mouse),
    NavTab("Tune", Icons.Outlined.Speed),
    NavTab("More", Icons.Outlined.Tune),
)

class MainActivity : ComponentActivity() {
    private val vm: HubViewModel by viewModels()

    private val usbReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context?, intent: Intent?) {
            vm.detect()
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT),
            navigationBarStyle = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT),
        )

        val filter = IntentFilter().apply {
            addAction(UsbManager.ACTION_USB_DEVICE_ATTACHED)
            addAction(UsbManager.ACTION_USB_DEVICE_DETACHED)
            addAction(UsbOtgTransport.ACTION_USB_PERMISSION)
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            registerReceiver(usbReceiver, filter, RECEIVER_NOT_EXPORTED)
        } else {
            @Suppress("DEPRECATION")
            registerReceiver(usbReceiver, filter)
        }

        setContent {
            FuryCubeTheme {
                FuryCubeHubApp(vm)
            }
        }
    }

    override fun onDestroy() {
        runCatching { unregisterReceiver(usbReceiver) }
        super.onDestroy()
    }
}

@Composable
fun FuryCubeHubApp(vm: HubViewModel) {
    val state by vm.ui.collectAsState()
    var tab by rememberSaveable { mutableIntStateOf(0) } // Start on visual Home screen
    var inspectorOpen by remember { mutableStateOf(false) }
    val snackHost = remember { SnackbarHostState() }

    val blePermissionLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestMultiplePermissions(),
    ) {
        vm.refreshBleState()
        vm.scanBle(includeAll = false)
    }

    LaunchedEffect(state.message, state.error) {
        val text = state.error ?: state.message
        if (text != null) {
            snackHost.showSnackbar(text)
            vm.clearMessages()
        }
    }

    BoxWithConstraints(modifier = Modifier.fillMaxSize().background(HubColors.Background)) {
        val useRail = maxWidth >= 640.dp

        Scaffold(
            containerColor = HubColors.Background,
            snackbarHost = { SnackbarHost(snackHost) },
            topBar = {
                Surface(color = HubColors.Background, modifier = Modifier.fillMaxWidth().statusBarsPadding()) {
                    Column {
                        Row(
                            modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 10.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(10.dp),
                        ) {
                            Box(
                                modifier = Modifier.size(10.dp).clip(CircleShape).background(
                                    when {
                                        state.busyLabel != null -> HubColors.Warning
                                        state.status.connected -> HubColors.Success
                                        else -> HubColors.Danger
                                    },
                                ),
                            )
                            Column(modifier = Modifier.weight(1f)) {
                                Text("FURYCUBE G11", color = HubColors.Text, fontWeight = FontWeight.Bold, fontSize = 15.sp)
                                Text(
                                    state.busyLabel ?: "${state.transportKind.shortLabel} • ${state.status.deviceLabel}",
                                    color = HubColors.Muted,
                                    fontSize = 11.sp,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis,
                                )
                            }
                            state.status.batteryPercent?.let { pct ->
                                Surface(
                                    color = HubColors.SurfaceRaised,
                                    shape = RoundedCornerShape(10.dp),
                                    border = BorderStroke(1.dp, HubColors.BorderStrong),
                                ) {
                                    Text(
                                        "${if (state.status.charging) "⚡" else ""}$pct%",
                                        color = HubColors.Text,
                                        fontSize = 11.sp,
                                        fontWeight = FontWeight.SemiBold,
                                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                                    )
                                }
                            }
                            IconButton(onClick = { inspectorOpen = true }) {
                                Icon(Icons.Outlined.Code, contentDescription = "HID Packet Log", tint = HubColors.Muted)
                            }
                        }
                        Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(HubColors.Border))
                    }
                }
            },
            bottomBar = {
                Column(modifier = Modifier.fillMaxWidth().background(HubColors.Surface)) {
                    Surface(
                        color = HubColors.Surface,
                        border = BorderStroke(1.dp, HubColors.Border),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Row(
                            modifier = Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 8.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Box(
                                modifier = Modifier.size(8.dp).clip(CircleShape)
                                    .background(if (state.dirty) HubColors.Warning else HubColors.Success),
                            )
                            Spacer(Modifier.width(8.dp))
                            Text(
                                text = if (state.dirty) "Unsaved changes (${state.activeProfile})" else "Saved (${state.activeProfile})",
                                color = if (state.dirty) HubColors.Warning else HubColors.Success,
                                fontSize = 12.sp,
                                fontWeight = FontWeight.Medium,
                                modifier = Modifier.weight(1f),
                            )
                            Button(
                                onClick = { vm.applyToMouse() },
                                enabled = state.busyLabel == null,
                                colors = ButtonDefaults.buttonColors(containerColor = HubColors.Accent),
                            ) {
                                if (state.busyLabel != null) {
                                    CircularProgressIndicator(color = Color.White, strokeWidth = 2.dp, modifier = Modifier.size(16.dp))
                                    Spacer(Modifier.width(6.dp))
                                }
                                Text("Apply", fontWeight = FontWeight.SemiBold)
                            }
                        }
                    }
                    if (!useRail) {
                        NavigationBar(containerColor = HubColors.Surface, tonalElevation = 0.dp) {
                            NAV_TABS.forEachIndexed { idx, item ->
                                NavigationBarItem(
                                    selected = tab == idx,
                                    onClick = { tab = idx },
                                    icon = { Icon(item.icon, contentDescription = item.label) },
                                    label = { Text(item.label, fontSize = 11.sp) },
                                    colors = NavigationBarItemDefaults.colors(
                                        selectedIconColor = HubColors.Accent,
                                        selectedTextColor = HubColors.Text,
                                        indicatorColor = HubColors.AccentSoft,
                                        unselectedIconColor = HubColors.Muted,
                                        unselectedTextColor = HubColors.Muted,
                                    ),
                                )
                            }
                        }
                    }
                }
            },
        ) { padding ->
            Row(modifier = Modifier.fillMaxSize().padding(padding)) {
                if (useRail) {
                    NavigationRail(containerColor = HubColors.Surface, modifier = Modifier.fillMaxHeight()) {
                        Spacer(Modifier.height(12.dp))
                        NAV_TABS.forEachIndexed { idx, item ->
                            NavigationRailItem(
                                selected = tab == idx,
                                onClick = { tab = idx },
                                icon = { Icon(item.icon, contentDescription = item.label) },
                                label = { Text(item.label, fontSize = 11.sp) },
                                colors = NavigationRailItemDefaults.colors(
                                    selectedIconColor = HubColors.Accent,
                                    selectedTextColor = HubColors.Text,
                                    indicatorColor = HubColors.AccentSoft,
                                    unselectedIconColor = HubColors.Muted,
                                    unselectedTextColor = HubColors.Muted,
                                ),
                            )
                        }
                    }
                }
                Box(modifier = Modifier.weight(1f).fillMaxHeight()) {
                    when (tab) {
                        0 -> HomeScreen(
                            state = state,
                            vm = vm,
                            onRequestBlePermissions = { blePermissionLauncher.launch(vm.blePermissions()) },
                            onOpenInspector = { inspectorOpen = true },
                        )
                        1 -> ButtonsScreen(state, vm)
                        2 -> TuneScreen(state, vm)
                        3 -> MoreScreen(state, vm, onOpenInspector = { inspectorOpen = true })
                    }
                }
            }
        }
    }

    if (inspectorOpen) {
        PacketInspectorSheet(
            logs = state.packetLogs,
            onClear = vm::clearLogs,
            onDismiss = { inspectorOpen = false },
        )
    }
}
