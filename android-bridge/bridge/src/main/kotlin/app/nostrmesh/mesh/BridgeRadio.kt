package app.nostrmesh.mesh

import app.nostrmesh.bridge.LoRaPreset
import app.nostrmesh.bridge.Route
import app.nostrmesh.bridge.TxResult
import io.github.jooray.meshcore.localapi.MeshEvent
import io.github.jooray.meshcore.localapi.SessionState
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow

/**
 * What the bridge needs from its Local API connection. [BridgeMesh] is a session of the bridge's own (the
 * standalone app); a host app that already has a session (LibreTag) lends it, so the phone has one client,
 * one cursor and one sender.
 */
interface BridgeRadio {
    val state: StateFlow<SessionState>
    /** Every datagram of the subscribed channels (the bridge sorts them by channel and data type). */
    val datagrams: SharedFlow<MeshEvent.ChannelData>
    val capabilities: Set<String>
    /** LoRa preset from `radio.stats`, else null. */
    val preset: LoRaPreset?
    /** When the server last sent anything (watchdog). */
    val lastActivityMs: Long
    /** MeshCore Open's own word on its radio, or null when unknown. */
    val radioConnected: Boolean?
    suspend fun sendData(channel: String, dataType: Int, payload: ByteArray, route: Route = Route.Flood, region: String? = null): TxResult
    /** `radio.stats` as a probe of the radio itself; null when not offered. */
    suspend fun probe(): Boolean?
    fun start()
    fun stop()
    /** Watchdog: drop the connection and start a fresh one. */
    fun restart()
    /** Further channels to read; true when they changed. */
    fun setExtraChannels(extras: Map<String, List<Int>>): Boolean
}
