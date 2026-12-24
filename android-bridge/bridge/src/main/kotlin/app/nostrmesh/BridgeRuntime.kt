package app.nostrmesh

import android.content.Context
import android.util.Log
import app.nostrmesh.bridge.Bridge
import app.nostrmesh.bridge.MeshLink
import app.nostrmesh.bridge.Publisher
import app.nostrmesh.bridge.Route
import app.nostrmesh.bridge.TxResult
import app.nostrmesh.bridge.Watchdog
import app.nostrmesh.data.Settings
import app.nostrmesh.data.StateStore
import app.nostrmesh.data.loadOrCreateBridgeKey
import app.nostrmesh.frames.Frames
import app.nostrmesh.libretag.QuietMesh
import app.nostrmesh.mesh.BridgeMesh
import app.nostrmesh.mesh.BridgeRadio
import app.nostrmesh.mesh.meta
import app.nostrmesh.relay.RelayPool
import java.io.File
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import kotlinx.serialization.json.JsonObject

/**
 * The bridge inside a host process: MeshCore Open / Hub (radio) <-> [Bridge] <-> [RelayPool] (Nostr). The
 * standalone "Nostr bridge" app and LibreTag both run one; the host keeps its process alive with a foreground
 * service ([onStart] / [onStop]) and may hold the bridge back with [gate] (LibreTag: only while its own
 * Local API session is connected, so a phone without a node never asks the user for a second client).
 *
 * [mainChannel] is the channel the Local API session follows (the standalone app: `#nostr`, asked for when
 * missing; LibreTag: `#libretag`, which the app already has). The other channels the settings want are extras;
 * [joinExtraChannels] false subscribes only those the radio already has.
 */
