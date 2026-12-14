package com.dimnih.furycubeg11.ui

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.BluetoothSearching
import androidx.compose.material.icons.outlined.TouchApp
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.dimnih.furycubeg11.R
import com.dimnih.furycubeg11.protocol.G11Tables
import com.dimnih.furycubeg11.protocol.RgbColor
import com.dimnih.furycubeg11.transport.PacketLogEntry
import kotlinx.coroutines.delay
import kotlin.math.PI
import kotlin.math.hypot
import kotlin.math.sin

@Composable
fun HubCard(
    title: String? = null,
    subtitle: String? = null,
    modifier: Modifier = Modifier,
    content: @Composable ColumnScope.() -> Unit,
) {
    Surface(
        modifier = modifier.fillMaxWidth(),
        color = HubColors.Surface,
        shape = RoundedCornerShape(14.dp),
        border = BorderStroke(1.dp, HubColors.Border),
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (title != null) {
                Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text(title, color = HubColors.Text, fontWeight = FontWeight.SemiBold, fontSize = 15.sp)
                    if (subtitle != null) {
                        Text(subtitle, color = HubColors.Muted, fontSize = 12.sp)
                    }
                }
            }
            content()
        }
    }
}

@Composable
fun SegmentedToggle(
    options: List<String>,
    selectedIndex: Int,
    onSelect: (Int) -> Unit,
    modifier: Modifier = Modifier,
) {
    Surface(
        modifier = modifier.fillMaxWidth(),
        color = HubColors.Background,
        shape = RoundedCornerShape(10.dp),
        border = BorderStroke(1.dp, HubColors.Border),
    ) {
        Row(modifier = Modifier.padding(4.dp), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
            options.forEachIndexed { idx, label ->
                val sel = idx == selectedIndex
                Surface(
                    modifier = Modifier
                        .weight(1f)
                        .clip(RoundedCornerShape(8.dp))
                        .clickable { onSelect(idx) },
                    color = if (sel) HubColors.Accent else Color.Transparent,
                    shape = RoundedCornerShape(8.dp),
                ) {
                    Text(
                        text = label,
                        color = if (sel) Color.White else HubColors.Muted,
                        fontWeight = if (sel) FontWeight.SemiBold else FontWeight.Medium,
                        fontSize = 13.sp,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.padding(vertical = 8.dp, horizontal = 8.dp),
                    )
                }
            }
        }
    }
}

/**
 * Interactive visual G11 Hero Studio: shows the crisp photo of the mouse, animated RGB halo
 * matching the current lighting mode/color, and optional battery arc.
 */
