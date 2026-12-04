package app.nostrmesh

import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Intent
import androidx.core.content.ContextCompat
import app.nostrmesh.bridge.Bridge
import app.nostrmesh.data.Settings
import app.nostrmesh.mesh.BridgeMesh
import app.nostrmesh.relay.RelayPool
import io.github.jooray.meshcore.localapi.SessionState
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob

/**
 * The standalone "Nostr bridge" app: one [BridgeRuntime] (the shared `:bridge` module, which LibreTag runs
 * too) in this process, on `#nostr`. [BridgeService] keeps the process alive while the bridge is on.
 */
class BridgeApp : Application() {
    lateinit var runtime: BridgeRuntime
        private set
    val settings: Settings get() = runtime.settings
    val mesh: BridgeMesh get() = runtime.mesh as BridgeMesh
    val relays: RelayPool get() = runtime.relays
    val bridge: Bridge get() = runtime.bridge

    val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)

    override fun onCreate() {
        super.onCreate()
        instance = this
        createChannel()
        runtime = BridgeRuntime(
            context = this,
            settings = Settings(this, BuildConfig.VERSION_NAME),
            scope = scope,
            clientName = "Nostr Mesh Bridge",
            appVersion = BuildConfig.VERSION_NAME,
            onStart = { ContextCompat.startForegroundService(this, Intent(this, BridgeService::class.java)) },
            onStop = { stopService(Intent(this, BridgeService::class.java)) },
        )
    }

    fun apply() = runtime.apply()

    fun meshText(s: SessionState): String = when (s) {
        is SessionState.Connected -> "MeshCore Open: pripojené" + (s.deviceName?.let { " ($it)" } ?: "") +
            (s.unknownRegion?.let { ", neznámy región $it" } ?: "")
        SessionState.Connecting -> "MeshCore Open: pripájam…"
        SessionState.Disconnected -> if (settings.enabled) "MeshCore Open: nepripojené (beží? je zapnuté Local API?)" else "MeshCore Open: most je vypnutý"
        SessionState.WaitingForApproval -> "Povoľ Nostr most v MeshCore Open"
        SessionState.NotApproved -> "MeshCore Open most nepovolil"
        SessionState.NoRadio -> "MeshCore Open nie je pripojený k rádiu"
        SessionState.WaitingForChannel -> "Pridaj kanál #nostr v MeshCore Open"
        SessionState.ChannelDenied -> "Kanál #nostr nebol pridaný"
        is SessionState.ChannelMissing -> "Rádio nemá kanál #nostr (${s.code ?: "?"})"
        is SessionState.Refused -> "MeshCore Open odmietol odber (${s.code ?: "?"})"
        is SessionState.Failed -> "Chyba spojenia: ${s.message}"
    }

    private fun createChannel() {
        getSystemService(NotificationManager::class.java).createNotificationChannel(
            NotificationChannel(CH_SERVICE, "Most beží", NotificationManager.IMPORTANCE_MIN)
        )
    }

    companion object {
        const val TAG = BridgeRuntime.TAG
        const val CH_SERVICE = "service"
        lateinit var instance: BridgeApp
            private set
    }
}
