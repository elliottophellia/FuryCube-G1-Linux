package com.dimnih.furycubeg11.data

import android.content.Context
import com.dimnih.furycubeg11.protocol.G11Settings
import com.dimnih.furycubeg11.protocol.MacroDef
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/** Persists profiles and macros in JSON compatible with the Linux desktop tool (`schema_version = 2`). */
class ProfileRepository(context: Context) {
    private val prefs = context.getSharedPreferences("furycube_g11_prefs", Context.MODE_PRIVATE)
    private val profilesDir = File(context.filesDir, "profiles").apply { mkdirs() }
    private val macrosFile = File(context.filesDir, "macros.json")

    fun listProfiles(): List<String> {
        val names = profilesDir.listFiles { f -> f.extension == "json" }
            ?.map { it.nameWithoutExtension }
            ?.sorted()
            .orEmpty()
        if (names.isEmpty()) {
            saveProfile("Default", G11Settings())
            return listOf("Default")
        }
        return names
    }

    fun loadProfile(name: String): G11Settings {
        val file = File(profilesDir, "$name.json")
        if (!file.isFile) return G11Settings()
        return runCatching {
            val obj = JSONObject(file.readText(Charsets.UTF_8))
            val cfg = G11Settings.fromJson(obj)
            if (obj.optInt("schema_version", 1) != 2) saveProfile(name, cfg)
            cfg
        }.getOrDefault(G11Settings())
    }

    fun saveProfile(name: String, cfg: G11Settings) {
        val safe = name.replace(Regex("[^A-Za-z0-9_\\- ]"), "_").trim().ifEmpty { "Default" }
        File(profilesDir, "$safe.json").writeText(cfg.toJson().toString(2), Charsets.UTF_8)
    }

    fun deleteProfile(name: String) {
        File(profilesDir, "$name.json").delete()
    }

    fun loadMacros(): List<MacroDef> {
        val loaded = if (macrosFile.isFile) {
            runCatching {
                val arr = JSONArray(macrosFile.readText(Charsets.UTF_8))
                (0 until arr.length()).mapNotNull { arr.optJSONObject(it)?.let(MacroDef::fromJson) }
            }.getOrDefault(emptyList())
        } else {
            emptyList()
        }.toMutableList()
        while (loaded.size < 8) {
            loaded.add(MacroDef(name = "Macro ${loaded.size + 1}"))
        }
        return loaded.take(8)
    }

    fun saveMacros(macros: List<MacroDef>) {
        val arr = JSONArray().apply { macros.take(8).forEach { put(it.toJson()) } }
        macrosFile.writeText(arr.toString(2), Charsets.UTF_8)
    }

    var bridgeHost: String
        get() = prefs.getString("bridge_host", "10.0.2.2") ?: "10.0.2.2"
        set(value) = prefs.edit().putString("bridge_host", value).apply()

    var bridgePort: Int
        get() = prefs.getInt("bridge_port", 8765)
        set(value) = prefs.edit().putInt("bridge_port", value).apply()

    var bridgePin: String
        get() = prefs.getString("bridge_pin", "") ?: ""
        set(value) = prefs.edit().putString("bridge_pin", value).apply()
}