@Composable
fun MouseHeroVisual(
    lightMode: Int,
    lightColor: RgbColor,
    lightSpeed: Int,
    lightBrightness: Int,
    activeDpi: Int,
    batteryPercent: Int?,
    modifier: Modifier = Modifier,
) {
    val transition = rememberInfiniteTransition(label = "heroRgb")
    val duration = ((10 - lightSpeed.coerceIn(4, 8)) * 550).coerceAtLeast(700)
    val phase by transition.animateFloat(
        initialValue = 0f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(tween(duration, easing = LinearEasing), RepeatMode.Restart),
        label = "phase",
    )

    val rgbColor = when (lightMode) {
        0 -> HubColors.BorderStrong
        1, 2, 8 -> {
            val base = Color(lightColor.r, lightColor.g, lightColor.b)
            val alpha = when (lightMode) {
                2 -> 0.25f + 0.65f * (0.5f + 0.5f * sin(phase * 2f * PI.toFloat()))
                1 -> (lightBrightness / 8f).coerceIn(0.25f, 1f)
                else -> if ((phase * 5).toInt() % 2 == 0) 0.9f else 0.15f
            }
            base.copy(alpha = alpha)
        }
        else -> Color.hsv((phase * 360f) % 360f, 0.85f, 0.95f)
    }

    Surface(
        modifier = modifier.fillMaxWidth(),
        color = HubColors.Background,
        shape = RoundedCornerShape(14.dp),
        border = BorderStroke(1.dp, HubColors.Border),
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(210.dp)
                .padding(12.dp),
            contentAlignment = Alignment.Center,
        ) {
            Canvas(modifier = Modifier.fillMaxSize()) {
                val c = Offset(size.width / 2f, size.height / 2f)
                val r = size.minDimension * 0.44f
                // Subtle flat telemetry ring around the mouse photo
                drawCircle(
                    color = HubColors.Border,
                    radius = r,
                    center = c,
                    style = Stroke(width = 6f),
                )
                drawCircle(
                    color = rgbColor.copy(alpha = if (lightMode == 0) 0.35f else 0.75f),
                    radius = r - 10f,
                    center = c,
                    style = Stroke(width = 4f),
                )
                if (batteryPercent != null) {
                    drawArc(
                        color = if (batteryPercent > 20) HubColors.Success else HubColors.Danger,
                        startAngle = -90f,
                        sweepAngle = (batteryPercent.coerceIn(0, 100) / 100f) * 360f,
                        useCenter = false,
                        topLeft = Offset(c.x - r, c.y - r),
                        size = Size(r * 2, r * 2),
                        style = Stroke(width = 6f, cap = StrokeCap.Round),
                    )
                }
            }
            Image(
                painter = painterResource(id = R.drawable.g11_mouse_clean),
                contentDescription = "FuryCube G11 Gaming Mouse",
                contentScale = ContentScale.Fit,
                modifier = Modifier
                    .fillMaxWidth(0.76f)
                    .height(175.dp),
            )
            // Corner micro-badges
            Row(
                modifier = Modifier.align(Alignment.TopStart),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                Surface(
                    color = HubColors.SurfaceRaised,
                    shape = RoundedCornerShape(8.dp),
                    border = BorderStroke(1.dp, HubColors.BorderStrong),
                ) {
                    Text(
                        "PAW3311 • $activeDpi DPI",
                        color = HubColors.Text,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.SemiBold,
                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                    )
                }
            }
            Image(
                painter = painterResource(id = R.drawable.furycube_logo),
                contentDescription = "FuryCube Logo",
                contentScale = ContentScale.Fit,
                modifier = Modifier
                    .align(Alignment.BottomEnd)
                    .height(14.dp),
            )
        }
    }
}

