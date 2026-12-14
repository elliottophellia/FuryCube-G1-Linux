package com.dimnih.furycubeg11.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

/** Flat dark palette matching the Linux desktop FuryCube G11 Hub (`#0f1012`, `#141516`, `#5e6ad2`). */
object HubColors {
    val Background = Color(0xFF0F1012)
    val Surface = Color(0xFF141516)
    val SurfaceRaised = Color(0xFF1C1C1F)
    val Border = Color(0xFF23252A)
    val BorderStrong = Color(0xFF2F3238)
    val Text = Color(0xFFF7F8F8)
    val Muted = Color(0xFF8A8F98)
    val Accent = Color(0xFF5E6AD2)
    val AccentSoft = Color(0xFF1D2040)
    val Success = Color(0xFF4CB782)
    val Warning = Color(0xFFF2C94C)
    val Danger = Color(0xFFEB5757)
    val DangerSoft = Color(0xFF2B1618)
}

private val HubColorScheme = darkColorScheme(
    primary = HubColors.Accent,
    onPrimary = Color.White,
    primaryContainer = HubColors.AccentSoft,
    onPrimaryContainer = Color.White,
    secondary = HubColors.Accent,
    background = HubColors.Background,
    onBackground = HubColors.Text,
    surface = HubColors.Surface,
    onSurface = HubColors.Text,
    surfaceVariant = HubColors.SurfaceRaised,
    onSurfaceVariant = HubColors.Muted,
    outline = HubColors.BorderStrong,
    error = HubColors.Danger,
)

@Composable
fun FuryCubeTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = HubColorScheme,
        content = content,
    )
}

