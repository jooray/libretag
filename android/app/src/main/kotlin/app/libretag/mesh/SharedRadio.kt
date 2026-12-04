package app.libretag.mesh

import app.nostrmesh.bridge.LoRaPreset
import app.nostrmesh.bridge.Route
import app.nostrmesh.bridge.TxResult
import app.nostrmesh.mesh.BridgeRadio
import app.nostrmesh.mesh.toApi
import app.nostrmesh.mesh.toPreset
import io.github.jooray.meshcore.localapi.ApiResponse
import io.github.jooray.meshcore.localapi.ApiResult
import io.github.jooray.meshcore.localapi.Capabilities
import io.github.jooray.meshcore.localapi.MeshCoreApiClient
import io.github.jooray.meshcore.localapi.MeshEvent
import io.github.jooray.meshcore.localapi.SessionState
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive

/**
 * The app's own Local API session lent to the bridge (0.15.0): one client in MeshCore Open, one replay cursor,
 * and one sender for this radio. The app keeps starting and stopping the session; the bridge only reads, sends
 * and, from its watchdog, may reconnect it.
 */
class SharedRadio(private val link: MeshLink, private val scope: CoroutineScope) : BridgeRadio {
    override val state: StateFlow<SessionState> get() = link.state
    override val datagrams: SharedFlow<MeshEvent.ChannelData> get() = link.datagrams
    override val capabilities: Set<String> get() = link.session.capabilities
    @Volatile override var preset: LoRaPreset? = null
        private set
    override val lastActivityMs: Long get() = link.session.lastActivityMs

    init {
        scope.launch {
            link.state.collect { st ->
                if (st is SessionState.Connected && Capabilities.RADIO_STATS in link.session.capabilities) {
                    link.session.client?.radioStats()?.valueOrNull?.preset?.toPreset()?.let { preset = it }
                }
            }
        }
    }

    override val radioConnected: Boolean?
        get() = when (state.value) {
            SessionState.NoRadio -> false
            is SessionState.Connected -> link.session.device.value?.connected ?: true
            else -> null
        }

    override suspend fun sendData(channel: String, dataType: Int, payload: ByteArray, route: Route, region: String?): TxResult {
        val s = link.session
        if (s.state.value !is SessionState.Connected) {
            return TxResult(false, if (s.state.value == SessionState.NoRadio) "not_connected" else "disconnected")
        }
        // a short zero-hop or direct send (an ACK, a command at a slot) skips the send gap: tx_now
        if (route != Route.Flood && MeshLink.TX_NOW in s.capabilities && Capabilities.TX_PATH_DATA in s.capabilities &&
            app.nostrmesh.bridge.Airtime.channelPacketBytes(payload.size, (route as? Route.Direct)?.path?.size ?: 0) - 2 <= TX_NOW_MAX_BYTES) {
            val params = MeshCoreApiClient.sendDataParams(channel, dataType, payload, null, route.toApi())
            return when (val r = s.request("channel.sendData", JsonObject(params + ("priority" to JsonPrimitive("now"))))) {
                is ApiResponse.Ok -> TxResult(true)
                is ApiResponse.Error -> TxResult(false, r.error.code)
                ApiResponse.Timeout -> TxResult(false, "timeout")
                else -> TxResult(false, "disconnected")
            }
        }
        return when (val r = s.sendData(payload, dataType, channel, region?.trim()?.ifEmpty { null }, route.toApi())) {
            is ApiResult.Ok -> TxResult(true)
            is ApiResult.Failed -> TxResult(false, r.error.code)
        }
    }

    override suspend fun probe(): Boolean? {
        val s = link.session
        if (Capabilities.RADIO_STATS !in s.capabilities) return null
        return s.client?.radioStats()?.isOk == true
    }

    // the app owns the session's life
    override fun start() {}
    override fun stop() {}
    override fun restart() { link.stop(); link.start() }
    // the app subscribes every channel the bridge reads (MeshLink.config)
    override fun setExtraChannels(extras: Map<String, List<Int>>) = false

    companion object {
        /** `priority: now` is for payloads of at most 40 B on air. */
        const val TX_NOW_MAX_BYTES = 40
    }
}