@Composable
fun InteractiveMouseDiagram(
    selectedSlot: Int,
    buttonIds: List<Int>,
    onSelectSlot: (Int) -> Unit,
) {
    val selectedCtrl = G11Tables.PHYSICAL_CONTROLS.firstOrNull { it.slot == selectedSlot }
    val selectedAction = G11Tables.BUTTON_ACTIONS[buttonIds.getOrNull(selectedSlot) ?: 0]?.label ?: "Disabled"

    val pulseTransition = rememberInfiniteTransition(label = "hotspot")
    val pulse by pulseTransition.animateFloat(
        initialValue = 1f,
        targetValue = 1.32f,
        animationSpec = infiniteRepeatable(tween(900), RepeatMode.Reverse),
        label = "pulse",
    )

    Column(
        modifier = Modifier.fillMaxWidth(),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        BoxWithConstraints(
            modifier = Modifier
                .fillMaxWidth()
                .aspectRatio(400f / 240f)
                .clip(RoundedCornerShape(12.dp))
                .background(HubColors.Background)
                .border(1.dp, HubColors.Border, RoundedCornerShape(12.dp)),
        ) {
            val wPx = constraints.maxWidth.toFloat()
            val hPx = constraints.maxHeight.toFloat()

            Image(
                painter = painterResource(id = R.drawable.g11_mouse_clean),
                contentDescription = "FuryCube G11 Mouse",
                contentScale = ContentScale.Fit,
                modifier = Modifier.fillMaxSize(),
            )

            Canvas(
                modifier = Modifier
                    .fillMaxSize()
                    .pointerInput(buttonIds) {
                        detectTapGestures { tap ->
                            val hit = G11Tables.PHYSICAL_CONTROLS.minByOrNull { ctrl ->
                                val cx = ctrl.normalizedX * size.width
                                val cy = ctrl.normalizedY * size.height
                                hypot(tap.x - cx, tap.y - cy)
                            }
                            if (hit != null) {
                                val dist = hypot(tap.x - hit.normalizedX * size.width, tap.y - hit.normalizedY * size.height)
                                if (dist <= 85f) onSelectSlot(hit.slot)
                            }
                        }
                    },
            ) {
                G11Tables.PHYSICAL_CONTROLS.forEach { ctrl ->
                    val center = Offset(ctrl.normalizedX * wPx, ctrl.normalizedY * hPx)
                    val sel = ctrl.slot == selectedSlot
                    if (sel) {
                        drawCircle(
                            color = HubColors.Accent.copy(alpha = 0.28f),
                            radius = 27f * pulse,
                            center = center,
                        )
                    }
                    val radius = if (sel) 24f else 19f
                    drawCircle(
                        color = if (sel) HubColors.Accent else HubColors.Surface,
                        radius = radius,
                        center = center,
                    )
                    drawCircle(
                        color = if (sel) Color.White else Color(0xFFC8CCD2),
                        radius = radius,
                        center = center,
                        style = Stroke(width = if (sel) 4f else 2.2f),
                    )
                }
            }

            G11Tables.PHYSICAL_CONTROLS.forEach { ctrl ->
                val sel = ctrl.slot == selectedSlot
                val dpX = (ctrl.normalizedX * maxWidth.value).dp
                val dpY = (ctrl.normalizedY * maxHeight.value).dp
                Box(
                    modifier = Modifier
                        .padding(start = (dpX - 15.dp).coerceAtLeast(0.dp), top = (dpY - 15.dp).coerceAtLeast(0.dp))
                        .size(30.dp)
                        .clip(CircleShape)
                        .clickable { onSelectSlot(ctrl.slot) },
                    contentAlignment = Alignment.Center,
                ) {
                    Text(
                        text = ctrl.number.toString(),
                        color = if (sel) Color.White else HubColors.Text,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Bold,
                    )
                }
            }
        }

        if (selectedCtrl != null) {
            Surface(
                color = HubColors.AccentSoft,
                shape = RoundedCornerShape(8.dp),
                border = BorderStroke(1.dp, HubColors.Accent),
            ) {
                Text(
                    text = "${selectedCtrl.number}. ${selectedCtrl.label}  ->  $selectedAction",
                    color = Color.White,
                    fontSize = 13.sp,
                    fontWeight = FontWeight.SemiBold,
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp),
                )
            }
        }
    }
}

/** Interactive Fire Auto-Click Tester Pad: hold the pad on screen to see live clicks/sec ticks! */
@Composable
fun FireAutoClickTestPad(intervalMs: Int) {
    var holding by remember { mutableStateOf(false) }
    var clicks by remember { mutableIntStateOf(0) }

    LaunchedEffect(holding, intervalMs) {
        if (holding) {
            clicks = 1
            while (holding) {
                delay(intervalMs.toLong().coerceAtLeast(10L))
                clicks++
            }
        }
    }

    val bg by animateColorAsState(
        targetValue = if (holding) HubColors.AccentSoft else HubColors.Background,
        label = "padBg",
    )
    Surface(
        color = bg,
        shape = RoundedCornerShape(10.dp),
        border = BorderStroke(1.dp, if (holding) HubColors.Accent else HubColors.BorderStrong),
        modifier = Modifier
            .fillMaxWidth()
            .pointerInput(Unit) {
                detectTapGestures(
                    onPress = {
                        holding = true
                        tryAwaitRelease()
                        holding = false
                    },
                )
            },
    ) {
        Row(
            modifier = Modifier.padding(12.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Icon(
                    Icons.Outlined.TouchApp,
                    contentDescription = null,
                    tint = if (holding) HubColors.Accent else HubColors.Muted,
                )
                Column {
                    Text(
                        if (holding) "FIRING..." else "Hold here to preview Fire speed",
                        color = HubColors.Text,
                        fontWeight = FontWeight.SemiBold,
                        fontSize = 13.sp,
                    )
                    Text("${1000 / intervalMs.coerceAtLeast(10)} clicks/sec ($intervalMs ms)", color = HubColors.Muted, fontSize = 11.sp)
                }
            }
            Text(
                "$clicks",
                color = HubColors.Accent,
                fontFamily = FontFamily.Monospace,
                fontWeight = FontWeight.Bold,
                fontSize = 20.sp,
            )
        }
    }
}