class BridgeRuntime(
    private val context: Context,
    val settings: Settings,
    private val scope: CoroutineScope,
    clientName: String,
    private val appVersion: String,
    private val mainChannel: String = Frames.CHANNEL_NOSTR,
    joinExtraChannels: Boolean = true,
    private val gate: () -> Boolean = { true },
    private val onStart: () -> Unit = {},
    private val onStop: () -> Unit = {},
    /** Where the bridge's field log folder goes (default: the app's external files). */
    fieldLogBase: File = context.getExternalFilesDir(null) ?: context.filesDir,
    /**
     * The Local API connection: null = a session of the bridge's own ([BridgeMesh], the standalone app); a host
     * app lends its own session (LibreTag), so the phone has one client and one sender.
     */
    private val radio: BridgeRadio? = null,
    /**
     * Run for the host app's own entries ([Bridge.onLocalEvent]) also while the switch ([Settings.enabled], "a
     * bridge for others") is off: then nothing goes to or comes from the relays, no receipts, no announcement.
     */
    private val ownEntriesAlways: Boolean = false,
    /** Ephemeral bridge keys (PROTOCOL.md 4.1): for a bridge that moves with its owner. */
    ephemeralKeys: Boolean = false,
    /** The bridge's clock (LibreTag: the phone's, corrected by the offset it measured against the relays). */
    clock: () -> Long = System::currentTimeMillis,
) {
    val relays: RelayPool
    val mesh: BridgeRadio
    val bridge: Bridge
    private val store: StateStore

    @Volatile var running = false
        private set
    @Volatile private var watchdog = Watchdog(startedAt = System.currentTimeMillis())
    private val alarmCheck = Channel<Unit>(Channel.CONFLATED)
    private val subIds = mutableSetOf<String>()
    private var outboxJob: kotlinx.coroutines.Job? = null

    init {
        FieldLog.init(fieldLogBase)
        FieldLog.ev("start", "version" to appVersion, "adapter" to Bridge.ADAPTER, "client" to clientName)
        lateinit var b: Bridge
        relays = RelayPool(scope) { ev, url -> b.onRelayEvent(ev, url) }
        mesh = radio ?: BridgeMesh(settings, scope, mainChannel, channelTypes(mainChannel), clientName, appVersion, joinExtraChannels)
        val link = object : MeshLink {
            override val maxPayload = Frames.MAX_BLE
            override val capabilities get() = mesh.capabilities
            override val preset get() = mesh.preset
            // the bridge logs `tx` itself (what, how, at, late_ms, result)
            override suspend fun send(channel: String, dataType: Int, payload: ByteArray, route: Route, region: String?): TxResult =
                mesh.sendData(channel, dataType, payload, route, region)
        }
        val pub = object : Publisher {
            // own entries only (the switch off): nothing leaves for the relays, and nothing is waited for
            override suspend fun publish(event: JsonObject) = if (forOthers) relays.publish(event) else true
            override suspend fun publishOneTry(event: JsonObject) = if (forOthers) relays.publish(event, retry = false) else true
            override suspend fun awaitConnected(timeoutMs: Long) =
                !forOthers || withTimeoutOrNull(timeoutMs) { relays.connected.first { it.first > 0 } } != null
            override fun subscribe(subId: String, filters: List<JsonObject>) { if (forOthers) relays.subscribe(subId, filters) }
            override val publishUrls get() = if (forOthers) relays.publishUrls else emptyList()
            override suspend fun query(filters: List<JsonObject>) = if (forOthers) relays.query(filters) else emptyList()
            // own entries only: they and their deletions come from this app, not from relays
            override suspend fun queryEose(filters: List<JsonObject>, maxEvents: Int) =
                if (forOthers) relays.queryEose(filters, 6_000, maxEvents) else emptyList<JsonObject>() to true
            override suspend fun publishOnce(event: JsonObject, urls: List<String>) = if (forOthers) relays.publishOnce(event, urls) else true
        }
        // Stable bridge key (PROTOCOL.md 4.1): claims, receipts, announcements. Kept out of backups.
        val bridgeKey = runCatching { loadOrCreateBridgeKey(File(context.noBackupFilesDir, "bridge.key")) }
            .onFailure { Log.w(TAG, "bridge key unavailable, claims will not count: ${it.message}") }.getOrNull()
        b = Bridge(scope, link, pub, bridgeConfig(), devices(), clock = clock, bridgeKey = bridgeKey,
            ephemeralKeys = ephemeralKeys, keyFile = File(context.noBackupFilesDir, "bridge-keys.json"))
        bridge = b
        store = StateStore(File(context.filesDir, "bridge-state.json"))
        store.load()?.let { bridge.importState(it) }
        TimedAlarm.handler = ::onTimedAlarm
        // Every mailbox change is saved at once (a command or a cancel must not be lost to a kill);
        // the channel coalesces bursts, the write runs off the caller's thread.
        val saves = Channel<Unit>(Channel.CONFLATED)
        bridge.onMailboxChange = { saves.trySend(Unit); alarmCheck.trySend(Unit) }
        scope.launch(Dispatchers.IO) {
            for (u in saves) {
                store.save(bridge.exportState())
                delay(250)
            }
        }
        scope.launch {
            // The library keeps the replay cursor (Settings.meshCursor) itself.
            // the bridge logs `rx` for #libretag itself (route, hops null for DIRECT, first, heard_direct)
            mesh.datagrams.collect { d -> bridge.onDatagram(d.channel, d.dataType, d.payload, d.meta(mesh.capabilities)) }
        }
        // MeshCore Open's own word on its radio (device.connected false, NoRadio): radio health (R37)
        scope.launch {
            mesh.state.collect { st ->
                FieldLog.ev("node_state", "state" to st::class.simpleName, "capabilities" to mesh.capabilities.sorted())
                mesh.radioConnected?.let { bridge.onRadioApi(it) }
            }
        }
        // R24: an exact alarm for the next due timed entry, re-set whenever the mailbox changes
        scope.launch {
            var scheduled: Long? = -1
            for (u in alarmCheck) {
                val next = if (running) bridge.nextDueMs() else null
                if (next != scheduled) {
                    scheduled = next
                    TimedAlarm.schedule(context, next)
                }
                delay(1_000)
            }
        }
        scope.launch { settings.version.collect { apply() } }
        // Timed mailbox entries (0.7 checks) go out at their `at`.
        scope.launch {
            while (true) {
                delay(500)
                if (running) runCatching { bridge.timedTick() }.onFailure { Log.w(TAG, "timed tick", it) }
            }
        }
        // radio.stats as a probe of the radio itself every 5 minutes (servers with radio_stats only)
        scope.launch {
            while (true) {
                delay(5 * 60_000L)
                if (running) mesh.probe()?.let { bridge.onRadioProbe(it) }
            }
        }
        // Once a minute: outbox retries, watchdog, heartbeat; persist (when changed) and move the
        // subscriptions' `since` forward.
        scope.launch {
            var saved = bridge.changeCount
            var tick = 0
            while (true) {
                delay(60_000)
                if (running) runCatching { minuteTick() }.onFailure { Log.w(TAG, "minute tick", it) }
                if (bridge.changeCount != saved) {
                    saved = bridge.changeCount
                    store.save(bridge.exportState())
                }
                if (++tick % 10 == 0 && running) subscribe()
            }
        }
    }

    private fun devices() = settings.devices.mapNotNull { it.toDevice() }

    /** The bridge for others (the switch on) and the relays are in use; off: only the host app's own entries. */
    @Volatile var forOthers = false
        private set

    /** The settings' bridge config; with the switch off nothing of anybody else's goes up or is announced. */
    private fun bridgeConfig() = settings.bridgeConfig().let {
        if (settings.enabled) it else it.copy(uplinkProfiles = emptySet(), receipts = false, announce = false, downlinkDm = false)
    }

    /**
     * The exact alarm fired [TimedAlarm.LEAD_MS] before a due entry: tick the timed entries with the wake
     * lock held until no entry is due within the next 15 s and no timed send or fallback is in flight.
     */
    fun onTimedAlarm(wl: android.os.PowerManager.WakeLock) {
        scope.launch {
            try {
                val until = System.currentTimeMillis() + TimedAlarm.MAX_HOLD_MS - 5_000
                while (System.currentTimeMillis() < until) {
                    if (running) runCatching { bridge.timedTick() }
                    val next = bridge.nextDueMs()
                    val soon = next != null && next - System.currentTimeMillis() < 15_000
                    if (!soon && !bridge.busy) break
                    delay(250)
                }
            } finally {
                runCatching { if (wl.isHeld) wl.release() }
                alarmCheck.trySend(Unit)
            }
        }
    }

    /**
     * Outbox retries; the radio watchdog (host bridge: exit 3 and the supervisor restarts it; here
     * the Local API client is restarted inside the process); the hourly heartbeat (log line and
     * status.json in app storage, same keys as the host bridge).
     */
    private suspend fun minuteTick() {
        // in its own job: relays that do not answer must not hold up the watchdog and the rest of the tick
        if (outboxJob?.isActive != true) {
            outboxJob = scope.launch { runCatching { bridge.retryOutbox() }.onFailure { Log.w(TAG, "outbox", it) } }
        }
        if (forOthers) bridge.retryDeletionLoad()
        bridge.radioTick()
        bridge.clockTick()
        bridge.announceIfDue()
        alarmCheck.trySend(Unit)
        val now = System.currentTimeMillis()
        val last = maxOf(bridge.lastRxMs, mesh.lastActivityMs)
        if (watchdog.due(now, last)) {
            Log.w(TAG, "watchdog: nothing from the radio for ${(now - last) / 60_000} min, reconnecting the Local API client")
            bridge.watchdogReconnected()
            mesh.restart()
        }
        if (bridge.heartbeatDue(now)) {
            val (st, line) = bridge.heartbeat(now, last)
            Log.i(TAG, line)
            writeStatus(st)
        }
    }

    private fun writeStatus(st: JsonObject) {
        runCatching {
            val f = File(context.filesDir, "status.json")
            val tmp = File(context.filesDir, "status.json.tmp")
            tmp.writeText(st.toString())
            if (!tmp.renameTo(f)) { f.delete(); tmp.renameTo(f) }
        }.onFailure { Log.w(TAG, "status file: ${it.message}") }
    }

    /** The channels the settings want, each with its data types; the main channel is always there. */
    private fun wantedChannels(): Map<String, List<Int>> = buildMap {
        put(Frames.CHANNEL_NOSTR, listOf(Frames.DATA_TYPE_NOSTR))
        if (settings.uplinkProfiles.any { it.startsWith("road.") }) put(Frames.CHANNEL_ROAD, listOf(Frames.DATA_TYPE_ROAD))
        if ("libretag" in settings.uplinkProfiles || settings.libretagCommands || mainChannel == Frames.CHANNEL_LIBRETAG) {
            put(Frames.CHANNEL_LIBRETAG, channelTypes(Frames.CHANNEL_LIBRETAG))
        }
    }

    /** Re-reads settings: profiles, devices, relays, channels; starts or stops everything. */
    @Synchronized
    fun apply() {
        bridge.config = bridgeConfig()
        bridge.devices = devices()
        val extras = wantedChannels() - mainChannel
        // A change of channels replaces the Local API session (restarted when it runs).
        mesh.setExtraChannels(extras)
        val on = (settings.enabled || ownEntriesAlways) && gate()
        val others = on && settings.enabled
        if (others != forOthers) {
            forOthers = others
            if (others) relays.setRelays(settings.relays, settings.relays) else { subscribe(); relays.stop() }
        }
        if (on) {
            if (others) {
                relays.setRelays(settings.relays, settings.relays)
                subscribe()
            }
            if (!running) {
                watchdog = Watchdog(bridge.config.rxSilenceMs, System.currentTimeMillis())
                writeStatus(bridge.status())
                if (radio == null) mesh.start()
                onStart()
                // announcement (kind 38244) at start, then hourly from the minute tick
                scope.launch { runCatching { bridge.announceIfDue() }.onFailure { Log.w(TAG, "announce", it) } }
            }
            running = true
        } else if (running) {
            running = false
            FieldLog.ev("stop", "version" to appVersion)
            store.save(bridge.exportState())
            if (radio == null) mesh.stop()
            relays.stop()
            TimedAlarm.schedule(context, null)
            onStop()
        }
        Log.i(TAG, "applied: on=$on channels=${listOf(mainChannel) + extras.keys}")
    }

    @Synchronized
    private fun subscribe() {
        val subs = if (forOthers) bridge.subscriptions() else emptyMap()
        (subIds - subs.keys).forEach { relays.unsubscribe(it) }
        subs.forEach { (id, f) -> relays.subscribe(id, f) }
        subIds.clear(); subIds.addAll(subs.keys)
    }

    companion object {
        const val TAG = "NostrMesh"

        /** 0xFF6C on #libretag: other bridges' fallback floods, so a command heard on air is not sent again. */
        fun channelTypes(channel: String): List<Int> = when (channel) {
            Frames.CHANNEL_LIBRETAG -> listOf(Frames.DATA_TYPE_LIBRETAG, QuietMesh.DATA_TYPE_RETRY)
            Frames.CHANNEL_ROAD -> listOf(Frames.DATA_TYPE_ROAD)
            else -> listOf(Frames.DATA_TYPE_NOSTR)
        }
    }
}