/** Interactive DPI Touchpad Preview: drag finger inside the pad to visualize pointer travel vs DPI. */
@Composable
fun InteractiveDpiPad(activeDpi: Int) {
    var pos by remember { mutableStateOf(Offset(0.5f, 0.5f)) }
    Surface(
        color = HubColors.Background,
        shape = RoundedCornerShape(10.dp),
        border = BorderStroke(1.dp, HubColors.Border),
        modifier = Modifier.fillMaxWidth().height(92.dp),
    ) {
        Box(contentAlignment = Alignment.Center) {
            Canvas(
                modifier = Modifier
                    .fillMaxSize()
                    .pointerInput(activeDpi) {
                        detectDragGestures { change, drag ->
                            change.consume()
                            val scale = (activeDpi / 4000f).coerceIn(0.3f, 3.2f)
                            val nx = (pos.x + (drag.x / size.width) * scale).coerceIn(0.06f, 0.94f)
                            val ny = (pos.y + (drag.y / size.height) * scale).coerceIn(0.15f, 0.85f)
                            pos = Offset(nx, ny)
                        }
                    },
            ) {
                val p = Offset(pos.x * size.width, pos.y * size.height)
                drawCircle(color = HubColors.Accent.copy(alpha = 0.25f), radius = 28f, center = p)
                drawCircle(color = HubColors.Accent, radius = 12f, center = p)
            }
            Text(
                "Drag here to feel $activeDpi DPI speed",
                color = HubColors.Muted,
                fontSize = 11.sp,
                modifier = Modifier.align(Alignment.BottomCenter).padding(bottom = 6.dp),
            )
        }
    }
}

/** Animated radar pulse shown while scanning nearby Bluetooth G11 mice. */
@Composable
fun BleRadarPulse(scanning: Boolean) {
    val tr = rememberInfiniteTransition(label = "bleRadar")
    val p by tr.animateFloat(
        initialValue = 0f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(tween(1400, easing = LinearEasing)),
        label = "pulse",
    )
    Box(modifier = Modifier.size(44.dp), contentAlignment = Alignment.Center) {
        Canvas(modifier = Modifier.fillMaxSize()) {
            if (scanning) {
                drawCircle(
                    color = HubColors.Accent.copy(alpha = (1f - p) * 0.7f),
                    radius = size.minDimension * 0.5f * p,
                    style = Stroke(width = 3f),
                )
            } else {
                drawCircle(color = HubColors.BorderStrong, radius = size.minDimension * 0.44f, style = Stroke(width = 2f))
            }
        }
        Icon(
            Icons.Outlined.BluetoothSearching,
            contentDescription = null,
            tint = if (scanning) HubColors.Accent else HubColors.Text,
            modifier = Modifier.size(20.dp),
        )
    }
}

@Composable
fun LiveRgbPreviewBar(
    mode: Int,
    color: RgbColor,
    speed: Int,
    brightness: Int,
) {
    val transition = rememberInfiniteTransition(label = "rgb")
    val duration = ((10 - speed.coerceIn(4, 8)) * 550).coerceAtLeast(700)
    val phase by transition.animateFloat(
        initialValue = 0f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(tween(duration, easing = LinearEasing), RepeatMode.Restart),
        label = "phase",
    )

    val base = Color(color.r, color.g, color.b)
    val brightFactor = if (mode == 1 || mode == 9) (brightness / 8f).coerceIn(0.2f, 1f) else 1f
    val colors: List<Color> = when (mode) {
        0 -> List(8) { HubColors.SurfaceRaised }
        1 -> List(8) { base.copy(alpha = brightFactor) }
        2, 4, 6 -> {
            val pulse = 0.2f + 0.8f * (0.5f + 0.5f * sin(phase * 2f * PI.toFloat()))
            val c = if (mode == 2) base else Color.hsv((phase * 360f) % 360f, 0.85f, 1f)
            List(8) { c.copy(alpha = pulse) }
        }
        3, 5, 7, 10, 11 -> List(8) { idx ->
            Color.hsv(((phase * 360f) + idx * 45f) % 360f, 0.85f, 0.95f)
        }
        8 -> List(8) { idx ->
            val pos = ((phase * 8f).toInt()) % 8
            if (idx == pos || idx == (pos + 1) % 8) base else HubColors.SurfaceRaised
        }
        else -> listOf(
            Color(255, 60, 60),
            Color(40, 230, 120),
            Color(94, 106, 210),
            Color(255, 190, 40),
            Color(0, 210, 255),
            Color(255, 80, 190),
            Color(255, 60, 60),
            Color(40, 230, 120),
        ).map { it.copy(alpha = brightFactor) }
    }

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .height(14.dp)
            .clip(RoundedCornerShape(7.dp))
            .border(1.dp, HubColors.BorderStrong, RoundedCornerShape(7.dp)),
    ) {
        colors.forEach { seg ->
            Box(modifier = Modifier.weight(1f).height(14.dp).background(seg))
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun ColorPickerDialog(
    title: String,
    initial: RgbColor,
    onDismiss: () -> Unit,
    onConfirm: (RgbColor) -> Unit,
) {
    var r by remember { mutableIntStateOf(initial.r) }
    var g by remember { mutableIntStateOf(initial.g) }
    var b by remember { mutableIntStateOf(initial.b) }

    val presets = listOf(
        RgbColor(94, 106, 210),
        RgbColor(0, 210, 255),
        RgbColor(255, 60, 60),
        RgbColor(40, 230, 120),
        RgbColor(175, 80, 255),
        RgbColor(255, 140, 0),
        RgbColor(255, 220, 40),
        RgbColor(255, 255, 255),
    )

    AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = HubColors.Surface,
        title = { Text(title, color = HubColors.Text) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(36.dp)
                        .clip(RoundedCornerShape(6.dp))
                        .background(Color(r, g, b))
                        .border(1.dp, HubColors.BorderStrong, RoundedCornerShape(6.dp)),
                    contentAlignment = Alignment.Center,
                ) {
                    val lum = r * 0.299 + g * 0.587 + b * 0.114
                    Text(
                        "#%02X%02X%02X".format(r, g, b),
                        color = if (lum > 150) Color.Black else Color.White,
                        fontFamily = FontFamily.Monospace,
                        fontWeight = FontWeight.Bold,
                    )
                }
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    presets.forEach { sw ->
                        Box(
                            modifier = Modifier
                                .size(28.dp)
                                .clip(CircleShape)
                                .background(Color(sw.r, sw.g, sw.b))
                                .border(1.dp, HubColors.BorderStrong, CircleShape)
                                .clickable { r = sw.r; g = sw.g; b = sw.b },
                        )
                    }
                }
                ChannelSlider("R", r, Color(0xFFEB5757)) { r = it }
                ChannelSlider("G", g, Color(0xFF4CB782)) { g = it }
                ChannelSlider("B", b, Color(0xFF5E6AD2)) { b = it }
            }
        },
        confirmButton = {
            Button(
                onClick = { onConfirm(RgbColor(r, g, b)) },
                colors = ButtonDefaults.buttonColors(containerColor = HubColors.Accent),
            ) { Text("Select") }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Cancel", color = HubColors.Muted) } },
    )
}

@Composable
private fun ChannelSlider(label: String, value: Int, color: Color, onChange: (Int) -> Unit) {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(label, color = HubColors.Muted, fontWeight = FontWeight.Bold, modifier = Modifier.width(18.dp))
        Slider(
            value = value.toFloat(),
            onValueChange = { onChange(it.toInt()) },
            valueRange = 0f..255f,
            colors = SliderDefaults.colors(thumbColor = color, activeTrackColor = color),
            modifier = Modifier.weight(1f),
        )
        Text(value.toString(), color = HubColors.Text, fontFamily = FontFamily.Monospace, modifier = Modifier.width(32.dp))
    }
}

@Composable
fun ShortcutComposerDialog(
    initialModMask: Int,
    initialHidKey: Int,
    onDismiss: () -> Unit,
    onConfirm: (Int, Int) -> Unit,
) {
    var ctrl by remember { mutableStateOf((initialModMask and 0x01) != 0) }
    var shift by remember { mutableStateOf((initialModMask and 0x02) != 0) }
    var alt by remember { mutableStateOf((initialModMask and 0x04) != 0) }
    var sup by remember { mutableStateOf((initialModMask and 0x08) != 0) }
    var hidKey by remember { mutableIntStateOf(initialHidKey) }
    var menuExpanded by remember { mutableStateOf(false) }

    val previewMask = (if (ctrl) 1 else 0) or (if (shift) 2 else 0) or (if (alt) 4 else 0) or (if (sup) 8 else 0)

    AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = HubColors.Surface,
        title = { Text("Custom Keyboard Shortcut", color = HubColors.Text) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(
                    "Preview: ${G11Tables.formatShortcut(previewMask, hidKey)}",
                    color = HubColors.Accent,
                    fontWeight = FontWeight.SemiBold,
                )
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Checkbox(ctrl, { ctrl = it }); Text("Ctrl", color = HubColors.Text)
                    Spacer(Modifier.width(12.dp))
                    Checkbox(shift, { shift = it }); Text("Shift", color = HubColors.Text)
                }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Checkbox(alt, { alt = it }); Text("Alt", color = HubColors.Text)
                    Spacer(Modifier.width(14.dp))
                    Checkbox(sup, { sup = it }); Text("Super / Win", color = HubColors.Text)
                }
                Box {
                    OutlinedButton(onClick = { menuExpanded = true }, modifier = Modifier.fillMaxWidth()) {
                        Text("Key: ${G11Tables.HID_KEYNAMES[hidKey] ?: "0x%02X".format(hidKey)}", color = HubColors.Text)
                    }
                    DropdownMenu(
                        expanded = menuExpanded,
                        onDismissRequest = { menuExpanded = false },
                        modifier = Modifier.background(HubColors.SurfaceRaised).height(300.dp),
                    ) {
                        G11Tables.HID_KEYCODES.forEach { (name, code) ->
                            DropdownMenuItem(
                                text = { Text(name, color = HubColors.Text) },
                                onClick = { hidKey = code; menuExpanded = false },
                            )
                        }
                    }
                }
            }
        },
        confirmButton = {
            Button(
                onClick = { onConfirm(previewMask, hidKey) },
                colors = ButtonDefaults.buttonColors(containerColor = HubColors.Accent),
            ) { Text("Set Shortcut") }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Cancel", color = HubColors.Muted) } },
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PacketInspectorSheet(
    logs: List<PacketLogEntry>,
    onClear: () -> Unit,
    onDismiss: () -> Unit,
) {
    ModalBottomSheet(onDismissRequest = onDismiss, containerColor = HubColors.Surface) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text("HID Packet Inspector (${logs.size})", color = HubColors.Text, fontWeight = FontWeight.Bold, fontSize = 16.sp)
                TextButton(onClick = onClear) { Text("Clear", color = HubColors.Muted) }
            }
            if (logs.isEmpty()) {
                Text("No HID traffic recorded yet. Tap Sync or Apply.", color = HubColors.Muted, fontSize = 13.sp)
                Spacer(Modifier.height(24.dp))
            } else {
                LazyColumn(
                    modifier = Modifier.height(340.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    items(logs) { log ->
                        Surface(
                            color = HubColors.Background,
                            shape = RoundedCornerShape(6.dp),
                            border = BorderStroke(1.dp, HubColors.Border),
                        ) {
                            Column(modifier = Modifier.fillMaxWidth().padding(10.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                                    Text(
                                        log.direction,
                                        color = if (log.direction == "TX") HubColors.Accent else HubColors.Success,
                                        fontWeight = FontWeight.Bold,
                                        fontSize = 11.sp,
                                    )
                                    Text(log.reportId, color = HubColors.Text, fontWeight = FontWeight.SemiBold, fontSize = 12.sp)
                                    Text(log.note, color = HubColors.Muted, fontSize = 11.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                }
                                Text(log.hex, color = HubColors.Muted, fontFamily = FontFamily.Monospace, fontSize = 10.sp)
                            }
                        }
                    }
                }
            }
            Spacer(Modifier.height(16.dp))
        }
    }
}
