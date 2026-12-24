package app.libretag

import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Intent
import androidx.appcompat.app.AppCompatDelegate
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import app.libretag.data.AnchorRec
import app.libretag.data.AppPrefs
import app.libretag.data.CommandResult
import app.libretag.data.EstimateRec
import app.libretag.data.NeighbourRec
import app.libretag.data.PendingCommand
import app.libretag.data.Position
import app.libretag.data.Status
import app.libretag.data.StatusKind
import app.libretag.data.Tracker
import app.libretag.data.TrackerStore
import app.libretag.keys.KeyChain
import app.libretag.keys.OwnerChain
import app.libretag.keys.SharedChain
import app.libretag.keys.TagWindow
import app.libretag.locate.AnchorResolver
import app.libretag.locate.Estimator
import app.libretag.locate.Geo
import app.libretag.mesh.MeshLink
import io.github.jooray.meshcore.localapi.MeshEvent
import io.github.jooray.meshcore.localapi.SessionState
import app.libretag.nostr.Bech32
import app.libretag.nostr.Nip04
import app.libretag.nostr.NostrEvent
import app.libretag.nostr.RelayPool
import app.libretag.proto.Command
import app.libretag.proto.Keys
import app.libretag.proto.LibreTag
import app.libretag.proto.Mode
import app.libretag.proto.Report
import app.libretag.proto.ReportExtras
import app.libretag.ui.Format
import app.libretag.ui.MainActivity
import app.libretag.usb.UsbTagSession
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import org.osmdroid.config.Configuration
import java.security.SecureRandom
import java.util.Base64

/** The four commands of the brief, the Bluetooth scan, and the report interval (PROTOCOL.md 3). */
enum class CommandKind { LOST, TRACK, BEEP, NORMAL, BLE_SCAN, INTERVAL, BLE_CONSOLE;
    /**
     * [arg]: TRACK interval in seconds, INTERVAL minutes (0 = the default); [durationMin]: how long TRACK
     * runs (0 = 1 h); [ackPatience] (INTERVAL, 0.10.0): 1 or 2, 0 keeps the tag's value
     */
    fun build(seq: Int, arg: Int = 0, checkS: Int = 0, reportEvery: Int = 0, durationMin: Int = 0, ackPatience: Int = 0): Command = when (this) {
        LOST -> Command.setMode(seq, Mode.LOST, Status.LOST_INTERVAL_S, LOST_MIN)
        TRACK -> Command.setMode(seq, Mode.TRACK, if (arg > 0) arg else Status.TRACK_INTERVAL_S, if (durationMin > 0) durationMin else TRACK_MIN)
        BEEP -> Command.buzz(seq, 10)
        NORMAL -> Command.setMode(seq, Mode.IDLE)
        BLE_SCAN -> Command.bleScan(seq, 0, false, 2)
        INTERVAL -> Command.setIdle(seq, if (arg > 0) arg else 60, 0, checkS, reportEvery, ackPatience)
        BLE_CONSOLE -> Command.bleConsole(seq, arg)
    }
    /**
     * The command's lifetime (SPEC.md 3.2): Beep 1 h, Bluetooth 4 h, Track, Normal and scan 12 h, Lost and
     * settings 48 h. Its mailbox entries expire with it, and at its end the owner is told (R7).
     */
    val mailboxTtlS: Long get() = when (this) { BEEP -> 3600L; BLE_CONSOLE -> 4 * 3600L; LOST, INTERVAL -> 48 * 3600L; else -> 12 * 3600L }
    companion object {
        const val LOST_MIN = 1440
        const val TRACK_MIN = 60
        fun of(name: String): CommandKind? = entries.firstOrNull { it.name == name }
    }
}

/** How the app reaches tags right now (the chip in the top bar). */
enum class Reach { MESH, NOSTR, OFFLINE }

/**
 * Holds the store, the MeshCore Open connection and the relays for the whole process. Reports
 * are processed here (not in an Activity) so they are stored and alarms fire while the app is in
 * the background; [TrackerService] keeps the process alive. Protocol: PROTOCOL.md v3 (LT3).
 */
class LibreTagApp : Application() {
    lateinit var store: TrackerStore
        private set
    lateinit var prefs: AppPrefs
        private set
    lateinit var mesh: MeshLink
        private set
    lateinit var relays: RelayPool
        private set
    lateinit var usb: UsbTagSession
        private set
    /** 0.8.0: console adverts of our tags, while a screen asks for them */
    val ble by lazy { app.libretag.ble.BleConsoleScanner(this) }
    /** public repeater map, downloaded once, for positions without GPS */
    val repeaters by lazy { app.libretag.locate.RepeaterDb(this) }

    val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    /** commands over Bluetooth advertising while one waits (PROTOCOL.md 3.1) */
    val bleBeacon by lazy { app.libretag.ble.BleCommandBeacon(this) }
    /** 0.13.1: the wake advert that opens a nearby tag's console without the report counter (firmware 0.9.5) */
    val bleWake by lazy { app.libretag.ble.BleWakeBeacon(this) }
    private val windows = mutableMapOf<String, TagWindow>()
    private val keyCache = mutableMapOf<String, Keys>()
    private val random = SecureRandom()
    /** our 4244 events, for cancelling them (NIP-09, signed with the same sk_n) and for bridge claims */
    val mailboxKeys by lazy { app.libretag.nostr.MailboxKeys(noBackupFilesDir.resolve("mailbox_keys.json")) }
    /** anchors this app keeps published for the next reports of each tag (PROTOCOL.md 4.2) */
    private val anchorBook by lazy { app.libretag.nostr.AnchorBook(noBackupFilesDir.resolve("anchors.json")) }

    private val _reach = MutableStateFlow(Reach.OFFLINE)
    val reach: StateFlow<Reach> = _reach
    /** when the last datagram came from MeshCore Open (ms) */
    val lastMeshPacket = MutableStateFlow(0L)
    /** receive times of our reports that bridges published to Nostr (Connections: "bridges") */
    val bridgeReports = MutableStateFlow<List<Long>>(emptyList())
    /** a command a tag confirmed: (tag id, kind), for the support ask's moment of value */
    private val _confirmed = MutableSharedFlow<Pair<String, CommandKind>>(extraBufferCapacity = 8)
    val confirmed: SharedFlow<Pair<String, CommandKind>> = _confirmed
    /** repeater map changed (downloaded): estimates are redone */
    val repeatersVersion = MutableStateFlow(0L)
    /** the owner's Nostr signer (for the backup copy to their npub) */
    val signers by lazy { app.libretag.signer.SignerStore(this) }
    /** both key backup copies (SPEC.md 12.2) */
    val backup by lazy { app.libretag.backup.BackupSync(this) }
    /**
     * 0.15.0: this phone as a Nostr bridge for everyone's tags (the shared `android-bridge/bridge` module, opt-out
     * in the menu). It runs only while this app's own MeshCore Open session is connected, with its own Local API
     * client ("LibreTag bridge") on `#libretag`, plus `#nostr` / `#roadstr` when the radio already has them.
     */
    lateinit var nostrBridge: app.nostrmesh.BridgeRuntime
        private set
    @Volatile private var bridgeGateOpen = false

    // ---------------------------------------------------------------- 0.12 tag diagnosis
    /** the phone has a usable default network (ConnectivityManager) */
    val online = MutableStateFlow(true)
    /** since when the phone can receive reports (docs/design/tag-diagnosis.md 4.5) */
    val pathLog = app.libretag.data.PathLog()
    /** the phone's clock against reports' fix times and relay event times (ms), null = no evidence */
    val clockSkewMs = MutableStateFlow<Long?>(null)
    /** 0.14.0 (R13): the bridge that heard the tag is offline (announcement older than 2 h, or radio down), by tag id */
    val bridgeDown = MutableStateFlow<Map<String, app.libretag.data.BridgeDownSeen>>(emptyMap())
    /** bridge receipts for counters above the newest opened one, by tag id (4.4) */
    val receipts = MutableStateFlow<Map<String, app.libretag.data.ReceiptSeen>>(emptyMap())
    /** what is on the USB cable, app-wide (4.2) */
    val cable by lazy { app.libretag.usb.CableWatch(this) }
    private val _diag = MutableStateFlow<Map<String, app.libretag.data.Diagnosis.Result>>(emptyMap())
    /** the diagnosis of every late tag: the list, the detail, the map and the notification read this one value */
    val diag: StateFlow<Map<String, app.libretag.data.Diagnosis.Result>> = _diag
    /** bumps when the diagnosis inputs change (path, cable, sighting, receipt) */
    val diagContextVersion = MutableStateFlow(0L)

    override fun onCreate() {
        super.onCreate()
        DiagLog.init(this)
        instance = this
        Configuration.getInstance().userAgentValue = "$packageName/${BuildConfig.VERSION_NAME}"
        Configuration.getInstance().osmdroidBasePath = filesDir.resolve("osmdroid")
        Configuration.getInstance().osmdroidTileCache = cacheDir.resolve("tiles")
        // 0.8.0: secrets wrapped with a Keystore key; must be in place before any store loads
        app.libretag.keys.Secrets.box = app.libretag.keys.KeystoreKey.box()
        if (app.libretag.keys.Secrets.box == null) DiagLog.w(TAG, "Keystore unavailable: secrets stay unwrapped")
        store = TrackerStore(this)
        prefs = AppPrefs(this)
        foldGlobalAlerts()
        applyTheme()
        mesh = MeshLink(store, scope)
        nostrBridge = app.nostrmesh.BridgeRuntime(
            context = this,
            settings = app.nostrmesh.data.Settings(this, BuildConfig.VERSION_NAME, defaultEnabled = true),
            scope = scope,
            clientName = "LibreTag bridge",
            appVersion = BuildConfig.VERSION_NAME,
            mainChannel = app.nostrmesh.frames.Frames.CHANNEL_LIBRETAG,
            joinExtraChannels = false,
            gate = { bridgeGateOpen },
            fieldLogBase = java.io.File(getExternalFilesDir(null) ?: filesDir, "bridge"),
            // one Local API client and one sender: the bridge uses this app's session, and every own radio send
            // (ACKs, commands) goes through it as a local mailbox entry, also with the switch off
            radio = app.libretag.mesh.SharedRadio(mesh, scope),
            ownEntriesAlways = true,
            ephemeralKeys = true,
            clock = { System.currentTimeMillis() - clockOffMs() },
        )
        nostrBridge.bridge.onLocalTx = { id, what, how, ok, at -> onLocalTx(id, what, how, ok, at) }
        usb = UsbTagSession(this)
        // the tag left the cable: drop the session wherever the app is
        androidx.core.content.ContextCompat.registerReceiver(this, object : android.content.BroadcastReceiver() {
            override fun onReceive(c: android.content.Context, i: Intent) { usb.usbDetached() }
        }, android.content.IntentFilter(android.hardware.usb.UsbManager.ACTION_USB_DEVICE_DETACHED), androidx.core.content.ContextCompat.RECEIVER_NOT_EXPORTED)
        createChannels()
        // 0.12: a restart of the process was blind since the last tick
        prefs.aliveAt.takeIf { it > 0 }?.let { pathLog.blindFrom = it }
        cable.start()
        watchNetwork()
        scope.launch { mesh.datagrams.collect { onDatagram(it) } }
        scope.launch { mesh.state.collect { st -> onNodeState(st) } }
        // Reports any bridge published (kind 4243) and our own command mailbox (kind 4244).
        relays = RelayPool(scope) { ev, _ -> onNostrEvent(ev) }
        // every mailbox event the app publishes reaches this phone's node first (0.15.0, one sender)
        relays.beforePublish = { ev -> toOwnNode(ev) }
        relays.setRelays(store.relays, store.relays)
        scope.launch { store.trackers.collect { resubscribe(it); subscribeClaims(); SilenceAlarm.schedule(this@LibreTagApp, it); ReportAlarm.schedule(this@LibreTagApp, it) } }
        scope.launch { store.trackers.collect { list -> list.forEach { ownNodeAnchors(it) } } }
        scope.launch { watchSilence() }
        scope.launch { watchCommands() }
        scope.launch { bleBeacon.run() } // 0.7.7: pending commands in this phone's Bluetooth advertising
        scope.launch { bleWake.run() }
        app.libretag.ble.BleSightScan.watchAdapter(this)
        scope.launch { watchReach() }
        scope.launch { watchReports() }
        scope.launch { watchBridgeGate() }
        backup.start()
        scope.launch { retryDeletions() }
        subscribeClaims()
        scope.launch { delay(3_000); ensureAllEstimates() }
        scope.launch { store.trackers.collect { recomputeDiag() } }
        scope.launch { cable.state.collect { recomputeDiag() } }
        scope.launch { diagContextVersion.collect { recomputeDiag() } }
        scope.launch { usb.state.collect { recomputeDiag() } }
        scope.launch {
            while (true) {
                app.libretag.ble.BleSightScan.update(this@LibreTagApp)
                checkNotHere()
                recomputeDiag()
                delay(30_000)
            }
        }
    }

    /** "Check if it's here" ran out without an advert: kept as a negative result for one period. */
    private fun checkNotHere() {
        val now = System.currentTimeMillis()
        for (t in store.trackers.value) if (app.libretag.ble.BleBoots.notHere(t, now)) {
            DiagLog.i(TAG, "${t.name}: not heard over Bluetooth by its wake-up")
            store.updateTracker(t.id) { it.copy(hereAskAt = null, notHereAt = now) }
        }
    }

    /** "Check if it's here": the console command over Bluetooth, and the time the tag should answer by. */
    fun checkHere(t: Tracker) {
        val now = System.currentTimeMillis()
        val at = app.libretag.data.Diagnosis.nextWake(t, now) ?: (now + t.intervalMin * 60_000L)
        store.updateTracker(t.id) { it.copy(hereAskAt = at, notHereAt = null) }
        diagContextVersion.value++
    }

    private fun watchNetwork() {
        val cm = getSystemService(android.net.ConnectivityManager::class.java) ?: return
        online.value = cm.activeNetwork?.let { cm.getNetworkCapabilities(it) }
            ?.hasCapability(android.net.NetworkCapabilities.NET_CAPABILITY_INTERNET) == true
        runCatching {
            cm.registerDefaultNetworkCallback(object : android.net.ConnectivityManager.NetworkCallback() {
                override fun onCapabilitiesChanged(n: android.net.Network, c: android.net.NetworkCapabilities) {
                    val on = c.hasCapability(android.net.NetworkCapabilities.NET_CAPABILITY_INTERNET)
                    if (online.value != on) { online.value = on; diagContextVersion.value++ }
                }
                override fun onLost(n: android.net.Network) { online.value = false; diagContextVersion.value++ }
            })
        }.onFailure { DiagLog.w(TAG, "network callback: ${it.message}") }
    }

    /** The relays answered the query for the tags' windows: the phone can see again (PathLog). */
    private fun markBackfilled() {
        pathLog.backfilled(System.currentTimeMillis())
        diagContextVersion.value++
    }

    /** The tag a bootloader or a download-mode ESP32 on the cable belongs to, null when none fits. */
    fun cableTagId(now: Long = System.currentTimeMillis()): String? {
        val raw = cable.state.value.raw
        if (raw != app.libretag.usb.CableClassify.Raw.BOOTLOADER && raw != app.libretag.usb.CableClassify.Raw.CP2102) return null
        val list = store.trackers.value
        val overdue = list.filter { app.libretag.data.Diagnosis.late(it, now) }.map { it.id }.toSet()
        return app.libretag.usb.CableClassify.attribute(raw == app.libretag.usb.CableClassify.Raw.CP2102, list, overdue, now)?.id
    }

    /** a bootloader on the cable that fits none of the tags (the home strip, 7.4) */
    fun cableUnattributed(): Boolean =
        cable.state.value.raw == app.libretag.usb.CableClassify.Raw.BOOTLOADER && cableTagId() == null

    fun bluetoothReady(): Boolean = runCatching {
        val a = getSystemService(android.bluetooth.BluetoothManager::class.java)?.adapter
        a != null && a.isEnabled && (android.os.Build.VERSION.SDK_INT < 31 ||
            checkSelfPermission(android.Manifest.permission.BLUETOOTH_SCAN) == android.content.pm.PackageManager.PERMISSION_GRANTED)
    }.getOrDefault(false)

    fun diagContext(t: Tracker, now: Long = System.currentTimeMillis()): app.libretag.data.DiagContext {
        val (up, all) = relays.connected.value
        val ms = mesh.state.value
        val link = when {
            ms is SessionState.Connected -> app.libretag.data.MeshLink.UP
            store.meshIdentity == null -> app.libretag.data.MeshLink.NEVER
            else -> app.libretag.data.MeshLink.DOWN
        }
        val cs = cable.state.value
        val session = usb.connected?.takeIf { it.via == app.libretag.usb.Via.USB }?.tagId
        return app.libretag.data.DiagContext(
            online = online.value, relaysUp = up, relaysAll = all, mesh = link,
            meshUpAt = prefs.meshUpAt.takeIf { it > 0 }, linkUp = pathLog.linkUp, pathUpSince = pathLog.upSince,
            blindFrom = pathLog.blindFrom, backfillAt = pathLog.backfillAt,
            cable = app.libretag.usb.CableClassify.cableFor(t, cs.raw, cs.espDownload, session, cableTagId(now)),
            receipt = receipts.value[t.id], clockSkewMs = clockSkewMs.value, minFirmware = MIN_FIRMWARE,
            bridgeDown = bridgeDown.value[t.id],
            bluetooth = bluetoothReady(),
        )
    }

    @Synchronized
    fun recomputeDiag() {
        val now = System.currentTimeMillis()
        val out = mutableMapOf<String, app.libretag.data.Diagnosis.Result>()
        for (t in store.trackers.value) {
            val d = app.libretag.data.Diagnosis.of(t, Status.of(t, now), diagContext(t, now), now) ?: continue
            out[t.id] = d
        }
        if (out != _diag.value) _diag.value = out
    }

    /**
     * 0.9: the app-wide alert switches are gone (one place per question: Tag settings). A switch
     * someone had turned off is carried into every tag's own switch, then the global one is set
     * back on, so nothing stays muted behind a switch nobody can see. Leaving a place follows
     * the place's own choice; guard and Lost always notify. Idempotent; the only reader of
     * [AppPrefs.notifySilent] and its siblings.
     */
    private fun foldGlobalAlerts() {
        val p = prefs
        if (p.notifySilent && p.notifyBattery && p.notifyZone && p.notifyGuard && p.notifyLostFound) return
        val silent = p.notifySilent
        val batt = p.notifyBattery
        val zone = p.notifyZone
        store.update { list ->
            list.map { t ->
                t.copy(
                    alerts = t.alerts.copy(silent = t.alerts.silent && silent, lowBattery = t.alerts.lowBattery && batt),
                    zones = if (zone) t.zones else t.zones.map { it.copy(notifyLeave = it.notifyLeave ?: false) },
                    wifiZones = if (zone) t.wifiZones else t.wifiZones.map { it.copy(notifyLeave = it.notifyLeave ?: false) },
                )
            }
        }
        p.notifySilent = true; p.notifyBattery = true; p.notifyZone = true; p.notifyGuard = true; p.notifyLostFound = true
    }

    fun applyTheme() {
        AppCompatDelegate.setDefaultNightMode(when (prefs.theme) {
            "light" -> AppCompatDelegate.MODE_NIGHT_NO
            "dark" -> AppCompatDelegate.MODE_NIGHT_YES
            else -> AppCompatDelegate.MODE_NIGHT_FOLLOW_SYSTEM
        })
    }

    private var lastMeshOk = false

    private suspend fun watchReach() {
        while (true) {
            val meshOk = mesh.state.value is SessionState.Connected
            val nostrOk = relays.connected.value.first > 0
            _reach.value = when {
                meshOk -> Reach.MESH
                nostrOk -> Reach.NOSTR
                else -> Reach.OFFLINE
            }
            // 0.12: the path log (the phone's own blindness is not the tag's silence)
            val now = System.currentTimeMillis()
            if (pathLog.update(meshOk || nostrOk, now)) {
                if (!pathLog.linkUp) prefs.blindFrom = pathLog.blindFrom ?: now
                diagContextVersion.value++
            }
            // the own node replays from its cursor: connected is caught up
            if (meshOk && pathLog.blind && pathLog.linkUp) markBackfilled()
            if (meshOk && now - prefs.meshUpAt > 60_000L) prefs.meshUpAt = now
            if (!pathLog.blind && now - prefs.aliveAt > 60_000L) prefs.aliveAt = now
            if (meshOk != lastMeshOk) { lastMeshOk = meshOk; diagContextVersion.value++ }
            delay(1_000)
        }
    }

    private fun createChannels() {
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(
            NotificationChannel(CH_SERVICE, getString(R.string.channel_service), NotificationManager.IMPORTANCE_MIN)
        )
        nm.createNotificationChannel(
            NotificationChannel(CH_ALERT, getString(R.string.channel_alerts), NotificationManager.IMPORTANCE_HIGH).apply {
                description = getString(R.string.channel_alerts_desc)
            }
        )
        // its own channel: muting "silent" must not mute the guard alarm
        nm.createNotificationChannel(
            NotificationChannel(CH_SILENT, getString(R.string.channel_silent), NotificationManager.IMPORTANCE_LOW).apply {
                description = getString(R.string.channel_silent_desc)
            }
        )
        nm.createNotificationChannel(
            NotificationChannel(CH_LOST, getString(R.string.channel_lost), NotificationManager.IMPORTANCE_HIGH).apply {
                description = getString(R.string.channel_lost_desc)
            }
        )
        // 0.9: leaving and arriving at a place are information, not alarms: default importance
        nm.createNotificationChannel(
            NotificationChannel(CH_PLACES, getString(R.string.channel_places), NotificationManager.IMPORTANCE_DEFAULT).apply {
                description = getString(R.string.channel_places_desc)
            }
        )
    }

    fun keysFor(t: Tracker): Keys? = synchronized(keyCache) {
        if (t.keyHex.isEmpty()) return null
        keyCache[t.keyHex] ?: LibreTag.hexToBytes(t.keyHex)?.takeIf { it.size == LibreTag.KEY_SIZE }
            ?.let { Keys(it) }?.also { keyCache[t.keyHex] = it }
    }

    /** The tag's console key: from K0 for our own tags, from the link for a full-access share. */
    fun consoleFor(t: Tracker): app.libretag.keys.ConsoleKey? =
        keysFor(t)?.let { app.libretag.keys.ConsoleKey.of(it) } ?: app.libretag.keys.ConsoleKey.shared(t)

    fun chainFor(t: Tracker): KeyChain? = if (t.isShared) SharedChain.of(t) else keysFor(t)?.let { OwnerChain(it) }

    @Synchronized
    private fun windowFor(t: Tracker): TagWindow? {
        val w = windows[t.id]
        if (w != null && w.lastN >= t.lastN) return w
        val chain = chainFor(t) ?: return null
        // a report known only from an approximate copy stays open for an exact one (0.8.1)
        return TagWindow(chain, t.lastN, t.positions.filter { !it.approx }.map { it.n }.filter { it >= 0 }).also { windows[t.id] = it }
    }

    @Synchronized
    fun forgetWindow(id: String) { windows.remove(id); subscribedAt.remove(id) }

    // ---------------------------------------------------------------- Nostr

    private val subscribedAt = mutableMapOf<String, Long>()

    private fun windowMode(): Boolean = store.reportWindowUntil > System.currentTimeMillis()

    @Synchronized
    private fun resubscribe(trackers: List<Tracker>) {
        subscribeTagDms(trackers)
        if (!windowMode()) {
            // 0.8.0: all kind 4243 live, matched here; no per-tag tags go to the relays
            if (trackers.isNotEmpty()) ensureLiveAll()
            trackers.filter { it.lastN < 0 && it.id !in initialSynced }.takeIf { it.isNotEmpty() }?.let { fresh ->
                initialSynced += fresh.map { it.id }
                scope.launch { syncBacklog(System.currentTimeMillis() / 1000 - FIRST_SYNC_S) }
            }
            return
        }
        for (t in trackers) {
            if (subscribedAt[t.id] == t.lastN) continue
            val w = windowFor(t) ?: continue
            subscribedAt[t.id] = t.lastN
            val tags = w.tagsAhead(if (t.lastN < 0) 256 else 64)
            val since = System.currentTimeMillis() / 1000 - 14 * 86400
            relays.subscribe("lt-" + t.id.take(8), listOf(buildJsonObject {
                put("kinds", buildJsonArray { add(JsonPrimitive(LibreTag.NOSTR_REPORT_KIND)) })
                put("#y", buildJsonArray { tags.forEach { add(JsonPrimitive(it)) } })
                put("since", since)
            }))
        }
    }

    private suspend fun onNostrEvent(raw: JsonObject) {
        val ev = NostrEvent.fromJson(raw) ?: return
        if (ev.kind == app.libretag.nostr.MailboxKeys.KIND_CLAIM) { onClaim(ev); return }
        if (ev.kind == 4) { onTagDm(ev); return }
        if (ev.kind != LibreTag.NOSTR_REPORT_KIND) return
        if (!windowMode() && liveRate.add(System.currentTimeMillis()) > app.libretag.nostr.ReportSync.LIVE_MAX_PER_HOUR) toWindowMode()
        if (ev.tags.none { it.size >= 2 && it[0] == "approx" }) noteRelayClock(ev.createdAt)
        onReportEvent(ev, live = true)
    }

    /** A kind 4243 from the live stream, a backlog page or a window query: open it if it is ours. */
    private suspend fun onReportEvent(ev: NostrEvent, live: Boolean = false) {
        val p = try { Base64.getDecoder().decode(ev.content) } catch (e: IllegalArgumentException) { return }
        if (p.size == LibreTag.BLE_P_LEN || p.size == LibreTag.BLE_P_LEN_STEALTH ||
            p.size == LibreTag.WIFI_P_LEN || p.size == LibreTag.WIFI_P_LEN_STEALTH) { if (ev.verify()) onExtra(p); return }
        if (!LibreTag.isReportLen(p.size)) return
        // match first (a table lookup), verify only ours: in the fetch-all query most events are other people's
        for (t in store.trackers.value) {
            val w = windowFor(t) ?: continue
            if (!w.knows(p)) continue
            if (!ev.verify()) return
            val (at, approxUntil) = app.libretag.nostr.ReportSync.reportTimeMs(ev)
            val (n, jj, r) = w.tryOpen(p, keep = approxUntil != null) ?: return
            // 0.12: a live report of an own tag says whether the phone's clock is behind; any other event can carry any time
            if (live) noteClock(System.currentTimeMillis() - ev.createdAt * 1000)
            DiagLog.i(TAG, "${t.name}: report n=$n j=$jj from a relay" + if (approxUntil != null) " (approximate time)" else "")
            DiagLog.ev("open", "tag" to t.id, "via" to "relay", "n" to n, "j" to jj, "x" to p.copyOf(4), "id" to ev.id,
                "pubkey" to ev.pubkey, "created_at" to ev.createdAt, "approx_until_ms" to approxUntil)
            bridgeReports.value = (bridgeReports.value + System.currentTimeMillis()).takeLast(500)
            handleReport(t, n, r, hops = null, snrDb = 0.0, via = "nostr", receivedAtMs = at,
                approxUntilMs = approxUntil, j = jj, x = LibreTag.bytesToHex(p.copyOf(4)))
            return
        }
        // P8: another copy of a report opened in the last 120 s (the own node had it first, or another j)
        for (t in store.trackers.value) {
            val w = windowFor(t) ?: continue
            val (n, jj, r) = w.trySecond(p) ?: continue
            if (!ev.verify()) return
            val (at, approxUntil) = app.libretag.nostr.ReportSync.reportTimeMs(ev)
            secondSighting(t, n, jj, r, via = "nostr", receivedAtMs = at, approx = approxUntil != null,
                x = LibreTag.bytesToHex(p.copyOf(4)), nodeDirect = false)
            return
        }
        if (ev.verify()) app.libretag.nostr.ReportSync.reportTimeMs(ev).let { (at, until) -> rememberUnmatched(p, at, "nostr", until) }
    }

    // ---------------------------------------------------------------- private report query (0.8.0)

    private val liveRate = app.libretag.nostr.ReportSync.Rate()
    private val initialSynced = mutableSetOf<String>()
    private var liveSince = 0L
    private val syncLock = Mutex()

    @Synchronized
    private fun ensureLiveAll(force: Boolean = false) {
        val nowS = System.currentTimeMillis() / 1000
        if (!force && liveSince > 0) return
        liveSince = nowS
        relays.subscribe("lt-all", listOf(buildJsonObject {
            put("kinds", buildJsonArray { add(JsonPrimitive(LibreTag.NOSTR_REPORT_KIND)) })
            put("since", nowS - 60)
        }))
    }

    /** Too many reports on the network for a phone: back to the per-tag window query for a day. */
    @Synchronized
    private fun toWindowMode() {
        if (windowMode()) return
        DiagLog.w(TAG, "report stream above ${app.libretag.nostr.ReportSync.LIVE_MAX_PER_HOUR}/h: window query for 24 h")
        store.reportWindowUntil = System.currentTimeMillis() + app.libretag.nostr.ReportSync.WINDOW_MODE_MS
        relays.unsubscribe("lt-all")
        liveSince = 0
        subscribedAt.clear()
        resubscribe(store.trackers.value)
    }

    /**
     * Keeps the fetch-all query going: the live subscription is renewed every [SYNC_EVERY_MS] (so a
     * reconnect doesn't replay hours), and each time, and after every reconnect, the backlog since the
     * last sync is fetched page by page.
     */
    private suspend fun watchReports() {
        var wasOnline = false
        var lastRun = 0L
        while (true) {
            delay(10_000)
            // a failed sync (a relay dropped mid-query, a bad event) must not end the loop: the
            // diagnosis would say "checking for missed reports" for good
            val ok = guarded({ DiagLog.w(TAG, "report sync failed, retrying: ${it.javaClass.simpleName}: ${it.message}") }) {
                val online = relays.connected.value.first > 0
                val now = System.currentTimeMillis()
                if (!online) { wasOnline = false; return@guarded }
                // the window subscriptions replay 14 days: connected is caught up
                if (windowMode()) { if (!wasOnline) markBackfilled(); wasOnline = true; return@guarded }
                if (store.reportWindowUntil != 0L) {
                    // the window period ended: back to fetching everything
                    store.reportWindowUntil = 0
                    store.trackers.value.forEach { relays.unsubscribe("lt-" + it.id.take(8)) }
                    subscribedAt.clear()
                    resubscribe(store.trackers.value)
                }
                if (!wasOnline || now - lastRun > SYNC_EVERY_MS) {
                    wasOnline = true
                    lastRun = now
                    if (store.trackers.value.isEmpty()) return@guarded
                    ensureLiveAll(force = true)
                    val last = store.reportSyncAt
                    // nobody answered: try again at the next pass, not in SYNC_EVERY_MS
                    if (!syncBacklog(if (last > 0) last - app.libretag.nostr.ReportSync.OVERLAP_S else now / 1000 - FIRST_SYNC_S)) wasOnline = false
                }
            }
            // try again at the next pass
            if (ok == null) wasOnline = false
        }
    }

    /**
     * Every kind 4243 from [sinceS] to now, page by page; past the cap the rest by the window query.
     * false: no relay answered (the sync mark stays where it was).
     */
    private suspend fun syncBacklog(sinceS: Long): Boolean = syncLock.withLock {
        val nowS = System.currentTimeMillis() / 1000
        val from = maxOf(sinceS, nowS - FIRST_SYNC_S)
        if (relays.connected.value.first == 0) return@withLock false
        // every page needs a real EOSE from at least one relay, or the range stays unsynced
        var answered = true
        val res = app.libretag.nostr.ReportSync.backlog(from, nowS, { s, u, l ->
            val (evs, eosed) = relays.queryAnswered(listOf(buildJsonObject {
                put("kinds", buildJsonArray { add(JsonPrimitive(LibreTag.NOSTR_REPORT_KIND)) })
                put("since", s); put("until", u); put("limit", l)
            }), 15_000)
            if (eosed == 0) answered = false
            evs.map { one -> one.mapNotNull { NostrEvent.fromJson(it) } }
        })
        for (e in res.events) onReportEvent(e)
        DiagLog.i(TAG, "report sync: ${res.events.size} events since ${nowS - from} s ago" + if (res.complete) "" else ", cap reached, window query for the rest")
        if (!res.complete) windowQuery(from, res.uncoveredUntil)
        if (!answered) {
            // connected sockets that stayed silent are dead: reconnect them, keep the mark, ask again next pass
            DiagLog.w(TAG, "report sync: no relay answered, the range stays open")
            relays.freshen()
            return@withLock false
        }
        store.reportSyncAt = maxOf(store.reportSyncAt, nowS)
        markBackfilled()
        true
    }

    /** Started by the backup alarm: wait for a relay and fetch what came since the last sync. */
    suspend fun quickSync() {
        while (relays.connected.value.first == 0) delay(250)
        if (windowMode()) return
        ensureLiveAll()
        val last = store.reportSyncAt
        syncBacklog(if (last > 0) last - app.libretag.nostr.ReportSync.OVERLAP_S else System.currentTimeMillis() / 1000 - FIRST_SYNC_S)
    }

    /** The pre-0.8 query for one time range: each tag's own `#y` window. */
    private suspend fun windowQuery(sinceS: Long, untilS: Long) {
        for (t in store.trackers.value) {
            val w = windowFor(t) ?: continue
            for (chunk in w.tagsAhead(if (t.lastN < 0) 256 else 64).chunked(WINDOW_CHUNK)) {
                val got = relays.query(listOf(buildJsonObject {
                    put("kinds", buildJsonArray { add(JsonPrimitive(LibreTag.NOSTR_REPORT_KIND)) })
                    put("#y", buildJsonArray { chunk.forEach { add(JsonPrimitive(it)) } })
                    put("since", sinceS); put("until", untilS)
                }), 15_000).mapNotNull { NostrEvent.fromJson(it) }.sortedBy { it.createdAt }
                for (e in got) onReportEvent(e)
            }
        }
    }

    // ---------------------------------------------------------------- resync (0.8.0)

    private class Unmatched(val p: ByteArray, val atMs: Long, val via: String, val approxUntilMs: Long? = null)

    /** reports nobody's window opened, by tag (hex of x): other people's, or ours past the window */
    private val unmatched = object : LinkedHashMap<String, Unmatched>(1024, 0.75f, false) {
        override fun removeEldestEntry(eldest: MutableMap.MutableEntry<String, Unmatched>?) = size > UNMATCHED_MAX
    }

    private fun rememberUnmatched(p: ByteArray, atMs: Long, via: String, approxUntilMs: Long? = null) {
        if (!LibreTag.isReportLen(p.size)) return
        synchronized(unmatched) {
            val key = LibreTag.bytesToHex(p.copyOf(LibreTag.TAG_LEN))
            // an exact copy already waiting wins over an approximate one
            if (approxUntilMs != null && unmatched[key]?.approxUntilMs == null && unmatched.containsKey(key)) return
            unmatched[key] = Unmatched(p, atMs, via, approxUntilMs)
        }
    }

    private val resyncAt = mutableMapOf<String, Long>()
    @Volatile private var unmatchedFilled = false
    private val resyncLock = Mutex()

    /** A silent tag may have run past the 2048-report window: search forward (blocks up to [TagWindow.RESYNC_CAP]). */
    private fun maybeResync(t: Tracker, now: Long) {
        synchronized(resyncAt) {
            if (now - (resyncAt[t.id] ?: 0L) < RESYNC_EVERY_MS) return
            resyncAt[t.id] = now
        }
        scope.launch { resyncLock.withLock { resync(t.id) } }
    }

    private suspend fun resync(id: String) {
        val t = store.get(id) ?: return
        val w = windowFor(t) ?: return
        val has = { x: String -> synchronized(unmatched) { unmatched.containsKey(x) } }
        var hit = w.searchForward(has)
        if (hit == null && !windowMode() && !unmatchedFilled) {
            // the cache lives in memory: once per process, refill it with the last two weeks, then look again
            unmatchedFilled = true
            syncBacklog(System.currentTimeMillis() / 1000 - FIRST_SYNC_S)
            hit = (windowFor(store.get(id) ?: return) ?: return).searchForward(has)
        }
        if (hit == null && windowMode()) {
            // window query mode: ask the relays block by block
            val base = if (t.lastN < 0) TagWindow.FIRST_SYNC else t.lastN + 1 + TagWindow.AHEAD
            var from = base
            val since = System.currentTimeMillis() / 1000 - FIRST_SYNC_S
            while (hit == null && from < maxOf(t.lastN, 0) + 1 + TagWindow.RESYNC_CAP) {
                for (chunk in w.blockTags(from, TagWindow.AHEAD).chunked(WINDOW_CHUNK)) {
                    relays.query(listOf(buildJsonObject {
                        put("kinds", buildJsonArray { add(JsonPrimitive(LibreTag.NOSTR_REPORT_KIND)) })
                        put("#y", buildJsonArray { chunk.forEach { add(JsonPrimitive(it)) } })
                        put("since", since)
                    }), 15_000).mapNotNull { NostrEvent.fromJson(it) }.filter { it.verify() }.forEach { e ->
                        runCatching { Base64.getDecoder().decode(e.content) }.getOrNull()?.let {
                            val (at, until) = app.libretag.nostr.ReportSync.reportTimeMs(e)
                            rememberUnmatched(it, at, "nostr", until)
                        }
                    }
                }
                hit = w.searchForward(has, cap = from + TagWindow.AHEAD - maxOf(t.lastN, 0) - 1)
                from += TagWindow.AHEAD
            }
        }
        val (n, j, x) = hit ?: run { DiagLog.i(TAG, "${t.name}: resync found nothing up to +${TagWindow.RESYNC_CAP}"); return }
        val u = synchronized(unmatched) { unmatched.remove(x) } ?: return
        val r = w.openAt(u.p, n, j, keep = u.approxUntilMs != null) ?: return
        DiagLog.i(TAG, "${t.name}: resync, report n=$n (was ${t.lastN})")
        handleReport(t, n, r, hops = null, snrDb = 0.0, via = u.via, receivedAtMs = u.atMs, approxUntilMs = u.approxUntilMs)
        // later reports of the same tag that waited in the cache open now with the moved window
        val rest = synchronized(unmatched) { unmatched.entries.sortedBy { it.value.atMs }.map { it.key to it.value } }
        for ((key, v) in rest) {
            val cur = store.get(id) ?: return
            val ww = windowFor(cur) ?: return
            val (n2, _, r2) = ww.tryOpen(v.p, keep = v.approxUntilMs != null) ?: continue
            synchronized(unmatched) { unmatched.remove(key) }
            handleReport(cur, n2, r2, hops = null, snrDb = 0.0, via = v.via, receivedAtMs = v.atMs, approxUntilMs = v.approxUntilMs)
        }
    }


    private fun notifyCritical(t: Tracker, batt: Int?) {
        notify(t.id, KIND_BATT, getString(R.string.notif_battery_crit_title, t.name),
            if (batt != null) getString(R.string.notif_battery_crit_text, batt) else getString(R.string.notif_battery_crit_text_unknown))
    }

    private var dmAuthors: Set<String> = emptySet()

    /** The tags' own DMs (kind 4 from their DM keys): the 10 % warning they send over the radio. */
    @Synchronized
    private fun subscribeTagDms(trackers: List<Tracker>) {
        val authors = trackers.mapNotNull { t -> keysFor(t)?.let { NostrEvent.xonly(it.dmSk).let { pk -> LibreTag.bytesToHex(pk) } } }.toSet()
        if (authors.isEmpty() || authors == dmAuthors) return
        dmAuthors = authors
        relays.subscribe("lt-dm", listOf(buildJsonObject {
            put("kinds", buildJsonArray { add(JsonPrimitive(4)) })
            put("authors", buildJsonArray { authors.forEach { add(JsonPrimitive(it)) } })
            put("since", System.currentTimeMillis() / 1000 - app.libretag.nostr.TagDm.LOW_BATTERY_TTL_S)
        }))
    }

    private fun onTagDm(ev: NostrEvent) {
        val t = store.trackers.value.firstOrNull { tr -> keysFor(tr)?.let { LibreTag.bytesToHex(NostrEvent.xonly(it.dmSk)) == ev.pubkey } == true } ?: return
        if (!ev.verify()) return
        val keys = keysFor(t) ?: return
        val peer = ev.tags.firstOrNull { it.size >= 2 && it[0] == "p" }?.get(1)?.let { LibreTag.hexToBytes(it) }?.takeIf { it.size == 32 } ?: return
        // NIP-04: ECDH(dm_sk, owner) = ECDH(owner_sk, dm_pk), so the sender's key opens its own DM
        val text = Nip04.decrypt(keys.dmSk, peer, ev.content) ?: return
        val pct = app.libretag.data.CritBattery.parseDm(text) ?: return
        var fire = false
        store.updateTracker(t.id) { cur -> app.libretag.data.CritBattery.onDm(cur, pct, ev.createdAt * 1000).also { fire = it.notify }.tracker }
        DiagLog.i(TAG, "${t.name}: tag DM, battery $pct %" + if (fire) ", notified" else "")
        val now = store.get(t.id) ?: return
        if (fire && now.alerts.lowBattery) notifyCritical(now, pct)
    }

    // ---------------------------------------------------------------- mesh

    /** when the own node's session last became connected and last went away (ms), for R11 */
    @Volatile private var nodeUpAt = 0L
    @Volatile private var nodeDownAt = 0L

    private fun onNodeState(st: SessionState) {
        val now = System.currentTimeMillis()
        if (st is SessionState.Connected) { if (nodeUpAt <= nodeDownAt || nodeUpAt == 0L) nodeUpAt = now }
        else if (nodeUpAt > nodeDownAt) nodeDownAt = now
        DiagLog.ev("node_state", "state" to st.javaClass.simpleName, "caps" to mesh.session.capabilities.toList().sorted())
    }

    /**
     * The bridge runs while this app's own node session is connected, and for [BRIDGE_GRACE_MS] after it dropped
     * (a short outage keeps the bridge's state and lets it announce "radio down"). It reads the app's relays.
     */
    private suspend fun watchBridgeGate() {
        var lastUp = 0L
        while (true) {
            val now = System.currentTimeMillis()
            if (mesh.state.value is SessionState.Connected) lastUp = now
            val open = lastUp > 0 && now - lastUp < BRIDGE_GRACE_MS
            val relaysNow = store.relays
            if (open && nostrBridge.settings.relays != relaysNow) nostrBridge.settings.relays = relaysNow
            if (open != bridgeGateOpen) {
                bridgeGateOpen = open
                DiagLog.i(TAG, "bridge for other tags: ${if (open) "node connected" else "no node"}, switch ${if (nostrBridge.settings.enabled) "on" else "off"}")
                nostrBridge.apply()
            }
            delay(if (open) 30_000 else 5_000)
        }
    }

    /** the node's server lists `rx_meta`: received packets carry their route type (needed for a node ACK) */
    val nodeRxMeta: Boolean get() = io.github.jooray.meshcore.localapi.Capabilities.RX_META in mesh.session.capabilities

    /** last x values decided on, for the one log line per datagram (P2) */
    private val datagramSeen = object : LinkedHashMap<String, String>(128, 0.75f, false) {
        override fun removeEldestEntry(eldest: MutableMap.MutableEntry<String, String>?) = size > 64
    }

    private suspend fun onDatagram(d: MeshEvent.ChannelData) {
        val now = System.currentTimeMillis()
        lastMeshPacket.value = now
        val at = d.receivedAt?.let { runCatching { java.time.Instant.parse(it).toEpochMilli() }.getOrNull() } ?: now
        // 0.15.0: the session also carries what only the bridge reads (other channels, fallback floods)
        if (d.channel != MeshLink.CHANNEL || d.dataType != MeshLink.DATA_TYPE_LIBRETAG) return
        val x = LibreTag.bytesToHex(d.payload.copyOf(minOf(4, d.payload.size)))
        val path = d.path?.let { LibreTag.bytesToHex(it) }
        DiagLog.ev("mesh_rx", "size" to d.payload.size, "x" to x, "rx_ms" to at, "received_at" to d.receivedAt, "hops" to d.hops,
            "route" to d.routeType, "path" to path, "phs" to d.pathHashSize, "snr" to d.snrDb, "rssi" to d.rssiDbm,
            "channel" to d.channel, "dt" to d.dataType)
        // LT3 tells the packets apart by length: 45 / 51 B Wi-Fi, 141 / 147 B BLE, 61 / 67 B a report copy
        if (d.payload.size == LibreTag.WIFI_P_LEN || d.payload.size == LibreTag.WIFI_P_LEN_STEALTH ||
            d.payload.size == LibreTag.BLE_P_LEN || d.payload.size == LibreTag.BLE_P_LEN_STEALTH) { onExtra(d.payload); return }
        if (!LibreTag.isReportLen(d.payload.size)) return
        // R11: a frame the radio held in its offline queue has the drain time, so it is approximate (no ACK,
        // anchor or command). The server says so with `queued` (rx_queued); one without rx_queued is read by
        // the old rule: every frame in the first 20 s after the node connected
        val queued = if (MeshLink.RX_QUEUED in mesh.session.capabilities) d.queued
            else nodeUpAt > 0 && at - nodeUpAt in 0 until NODE_QUEUED_MS
        val earliest = if (queued) (if (nodeDownAt in 1 until at) nodeDownAt else at - NODE_QUEUED_GUESS_MS) else at
        val flood = d.routeType == "flood" || d.routeType == "tflood"
        val direct = d.routeType == "direct" || d.routeType == "tdirect"
        for (t in store.trackers.value) {
            val w = windowFor(t) ?: continue
            val (n, j, r) = w.tryOpen(d.payload, keep = queued) ?: continue
            // heard directly: a hello (only ever sent zero-hop) on a DIRECT route, or a flood with 0 hops (R36)
            val nodeDirect = (direct && j == app.libretag.proto.QuietMesh.J_NEAR) || (flood && (d.path == null || d.path!!.isEmpty()) && d.hops == 0)
            logDatagram(x, "opened by ${t.name} n=$n j=$j")
            DiagLog.ev("open", "tag" to t.id, "via" to "node", "n" to n, "j" to j, "x" to x,
                "rx_ms" to at, "hops" to d.hops, "route" to d.routeType, "path" to path, "snr" to d.snrDb, "rssi" to d.rssiDbm,
                "queued" to queued, "node_direct" to nodeDirect)
            handleReport(t, n, r, d.hops, d.snrDb ?: 0.0, "mesh", if (queued) earliest else at,
                approxUntilMs = if (queued) at else null, j = j, x = x, route = d.routeType, nodeDirect = nodeDirect)
            return
        }
        for (t in store.trackers.value) {
            val w = windowFor(t) ?: continue
            val (n, j, r) = w.trySecond(d.payload) ?: continue
            val nodeDirect = (direct && j == app.libretag.proto.QuietMesh.J_NEAR) || (flood && (d.path == null || d.path!!.isEmpty()) && d.hops == 0)
            logDatagram(x, "duplicate of ${t.name} n=$n j=$j")
            secondSighting(t, n, j, r, via = "mesh", receivedAtMs = at, approx = queued, x = x, nodeDirect = nodeDirect,
                route = d.routeType, hops = d.hops)
            return
        }
        logDatagram(x, "unknown x=$x, kept for resync")
        DiagLog.ev("open_fail", "via" to "node", "size" to d.payload.size, "x" to x)
        rememberUnmatched(d.payload, at, "mesh")
    }

    /** P2: one line per datagram, decided once after trying every tag; a repeat of the same x is not logged again. */
    private fun logDatagram(x: String, what: String) {
        val again = synchronized(datagramSeen) { datagramSeen.put(x, what) == what }
        if (!again) DiagLog.i(TAG, "mesh datagram: $what")
    }

    /**
     * P8: a second copy of report [n] within 120 s (another path or another j): it adds its path to
     * the stored position, and does what the first copy could not (an ACK from the own node or for
     * the bridge that heard it, the own node's command), never a second notification.
     */
    private suspend fun secondSighting(t0: Tracker, n: Long, j: Int, r: Report, via: String, receivedAtMs: Long, approx: Boolean,
                                       x: String, nodeDirect: Boolean, route: String? = null, hops: Int? = null) {
        val t = store.get(t0.id) ?: return
        val pos = t.positions.lastOrNull { it.n == n && it.via != VIA_USB_QUIET } ?: return
        DiagLog.ev("report", "tag" to t.id, "n" to n, "j" to j, "x" to x, "via" to if (via == "mesh") "node" else "relay",
            "rx_time" to receivedAtMs, "age_ms" to System.currentTimeMillis() - receivedAtMs, "approx" to approx,
            "is_new" to false, "second_sighting" to true, "hops" to hops, "route" to route, "anchor_delta" to r.anchorDelta,
            "sched_mismatch" to r.schedMismatch, "must_flood" to r.mustFlood)
        val newest = n == t.lastN
        store.updateTracker(t.id) { cur ->
            cur.copy(positions = cur.positions.map { p ->
                if (p.n != n || p.via == VIA_USB_QUIET) p
                else p.copy(alsoVia = if (p.via != via) via else p.alsoVia, nodeDirect = p.nodeDirect || nodeDirect,
                    hops = p.hops ?: hops, route = p.route ?: route)
            }, anchor = if (newest && !approx && !pos.approx) app.libretag.data.QuietPlan.anchorAfter(cur.anchor, n, j, gridTime(via, receivedAtMs),
                r.anchorDelta, liveAck = false, schedMismatch = r.schedMismatch, x = x, mustFlood = r.mustFlood) { gn, gt -> gridFor(cur, gn, gt) } else cur.anchor)
        }
        val now = store.get(t.id) ?: return
        if (!newest || approx || pos.approx) return
        val fresh = System.currentTimeMillis() - receivedAtMs < CMD_FRESH_MS
        // the ACK the first copy could not get
        val ack = now.lastAck?.takeIf { it.n == n }
        val needNode = via == "mesh" && nodeDirect && ack?.path != "node"
        // finding 1: a sibling copy (another x of the same n) gets its own live entry while no note settled one of n's
        // entries; a bridge that heard only this copy cannot use an entry that names another copy's x
        val sibling = via == "nostr" && ack != null && j in app.libretag.proto.QuietMesh.J_ON_AIR &&
            app.libretag.data.QuietPlan.siblingAckAllowed(ack, n, x, app.libretag.proto.QuietMesh.formFor(j).wire)
        val needNostr = via == "nostr" && (ack == null || sibling)
        if (needNode || needNostr) {
            // a sibling carries what the first entry of n said (KEEP_ANCHOR or not): whichever copy's ACK lands, the tag does the same
            val keepAnchor = if (sibling) ack?.keepAnchor == true else app.libretag.data.QuietPlan.shouldKeepAnchor(now, j, now.last ?: pos, System.currentTimeMillis())
            // a sibling goes live or not at all: the timed entries of n (if any) already name every copy
            val choice = if (!sibling || needNode) null else app.libretag.data.QuietPlan.ackChoice(true, false, now.canCommand, j, false, false,
                nodeRxMeta, mesh.canZeroHop, reportAgeMs("nostr", receivedAtMs))
                .let { c -> if (c.way == app.libretag.data.QuietPlan.AckWay.NOSTR) c else c.copy(way = app.libretag.data.QuietPlan.AckWay.SKIP, why = "sibling_" + c.why) }
            if (sibling) DiagLog.ev("ack", "tag" to t.id, "n" to n, "j" to j, "x" to x, "sibling" to true, "way" to choice?.way?.name)
            ackReport(now, n, j, now.last ?: pos, receivedAtMs, viaNode = via == "mesh", nodeDirect = nodeDirect, x = x, choice = choice, keepAnchor = keepAnchor)
            // a live ACK went out now: unless KEEP_ANCHOR was set, the tag anchors on n, so n is a candidate grid (PROTOCOL.md 2.6);
            // when KEEP_ANCHOR was set, refresh the kept anchor's vias with x so a newly nearby bridge can serve timed slots (Audit 2.1 C).
            val last = store.get(t.id)?.lastAck?.takeIf { it.n == n && !it.timed }
            if (last != null && !last.keepAnchor && ack?.let { !it.timed } != true) store.updateTracker(t.id) { cur ->
                val before = cur.anchor
                val after = app.libretag.data.QuietPlan.liveAckOnSecond(before, n, j, gridTime(via, receivedAtMs), r.anchorDelta, r.schedMismatch, x) { gn, gt -> gridFor(cur, gn, gt) }
                if (after != before) logAnchor(cur.id, after, 0, "live_ack_second")
                cur.copy(anchor = after)
            } else if (last != null && last.keepAnchor) store.updateTracker(t.id) { cur ->
                cur.copy(anchor = app.libretag.data.QuietPlan.refreshAnchorVias(cur.anchor, n, x))
            }
        }
        // the own node's command goes from the bridge, which heard this copy on the same radio (0.15.0)
    }

    /** A BLE surroundings packet or a Wi-Fi packet that belongs to a recent report. */
    private fun onExtra(p: ByteArray): Boolean {
        for (t in store.trackers.value) {
            val w = windowFor(t) ?: continue
            val (n, _, x) = w.tryOpenExtra(p) ?: continue
            when (x) {
                is app.libretag.proto.BlePacket -> store.updateTracker(t.id) { cur ->
                    val prev = cur.bleScan?.takeIf { it.n == n }?.devices ?: emptyList()
                    val add = x.devices.map { dv ->
                        app.libretag.data.BleSeenRec(dv.addrHex, when (dv.kind) {
                            app.libretag.proto.BleDevice.ADDR_PUBLIC -> "public"
                            app.libretag.proto.BleDevice.ADDR_STATIC -> "static"
                            app.libretag.proto.BleDevice.ADDR_RPA -> "rpa"
                            else -> "nrpa"
                        }, dv.rssi, dv.name, dv.company, dv.anchor)
                    }
                    cur.copy(bleScan = app.libretag.data.BleScanRec(System.currentTimeMillis(), n,
                        (prev + add).distinctBy { it.address }, maxOf(x.total, (prev + add).size)))
                }
                is app.libretag.proto.WifiPacket -> store.updateTracker(t.id) { cur ->
                    cur.copy(positions = cur.positions.map { pos ->
                        if (pos.n != n) pos else pos.copy(wifi = app.libretag.data.WifiMerge.withPacket(pos.wifi, x))
                    })
                }
            }
            DiagLog.i(TAG, "${t.name}: extra packet for n=$n")
            return true
        }
        return false
    }

    /** History records read over USB (copy j = 2): merged by counter, no alarms for old ones. */
    fun mergeHistory(id: String, records: List<Triple<Long, Int, ByteArray>>): Int {
        val t = store.get(id) ?: return 0
        val chain = chainFor(t) ?: return 0
        val w = TagWindow(chain, t.lastN)
        val have = t.positions.map { it.n }.toSet()
        val quietHave = t.positions.filter { it.via == VIA_USB_QUIET }.map { it.n to it.fixTime }.toSet()
        val add = records.mapNotNull { (n, j, p) ->
            val r = w.openHistory(n, p, j) ?: return@mapNotNull null
            // a wake-up without a report (j = 3) shares n with the next report: keep it beside
            val quiet = j == LibreTag.J_HIST_SILENT
            if (!quiet && n in have) return@mapNotNull null
            if (quiet && ((n to r.fixTime) in quietHave || !r.hasFix)) return@mapNotNull null
            // the record has no receive time: use fix time ONLY when it actually has a fresh fix,
            // else interpolate later by counter (without HAS_FIX, fixTime is the stale last fix!)
            val fixMs = if (r.hasFix && r.fixTime > 0) r.fixTime * 1000 else 0L
            positionOf(n, r, null, 0.0, if (quiet) VIA_USB_QUIET else "usb", fixMs)
        }
        if (add.isEmpty()) return 0
        val nowMs = System.currentTimeMillis()
        store.updateTracker(id) { cur ->
            val merged = (cur.positions + add).sortedWith(compareBy({ it.n >= 0 }, { it.n }, { if (it.via == VIA_USB_QUIET) 0 else 1 }))
            // records without a time get the time of their neighbours by counter
            val fixed = fillTimes(merged, cur.reportPeriodMin * 60_000L, nowMs)
            cur.copy(positions = fixed.takeLast(TrackerStore.MAX_HISTORY), lastN = maxOf(cur.lastN, add.filter { it.via == "usb" }.maxOfOrNull { it.n } ?: -1),
                historyAdded = add.size, lastHistorySync = nowMs)
        }
        forgetWindow(id)
        scope.launch { ensureEstimates(id) }
        return add.size
    }

    private fun fillTimes(list: List<Position>, periodMs: Long = 3_600_000L, nowMs: Long = System.currentTimeMillis()): List<Position> {
        if (list.none { it.receivedAt == 0L }) return list
        val known = list.filter { it.receivedAt > 0 && it.n >= 0 }
        val stepMs = periodMs.coerceAtLeast(60_000L)
        return list.map { p ->
            if (p.receivedAt > 0 || known.isEmpty()) p else {
                val before = known.lastOrNull { it.n < p.n }
                val after = known.firstOrNull { it.n > p.n }
                val t = when {
                    before != null && after != null -> before.receivedAt +
                        (after.receivedAt - before.receivedAt) * (p.n - before.n) / maxOf(1, after.n - before.n)
                    before != null -> minOf(nowMs, before.receivedAt + (p.n - before.n) * stepMs)
                    after != null -> after.receivedAt - (after.n - p.n) * stepMs
                    else -> 0L
                }
                p.copy(receivedAt = t)
            }
        }
    }

    private fun positionOf(n: Long, r: Report, hops: Int?, snrDb: Double, via: String, receivedAtMs: Long, approxUntilMs: Long? = null,
                           j: Int = -1, route: String? = null, nodeDirect: Boolean = false): Position {
        val x = ReportExtras.of(r)
        return Position(
            fixTime = r.fixTime, receivedAt = receivedAtMs, hasFix = r.hasFix,
            lat = if (r.hasFix) r.lat else 0.0, lon = if (r.hasFix) r.lon else 0.0, altM = 0,
            battery = r.batteryPct, mode = r.mode.name, hops = hops, snrDb = snrDb, via = via, n = n,
            lastFixTime = r.lastFix?.time ?: 0, lastLat = r.lastFix?.lat ?: 0.0, lastLon = r.lastFix?.lon ?: 0.0,
            neighbours = r.neighbours.map { NeighbourRec(it.hash, it.snrDb) },
            nbTotal = r.nbTotal, nbFromDiscover = r.nbDiscover, haccM = r.haccM,
            cmdAck = r.cmdAck, cmdSeq = r.cmdSeq, cmdFp = r.cmdFp, lowBatt = r.lowBatt,
            nextInS = x.nextInS, quiet = x.quiet, quietReason = x.quietReason,
            anchorDelta = r.anchorDelta, schedMismatch = r.schedMismatch, mustFlood = r.mustFlood,
            schedIntervalMin = r.schedIntervalMin, schedReportEvery = r.schedReportEvery, checkS = r.checkS,
            holdLeftQ = r.holdLeftQ, holdCfg = r.holdCfg, ackPatience = r.ackPatience, link = r.link, prevActive = r.prevActive,
            energyMah = x.energyMah, bleDevices = x.bleDevices, bleStable = x.bleStable,
            wifi = app.libretag.data.WifiMerge.ofReport(x),
            approxUntil = approxUntilMs?.coerceAtLeast(receivedAtMs),
            boot = r.boot, bootCause = r.bootCause, bootResets = r.bootResets,
            j = j, route = route, nodeDirect = nodeDirect,
        )
    }

    /**
     * The tag runs at least firmware [v] (its console advert, an LT3 report): raise the recorded version
     * when it is older or unknown. A USB or Bluetooth session's `version` replaces it with the exact one.
     */
    fun noteFirmwareAtLeast(id: String, v: String) {
        val cur = store.get(id)?.firmware
        if (cur != null && !app.libretag.usb.ConsoleParsers.isOlder(cur, v)) return
        store.updateTracker(id) { t -> if (t.firmware == null || app.libretag.usb.ConsoleParsers.isOlder(t.firmware, v)) t.copy(firmware = v) else t }
    }

    private suspend fun handleReport(
        t: Tracker, n: Long, r: Report, hops: Int?, snrDb: Double, via: String,
        receivedAtMs: Long = System.currentTimeMillis(),
        /** 0.8.1: a bridge drained the report late (tag `approx`), the time lies in [receivedAtMs, approxUntilMs] */
        approxUntilMs: Long? = null,
        /** 0.14.0: the copy opened, its x, the node's route type, and whether the node heard it directly */
        j: Int = -1, x: String? = null, route: String? = null, nodeDirect: Boolean = false,
    ) {
        // a report on air is sealed LT3, which only firmware 0.11.0 and newer sends; an unknown version
        // stays unknown
        if (t.firmware != null) noteFirmwareAtLeast(t.id, REPORT_LT3_FIRMWARE)
        val pos = positionOf(n, r, hops, snrDb, via, receivedAtMs, approxUntilMs, j, route, nodeDirect)
        val isNew = n > t.lastN
        DiagLog.ev("report", "tag" to t.id, "n" to n, "j" to j, "x" to x, "via" to if (via == "mesh") "node" else "relay",
            "rx_time" to receivedAtMs, "age_ms" to System.currentTimeMillis() - receivedAtMs, "approx" to (approxUntilMs != null),
            "approx_until_ms" to approxUntilMs, "is_new" to isNew, "second_sighting" to false, "hops" to hops, "route" to route,
            "node_direct" to nodeDirect, "anchor_delta" to r.anchorDelta, "sched_mismatch" to r.schedMismatch,
            "must_flood" to r.mustFlood, "link" to r.link, "sched_cfg" to "${r.schedIntervalMin}/${r.schedReportEvery}",
            "check_s" to r.checkS, "hold_left_q" to r.holdLeftQ, "hold_cfg" to r.holdCfg, "boot" to r.boot, "low" to r.lowBatt, "fix" to r.hasFix,
            "lat" to if (r.hasFix) r.lat else null, "lon" to if (r.hasFix) r.lon else null, "hacc_m" to r.haccM,
            "fix_time" to r.fixTime.takeIf { r.hasFix && it > 0 }, "batt" to r.batteryPct, "mode" to r.mode.name,
            "cmd_ack" to r.cmdAck, "cmd_seq" to r.cmdSeq, "cmd_fp" to r.cmdFp, "quiet" to r.quiet, "parked" to r.parked, "next_in_s" to r.nextInS, "nb" to r.nbTotal)
        // an approximate copy of a report we already have exactly adds nothing
        if (app.libretag.data.ReportMerge.redundant((store.get(t.id) ?: t).positions, pos)) return
        // 0.12: the counter went back (tag-diagnosis 4.3); a boot report; the phone's clock (4.6)
        val back = !isNew && app.libretag.data.CounterGaps.counterBack((store.get(t.id) ?: t).positions, pos)
        if (via == "mesh" && r.hasFix && r.fixTime > 0 && System.currentTimeMillis() - receivedAtMs < 60_000L) noteClock(receivedAtMs - r.fixTime * 1000 - 5_000L)
        val prevCur = store.get(t.id) ?: t
        val prevPos = prevCur.last
        // the ACK decision comes first: the anchor needs to know whether a live ACK goes out (R1)
        val ageMs = reportAgeMs(via, receivedAtMs)
        val standing = app.libretag.data.QuietPlan.still(prevPos, pos)
        val choice = app.libretag.data.QuietPlan.ackChoice(isNew, pos.approx, t.canCommand && chainFor(t)?.canCommand == true, j,
            via == "mesh", nodeDirect, nodeRxMeta, mesh.canZeroHop, ageMs)
        val liveAck = choice.way == app.libretag.data.QuietPlan.AckWay.NODE || choice.way == app.libretag.data.QuietPlan.AckWay.NOSTR
        var keepAnchor = false
        var upgrade = false
        val batt = r.batteryPct
        val low = r.lowBatt || (batt != null && batt <= LOW_BATT_PCT)
        var notifyLow = false
        var notifyCrit = false
        var sendLowDm = false
        var guardAlarm = false
        var zoneLeft: String? = null
        var zoneArrived: String? = null
        var confirmedKind: CommandKind? = null
        var ackedSeq: Int? = null
        var ackedPending: PendingCommand? = null
        var lostReport = false
        var supersededLog: Int? = null
        var requeue: PendingCommand? = null
        var supersededPending: PendingCommand? = null
        var supersededUnknown = false
        var ranEnded: app.libretag.data.EndedCommand? = null
        store.updateTracker(t.id) { cur ->
            var pending = cur.pending
            var lastCommand = cur.lastCommand
            var modeUntil = cur.modeUntil
            var modeIntervalS = cur.modeIntervalS
            var intervalMin = cur.intervalMin
            var reportEvery = cur.reportEvery
            var reportAtOnce = cur.reportAtOnce
            var checkS = cur.checkS
            var anchor = cur.anchor
            var ended = cur.ended
            // the counters seen while it is pending: a superseded command is queued again only without a gap
            pending = pending?.let { app.libretag.data.QuietPlan.seen(it, n) }
            val decision = pending?.let { app.libretag.data.QuietPlan.decide(it, n, isNew, r.cmdSeq, r.cmdFp) }
            if (pending != null && decision == app.libretag.data.QuietPlan.Decision.CONFIRMED && r.cmdRefused) {
                // tag 0.12.0: it took the command but does not know its opcode (byte 43 bit 6). Nothing changed on the
                // tag; the entries are deleted as after a confirmation and the owner is told it is not supported.
                lastCommand = CommandResult(pending.kind, pending.seq, receivedAtMs, pending.sentAt, refused = true)
                ackedSeq = pending.seq
                ackedPending = pending
                pending = null
            } else if (pending != null && decision == app.libretag.data.QuietPlan.Decision.CONFIRMED) {
                // PROTOCOL.md 3: the command's cmd_seq and cmd_fp in a report newer than the one it was queued after
                val kind = CommandKind.of(pending.kind)
                confirmedKind = kind
                lastCommand = CommandResult(pending.kind, pending.seq, receivedAtMs, pending.sentAt)
                val body = LibreTag.hexToBytes(pending.body)?.let { Command.decode(it) }
                when (kind) {
                    CommandKind.LOST -> { modeUntil = receivedAtMs + CommandKind.LOST_MIN * 60_000L; modeIntervalS = Status.LOST_INTERVAL_S }
                    CommandKind.TRACK -> { modeUntil = receivedAtMs + (body?.let { Command.modeDurationMin(it) } ?: CommandKind.TRACK_MIN) * 60_000L
                        modeIntervalS = body?.let { Command.modeIntervalS(it) } ?: Status.TRACK_INTERVAL_S }
                    CommandKind.NORMAL -> { modeUntil = null; modeIntervalS = null }
                    CommandKind.INTERVAL -> body?.let { b ->
                        Command.idleIntervalMin(b)?.let { intervalMin = it }
                        Command.idleReportEvery(b)?.let { reportEvery = it }
                        Command.idleAckPatience(b)?.let { reportAtOnce = it == 2 }
                    }
                    else -> {}
                }
                // the send it answered was on one of the grids: that grid is the tag's (R32)
                val q = pending
                val g = q.sentForN
                if (g != null && q.sentForCheck != null) anchor = app.libretag.data.QuietPlan.confirmed(anchor, g, pos.approx)
                ackedSeq = q.seq
                ackedPending = q
                pending = null
            } else if (pending != null && decision == app.libretag.data.QuietPlan.Decision.SUPERSEDED) {
                // another device's command reached the tag first: this one can no longer run (PROTOCOL.md 3). It
                // goes out once more with the next number when the app saw every report since it was queued (else
                // its answer may have been lost and it may have run: the owner decides); the second time the owner
                // is told it was not carried out.
                supersededLog = pending.seq
                ended = app.libretag.data.QuietPlan.endCommand(ended, pending, "superseded", receivedAtMs)
                when (app.libretag.data.QuietPlan.supersededAction(pending.queuedAtN, pending.seenNs, n, pending.requeued)) {
                    app.libretag.data.QuietPlan.SupersededAction.REQUEUE -> requeue = pending
                    app.libretag.data.QuietPlan.SupersededAction.TOLD ->
                        lastCommand = CommandResult(pending.kind, pending.seq, receivedAtMs, pending.sentAt, superseded = true)
                    app.libretag.data.QuietPlan.SupersededAction.UNKNOWN -> {
                        supersededUnknown = true
                        lastCommand = CommandResult(pending.kind, pending.seq, receivedAtMs, pending.sentAt, superseded = true, unknown = true)
                    }
                }
                supersededPending = pending
                pending = null
            } else if (pending != null && isNew && n > (pending.sentForN ?: Long.MAX_VALUE)) {
                pending = pending.copy(notConfirmed = true) // retried with this report
            }
            // a command this app ended (cancelled, replaced, expired) that the tag carried out anyway: a bridge sent it
            // before the deletion reached it. The owner is told, and the mode it set counts from this report.
            if (confirmedKind == null && supersededPending == null && ackedPending == null && !r.cmdRefused) app.libretag.data.QuietPlan.ranAfterEnd(ended, n, r.cmdSeq, r.cmdFp, System.currentTimeMillis())?.let { e ->
                ranEnded = e
                ended = ended - e
                lastCommand = CommandResult(e.kind, e.seq, approxUntilMs ?: receivedAtMs, ended = e.why)
                val body = LibreTag.hexToBytes(e.body)?.let { Command.decode(it) }
                if (isNew && e.kind == CommandKind.LOST.name && r.mode == Mode.LOST) {
                    modeUntil = receivedAtMs + CommandKind.LOST_MIN * 60_000L; modeIntervalS = Status.LOST_INTERVAL_S
                } else if (isNew && e.kind == CommandKind.TRACK.name && r.mode == Mode.TRACK) {
                    modeUntil = receivedAtMs + (body?.let { Command.modeDurationMin(it) } ?: CommandKind.TRACK_MIN) * 60_000L
                    modeIntervalS = body?.let { Command.modeIntervalS(it) } ?: Status.TRACK_INTERVAL_S
                }
            }
            if (r.mode == Mode.IDLE && isNew && confirmedKind == null) { modeUntil = null; modeIntervalS = null }
            // LT3: the report states the tag's IDLE config (sched_cfg, check_s, ack_patience); take it unless a change
            // made here still waits for the cable or for an INTERVAL command
            if (isNew && !cur.cableDirty && pending?.kind != CommandKind.INTERVAL.name) {
                app.libretag.data.QuietPlan.configFromReport(pos)?.let { c ->
                    intervalMin = c.intervalMin; reportEvery = c.reportEvery
                    c.checkS?.let { checkS = it }
                    c.reportAtOnce?.let { reportAtOnce = it }
                }
            }
            notifyLow = low && !cur.lowBattNotified && cur.alerts.lowBattery && isNew
            sendLowDm = low && !cur.lowBattDmSent && isNew && !cur.isShared
            // R16: the guard moves at max(300 m, 3 x accuracy), on exact reports only (the tag's own rule)
            val moved = cur.guardLat != null && cur.guardLon != null && r.hasFix && !pos.approx &&
                Geo.distanceM(cur.guardLat, cur.guardLon, r.lat, r.lon) > app.libretag.proto.QuietMesh.moveM(r.haccM)
            upgrade = app.libretag.data.ReportMerge.upgrades(cur, pos)
            guardAlarm = app.libretag.data.ReportMerge.guardFires(moved, cur.guardAlerted, isNew, upgrade)
            // zones: "left Home" when a fix lands outside after being inside
            var inZone = cur.inZone
            var inZoneWifi = cur.inZoneWifi
            val wifiTag = cur.wifiTag || r.wifi != null
            var alarm = cur.alarm
            // 0.9: leaving a place is an event (leftPlace / leftAt), not a latched alarm
            var leftPlace = cur.leftPlace
            var leftAt = cur.leftAt
            if (r.hasFix && isNew && cur.zones.isNotEmpty()) {
                fun d(z: app.libretag.data.Zone) = Geo.distanceM(r.lat, r.lon, z.lat, z.lon)
                // inside at d < r, outside only at d > r + 50 m (hysteresis, SPEC 11.1 review)
                val prev = cur.zones.firstOrNull { it.name == inZone }
                val z = if (prev != null && d(prev) <= prev.radiusM + ZONE_HYST_M) prev
                    else cur.zones.firstOrNull { d(it) <= it.radiusM }
                // left together with the owner's device (the tag says it is quiet because of it): no alarm
                if (z == null && inZone != null && !(r.quiet && r.quietOwner)) {
                    zoneLeft = inZone
                    leftPlace = inZone; leftAt = receivedAtMs
                }
                inZone = z?.name
                inZoneWifi = false
            }
            // Wi-Fi zones (tags without GPS): in while the tag says quiet-in-a-zone, out at its next normal report
            app.libretag.data.WifiZoneTransit.step(inZone, inZoneWifi, r, isNew, wifiTag, app.libretag.data.Status.wifiZoneName(cur), n, cur.lastN)?.let { w ->
                w.left?.let { left ->
                    zoneLeft = left
                    leftPlace = left; leftAt = receivedAtMs
                }
                inZone = w.inZone
                inZoneWifi = w.inZoneWifi
            }
            // at a place again: the departure is over; a new place (not the first report after pairing) is an arrival
            if (inZone != null) { leftPlace = null; leftAt = null }
            if (inZone != null && inZone != cur.inZone && isNew && cur.lastN >= 0) zoneArrived = inZone
            // arming the guard is the consent: it always raises the alarm (no switch since 0.9)
            if (guardAlarm) alarm = app.libretag.data.Places.guardAlarm(receivedAtMs)
            lostReport = r.mode == Mode.LOST && isNew
            // the anchor (PROTOCOL.md 2.6): never on an approximate time, never from an older report (R8)
            if ((isNew || upgrade) && !pos.approx) {
                val gt = gridTime(via, receivedAtMs)
                val gridFn = { gn: Long, t0: Long -> gridFor(cur.copy(intervalMin = intervalMin), gn, t0) }
                // exact receive times of the reports kept, so an anchor_delta past the anchor's own memory finds its t0
                val seen = app.libretag.data.QuietPlan.seenOf(cur.positions) { gridTime(it.via, it.receivedAt) }
                val before = anchor
                // Settle the anchor (anchor_delta, flood) and vias on the new report FIRST, then decide KEEP_ANCHOR
                // against the post-report anchor, and only add n as the candidate when the live ACK does not keep it.
                val postReport = app.libretag.data.QuietPlan.anchorAfter(anchor, n, j, gt, r.anchorDelta, liveAck = false,
                    schedMismatch = r.schedMismatch, x = x, seen = seen, mustFlood = r.mustFlood, grid = gridFn)
                keepAnchor = liveAck && app.libretag.data.QuietPlan.shouldKeepAnchor(
                    cur.copy(anchor = postReport, intervalMin = intervalMin, reportEvery = reportEvery),
                    j, pos, System.currentTimeMillis())
                anchor = if (liveAck && !keepAnchor) {
                    app.libretag.data.QuietPlan.anchorAfter(postReport, n, j, gt, r.anchorDelta, liveAck = true,
                        schedMismatch = r.schedMismatch, x = x, mustFlood = r.mustFlood, grid = gridFn)
                } else if (liveAck && keepAnchor) {
                    app.libretag.data.QuietPlan.refreshAnchorVias(postReport, n, x)
                } else postReport
                // another controller's ACK for n whose "ack sent" note came before the report itself
                earlyAckNotes.remove("${cur.id}:$n")?.let { (_, y) -> anchor = app.libretag.data.QuietPlan.onForeignAck(anchor, n, y, gridFn) }
                if (anchor != before) logAnchor(cur.id, anchor, n - cur.lastN, if (pos.flood) "flood" else if (liveAck && !keepAnchor) "live_ack"
                    else if (r.mustFlood) "must_flood" else if (r.schedMismatch) "sched_mismatch" else "anchor_delta")
            }
            // the last ACK: settled when the next report's anchor_delta names it, or by a note/keepAnchor and a hello
            // (or routed keepAnchor) (A2)
            val lastAck = cur.lastAck?.let { a ->
                if (!isNew || a.settled != null || n != a.n + 1) a
                else if (!a.keepAnchor && r.anchorDelta == 1) a.copy(settled = "anchor")
                else if ((a.noteAt != null || a.keepAnchor) && j == app.libretag.proto.QuietMesh.J_NEAR) a.copy(settled = "next_zero_hop")
                else if (a.keepAnchor && j == app.libretag.proto.QuietMesh.J_ROUTED) a.copy(settled = "next_routed")
                else a.copy(settled = "no")
            }
            val acksNoNote = if (!isNew) cur.acksNoNote else app.libretag.data.QuietPlan.acksNoNoteAfter(cur.lastAck, cur.acksNoNote)
            // never "recovered" while the tag still flags LOW_BATT (its threshold is configurable, up to 100 %)
            val recovered = !low && batt != null && batt > LOW_BATT_RESET_PCT
            val crit = app.libretag.data.CritBattery.onReport(cur, batt, isNew, receivedAtMs)
            notifyCrit = crit.notify && cur.alerts.lowBattery
            if (notifyCrit) notifyLow = false // one notification: the stronger one
            crit.tracker.copy(
                lastN = maxOf(cur.lastN, n),
                pending = pending,
                lastCommand = lastCommand,
                ended = ended,
                modeUntil = modeUntil,
                modeIntervalS = modeIntervalS,
                intervalMin = intervalMin,
                reportEvery = reportEvery,
                reportAtOnce = reportAtOnce,
                checkS = checkS,
                anchor = if (intervalMin != cur.intervalMin) regrid(cur.copy(intervalMin = intervalMin), anchor) else anchor,
                lastAck = lastAck,
                acksNoNote = acksNoNote,
                // a copy that is not 11 means the tag dropped its path (or never had one)
                routedVia = if (isNew && j >= 0 && j != app.libretag.proto.QuietMesh.J_ROUTED && !(pos.flood && standing)) null else cur.routedVia,
                routedBridge = if (isNew && j >= 0 && j != app.libretag.proto.QuietMesh.J_ROUTED && !(pos.flood && standing)) null else cur.routedBridge,
                routedAlso = if (isNew && j >= 0 && j != app.libretag.proto.QuietMesh.J_ROUTED && !(pos.flood && standing)) emptyList() else cur.routedAlso,
                lowBattNotified = if (low || crit.notify) true else if (recovered) false else cur.lowBattNotified,
                lowBattDmSent = if (sendLowDm) true else if (recovered) false else cur.lowBattDmSent,
                guardAlerted = cur.guardAlerted || guardAlarm,
                // R8: an older report does not clear the silent latch
                silentAlerted = if (isNew) false else cur.silentAlerted,
                counterBackAt = if (back) receivedAtMs else cur.counterBackAt,
                bootRecs = bootRecsAfter(cur, pos),
                hereAskAt = if (isNew) null else cur.hereAskAt,
                notHereAt = if (isNew) null else cur.notHereAt,
                dfuStartedAt = if (isNew && cur.dfuStartedAt != null && receivedAtMs > cur.dfuStartedAt) null else cur.dfuStartedAt,
                inZone = inZone,
                inZoneWifi = inZoneWifi,
                wifiTag = wifiTag,
                alarm = alarm,
                leftPlace = leftPlace,
                leftAt = leftAt,
                // late reports (relay copy, a bridge's backlog) slot in by counter
                positions = app.libretag.data.ReportMerge.merge(cur.positions, pos, TrackerStore.MAX_HISTORY),
            )
        }
        supersededLog?.let { DiagLog.ev("cmd_ended", "tag" to t.id, "seq" to it, "why" to "superseded", "n" to n,
            "tag_seq" to r.cmdSeq, "requeued" to (requeue != null), "unknown" to supersededUnknown) }
        supersededPending?.let { old -> launchDeletion(t.id, old.seq) }
        requeue?.let { old -> requeueCommand(t.id, old) }
        if (requeue == null) supersededPending?.let { old ->
            CommandKind.of(old.kind)?.let { k ->
                val name = app.libretag.ui.TagText.cmdName(this, k)
                if (supersededUnknown) notify(t.id, KIND_NOT_DELIVERED, getString(R.string.notif_superseded_unknown_title, name, t.name),
                    getString(R.string.notif_superseded_unknown_text), alarm = false)
                else notify(t.id, KIND_NOT_DELIVERED, getString(R.string.notif_not_delivered_title, name, t.name),
                    getString(R.string.notif_superseded_text), alarm = false)
            }
        }
        val now = store.get(t.id) ?: return
        val name = now.name
        // 0.9: per tag (Tag settings), no global switches; Android's channels are the global control
        if (notifyLow) notify(t.id, KIND_BATT, getString(R.string.notif_battery_title, name),
            if (batt != null) getString(R.string.notif_battery_text, batt) else getString(R.string.notif_battery_text_unknown))
        if (notifyCrit) notifyCritical(now, batt)
        if (sendLowDm) scope.launch { sendOwnerDm(now, getString(R.string.dm_low_battery, name, batt?.toString() ?: "?"), app.libretag.nostr.TagDm.LOW_BATTERY_TTL_S) }
        if (guardAlarm) {
            val ps = posSummary(now, pos)
            val ns = nextSummary(now)
            val msg = if (ns.isNotEmpty()) getString(R.string.notif_guard_text, Format.distance(this, GUARD_M), ps, ns)
                else getString(R.string.notif_guard_text, Format.distance(this, GUARD_M), ps, "").trimEnd().removeSuffix(".")
            notify(t.id, KIND_ALARM, getString(R.string.notif_guard_title, name), msg)
        }
        // leaving and arriving are events on the Places channel, as each place says (Tracker.notifies)
        zoneLeft?.let { z -> if (now.notifies(z, leave = true)) notifyPlace(now, z, leave = true, receivedAtMs, pos) }
        zoneArrived?.let { z -> if (now.notifies(z, leave = false)) notifyPlace(now, z, leave = false, receivedAtMs, pos) }
        // the owner turned Lost on: every Lost report tells (no switch)
        if (lostReport) {
            val ps = posSummary(now, pos)
            val ns = nextSummary(now)
            notify(t.id, KIND_LOST, getString(R.string.notif_lost_title, name),
                if (ns.isNotEmpty()) getString(R.string.notif_lost_text, ps, ns) else ps, channel = CH_LOST, onlyOnce = true)
        }
        confirmedKind?.let { _confirmed.tryEmit(t.id to it) }
        ranEnded?.let { e ->
            DiagLog.ev("cmd_ran_after_end", "tag" to t.id, "kind" to e.kind, "seq" to e.seq, "why" to e.why, "n" to n, "via" to via)
            CommandKind.of(e.kind)?.let { k ->
                val text = when (e.why) {
                    "replaced" -> R.string.notif_ended_ran_replaced
                    "expired" -> R.string.notif_ended_ran_expired
                    "superseded" -> R.string.notif_ended_ran_superseded
                    else -> R.string.notif_ended_ran_cancelled
                }
                notify(t.id, KIND_NOT_DELIVERED, getString(R.string.notif_ended_ran_title, app.libretag.ui.TagText.cmdName(this, k), name),
                    getString(text), alarm = false)
            }
        }
        ackedPending?.let { q ->
            DiagLog.ev("cmd_confirmed", "tag" to t.id, "kind" to q.kind, "seq" to q.seq, "n" to n, "via" to via, "rx_ms" to receivedAtMs,
                "since_queued_ms" to receivedAtMs - q.queuedAt, "since_send_ms" to q.sentAt?.let { receivedAtMs - it }, "tries" to q.tries, "refused" to r.cmdRefused)
        }
        // acknowledged: the rest of its mailbox entries would only repeat it on air (at the next
        // reports and at their check times), so they are deleted, not just forgotten
        ackedSeq?.let { seq -> scope.launch { deleteMailbox(t.id, seq) } }
        // Wi-Fi lookup by itself, as Settings say (never a report quiet at one of its places)
        app.libretag.ui.WifiPositioning.autoAfterReport(now, pos, isNew)
        if (isNew) cancel(t.id, KIND_SILENT)
        receipts.value[t.id]?.let { if (it.n <= n) dropReceipt(t.id) }
        bridgeDown.value[t.id]?.let { if (isNew) { bridgeDown.value = bridgeDown.value - t.id } }
        diagContextVersion.value++

        if (!pos.hasFix && pos.neighbours.isNotEmpty()) scope.launch { ensureEstimates(t.id) }
        if (!isNew && !upgrade) return

        // timed ACK entries for older reports are useless once a newer one is in (R28)
        if (isNew) mailboxKeys.obsolete(t.id, ACK_SEQ, n).takeIf { it.isNotEmpty() }?.let { old -> scope.launch { publishDeletions(old) } }
        // the ACK sender (SPEC.md 3.2): own node, relay entry, or timed for the next slots
        if (choice.way == app.libretag.data.QuietPlan.AckWay.SKIP) DiagLog.ev("ack", "tag" to t.id, "n" to n, "skip" to choice.why)

        // Only for a fresh, new report the own node heard directly: zero-hop is the only way it sends
        // (SPEC.md 3.2). Bridges cover the rest through the mailbox.
        val fresh = System.currentTimeMillis() - receivedAtMs < CMD_FRESH_MS
        val p = now.pending?.let { q -> if (isNew) mailboxFallback(now, q, receivedAtMs) else q }
        // entries sealed for an older report can no longer reach the tag (its counter moved on,
        // also by a reboot): delete them before a bridge floods them at their time
        val gridNs = now.anchor.grids.flatMap { listOf(it.n, it.signingN) }.toSet()
        if (p != null && isNew) mailboxKeys.obsolete(t.id, p.seq, n, gridNs).takeIf { it.isNotEmpty() }?.let { old ->
            scope.launch {
                val done = publishDeletions(old)
                DiagLog.i(TAG, "${now.name}: report n=$n, ${done.size}/${old.size} older mailbox entries deleted")
            }
        }
        // 0.15.0: the own node's ACK and command go from the bridge on this phone (the ACK first, the command 300 ms later)
        // P9: in this order, 150 ms apart: the ACK, the command's entries, then the anchors (PROTOCOL.md 4.3)
        scope.launch {
            if (choice.way != app.libretag.data.QuietPlan.AckWay.SKIP)
                ackReport(now, n, j, pos, receivedAtMs, viaNode = via == "mesh", nodeDirect = nodeDirect, x = x, choice = choice, keepAnchor = keepAnchor)
            if (p != null) publishMailbox(now, p, timedOnly = !isNew)
            // anchors for the next reports (PROTOCOL.md 4.2), renewed as reports arrive
            if (isNew) { ownNodeAnchors(now); maintainAnchors(now) }
        }
        if (p != null) checksChanged.trySend(Unit)
    }

    /** The age of a report by its radio time (R17): a relay's created_at is in the bridge's clock, corrected by the offset measured against the relays. */
    private fun reportAgeMs(via: String, receivedAtMs: Long): Long {
        val now = System.currentTimeMillis()
        val off = if (via == "nostr") clockOffMs() else 0L
        return now - off - receivedAtMs
    }

    /** The phone's clock minus the bridges' as applied (R17): the measured offset when above 2 s, else 0. */
    private fun clockOffMs(): Long = relayOffsetMs.takeIf { kotlin.math.abs(it) > CLOCK_APPLY_MS } ?: 0L

    /**
     * A report's time on the bridges' clock, which grids keep (SPEC.md 3.2): a timed entry's `at` is read by a
     * bridge's clock, and a relay copy's created_at is already on it. A time the own node gave (phone clock)
     * moves by the measured offset; own-node slot sends move back by it ([watchSlots]).
     */
    private fun gridTime(via: String, receivedAtMs: Long): Long = if (via == "mesh") receivedAtMs - clockOffMs() else receivedAtMs

    /** One grid of slots anchored on report [n] at [t0] (ms): needs the command chain at n's epoch. */
    fun gridFor(t: Tracker, n: Long, t0: Long): app.libretag.data.CheckPlan? {
        if (n < 0 || t.intervalMin <= 0) return null
        val ce = chainFor(t)?.cmd(LibreTag.epoch(n)) ?: return null
        val ks = app.libretag.proto.QuietMesh.slotKey(ce, n)
        val offs = app.libretag.proto.QuietMesh.slotOffsets(ks, t.intervalMin * 60L, app.libretag.data.QuietPlan.slotCount(t.intervalMin))
        return app.libretag.data.CheckPlan(n, t0, t.intervalMin, offs)
    }

    /** The grids again at a new IDLE interval (a confirmed SET_IDLE): the tag counts its slots with the new base. */
    private fun regrid(t: Tracker, a: app.libretag.data.AnchorState): app.libretag.data.AnchorState {
        fun g(p: app.libretag.data.CheckPlan) = gridFor(t, p.n, p.t0)?.copy(vias = p.vias, viaN = p.viaN)
        return a.copy(a = a.a?.let { g(it) }, cands = a.cands.mapNotNull { g(it) })
    }

    private fun logAnchor(id: String, a: app.libretag.data.AnchorState, gap: Long, reason: String) {
        DiagLog.ev("anchor", "tag" to id, "a" to a.a?.let { listOf(it.n, it.t0) }, "cands" to a.cands.map { listOf(it.n, it.t0) },
            "gap" to gap, "reason" to reason, "known" to a.known)
    }

    private fun posSummary(t: Tracker, p: Position): String =
        app.libretag.ui.TagText.position(this, t, p, latest = true)

    private fun nextSummary(t: Tracker): String =
        app.libretag.ui.TagText.nextLine(this, t, Status.of(t))?.trimEnd('.') ?: ""

    // ---------------------------------------------------------------- estimates

    private val estimateLock = Mutex()

    /** Area estimates for reports without a fix that don't have one yet (or an outdated one). */
    suspend fun ensureEstimates(id: String) = estimateLock.withLock {
        val t = store.get(id) ?: return@withLock
        val db = repeaters
        val dbAt = db.downloadedAt
        val todo = t.positions.filter { !it.hasFix && it.neighbours.isNotEmpty() && (it.est == null || it.est.dbAt != dbAt) }
            .takeLast(MAX_ESTIMATES_PER_RUN)
        if (todo.isEmpty()) return@withLock
        val results = HashMap<Long, EstimateRec>()
        for (p in todo) results[p.n * 1_000_000_000L + p.receivedAt % 1_000_000_000L] = estimate(t, p)
        store.updateTracker(id) { cur ->
            cur.copy(positions = cur.positions.map { p -> results[p.n * 1_000_000_000L + p.receivedAt % 1_000_000_000L]?.let { p.copy(est = it) } ?: p })
        }
    }

    suspend fun ensureAllEstimates() { store.trackers.value.forEach { ensureEstimates(it.id) } }

    private fun estimate(t: Tracker, p: Position): EstimateRec {
        val db = repeaters
        val dbAt = db.downloadedAt
        if (db.all().isEmpty()) return EstimateRec(state = "nodb", dbAt = dbAt)
        // prior: the fix the report carries, else the newest fix this app has seen from the tag
        val hist = t.positions.lastOrNull { it.hasFix && it.receivedAt <= p.receivedAt }
        val (lastFix, fixS) = when {
            p.lastFixTime > 0 -> (p.lastLat to p.lastLon) to p.lastFixTime
            hist != null -> (hist.lat to hist.lon) to (if (hist.fixTime > 0) hist.fixTime else hist.receivedAt / 1000)
            else -> null to 0L
        }
        val ageS = if (lastFix != null) maxOf(0L, p.receivedAt / 1000 - fixS) else null
        val r = AnchorResolver.resolve(p.neighbours.map { AnchorResolver.Heard(it.hash, it.snrDb) }, { db.byPrefix(it) }, lastFix, ageS)
        // one repeater guessed among look-alikes in other countries is not an estimate
        if (r.ambiguous > 0 && lastFix == null) return EstimateRec(state = "ambiguous", dbAt = dbAt)
        if (r.anchors.isEmpty()) return EstimateRec(state = "none", dbAt = dbAt)
        val e = Estimator.estimate(r.anchors, lastFix, ageS) ?: return EstimateRec(state = "none", dbAt = dbAt)
        return EstimateRec(e.lat, e.lon, e.r68, e.r95, "ok",
            e.anchors.map { AnchorRec(it.rep.name, it.rep.lat, it.rep.lon, it.snrDb, it.rep.key.take(4)) }, dbAt)
    }

    // ---------------------------------------------------------------- commands

    /**
     * 0.11.3: a command meant to go only by the phone's advert or zero-hop missed the wake-up it was
     * expected at (the phone was not near): from this report on the mailbox carries it
     * ([app.libretag.mesh.CommandRoute.mailboxFallback]). Returns the pending command as it is now.
     */
    private fun mailboxFallback(t: Tracker, p: PendingCommand, reportAtMs: Long): PendingCommand {
        if (!app.libretag.mesh.CommandRoute.mailboxFallback(p.mailbox, p.via, p.expectAt, reportAtMs)) return p
        store.updateTracker(t.id) { cur ->
            cur.pending?.takeIf { it.seq == p.seq }?.let { cur.copy(pending = it.copy(mailbox = true,
                via = app.libretag.mesh.CommandRoute.Via.NOSTR.name, expectAt = 0L)) } ?: cur
        }
        DiagLog.i(TAG, "${t.name}: ${p.kind} not taken at the expected wake-up, now through the mailbox")
        return store.get(t.id)?.pending ?: p
    }

    /** When the tag should take a command going by [via]: its next wake-up that scans for BLE, else its next listening one. */
    fun expectedAt(t: Tracker, via: app.libretag.mesh.CommandRoute.Via?, now: Long = System.currentTimeMillis()): Long? {
        val nextReport = Status.nextAt(t, now)
        return if (via == app.libretag.mesh.CommandRoute.Via.BLE)
            app.libretag.mesh.CommandRoute.nextScanAt(Status.gridPlan(t, now), nextReport, now)
        else Status.of(t, now).nextCheckAt ?: nextReport
    }

    /** The own node heard the tag's last report directly and is connected: a zero-hop send reaches it. */
    fun nodeReaches(t: Tracker): Boolean = mesh.state.value is SessionState.Connected && mesh.canZeroHop &&
        t.last?.let { it.nodeDirect && !it.approx } == true

    fun commandRoute(t: Tracker, kind: CommandKind, now: Long = System.currentTimeMillis()): app.libretag.mesh.CommandRoute.Plan {
        val beaconOk = app.libretag.ble.BleBeaconPlan.eligible(t) && app.libretag.ble.BleCommandBeacon.canAdvertise(this)
        val s = Status.of(t, now)
        val nextReport = Status.nextAt(t, now)
        val window = s.nextCheckAt ?: nextReport
        val scan = app.libretag.mesh.CommandRoute.nextScanAt(Status.gridPlan(t, now), nextReport, now)
        val near = app.libretag.mesh.CommandRoute.isNear(t.bleSight?.at, t.last?.quietReason,
            t.lastAck?.let { it.path == "node" && it.n == t.lastN } == true, now)
        return app.libretag.mesh.CommandRoute.plan(kind, beaconOk, nodeReaches(t), window, scan, near)
    }

    /** a command was queued or a new report changed the slots: the scheduler looks again */
    private val checksChanged = kotlinx.coroutines.channels.Channel<Unit>(kotlinx.coroutines.channels.Channel.CONFLATED)

    /** Wakes [watchSlots] (the slot alarm, SlotAlarm). */
    fun pokeSlots() { checksChanged.trySend(Unit) }

    /**
     * Queue a command. It goes out (1) from the own node zero-hop right after the tag's next report
     * or at its slots, when the node hears the tag directly, and (2) through the Nostr mailbox:
     * untimed for the next counters, a late entry for the report that just came, and timed for the
     * next slots on every grid the app holds (PROTOCOL.md 4, 4.3). [blind]: Lost behind the owner's
     * confirmation, also flooded blind by a named bridge (4.3).
     */
    fun queueCommand(id: String, kind: CommandKind, arg: Int = 0, checkS: Int = 0, reportEvery: Int = 0, durationMin: Int = 0,
                     ackPatience: Int = 0, blind: Boolean = false) {
        val current = store.get(id)
        // If this tag is connected over USB/BLE console right now and the command has a direct
        // console equivalent (TRACK, NORMAL, BEEP), execute it immediately instead of queuing.
        if (current != null && usb.tagFor(current)) {
            val ivS = if (arg > 0) arg else Status.TRACK_INTERVAL_S
            val durMin = if (durationMin > 0) durationMin else CommandKind.TRACK_MIN
            val consoleCmd = when (kind) {
                CommandKind.TRACK -> app.libretag.usb.ConsoleCommands.track(ivS, durMin)
                CommandKind.NORMAL -> app.libretag.usb.ConsoleCommands.IDLE
                CommandKind.BEEP -> app.libretag.usb.ConsoleCommands.buzz(10)
                else -> null
            }
            if (consoleCmd != null) {
                scope.launch {
                    val res = runCatching { usb.command(consoleCmd) }.getOrNull()
                    if (res != null && app.libretag.usb.ConsoleParsers.isOk(res)) {
                        val now = System.currentTimeMillis()
                        var old: PendingCommand? = null
                        store.updateTracker(id) { cur ->
                            old = cur.pending
                            // a console command has no number: the tag's (cmd_seq, cmd_fp) and our own last number stay
                            val result = CommandResult(kind.name, 0, now, now)
                            // a command that still waited is replaced: remembered, in case a bridge had sent it already
                            val ended = app.libretag.data.QuietPlan.endCommand(cur.ended, cur.pending, "replaced", now)
                            when (kind) {
                                CommandKind.TRACK -> cur.copy(pending = null, lastCommand = result, ended = ended,
                                    modeUntil = now + durMin * 60_000L, modeIntervalS = ivS)
                                CommandKind.NORMAL -> cur.copy(pending = null, lastCommand = result, ended = ended,
                                    modeUntil = null, modeIntervalS = null)
                                else -> cur.copy(pending = null, lastCommand = result, ended = ended)
                            }
                        }
                        old?.let { deleteMailbox(id, it.seq) }
                        DiagLog.ev("cmd_console", "tag" to id, "kind" to kind.name, "cmd" to consoleCmd)
                        return@launch
                    }
                    // Console failed (e.g. cable just unplugged): fall back to normal mesh/mailbox queue
                    queueCommandOverMesh(id, kind, arg, checkS, reportEvery, durationMin, ackPatience, blind)
                }
                return
            }
        }
        queueCommandOverMesh(id, kind, arg, checkS, reportEvery, durationMin, ackPatience, blind)
    }

    private fun queueCommandOverMesh(id: String, kind: CommandKind, arg: Int = 0, checkS: Int = 0, reportEvery: Int = 0, durationMin: Int = 0,
                                     ackPatience: Int = 0, blind: Boolean = false) =
        queueBuilt(id, kind, blind) { seq -> kind.build(seq, arg, checkS, reportEvery, durationMin, ackPatience) }

    /**
     * Another device's command reached the tag before [old] (PROTOCOL.md 3): [old] can no longer run, so it is
     * queued once more with the next number (the same plaintext otherwise), and the slip says why.
     */
    private fun requeueCommand(id: String, old: PendingCommand) {
        val kind = CommandKind.of(old.kind) ?: return
        val body = LibreTag.hexToBytes(old.body)?.let { Command.decode(it) } ?: return
        queueBuilt(id, kind, blind = false, requeued = true) { seq -> body.copy(seq = seq) }
    }

    /**
     * "Send again" on a command that may or may not have run ([CommandResult.unknown]): the owner decided, so it goes
     * out with the next number, the same plaintext otherwise. False when its body is no longer known.
     */
    fun sendAgain(id: String): Boolean {
        val t = store.get(id) ?: return false
        val lc = t.lastCommand?.takeIf { it.unknown } ?: return false
        val e = t.ended.lastOrNull { it.seq == (lc.seq and 0xFF) && it.why == "superseded" } ?: return false
        val kind = CommandKind.of(e.kind) ?: return false
        val body = LibreTag.hexToBytes(e.body)?.let { Command.decode(it) } ?: return false
        queueBuilt(id, kind, blind = false) { seq -> body.copy(seq = seq) }
        return true
    }

    private fun queueBuilt(id: String, kind: CommandKind, blind: Boolean, requeued: Boolean = false, build: (Int) -> Command) {
        var queued: PendingCommand? = null
        var replaced: PendingCommand? = null
        val now = System.currentTimeMillis()
        store.updateTracker(id) { t ->
            replaced = t.pending
            // PROTOCOL.md 3: one after the newer of the tag's last number and our own, so the tag (0.12.0) runs it
            // and a replacement is always newer than what it replaces
            val seq = app.libretag.data.QuietPlan.pickSeq(t.last?.cmdSeq, t.cmdSeq)
            val route = commandRoute(t, kind, now)
            val p = PendingCommand(seq, kind.name.lowercase(), LibreTag.bytesToHex(build(seq).encode()),
                kind = kind.name, queuedAt = now, group = app.libretag.nostr.MailboxPlan.newGroup(random),
                mailbox = route.mailbox, via = if (app.libretag.mesh.CommandRoute.quietLocally(kind)) route.via.name else "",
                expectAt = route.at ?: 0L, queuedAtN = t.lastN, expiresAt = now + kind.mailboxTtlS * 1000, requeued = requeued)
            queued = p
            t.copy(cmdSeq = seq, pending = p, ended = app.libretag.data.QuietPlan.endCommand(t.ended, t.pending, "replaced", now))
        }
        val p = queued ?: return
        DiagLog.ev("cmd_queued", "tag" to id, "kind" to p.kind, "seq" to p.seq, "queued_at_n" to p.queuedAtN, "lifetime_s" to kind.mailboxTtlS,
            "mailbox" to p.mailbox, "local_via" to p.via, "expect_at" to p.expectAt.takeIf { it > 0 }, "replaced" to replaced?.seq, "blind" to blind,
            "requeued" to requeued)
        replaced?.let { old -> DiagLog.ev("cmd_ended", "tag" to id, "seq" to old.seq, "why" to "replaced", "tries" to old.tries) }
        // the new command replaces the old one: bridges must not deliver the old one any more
        replaced?.let { old -> launchDeletion(id, old.seq) }
        val t = store.get(id) ?: return
        scope.launch {
            // a tag on 0.11.x runs an older command after a newer one: the replaced command's deletions go to the
            // relays first, so a bridge that gets the new entries from a relay has the deletions already
            if (app.libretag.data.QuietPlan.mayRunOlder(t)) awaitDeletions(id)
            publishMailbox(t, p, blind = blind); maintainAnchors(t); timedAcksWithMore(id)
        }
        checksChanged.trySend(Unit)
    }

    /**
     * Drop the pending command and delete its mailbox events (NIP-09, signed by each event's own
     * key), so bridges do not transmit it. The UI offers it only while the command waits (not sent
     * by our radio, no bridge claim seen).
     */
    fun cancelCommand(id: String) {
        var old: PendingCommand? = null
        store.updateTracker(id) {
            old = it.pending
            it.copy(pending = null, hereAskAt = if (it.pending?.kind == CommandKind.BLE_CONSOLE.name) null else it.hereAskAt,
                ended = app.libretag.data.QuietPlan.endCommand(it.ended, it.pending, "cancelled", System.currentTimeMillis()))
        }
        old?.let { p ->
            if (p.kind == CommandKind.BLE_CONSOLE.name) bleWake.cancel(id)
            DiagLog.ev("cmd_ended", "tag" to id, "seq" to p.seq, "why" to "cancelled", "tries" to p.tries)
            launchDeletion(id, p.seq)
        }
    }

    /** The deletions under way per tag (cancel, replace, superseded): a tag on 0.11.x waits for them ([awaitDeletions]). */
    private val deletionJobs = java.util.concurrent.ConcurrentHashMap<String, MutableList<kotlinx.coroutines.Job>>()

    private fun launchDeletion(id: String, seq: Int) {
        val j = scope.launch { deleteMailbox(id, seq) }
        deletionJobs.compute(id) { _, l -> (l.orEmpty().filter { it.isActive } + j).toMutableList() }
    }

    /** Wait (at most 15 s) until the relays answered the tag's deletions under way. */
    private suspend fun awaitDeletions(id: String) {
        val jobs = deletionJobs[id]?.toList().orEmpty()
        if (jobs.isEmpty()) return
        val t0 = System.currentTimeMillis()
        val done = kotlinx.coroutines.withTimeoutOrNull(OLD_TAG_DELETION_WAIT_MS) { jobs.forEach { it.join() }; true } == true
        DiagLog.ev("cmd_old_tag_wait", "tag" to id, "ms" to System.currentTimeMillis() - t0, "done" to done)
    }

    /**
     * Every 30 s: a command whose lifetime ran out ends with a notice (R7); one no relay accepted
     * yet goes out again (R10); Lost or Track that ran out is told once (R15).
     */
    private suspend fun watchCommands() {
        var first = true
        var lastTick = System.currentTimeMillis()
        var lastClock = 0L
        while (true) {
            delay(if (first) 5_000 else COMMAND_LOOP_MS)
            val now = System.currentTimeMillis()
            if (now - lastTick > DOZE_GAP_MS) DiagLog.ev("doze", "gap_ms" to now - lastTick)
            lastTick = now
            if (now - lastClock > 3600_000L) { lastClock = now; DiagLog.ev("clock", "offset_ms" to relayOffsetMs.takeIf { relaySamples.isNotEmpty() }) }
            for (t in store.trackers.value) {
                val p = t.pending
                if (p != null && app.libretag.data.QuietPlan.expired(p, now)) { expireCommand(t, p); continue }
                // R10: republished at start, and every 30 s while no relay took any of its entries
                if (p != null && p.mailbox && t.canCommand && relays.connected.value.first > 0 && (first || p.accepted == 0)) publishMailbox(t, p)
                app.libretag.data.QuietPlan.modeEnded(t, now)?.let { until ->
                    store.updateTracker(t.id) { it.copy(modeEndNotified = until) }
                    val k = if (t.last?.mode == "LOST") R.string.notif_lost_ended_title else R.string.notif_track_ended_title
                    noteNotify(t.id)
                    notify(t.id, KIND_MODE_END, getString(k, t.name), getString(R.string.notif_mode_ended_text), alarm = false)
                    DiagLog.ev("notify", "tag" to t.id, "kind" to "mode_ended", "value" to until)
                }
            }
            first = false
        }
    }

    /** R7: the command's lifetime is over: delete its entries and tell the owner once. */
    private suspend fun expireCommand(t: Tracker, p: PendingCommand) {
        store.updateTracker(t.id) { cur -> if (cur.pending?.seq == p.seq) cur.copy(pending = null, expiredNotified = p.seq,
            ended = app.libretag.data.QuietPlan.endCommand(cur.ended, cur.pending, "expired", System.currentTimeMillis())) else cur }
        DiagLog.ev("cmd_ended", "tag" to t.id, "seq" to p.seq, "why" to "expired", "tries" to p.tries, "sent" to (p.sentAt != null))
        deleteMailbox(t.id, p.seq)
        val k = CommandKind.of(p.kind) ?: return
        val why = when {
            p.missAt != null -> getString(R.string.notif_not_delivered_miss, Format.at(this, p.missAt))
            p.sentAt != null -> getString(R.string.notif_not_delivered_sent)
            else -> getString(R.string.notif_not_delivered_unheard, t.name)
        }
        notify(t.id, KIND_NOT_DELIVERED, getString(R.string.notif_not_delivered_title, app.libretag.ui.TagText.cmdName(this, k), t.name), why, alarm = false)
        DiagLog.ev("notify", "tag" to t.id, "kind" to "not_delivered", "value" to p.seq)
    }

    /** Publish the deletions of command (id, seq); keys whose deletion no relay took stay for [retryDeletions]. */
    private suspend fun deleteMailbox(id: String, seq: Int) {
        val keys = mailboxKeys.cancel(id, seq)
        if (keys.isEmpty()) return
        val done = publishDeletions(keys)
        DiagLog.i(TAG, "cancel seq=$seq: ${done.size}/${keys.size} mailbox deletions accepted")
    }

    /** [signer]: the tag as it was, when its key has changed since ([rekeyed]); null: as it is. */
    private suspend fun publishDeletions(keys: List<app.libretag.nostr.MailboxKey>, signer: Tracker? = null): Set<String> {
        val nowS = System.currentTimeMillis() / 1000
        val done = kotlinx.coroutines.coroutineScope {
            keys.map { k ->
                async {
                    val ev = if (k.exp > nowS) app.libretag.nostr.MailboxKeys.deletion(k, nowS, LibreTag.NOSTR_COMMAND_KIND,
                        mailboxSkFor(k.tracker, k.n, signer)) else null
                    k.id.takeIf { ev == null || relays.publish(ev.toJson()) } // expired or broken key: nothing to delete
                }
            }.awaitAll().filterNotNull().toSet()
        }
        keys.groupBy { it.tracker to it.seq }.forEach { (ts, ks) ->
            mailboxKeys.remove(ts.first, ts.second, ks.map { it.id }.filter { it in done }.toSet())
        }
        return done
    }

    /**
     * Deletions that found no relay (offline when cancelled) go out again once a minute; every
     * 10 minutes the anchors of every tag are looked at ([maintainAnchors]).
     */
    private suspend fun retryDeletions() {
        var round = 0
        while (true) {
            delay(60_000)
            val nowS = System.currentTimeMillis() / 1000
            mailboxKeys.prune(nowS)
            subscribeClaims()
            val todo = mailboxKeys.toDelete(nowS)
            if (todo.isNotEmpty() && relays.connected.value.first > 0) publishDeletions(todo)
            if (round++ % 10 == 0) for (t in store.trackers.value) maintainAnchors(t)
        }
    }

    /** sk_n of report [n] of tag [trackerId] (PROTOCOL.md 4.2), or null (no command chain, tag removed). */
    private fun mailboxSkFor(trackerId: String, n: Long, signer: Tracker? = null): ByteArray? {
        if (n < 0) return null
        // a removed tag's deletions may still have to go out
        val t = signer ?: store.get(trackerId) ?: gone[trackerId] ?: return null
        val ce = chainFor(t)?.cmd(LibreTag.epoch(n)) ?: return null
        return LibreTag.mailboxSk(ce, n)
    }

    private fun keepKey(t: Tracker, seq: Int, ev: NostrEvent, exp: Long, nowS: Long, n: Long) {
        val ys = ev.tags.filter { it.size >= 2 && it[0] == "y" }.map { it[1] }
        val at = ev.tags.firstOrNull { it.size >= 2 && it[0] == "at" }?.get(1)?.toLongOrNull()
        mailboxKeys.add(app.libretag.nostr.MailboxKey(t.id, seq, ev.id, exp, ys = ys, n = n, at = at), nowS)
        subscribeClaims()
    }

    private val anchorLock = Mutex()

    /**
     * Keep anchors (PROTOCOL.md 4.2, 4.3) published for the next reports of a tag we can command,
     * whether a command waits or not: 16 ahead in IDLE, 24 in TRACK and LOST, the two counters a
     * reboot lands on and the next epoch, five y each, expiring with them (up to 50 h). Missing ones
     * and those past half their life go out, named for the bridges that heard the tag (open when
     * none is known), created_at spread over 5 minutes, 150 ms apart (P9).
     */
    private suspend fun maintainAnchors(tIn: Tracker) = anchorLock.withLock {
        val t = store.get(tIn.id) ?: return@withLock
        if (!t.canCommand || relays.connected.value.first == 0) return@withLock
        val chain = chainFor(t) ?: return@withLock
        val nowS = System.currentTimeMillis() / 1000
        val moving = Status.modeNow(t, nowS * 1000) != "IDLE"
        val ahead = if (moving) app.libretag.nostr.AnchorPlan.AHEAD_MOVING else app.libretag.nostr.AnchorPlan.AHEAD
        val period = if (moving) Status.intervalS(t, t.last, nowS * 1000).toLong() else t.reportPeriodMin * 60L
        val ttl = app.libretag.nostr.AnchorPlan.ttlS(period, ahead)
        val wanted = app.libretag.nostr.AnchorPlan.wanted(t.lastN, moving)
        val expiring = app.libretag.nostr.AnchorPlan.due(wanted, anchorBook.published(t.id, nowS), nowS, ttl)
        val view = runCatching { bridgeView(t, chain, null) }.getOrNull()
        val targets = view?.untimed(nowS) ?: app.libretag.nostr.Targets.OPEN
        // 0.16.2: a bridge that started hearing the tag gets the anchors ahead again, named (PROTOCOL.md 4.1)
        val stable = view?.receipts.orEmpty().filter { !it.ephemeral }.map { it.pubkey }.toSet()
        val retarget = if (view == null) emptyList()
            else app.libretag.nostr.AnchorPlan.retarget(wanted, anchorBook.publishedP(t.id, nowS), targets) { it in stable }
        val due = (expiring + retarget).distinct().sorted()
        if (due.isEmpty()) return@withLock
        if (retarget.isNotEmpty()) DiagLog.ev("anchor_retarget", "tag" to t.id, "count" to retarget.size,
            "p" to targets.p.map { it.take(16) })
        var ok = 0
        for (n in due) {
            val e = LibreTag.epoch(n)
            val ce = chain.cmd(e) ?: continue
            val ve = chain.view(e) ?: continue
            val exp = nowS + ttl
            val ev = app.libretag.nostr.AnchorPlan.event(ce, ve, n, nowS - random.nextInt(app.libretag.nostr.AnchorPlan.SPREAD_S), exp, targets)
            if (relays.publish(ev.toJson())) { anchorBook.record(t.id, n, exp, nowS, targets.p); ok++ }
            delay(PUBLISH_GAP_MS)
        }
        DiagLog.i(TAG, "${t.name}: $ok/${due.size} anchors published (n ${due.first()}..${due.last()}, ${ttl / 3600} h)")
    }

    private var claimYs: Set<String> = emptySet()
    private var claimGs: Set<String> = emptySet()

    /** y of every copy of each tag's newest report and the next three -> (tag id, n): "ack sent" notes of other controllers */
    @Volatile private var reportYs: Map<String, Pair<String, Long>> = emptyMap()
    private val reportYsCache = mutableMapOf<String, Pair<Long, Map<String, Long>>>()

    /** A foreign "ack sent" note that came before its report: "id:n" -> (ms, the note's y), applied when the report arrives. */
    private val earlyAckNotes = java.util.concurrent.ConcurrentHashMap<String, Pair<Long, String>>()

    @Synchronized
    private fun reportYsNow(): Map<String, Pair<String, Long>> {
        val out = mutableMapOf<String, Pair<String, Long>>()
        val ids = mutableSetOf<String>()
        for (t in store.trackers.value) {
            if (t.lastN < 0) continue
            ids += t.id
            val cached = reportYsCache[t.id]?.takeIf { it.first == t.lastN }?.second ?: run {
                val chain = chainFor(t) ?: return@run null
                val m = mutableMapOf<String, Long>()
                for (n in t.lastN..t.lastN + 3) {
                    val v = runCatching { chain.view(LibreTag.epoch(n)) }.getOrNull() ?: continue
                    for (j in app.libretag.proto.QuietMesh.J_ON_AIR) m[LibreTag.bytesToHex(LibreTag.reportTag(v, n, j))] = n
                }
                reportYsCache[t.id] = t.lastN to m
                m
            } ?: continue
            for ((y, n) in cached) out[y] = t.id to n
        }
        reportYsCache.keys.retainAll(ids)
        return out
    }

    /**
     * Kind 24244 by y: bridge claims and notes for the tags of our pending entries, "ack sent" notes for the copies
     * of each tag's newest and next reports (PROTOCOL.md 4.3, another controller's ACK), and miss notes by group.
     */
    @Synchronized
    private fun subscribeClaims() {
        val nowS = System.currentTimeMillis() / 1000
        reportYs = reportYsNow()
        // our own entries last: they are kept when the filter is cut
        val ys = (reportYs.keys + mailboxKeys.pendingYs(nowS)).toList().takeLast(500).toSet()
        val gs = store.trackers.value.mapNotNull { it.pending?.group?.takeIf { g -> g.isNotEmpty() } }.toSet()
        if ((ys.isEmpty() && gs.isEmpty()) || (ys == claimYs && gs == claimGs)) return
        claimYs = ys
        claimGs = gs
        relays.subscribe("lt-claims", listOfNotNull(
            ys.takeIf { it.isNotEmpty() }?.let { y -> buildJsonObject {
                put("kinds", buildJsonArray { add(JsonPrimitive(app.libretag.nostr.MailboxKeys.KIND_CLAIM)) })
                put("#y", buildJsonArray { y.forEach { add(JsonPrimitive(it)) } })
                put("since", nowS - 60)
            } },
            gs.takeIf { it.isNotEmpty() }?.let { g -> buildJsonObject {
                put("kinds", buildJsonArray { add(JsonPrimitive(app.libretag.nostr.MailboxKeys.KIND_CLAIM)) })
                put("#g", buildJsonArray { g.forEach { add(JsonPrimitive(it)) } })
                put("since", nowS - 60)
            } },
        ))
    }

    /**
     * Kind 24244 from a bridge (PROTOCOL.md 4, 4.3): a claim for one of our pending commands (it is
     * about to transmit it: shown as sent), an "ack sent" note for one of our ACK entries, or a miss
     * note for a timed entry it could not send ("Not sent at hh:mm").
     */
    private fun onClaim(ev: NostrEvent) {
        val nowS = System.currentTimeMillis() / 1000
        if (kotlin.math.abs(nowS - ev.createdAt) > CLAIM_MAX_AGE_S) return
        fun tag(k: String) = ev.tags.firstOrNull { it.size >= 2 && it[0] == k }?.get(1)
        tag("miss")?.let { why -> onMissNote(ev, why); return }
        if (app.libretag.data.QuietPlan.cmdNote(ev.tags) != null) { onCmdNote(ev, tag("e"), nowS); return }
        val y = tag("y") ?: return
        val ackForm = tag("ack")
        val report = if (ackForm != null) reportYs[y] else null
        val key = mailboxKeys.keyFor(y)
        if (key == null && report == null) return
        if (!ev.verify()) return
        if (ackForm != null) {
            scope.launch {
                if (!bridges.isBridge(ev.pubkey)) return@launch
                val isOwn = { e: String -> mailboxKeys.byId(e) != null || localAcks.containsKey(e) }
                val foreign = app.libretag.data.QuietPlan.foreignAckNote(ev.tags, isOwn)
                if (report != null && foreign) onForeignAckNote(report.first, report.second, y, ev)
                // the note for our own entry (a timed note's y is our xa; one without e cannot be told apart)
                if (key != null) onAckNote(key.tracker, ev, y, ackForm, key.n, own = tag("e")?.let(isOwn) ?: true, e = tag("e"))
            }
            return
        }
        // a claim for a routed ACK (["a", "1"], PROTOCOL.md 4.1, 4.3) shares the y of the report copy with the command
        // entries for that report: it is never a command claim
        if (app.libretag.data.QuietPlan.isAckClaim(ev.tags)) return
        if (key == null || key.seq == ACK_SEQ) return
        val (id, seq) = key.tracker to key.seq
        // 4.1: only a claim signed by an announced bridge key counts (random keys are anyone's)
        scope.launch { if (bridges.isBridge(ev.pubkey)) markClaimed(id, seq, ev, nowS) }
    }

    /**
     * A claim means a bridge is about to send (PROTOCOL.md 4.1): the slip says "a bridge is sending it". Only its
     * "command sent" note ([onCmdNote]) or this phone's node makes it "sent"; bridges older than the note show the
     * softer state until the tag's report confirms the command.
     */
    private fun markClaimed(id: String, seq: Int, ev: NostrEvent, nowS: Long) {
        var marked = false
        store.updateTracker(id) { t ->
            val p = t.pending
            if (p == null || p.seq != seq || (p.sentAt != null && !p.notConfirmed)) t
            else { marked = true; t.copy(pending = p.copy(claimedAt = minOf(ev.createdAt, nowS) * 1000)) }
        }
        if (marked) DiagLog.i(TAG, "bridge claim for seq=$seq: a bridge is sending it")
        DiagLog.ev("claim_seen", "tag" to id, "seq" to seq, "id" to ev.id, "pubkey" to ev.pubkey, "created_at" to ev.createdAt,
            "hops" to ev.tags.firstOrNull { it.size >= 2 && it[0] == "hops" }?.get(1), "first" to marked)
    }

    /**
     * "Command sent" (PROTOCOL.md 4.1): a bridge's radio took the frame of entry [e]. It counts when [e] is an entry of
     * the pending command and the author is a bridge (announcement or a live receipt key); then the slip says "sent",
     * and the note's entry gives the report it went for ("not confirmed" after a later report without the answer).
     */
    private fun onCmdNote(ev: NostrEvent, e: String?, nowS: Long) {
        val key = e?.let { mailboxKeys.byId(it) } ?: return
        if (key.seq == ACK_SEQ || !ev.verify()) return
        scope.launch {
            if (!bridges.isBridge(ev.pubkey)) return@launch
            var marked = false
            store.updateTracker(key.tracker) { t ->
                val p = t.pending
                if (p == null || p.seq != key.seq) t
                else {
                    val q = app.libretag.data.QuietPlan.noteSent(p, t.anchor, key.n, key.at, minOf(ev.createdAt, nowS) * 1000)
                    marked = q !== p
                    if (marked) t.copy(pending = q) else t
                }
            }
            DiagLog.ev("cmd_note", "tag" to key.tracker, "seq" to key.seq, "e" to e, "n" to key.n, "at" to key.at,
                "form" to ev.tags.firstOrNull { it.size >= 2 && it[0] == "cmd" }?.get(1), "pubkey" to ev.pubkey, "marked" to marked)
        }
    }

    /**
     * An "ack sent" note (PROTOCOL.md 4.3) for a live ACK of report [n] that is not ours: another controller (a second
     * phone with a control share, the web app) re-anchored the tag on n. n becomes the candidate
     * ([app.libretag.data.QuietPlan.onForeignAck]); a note that came before the report waits for it.
     */
    private fun onForeignAckNote(id: String, n: Long, y: String, ev: NostrEvent) {
        var early = false
        store.updateTracker(id) { cur ->
            if (n > cur.anchor.lastN) {
                // F14: a report this app does not have was ACKed: no exact schedule until it arrives
                early = true
                return@updateTracker cur.copy(anchor = app.libretag.data.QuietPlan.onForeignAckAhead(cur.anchor, n))
            }
            val after = app.libretag.data.QuietPlan.onForeignAck(cur.anchor, n, y) { gn, gt -> gridFor(cur, gn, gt) }
            if (after !== cur.anchor) logAnchor(cur.id, after, 0, "foreign_ack")
            // a bridge answered report n, only with the other controller's entry: the tag did get an answer
            val ack = cur.lastAck?.let { a -> if (a.n == n && a.foreignNoteAt == null) a.copy(foreignNoteAt = minOf(ev.createdAt * 1000, System.currentTimeMillis())) else a }
            cur.copy(anchor = after, lastAck = ack, acksNoNote = if (ack !== cur.lastAck) 0 else cur.acksNoNote)
        }
        if (early) {
            val now = System.currentTimeMillis()
            earlyAckNotes.entries.removeIf { now - it.value.first > 300_000L }
            earlyAckNotes["$id:$n"] = now to y
        }
        DiagLog.ev("ack_note_foreign", "tag" to id, "n" to n, "y" to y, "e" to ev.tags.firstOrNull { it.size >= 2 && it[0] == "e" }?.get(1),
            "pubkey" to ev.pubkey, "early" to early)
    }

    /**
     * "ack sent" (PROTOCOL.md 4.3): a bridge transmitted an ACK for one of our entries' y; an ["ack","2"] author is the p
     * of the next routed entries. [own]: the note names our entry (only then it is the note for our ACK).
     */
    private fun onAckNote(id: String, ev: NostrEvent, y: String, form: String, keyN: Long = -1L, own: Boolean = true, e: String? = null) {
        // a routed note names the path record it used (["via", x], PROTOCOL.md 4.3): the next routed entries name it.
        // Its y is no path record for a timed ACK (y is the xa there), so only via counts
        val via = ev.tags.firstOrNull { it.size >= 2 && it[0] == "via" }?.get(1)?.takeIf { app.libretag.nostr.isLowerHex(it, 4) }
        val timedNote = ev.tags.any { it.size >= 2 && it[0] == "at" }
        // ["hops", n] (0.11.2 bridges): a routed ACK over 3 repeaters is evidence only, the tag stored no path,
        // so neither its via nor its author is the route of the next commands; a malformed hops says nothing
        val hops = app.libretag.data.QuietPlan.ackNoteHops(form, ev.tags)
        var matched = false
        var route: Pair<String, String>? = null
        if (own) store.updateTracker(id) { t ->
            // matched to our record by the entry id (and so to its report window); bridge and via only as a pair
            val r = app.libretag.data.QuietPlan.applyAckNote(t.lastAck, e, keyN, timedNote, ev.createdAt * 1000, form, hops, via, ev.pubkey)
            matched = r.matched
            route = r.route
            if (!r.matched) t
            else t.copy(lastAck = r.ack, acksNoNote = 0,
                routedVia = r.route?.second ?: t.routedVia, routedBridge = r.route?.first ?: t.routedBridge,
                // F15: a new pair starts the list over; another bridge on the same via joins it (p names both)
                routedAlso = when {
                    r.route != null -> emptyList()
                    r.also != null && r.also != t.routedBridge && r.also !in t.routedAlso -> (t.routedAlso + r.also).take(2)
                    else -> t.routedAlso
                })
        }
        DiagLog.ev("ack_note", "tag" to id, "y" to y, "ack" to form, "e" to e, "via" to via, "hops" to hops, "pubkey" to ev.pubkey,
            "at" to ev.tags.firstOrNull { it.size >= 2 && it[0] == "at" }?.get(1), "matched" to matched, "route" to (route != null),
            "note_ms" to store.get(id)?.lastAck?.let { ev.createdAt * 1000 - it.at })
    }

    /** A miss note: a bridge could not send a timed entry of one of our commands (R20). */
    private fun onMissNote(ev: NostrEvent, why: String) {
        val e = ev.tags.firstOrNull { it.size >= 2 && it[0] == "e" }?.get(1) ?: return
        val key = mailboxKeys.all().firstOrNull { it.id == e } ?: return
        if (!ev.verify()) return
        val atS = ev.tags.firstOrNull { it.size >= 2 && it[0] == "at" }?.get(1)?.toLongOrNull() ?: ev.createdAt
        scope.launch {
            if (!bridges.isBridge(ev.pubkey)) return@launch
            store.updateTracker(key.tracker) { t ->
                val p = t.pending
                if (p == null || p.seq != key.seq) t else t.copy(pending = p.copy(missAt = atS * 1000, missWhy = why.take(16)))
            }
            DiagLog.ev("miss_seen", "tag" to key.tracker, "seq" to key.seq, "id" to e, "pubkey" to ev.pubkey, "at" to atS, "reason" to why)
        }
    }

    /**
     * One mailbox entry: untimed ([atS] null, waits for report n), late (untimed for report n that
     * already came, PROTOCOL.md 4.2) or timed (slot k of the grid of anchor n). Signed with sk_n.
     */
    private class MailboxEntry(val n: Long, val tags: List<List<String>>, val pc: ByteArray, val atS: Long?, val ttlS: Long,
        val targets: app.libretag.nostr.Targets = app.libretag.nostr.Targets.OPEN, val late: Boolean = false, val ack: Boolean = false,
        val k: Int = 0, val grid: Boolean = false)

    /** Receipts and announcements (PROTOCOL.md 4.1): which bridges to name in format 2 entries. */
    private val bridges by lazy { app.libretag.nostr.BridgeLookup({ f, ms -> relays.query(f, ms) }) }

    // ---------------------------------------------------------------- 0.12: receipts ahead (tag-diagnosis 4.4)

    /** the tag whose detail is open: its relays are asked every 15 min instead of every hour while it is late */
    @Volatile var detailOpenId: String? = null
    private val aheadAt = mutableMapOf<String, Long>()
    private val aheadLock = Mutex()

    /** A late tag: ask the relays once for receipts and reports of the counters the app has not opened. */
    fun maybeAskAhead(t: Tracker, now: Long, force: Boolean = false) {
        if (t.lastN < 0) return
        val every = if (t.id == detailOpenId) AHEAD_DETAIL_MS else AHEAD_EVERY_MS
        synchronized(aheadAt) {
            if (!force && now - (aheadAt[t.id] ?: 0L) < every) return
            aheadAt[t.id] = now
        }
        scope.launch { aheadLock.withLock { runCatching { askAhead(t.id) }.onFailure { DiagLog.w(TAG, "receipts ahead: ${it.message}") } } }
    }

    private suspend fun askAhead(id: String) {
        val t = store.get(id) ?: return
        val chain = chainFor(t) ?: return
        if (relays.connected.value.first == 0) return
        val yOf = { n: Long, j: Int -> chain.view(LibreTag.epoch(n))?.let { LibreTag.bytesToHex(LibreTag.reportTag(it, n, j)) } }
        val ys = app.libretag.nostr.BridgeTargets.nextYs(t.lastN, yOf)
        val res = bridges.ahead(ys.keys)
        // relays that were unreachable when the report was live may have it now
        for (e in res.reports) onReportEvent(e)
        val cur = store.get(id) ?: return
        val nowS = System.currentTimeMillis() / 1000
        val hit = app.libretag.nostr.BridgeTargets.ahead(res.receipts, res.announcements, ys, nowS)?.takeIf { it.n > cur.lastN }
        if (hit == null) { dropReceipt(id); return }
        // the report itself from the relays the bridge publishes to
        val relaysOf = hit.announcement.relays
        if (relaysOf.isNotEmpty()) {
            val want = ys.filterValues { it == hit.n }.keys
            val got = app.libretag.nostr.RelayOnce.query(relaysOf, listOf(buildJsonObject {
                put("kinds", buildJsonArray { add(JsonPrimitive(LibreTag.NOSTR_REPORT_KIND)) })
                put("#y", buildJsonArray { want.forEach { add(JsonPrimitive(it)) } })
            })).events
            for (e in got) onReportEvent(e)
        }
        val after = store.get(id) ?: return
        if (after.lastN >= hit.n) { dropReceipt(id); return }
        // "Add relay" only for a bridge with receipts for this tag on two different days (owner decision 8)
        val recent = app.libretag.nostr.BridgeTargets.recentYs(after.lastN, null, yOf, count = 48)
        val view = bridges.view(recent)
        val days = app.libretag.nostr.BridgeTargets.receiptDays(view.receipts + hit.receipt, hit.receipt.pubkey, recent.keys + hit.receipt.y)
        val mine = store.relays.map { it.trimEnd('/') }.toSet()
        val relay = relaysOf.firstOrNull { it.trimEnd('/') !in mine }
        DiagLog.i(TAG, "${after.name}: a bridge heard n=${hit.n} (${hit.receipt.hops}), not on our relays; receipts on $days day(s)")
        receipts.value = receipts.value + (id to app.libretag.data.ReceiptSeen(hit.receipt.heardAt * 1000, hit.n, hit.receipt.hops,
            relay, trusted = days >= 2, fetchFailed = true))
        diagContextVersion.value++
    }

    private fun dropReceipt(id: String) {
        if (id in receipts.value) { receipts.value = receipts.value - id; diagContextVersion.value++ }
    }

    /** "Add relay": the bridge's relay joins the relays the app reads (after the owner confirmed the URL). */
    fun addRelay(url: String) {
        val list = (store.relays + url).distinctBy { it.trimEnd('/') }
        store.relays = list
        relays.setRelays(list, list)
        store.trackers.value.forEach { t -> receipts.value[t.id]?.let { scope.launch { delay(5_000); maybeAskAhead(t, System.currentTimeMillis(), force = true) } } }
    }

    /** "Try again": reconnect every relay, then the backfill query. */
    fun retryRelays() {
        val list = store.relays
        relays.setRelays(emptyList(), emptyList())
        relays.setRelays(list, list)
        scope.launch { quickSync() }
    }

    /** The bridges that heard the tag's last reports (and report [extraN]); empty (open entries) on any failure. */
    private suspend fun bridgeView(t: Tracker, chain: KeyChain, extraN: Long?, timeoutMs: Long = app.libretag.nostr.BridgeLookup.QUERY_TIMEOUT_MS): app.libretag.nostr.BridgeLookup.View {
        val recent = app.libretag.nostr.BridgeTargets.recentYs(t.lastN, extraN, { n, j ->
            chain.view(LibreTag.epoch(n))?.let { LibreTag.bytesToHex(LibreTag.reportTag(it, n, j)) }
        })
        return bridges.view(recent, timeoutMs)
    }

    /** one command's entries at a time */
    private val publishLock = Mutex()

    /** The route a command entry asks for (PROTOCOL.md 4.3): `both` for Lost and Track, else `flood`. */
    private fun routeOf(kind: CommandKind?, later: Boolean = false): String =
        if (kind == CommandKind.LOST || kind == CommandKind.TRACK || later) "both" else "flood"

    /**
     * Queue the whole command into the mailbox (PROTOCOL.md 4, 4.3): a late entry for the report
     * that just came while the tag still listens (under 40 s, P6: no receipt wait), untimed entries
     * for the next [QuietMesh.UNTIMED_AHEAD] counters (five y each), and timed entries for the next
     * slots on every grid the app holds ([timedEntries]). A ROUTED tag gets `via` on every entry.
     */
    private suspend fun publishMailbox(t0: Tracker, p: PendingCommand, timedOnly: Boolean = false, blind: Boolean = false) {
        // only local ways (CommandRoute): nothing for the bridges to flood, entries for this phone's node alone (0.15.0)
        val localOnly = !p.mailbox
        val t = store.get(t0.id) ?: t0
        val chain = chainFor(t) ?: return
        val cmd = Command.decode(LibreTag.hexToBytes(p.body) ?: return) ?: return
        val kind = CommandKind.of(p.kind)
        val lost = kind == CommandKind.LOST
        val maxExpS = (if (p.expiresAt > 0) p.expiresAt else p.queuedAt + (kind?.mailboxTtlS ?: 172_800L) * 1000) / 1000
        val ttl = maxExpS - System.currentTimeMillis() / 1000
        if (ttl <= 0) return
        val entries = mutableListOf<MailboxEntry>()
        // F15: a report answered both near and routed shows NEAR, but its commands carry the routed via and go `both`
        val nearRouted = app.libretag.data.QuietPlan.nearAndRouted(t)
        val routed = t.routedVia?.takeIf { nearRouted || app.libretag.data.QuietPlan.link(t) == app.libretag.data.QuietPlan.Link.ROUTED }
        val last = t.last
        fun ysOf(n: Long): List<List<String>>? {
            val ve = chain.view(LibreTag.epoch(n)) ?: return null
            return app.libretag.proto.QuietMesh.J_ON_AIR.map { j -> listOf("y", LibreTag.bytesToHex(LibreTag.reportTag(ve, n, j))) }
        }
        // a late entry: the tag still listens after its last report, a bridge that heard it sends at once
        val lateOk = t.lastN >= 0 && last != null && last.n == t.lastN && !last.approx &&
            app.libretag.nostr.MailboxPlan.lateOk(reportAgeMs(last.via, last.receivedAt) / 1000)
        val quick = if (lost || localOnly) app.libretag.nostr.Targets.OPEN
            else bridges.cachedView()?.untimed(System.currentTimeMillis() / 1000) ?: app.libretag.nostr.Targets.OPEN
        if (!timedOnly && lateOk) {
            val n = t.lastN
            val ce = chain.cmd(LibreTag.epoch(n))
            val ys = ysOf(n)
            if (ce != null && ys != null) entries += MailboxEntry(n, ys + app.libretag.nostr.BridgeTargets.entryTags(quick, routeOf(kind, later = nearRouted)) +
                listOfNotNull(routed?.let { listOf("via", it) }), LibreTag.sealCommand(ce, n, cmd), null, ttl, quick, late = true)
        }
        if (entries.isNotEmpty()) publishEntries(t, p.seq, entries.toList(), localOnly, maxExpS)
        entries.clear()
        val view = if (localOnly) app.libretag.nostr.BridgeLookup.View.EMPTY else bridgeView(t, chain, Status.sendGrids(t).firstOrNull()?.signingN)
        // 4.1: name the bridges that heard the tag; a lost tag may be anywhere, so its entries stay open
        val untimed = if (lost) app.libretag.nostr.Targets.OPEN else view.untimed(System.currentTimeMillis() / 1000)
        if (!timedOnly) for (k in 1..app.libretag.proto.QuietMesh.UNTIMED_AHEAD) {
            val n = maxOf(t.lastN, -1) + k
            if (n < 0) continue
            val ce = chain.cmd(LibreTag.epoch(n)) ?: continue
            val ys = ysOf(n) ?: continue
            entries += MailboxEntry(n, ys + app.libretag.nostr.BridgeTargets.entryTags(untimed, routeOf(kind, later = nearRouted)) +
                listOfNotNull(routed?.let { listOf("via", it) }), LibreTag.sealCommand(ce, n, cmd), null, ttl, untimed)
        }
        entries += timedEntries(t, chain, cmd, kind, view, System.currentTimeMillis() / 1000, maxExpS, blind && !localOnly)
        publishEntries(t, p.seq, entries, localOnly, maxExpS)
    }

    /**
     * Timed entries (PROTOCOL.md 2.6, 4): for every grid the app holds, the next 3 slots, then every
     * 3rd until the command's lifetime (LOST every slot for its first 6 h), at most 12 per grid; each
     * sealed for its own (n_a, k) from the slot key, with ["at", t_k + 1], a ["via"] per copy of
     * the anchor the app has, the first slot `flood` and the later ones `both` (a slot that came
     * unconfirmed), and ["fb", "0"] on all but the latest grid's send of the same try except for
     * Lost and Track (R3, R35). [blind]: Lost also as blind entries for the named bridge (4.3).
     */
    private fun timedEntries(t: Tracker, chain: KeyChain, cmd: Command, kind: CommandKind?, view: app.libretag.nostr.BridgeLookup.View,
                             nowS: Long, untilS: Long, blind: Boolean): List<MailboxEntry> {
        val grids = Status.sendGrids(t, nowS * 1000)
        if (grids.isEmpty()) return emptyList()
        val lostOrTrack = kind == CommandKind.LOST || kind == CommandKind.TRACK
        val perGrid = grids.map { g ->
            val offs = g.offsetsS
            val fromK = offs.indexOfFirst { g.t0 / 1000 + it + 1 > nowS + 5 } + 1
            // P2.11: bridges reject timed entries with at > heard_at(via) + 25 h (PROTOCOL.md 4)
            val gridUntilS = minOf(untilS, g.t0 / 1000 + 25 * 3600L - 60L)
            if (fromK <= 0 || gridUntilS <= nowS + 5) g to emptyList() else g to app.libretag.proto.QuietMesh.commandSlots(offs, fromK, gridUntilS - g.t0 / 1000,
                kind == CommandKind.LOST, max = MAILBOX_CHECKS)
        }
        val out = mutableListOf<MailboxEntry>()
        val tries = perGrid.maxOf { it.second.size }
        // P2.7: a 12 s fallback at t_k + 13 s lands outside a custom short check_s (< 15 s)
        val shortWindow = t.checkS in 1..14
        for (i in 0 until tries) {
            val sends = perGrid.mapNotNull { (g, ks) -> ks.getOrNull(i)?.let { g to it } }
            val fbs = if (shortWindow) List(sends.size) { false }
                else app.libretag.proto.QuietMesh.pairFallback(sends.map { (g, k) -> g.t0 / 1000 + g.offsetsS[k - 1] }, lostOrTrack)
            sends.forEachIndexed { si, (g, k) ->
                val ce = chain.cmd(LibreTag.epoch(g.n)) ?: return@forEachIndexed
                val ks = app.libretag.proto.QuietMesh.slotKey(ce, g.n)
                val atS = app.libretag.proto.QuietMesh.slotSendAt(g.t0 / 1000, g.offsetsS[k - 1])
                val vias = g.vias.ifEmpty { listOfNotNull(chain.view(LibreTag.epoch(g.signingN))?.let { LibreTag.bytesToHex(LibreTag.reportTag(it, g.signingN, LibreTag.J_HOME)) }) }
                val targets = if (kind == CommandKind.LOST) app.libretag.nostr.Targets.OPEN else vias.firstOrNull()?.let { view.timed(it, nowS) } ?: app.libretag.nostr.Targets.OPEN
                val tags = listOf(listOf("y", LibreTag.bytesToHex(app.libretag.proto.QuietMesh.slotCommandTag(ks, k)))) +
                    app.libretag.nostr.BridgeTargets.entryTags(targets, routeOf(kind, later = i > 0)) +
                    listOf(listOf("at", atS.toString())) + vias.map { listOf("via", it) } +
                    listOfNotNull(listOf("fb", "0").takeIf { !fbs[si] })
                out += MailboxEntry(g.signingN, tags, app.libretag.proto.QuietMesh.sealSlotCommand(ks, k, cmd), atS, CHECK_SLOT_TTL_S, targets, k = k, grid = true)
            }
        }
        // blind Lost (behind the owner's confirmation): a named bridge floods it at three slots without having heard via
        if (blind && kind == CommandKind.LOST) {
            val bridge = bridges.anyKnownBridge()
            val g = grids.first()
            if (bridge != null) {
                val ce = chain.cmd(LibreTag.epoch(g.n))
                val vias = g.vias.ifEmpty { listOfNotNull(chain.view(LibreTag.epoch(g.signingN))?.let { LibreTag.bytesToHex(LibreTag.reportTag(it, g.signingN, LibreTag.J_HOME)) }) }
                val gridUntilS = minOf(untilS, g.t0 / 1000 + 25 * 3600L - 60L)
                if (ce != null && vias.isNotEmpty()) {
                    val ks = app.libretag.proto.QuietMesh.slotKey(ce, g.n)
                    g.offsetsS.withIndex().filter {
                        val atS = g.t0 / 1000 + it.value + 1
                        atS > nowS + 5 && atS <= gridUntilS
                    }.take(BLIND_TRIES).forEach { (i, off) ->
                        val k = i + 1
                        val atS = app.libretag.proto.QuietMesh.slotSendAt(g.t0 / 1000, off)
                        val tags = listOf(listOf("y", LibreTag.bytesToHex(app.libretag.proto.QuietMesh.slotCommandTag(ks, k))),
                            listOf("v", "3"), listOf("route", "flood"), listOf("p", bridge), listOf("blind", "1"), listOf("at", atS.toString())) +
                            vias.map { listOf("via", it) }
                        out += MailboxEntry(g.signingN, tags, app.libretag.proto.QuietMesh.sealSlotCommand(ks, k, cmd), atS, CHECK_SLOT_TTL_S, k = k, grid = true)
                    }
                }
            } else DiagLog.i(TAG, "${t.name}: blind Lost asked, but no bridge is known to name")
        }
        return out
    }

    /** The command's group tag (16 lowercase hex, random per command), made once and kept with it. */
    private fun groupOf(id: String, seq: Int): String? {
        var g: String? = null
        store.updateTracker(id) { cur ->
            val p = cur.pending
            if (p == null || p.seq != seq) cur
            else if (p.group.isNotEmpty()) { g = p.group; cur }
            else { val ng = app.libretag.nostr.MailboxPlan.newGroup(random); g = ng; cur.copy(pending = p.copy(group = ng)) }
        }
        return g
    }

    /**
     * Sign and publish entries one by one, 150 ms apart (P9): the late one and the untimed ones
     * first, then timed in ascending `at`. Every entry for report n is signed with sk_n (PROTOCOL.md
     * 4.2), the key that report commits to, and carries the command's ["g", group]. The relays that
     * accepted are counted into the command (R10).
     */
    private suspend fun publishEntries(t: Tracker, seq: Int, entries: List<MailboxEntry>, localOnly: Boolean = false, maxExpS: Long? = null) {
        if (entries.isEmpty()) return
        val group = groupOf(t.id, seq) ?: return
        val chain = chainFor(t) ?: return
        val ordered = app.libretag.nostr.MailboxPlan.order(entries, { it.atS }, { it.n })
        publishLock.withLock {
            var sent = 0
            var accepted = 0
            val plan = mutableListOf<Map<String, Any?>>()
            for (en in ordered) {
                if (!stillPending(t.id, seq)) return
                val nowS = System.currentTimeMillis() / 1000
                // P2.12: never extend NIP-40 expiration past the command's original expiresAt
                val exp = minOf((en.atS ?: nowS) + en.ttlS, maxExpS ?: Long.MAX_VALUE)
                if (exp <= nowS) continue
                if (en.atS != null && en.atS <= nowS + 5) continue // its slot has come
                // a newer report came meanwhile (the command was queued just before it arrived)
                if (!en.grid && app.libretag.nostr.MailboxPlan.stale(en.n, en.atS != null, store.get(t.id)?.lastN ?: -1, en.late)) continue
                // a relay took this entry already (same y, still alive): no second copy (PROTOCOL.md 4)
                if (!localOnly && mailboxKeys.isOut(t.id, seq, en.tags.filter { it.size >= 2 && it[0] == "y" }.map { it[1] }, nowS)) continue
                val ce = chain.cmd(LibreTag.epoch(en.n)) ?: continue
                val tags = app.libretag.nostr.MailboxPlan.tags(en.tags, exp, group)
                val ev = NostrEvent.sign(LibreTag.mailboxSk(ce, en.n), nowS, LibreTag.NOSTR_COMMAND_KIND, tags,
                    Base64.getEncoder().encodeToString(en.pc))
                keepKey(t, seq, ev, exp, nowS, en.n)
                localCmds[ev.id] = LocalCmd(t.id, seq, en.n, en.k)
                if (localCmds.size > 2_000) localCmds.clear()
                // publishing hands it to this phone's node first (RelayPool.beforePublish)
                val ok = if (localOnly) { toOwnNode(ev.toJson()); 0 } else relays.publishCount(ev.toJson())
                if (ok > 0) mailboxKeys.markOut(ev.id)
                accepted = maxOf(accepted, ok)
                fun tg(k: String) = en.tags.firstOrNull { it.size >= 2 && it[0] == k }?.get(1)
                plan += mapOf("n" to en.n, "k" to en.k, "at" to en.atS, "route" to tg("route"), "fb" to (tg("fb") ?: "1"), "late" to en.late)
                DiagLog.ev("cmd_sent", "tag" to t.id, "path" to "mailbox", "id" to ev.id, "seq" to seq, "n" to en.n, "k" to en.k, "xc" to en.pc.copyOf(4),
                    "at" to en.atS, "late" to en.late, "y" to en.tags.filter { it.size >= 2 && it[0] == "y" }.map { it[1] },
                    "route" to tg("route"), "fb" to tg("fb"), "relays_ok" to ok)
                sent++
                if (en.late) DiagLog.i(TAG, "${t.name}: late mailbox entry for n=${en.n}")
                delay(PUBLISH_GAP_MS)
            }
            if (sent > 0) DiagLog.ev("cmd_plan", "tag" to t.id, "seq" to seq, "entries" to plan)
            if (accepted > 0) store.updateTracker(t.id) { cur ->
                val q = cur.pending
                if (q == null || q.seq != seq) cur else cur.copy(pending = q.copy(accepted = maxOf(q.accepted, accepted)))
            }
            DiagLog.i(TAG, "${t.name}: $sent mailbox entries for seq=$seq, $accepted relay(s) took them")
        }
    }

    /** the command was not cancelled or replaced meanwhile (publishing runs in the background) */
    private fun stillPending(id: String, seq: Int) = store.get(id)?.pending?.seq == seq

    // ---------------------------------------------------------------- the ACK sender (SPEC.md 3.2, PROTOCOL.md 3.3, 4.3)

    /** when a notification about a tag went out (MORE for 30 s after it) */
    private val notifiedAt = java.util.concurrent.ConcurrentHashMap<String, Long>()
    private fun noteNotify(id: String) { notifiedAt[id] = System.currentTimeMillis() }

    private fun moreFor(t: Tracker): Boolean =
        app.libretag.data.QuietPlan.more(t.pending != null, detailOpenId == t.id, notifiedAt[t.id], System.currentTimeMillis())

    /**
     * The ACK for report [n] copy [j] (SPEC.md 3.2, the machine Opened -> LiveNode, LiveNostr, Timed ->
     * Sent -> Settled): from the own node zero-hop when it heard the copy directly, else an ACK entry
     * on the relays at once, else (late) timed entries for the next slots. Never a flood.
     */
    private suspend fun ackReport(t0: Tracker, n: Long, j: Int, pos: Position, receivedAtMs: Long, viaNode: Boolean, nodeDirect: Boolean,
                                  x: String?, choice: app.libretag.data.QuietPlan.AckChoice? = null, keepAnchor: Boolean = false) {
        val t = store.get(t0.id) ?: return
        if (t.lastN != n) return
        val c = choice ?: app.libretag.data.QuietPlan.ackChoice(true, pos.approx, t.canCommand, j, viaNode, nodeDirect, nodeRxMeta,
            mesh.canZeroHop, reportAgeMs(if (viaNode) "mesh" else "nostr", receivedAtMs))
        val hold = t.holdNow
        val more = moreFor(t)
        when (c.way) {
            app.libretag.data.QuietPlan.AckWay.NODE -> if (x == null || !nodeAckEntry(t, n, x, hold, more, receivedAtMs, keepAnchor))
                timedAcks(t, n, c.form, hold, more, receivedAtMs, "node_failed")
            app.libretag.data.QuietPlan.AckWay.NOSTR -> if (x == null || !liveAckEntry(t, n, j, c.form, hold, more, x, receivedAtMs, keepAnchor))
                timedAcks(t, n, c.form, hold, more, receivedAtMs, "relay_refused")
            app.libretag.data.QuietPlan.AckWay.TIMED -> timedAcks(t, n, c.form, hold, more, receivedAtMs, c.why)
            app.libretag.data.QuietPlan.AckWay.SKIP -> DiagLog.ev("ack", "tag" to t.id, "n" to n, "skip" to c.why)
        }
    }

    // ---------------------------------------------------------------- the own node through the bridge (0.15.0)

    /** ACK entries handed to this phone's node: entry id -> what lastAck becomes once the radio sent it. */
    private val localAcks = java.util.concurrent.ConcurrentHashMap<String, app.libretag.data.AckRec>()
    /** Command entries handed to this phone's node: entry id -> (tag id, seq, report n, slot k). */
    private data class LocalCmd(val tag: String, val seq: Int, val n: Long, val k: Int)
    private val localCmds = java.util.concurrent.ConcurrentHashMap<String, LocalCmd>()

    /**
     * A mailbox event (kind 4244 or its NIP-09 deletion) for this phone's node: the bridge in this process checks
     * it like any bridge (signed mailbox) and sends what is its to send, by the owner's-node rule (zero-hop to a
     * tag it heard directly) unless the entry names it. Called before publishing, and for entries the relays never
     * see (an ACK or a command for the own node alone).
     */
    private suspend fun toOwnNode(ev: kotlinx.serialization.json.JsonObject) {
        val kind = (ev["kind"] as? kotlinx.serialization.json.JsonPrimitive)?.content?.toIntOrNull()
        if (kind != LibreTag.NOSTR_COMMAND_KIND && kind != 5) return
        runCatching { nostrBridge.bridge.onLocalEvent(ev) }.onFailure { DiagLog.w(TAG, "own node: ${it.message}") }
    }

    /** Anchors (PROTOCOL.md 4.2) for this phone's node, also without relays: the keys lock on the node's own hearing. */
    private val ownAnchored = java.util.concurrent.ConcurrentHashMap<String, MutableSet<Long>>()

    private suspend fun ownNodeAnchors(t: Tracker) {
        if (!t.canCommand) return
        val chain = chainFor(t) ?: return
        val nowS = System.currentTimeMillis() / 1000
        val moving = Status.modeNow(t, nowS * 1000) != "IDLE"
        val period = if (moving) Status.intervalS(t, t.last, nowS * 1000).toLong() else t.reportPeriodMin * 60L
        val ahead = if (moving) app.libretag.nostr.AnchorPlan.AHEAD_MOVING else app.libretag.nostr.AnchorPlan.AHEAD
        val ttl = app.libretag.nostr.AnchorPlan.ttlS(period, ahead)
        val done = ownAnchored.getOrPut(t.id) { java.util.Collections.synchronizedSet(mutableSetOf()) }
        for (n in app.libretag.nostr.AnchorPlan.wanted(t.lastN, moving)) {
            if (n in done) continue
            val e = LibreTag.epoch(n)
            val ce = chain.cmd(e) ?: continue
            val ve = chain.view(e) ?: continue
            val ev = app.libretag.nostr.AnchorPlan.event(ce, ve, n, nowS, nowS + ttl, app.libretag.nostr.Targets.OPEN)
            toOwnNode(ev.toJson())
            done += n
        }
        if (done.size > 200) synchronized(done) { done.removeAll { it < t.lastN } }
    }

    /**
     * The near ACK for report [n] (copy [x], heard directly by this phone's node) as a local ACK entry: the
     * bridge sends it zero-hop after 100 to 600 ms unless it heard the same Pa from another bridge first. Never
     * published: the relays carry it only when the node did not hear the copy (a live ACK entry, then).
     */
    private suspend fun nodeAckEntry(t: Tracker, n: Long, x: String, hold: Int, more: Boolean, reportAt: Long, keepAnchor: Boolean = false): Boolean {
        val ce = chainFor(t)?.cmd(LibreTag.epoch(n)) ?: return false
        val nowS = System.currentTimeMillis() / 1000
        val form = app.libretag.proto.QuietMesh.Form.NEAR
        val tags = listOf(listOf("v", "3"), listOf("a", "1"), listOf("y", x), listOf("route", app.libretag.proto.QuietMesh.ackRoute(form)),
            listOf("expiration", (nowS + app.libretag.proto.QuietMesh.ACK_LIVE_TTL_S).toString()))
        val ev = NostrEvent.sign(LibreTag.mailboxSk(ce, n), nowS, LibreTag.NOSTR_COMMAND_KIND, tags,
            app.libretag.proto.QuietMesh.ackEntryContent(ce, n, 0, form, hold, more, keepAnchor))
        val xa = LibreTag.bytesToHex(app.libretag.proto.QuietMesh.ackTag(ce, n, 0))
        keepKey(t, ACK_SEQ, ev, nowS + app.libretag.proto.QuietMesh.ACK_LIVE_TTL_S, nowS, n)
        localAcks[ev.id] = app.libretag.data.AckRec(n, 0L, hold, "near", "node", timed = false, reportAt = reportAt, xa = xa, keepAnchor = keepAnchor, eventId = ev.id)
        DiagLog.ev("ack", "tag" to t.id, "n" to n, "xa" to xa, "form" to "near", "timed" to false, "k" to 0, "path" to "node",
            "hold" to hold, "more" to more, "keep_anchor" to keepAnchor, "report_age_ms" to System.currentTimeMillis() - reportAt, "id" to ev.id)
        // recorded at once: a relay copy of the same report arriving before the bridge's 100 to 600 ms jitter is over
        // must not add an ACK entry for another bridge (two ACKs on air)
        val nodeTry = app.libretag.data.AckTry(x, "near", ev.id)
        store.updateTracker(t.id) { cur ->
            val a = cur.lastAck
            if (cur.lastN != n) cur
            else if (a?.n == n) cur.copy(lastAck = a.copy(tries = (a.tries + nodeTry).distinct(), entryIds = (a.entryIds + ev.id).distinct()))
            else cur.copy(lastAck = app.libretag.data.AckRec(n, System.currentTimeMillis(), hold, "near", "node", timed = false, reportAt = reportAt, xa = xa,
                keepAnchor = keepAnchor, eventId = ev.id, tries = listOf(nodeTry), entryIds = listOf(ev.id)))
        }
        toOwnNode(ev.toJson())
        // no send from the node within a few seconds (radio refused, another bridge's ACK heard first): timed entries
        scope.launch {
            delay(NODE_ACK_WAIT_MS)
            val cur = store.get(t.id) ?: return@launch
            if (localAcks.containsKey(ev.id) && cur.lastN == n && (cur.lastAck?.n != n || cur.lastAck.path == "node")) {
                localAcks.remove(ev.id)
                timedAcks(cur, n, form, hold, moreFor(cur), reportAt, "node_failed")
            }
        }
        return true
    }

    /** The bridge sent (or the radio refused) one of the app's own entries from this phone's node. */
    private fun onLocalTx(id: String, what: String, how: String, ok: Boolean, at: Long) {
        localAcks[id]?.let { tmpl ->
            if (!ok) return
            localAcks.remove(id)
            val tag = mailboxKeys.byId(id)?.tracker ?: return
            // this phone's node sent it: as good as an "ack sent" note, no sibling entries for this report after it
            store.updateTracker(tag) { cur ->
                val a = cur.lastAck?.takeIf { it.n == tmpl.n }
                if (cur.lastN != tmpl.n) cur
                else cur.copy(lastAck = tmpl.copy(at = at, tries = a?.tries.orEmpty(), entryIds = (a?.entryIds.orEmpty() + id).distinct(),
                    noteAt = a?.noteAt ?: at, noteHops = a?.noteHops, settledBy = a?.settledBy ?: id))
            }
            DiagLog.ev("ack_node", "tag" to tag, "n" to tmpl.n, "xa" to tmpl.xa, "timed" to tmpl.timed, "how" to how, "at" to at)
            return
        }
        val c = localCmds[id] ?: mailboxKeys.byId(id)?.let { LocalCmd(it.tracker, it.seq, it.n, 0) } ?: return
        DiagLog.ev("cmd_sent", "tag" to c.tag, "path" to "node", "route" to how, "what" to what, "seq" to c.seq, "n" to c.n, "k" to c.k,
            "id" to id, "sent_at" to at, "ok" to ok)
        if (!ok) return
        store.updateTracker(c.tag) { cur ->
            val p = cur.pending
            if (p == null || p.seq != c.seq) cur
            else cur.copy(pending = p.copy(sentForN = c.n, sentAt = p.sentAt ?: at, sentForCheck = c.k.takeIf { it > 0 }, tries = p.tries + 1))
        }
        store.get(c.tag)?.let { DiagLog.i(TAG, "${it.name}: sent ${it.pending?.kind} for n=${c.n}" + (if (c.k > 0) " slot ${c.k}" else "") + " from this phone's node ($how)") }
    }

    /**
     * A live ACK entry (PROTOCOL.md 4.3) for copy [j] whose x is [x]: near (route near) for a hello, both
     * forms (route direct) for a flood copy, routed (route direct, via the path
     * record, p the bridge of the last routed ACK) for copy 11. `p` from a receipt only within 500 ms.
     * If no bridge says it sent it within 10 s, timed entries follow.
     */
    private suspend fun liveAckEntry(t: Tracker, n: Long, j: Int, form: app.libretag.proto.QuietMesh.Form, hold: Int, more: Boolean, x: String, reportAt: Long, keepAnchor: Boolean = false): Boolean {
        val ce = chainFor(t)?.cmd(LibreTag.epoch(n)) ?: return false
        val nowS = System.currentTimeMillis() / 1000
        val routedForm = form == app.libretag.proto.QuietMesh.Form.ROUTED
        // copy 10 goes out only after copy 0 got no answer: no bridge heard it zero-hop, so no receipt to wait for (0.11.2)
        val p = if (routedForm) listOfNotNull(t.routedBridge) + t.routedAlso else if (j == 10) emptyList() else bridges.receiptAuthors(x, RECEIPT_WAIT_MS).take(1)
        val tags = listOf(listOf("v", "3"), listOf("a", "1"), listOf("y", x), listOf("route", app.libretag.proto.QuietMesh.ackRoute(form))) +
            listOfNotNull(t.routedVia?.takeIf { routedForm }?.let { listOf("via", it) }) + p.map { listOf("p", it) } +
            listOf(listOf("expiration", (nowS + app.libretag.proto.QuietMesh.ACK_LIVE_TTL_S).toString()))
        val content = app.libretag.proto.QuietMesh.ackEntryContent(ce, n, 0, form, hold, more, keepAnchor)
        val ev = NostrEvent.sign(LibreTag.mailboxSk(ce, n), nowS, LibreTag.NOSTR_COMMAND_KIND, tags, content)
        val xa = LibreTag.bytesToHex(app.libretag.proto.QuietMesh.ackTag(ce, n, 0))
        // Record lastAck before publishCount() (.awaitAll() across relays): a fast bridge's kind 24244
        // "ack sent" note can arrive while slower relays are still finishing their OK, and must not be
        // overwritten with noteAt = null.
        val sentAt = System.currentTimeMillis()
        val pendingAck = app.libretag.data.AckRec(n, sentAt, hold, form.wire, "nostr", reportAt = reportAt, xa = xa, keepAnchor = keepAnchor, eventId = ev.id,
            tries = listOf(app.libretag.data.AckTry(x, form.wire, ev.id)), entryIds = listOf(ev.id))
        var prevAck: app.libretag.data.AckRec? = null
        store.updateTracker(t.id) { cur ->
            prevAck = cur.lastAck
            cur.copy(lastAck = app.libretag.data.QuietPlan.recordLiveAck(cur.lastAck, pendingAck))
        }
        keepKey(t, ACK_SEQ, ev, nowS + app.libretag.proto.QuietMesh.ACK_LIVE_TTL_S, nowS, n)
        val ok = relays.publishCount(ev.toJson(), app.libretag.nostr.RelayPool.ONCE)
        DiagLog.ev("ack", "tag" to t.id, "n" to n, "xa" to xa, "form" to form.wire, "timed" to false, "k" to 0, "path" to "nostr",
            "p" to p.firstOrNull()?.take(16), "hold" to hold, "more" to more, "keep_anchor" to keepAnchor, "report_age_ms" to System.currentTimeMillis() - reportAt,
            "id" to ev.id, "relays_ok" to ok)
        if (ok == 0) {
            var gotNote = false
            store.updateTracker(t.id) { cur ->
                val rolled = app.libretag.data.QuietPlan.rollbackLiveAck(cur.lastAck, pendingAck, prevAck)
                gotNote = rolled?.n == n && rolled.noteAt != null
                cur.copy(lastAck = rolled)
            }
            if (!gotNote) return false
        }
        // Sent -> Timed: no "ack sent" note within 10 s means no bridge transmitted it
        scope.launch {
            val waitMs = (sentAt + ACK_NOTE_WAIT_MS - System.currentTimeMillis()).coerceAtLeast(0L)
            if (waitMs > 0) delay(waitMs)
            val cur = store.get(t.id) ?: return@launch
            val a = cur.lastAck
            // a sibling entry has its own wait: only the newest attempt of n falls back, and only once (timedAcks)
            if (cur.lastN == n && a != null && a.n == n && a.path == "nostr" && a.noteAt == null && a.settledBy == null && (a.timed || a.eventId == ev.id))
                timedAcks(cur, n, form, hold, moreFor(cur), reportAt, "no_note")
        }
        return true
    }

    /**
     * Timed ACKs (PROTOCOL.md 4.3, R28): Pa(n, k) for the next slots on each grid, 2 for the near
     * form, 1 for the routed form, signed with sk of the anchor report, `at` t_k + 1, a `via` per
     * copy of the anchor, expiring at + 120 s; deleted once a newer report is in. Through the own
     * node as well when it heard the tag directly.
     */
    /** The timed ACK entries last published per tag, so a command queued after them can set MORE (PROTOCOL.md 3.3). */
    private data class TimedAckSet(val n: Long, val form: app.libretag.proto.QuietMesh.Form, val hold: Int, val more: Boolean,
                                   val reportAt: Long, val ids: Set<String>, val lastAtS: Long)
    private val timedAckSets = java.util.concurrent.ConcurrentHashMap<String, TimedAckSet>()

    /**
     * A command was queued after timed ACKs without MORE went out: a tag at a listen-only slot would close its
     * receiver right after the ACK and miss the command 300 ms behind it. The entries are deleted and published
     * again with MORE for the slots still ahead (the firmware also keeps the receiver on 1 s after such an ACK).
     */
    private suspend fun timedAcksWithMore(id: String) {
        val set = timedAckSets[id] ?: return
        val t = store.get(id) ?: return
        val nowS = System.currentTimeMillis() / 1000
        if (set.more || t.lastN != set.n || set.lastAtS <= nowS + 2) return
        timedAckSets.remove(id)
        val old = mailboxKeys.cancelIds(id, ACK_SEQ, set.ids)
        if (old.isNotEmpty()) publishDeletions(old)
        DiagLog.ev("ack", "tag" to id, "n" to set.n, "timed" to true, "republish" to "more", "deleted" to old.size)
        timedAcks(t, set.n, set.form, set.hold, true, set.reportAt, "cmd_queued")
    }

    private suspend fun timedAcks(t0: Tracker, n: Long, form: app.libretag.proto.QuietMesh.Form, hold: Int, more: Boolean, reportAt: Long, why: String) {
        val t = store.get(t0.id) ?: return
        if (t.lastN != n) return
        // one timed set per report (a sibling's relay refusal or its own no-note wait must not add a second)
        if (timedAckSets[t.id]?.n == n) { DiagLog.ev("ack", "tag" to t.id, "n" to n, "timed" to true, "skip" to "timed_already", "why" to why); return }
        val chain = chainFor(t) ?: return
        val ce = chain.cmd(LibreTag.epoch(n)) ?: return
        val now = System.currentTimeMillis()
        val slots = app.libretag.data.QuietPlan.timedAckSlots(Status.sendGrids(t, now), form, now)
        if (slots.isEmpty()) { DiagLog.ev("ack", "tag" to t.id, "n" to n, "timed" to true, "skip" to "no_grid", "why" to why); return }
        val nowS = now / 1000
        val ids = mutableSetOf<String>()
        var lastAtS = 0L
        for ((g, k) in slots) {
            val signN = g.signingN
            val ceA = chain.cmd(LibreTag.epoch(signN)) ?: continue
            val atS = app.libretag.proto.QuietMesh.slotSendAt(g.t0 / 1000, g.offsetsS[k - 1])
            val xa = LibreTag.bytesToHex(app.libretag.proto.QuietMesh.ackTag(ce, n, k))
            val vias = g.vias.ifEmpty { listOfNotNull(chain.view(LibreTag.epoch(signN))?.let { LibreTag.bytesToHex(LibreTag.reportTag(it, signN, LibreTag.J_HOME)) }) }
            if (vias.isEmpty()) continue
            val exp = atS + app.libretag.proto.QuietMesh.ACK_TIMED_TTL_S
            val tags = listOf(listOf("v", "3"), listOf("a", "1"), listOf("y", xa), listOf("route", app.libretag.proto.QuietMesh.ackRoute(form)),
                listOf("at", atS.toString())) + vias.map { listOf("via", it) } + listOf(listOf("expiration", exp.toString()))
            val ev = NostrEvent.sign(LibreTag.mailboxSk(ceA, signN), nowS, LibreTag.NOSTR_COMMAND_KIND, tags,
                app.libretag.proto.QuietMesh.ackEntryContent(ce, n, k, form, hold, more))
            keepKey(t, ACK_SEQ, ev, exp, nowS, signN)
            // the bridge on this phone sends it at `at` too when its node heard the tag directly (it is a local entry)
            if (form != app.libretag.proto.QuietMesh.Form.ROUTED) localAcks[ev.id] = app.libretag.data.AckRec(n, 0L, hold, "near", "node",
                timed = true, reportAt = reportAt, xa = xa)
            ids += ev.id
            lastAtS = maxOf(lastAtS, atS)
            val ok = relays.publishCount(ev.toJson())
            DiagLog.ev("ack", "tag" to t.id, "n" to n, "xa" to xa, "form" to form.wire, "timed" to true, "k" to k, "at" to atS, "grid" to g.n,
                "path" to "nostr", "hold" to hold, "more" to more, "report_age_ms" to now - reportAt, "why" to why, "id" to ev.id, "relays_ok" to ok)
            delay(PUBLISH_GAP_MS)
        }
        if (ids.isNotEmpty()) timedAckSets[t.id] = TimedAckSet(n, form, hold, more, reportAt, ids, lastAtS)
        if (!more && store.get(t.id)?.pending != null) timedAcksWithMore(t.id) // a command came in while they went out
        store.updateTracker(t.id) { cur ->
            cur.copy(lastAck = app.libretag.data.QuietPlan.recordTimedAck(cur.lastAck,
                app.libretag.data.AckRec(n, now, hold, form.wire, "nostr", timed = true, reportAt = reportAt), ids))
        }
    }

    // ---------------------------------------------------------------- clock against the relays (R17)

    /** recent (phone arrival - created_at) of live report events, ms; the smallest is network delay plus the offset */
    private val relaySamples = ArrayDeque<Long>()
    /** the phone's clock minus the bridges' (ms, the smallest sample); applied above 2 s */
    @Volatile var relayOffsetMs: Long = 0L
        private set

    private fun noteRelayClock(createdAtS: Long) {
        val d = System.currentTimeMillis() - createdAtS * 1000
        if (kotlin.math.abs(d) > 10 * 60_000L) return // a backlog event, not a live one
        synchronized(relaySamples) {
            relaySamples.addLast(d)
            while (relaySamples.size > 20) relaySamples.removeFirst()
            relayOffsetMs = relaySamples.min()
        }
    }

    // ---------------------------------------------------------------- DMs (PROTOCOL.md 5)

    /** Each relay's answer to a DM; [ok] = how many accepted it. */
    data class DmResult(val acks: List<app.libretag.nostr.RelayAck>) {
        val ok: Int get() = acks.count { it.ok }
        val failed: List<app.libretag.nostr.RelayAck> get() = acks.filter { !it.ok }
    }

    /**
     * A DM from the tag's own Nostr key, sent from the phone over the internet: to our relays and the
     * recipient's inbox relays (NIP-65 read / NIP-17 10050), one short connection each, answering
     * NIP-42 AUTH with the tag's dm key. When no relay took it, the pool keeps retrying in the background.
     */
    suspend fun sendDm(t: Tracker, toPubkey: ByteArray, text: String, expiresAfterS: Long? = null): DmResult {
        val keys = keysFor(t) ?: return DmResult(emptyList())
        val nowS = System.currentTimeMillis() / 1000
        val inbox = inboxRelays(LibreTag.bytesToHex(toPubkey))
        if (inbox.dm.isNotEmpty()) {
            // 0.8.0: NIP-17 gift wrap, only to the recipient's kind 10050 relays (NIP-17 "Publishing");
            // AUTH with the wrap's one-time key, so the relay doesn't learn the tag's key either
            val w = app.libretag.nostr.Nip17.dm(keys.dmSk, toPubkey, text, nowS, expiresAfterS?.let { nowS + it })
            val r = DmResult(app.libretag.nostr.DmPublish.publish(inbox.dm, w.wrap, w.wrapSk))
            DiagLog.i(TAG, "${t.name}: NIP-17 DM to ${inbox.dm.size} inbox relay(s), ok=${r.ok}" +
                r.failed.joinToString("") { "; ${it.host}: ${it.reason}" })
            if (r.ok > 0) return r
        }
        // no kind 10050 (the recipient's client may not read NIP-17), or no inbox relay took it: NIP-04 as before
        val ev = app.libretag.nostr.TagDm.event(keys.dmSk, toPubkey, text, nowS, expiresAfterS)
        val targets = app.libretag.nostr.InboxRelays.dmTargets(store.relays, inbox.all)
        val r = DmResult(app.libretag.nostr.DmPublish.publish(targets, ev, keys.dmSk))
        DiagLog.i(TAG, "${t.name}: NIP-04 DM to ${targets.size} relay(s), ok=${r.ok}" +
            r.failed.joinToString("") { "; ${it.host}: ${it.reason}" })
        if (r.ok == 0) scope.launch { relays.publish(ev.toJson()) }
        return r
    }

    /** The tag's kind 0 (a recognisable sender in Nostr clients), to the same relays as its DM. */
    private suspend fun publishTagProfile(t: Tracker, toPubkey: ByteArray) {
        val keys = keysFor(t) ?: return
        val ev = app.libretag.nostr.TagProfile.event(keys.dmSk, System.currentTimeMillis() / 1000)
        val targets = app.libretag.nostr.InboxRelays.dmTargets(store.relays, inboxRelays(LibreTag.bytesToHex(toPubkey)).all)
        val ok = app.libretag.nostr.DmPublish.publish(targets, ev, keys.dmSk).count { it.ok }
        DiagLog.i(TAG, "${t.name}: profile to ${targets.size} relay(s), ok=$ok")
    }

    /**
     * The welcome DM to the owner (and the tag's profile). Null when no owner npub is set.
     * [Tracker.welcomeSentAt] is set only when at least one relay accepted the DM.
     */
    suspend fun sendWelcome(t: Tracker): DmResult? {
        val owner = store.ownerNpub?.let { Bech32.pubkey(it) } ?: return null
        if (!app.libretag.data.Welcome.canSend(t)) return DmResult(emptyList())
        val profile = scope.async { runCatching { publishTagProfile(t, owner) } }
        val r = sendDm(t, owner, getString(R.string.dm_welcome, t.name))
        profile.await()
        store.updateTracker(t.id) { app.libretag.data.Welcome.afterSend(it, r.ok, System.currentTimeMillis()) }
        return r
    }

    /** [dm]: the NIP-17 inbox (kind 10050 only); [all]: 10050 and 10002 read relays, for NIP-04 and the profile */
    data class Inbox(val dm: List<String>, val all: List<String>)

    private val inboxCache = HashMap<String, Pair<Long, Inbox>>()

    /** The recipient's inbox relays, from kinds 10002 and 10050 on our relays, cached 6 h. */
    private suspend fun inboxRelays(pubkeyHex: String): Inbox {
        synchronized(inboxCache) {
            inboxCache[pubkeyHex]?.takeIf { System.currentTimeMillis() - it.first < app.libretag.nostr.InboxRelays.CACHE_MS }?.let { return it.second }
        }
        val events = relays.query(listOf(buildJsonObject {
            put("kinds", buildJsonArray { add(JsonPrimitive(app.libretag.nostr.InboxRelays.KIND_RELAY_LIST)); add(JsonPrimitive(app.libretag.nostr.InboxRelays.KIND_DM_RELAYS)) })
            put("authors", buildJsonArray { add(JsonPrimitive(pubkeyHex)) })
        }), 6_000).mapNotNull { NostrEvent.fromJson(it) }.filter { it.verify() }
        val found = events.ifEmpty {
            // the pool may be offline or its relays may not have the lists: ask once, plus an indexer
            app.libretag.nostr.RelayOnce.query(store.relays + INBOX_INDEXERS, listOf(buildJsonObject {
                put("kinds", buildJsonArray { add(JsonPrimitive(app.libretag.nostr.InboxRelays.KIND_RELAY_LIST)); add(JsonPrimitive(app.libretag.nostr.InboxRelays.KIND_DM_RELAYS)) })
                put("authors", buildJsonArray { add(JsonPrimitive(pubkeyHex)) })
            }), 6_000).events.filter { it.verify() }
        }
        val list = Inbox(app.libretag.nostr.InboxRelays.dmRelays(found, pubkeyHex), app.libretag.nostr.InboxRelays.parse(found, pubkeyHex))
        // an empty answer (offline) is not cached for long
        synchronized(inboxCache) { inboxCache[pubkeyHex] = (if (found.isEmpty()) System.currentTimeMillis() - app.libretag.nostr.InboxRelays.CACHE_MS + 600_000L else System.currentTimeMillis()) to list }
        return list
    }

    suspend fun sendOwnerDm(t: Tracker, text: String, expiresAfterS: Long? = null): DmResult? {
        val owner = store.ownerNpub?.let { Bech32.pubkey(it) } ?: return null
        return sendDm(t, owner, text, expiresAfterS)
    }

    fun nostrNpub(pubkeyHex: String): String? = LibreTag.hexToBytes(pubkeyHex)?.let { Bech32.npub(it) }

    fun trackerNpub(t: Tracker): String? = keysFor(t)?.let { Bech32.npub(NostrEvent.xonly(it.dmSk)) }

    // ---------------------------------------------------------------- alarms

    fun setGuard(id: String, on: Boolean) {
        store.updateTracker(id) { t -> if (on && t.lastFix != null) t.guardHere(System.currentTimeMillis()) else t.guardOff() }
        if (!on) cancel(id, KIND_ALARM)
    }

    /** "Guard the new spot" after a guard alarm: the spot moves to the newest fix, the alarm ends. */
    fun rearmGuard(id: String) {
        store.updateTracker(id) { it.guardHere(System.currentTimeMillis()) }
        cancel(id, KIND_ALARM)
    }

    /** Boots after a new report: the BOOT bit, else a restart the counter gap shows (tag-diagnosis 4.3). */
    private fun bootRecsAfter(cur: Tracker, pos: Position): List<app.libretag.data.BootRec> {
        if (cur.bootRecs.any { it.n == pos.n }) return cur.bootRecs
        val prev = app.libretag.data.CounterGaps.reports(cur).lastOrNull { it.n < pos.n }
        val rec = when {
            pos.boot -> app.libretag.data.BootRec(pos.receivedAt, pos.n, pos.bootCause, pos.bootResets)
            prev != null && app.libretag.data.CounterGaps.classify(cur, prev, pos).kind == app.libretag.data.CounterGaps.Kind.RESTART ->
                app.libretag.data.BootRec(pos.receivedAt, pos.n, inferred = true)
            else -> return cur.bootRecs
        }
        return (cur.bootRecs + rec).sortedBy { it.at }.takeLast(6)
    }

    /**
     * The phone's clock against a trusted time (4.6): a fix time or a relay event in the phone's
     * future by more than 2 min means the phone is behind. A sane sample clears it.
     */
    private fun noteClock(skewMs: Long) {
        val v = app.libretag.data.Diagnosis.clockSample(skewMs) ?: return
        if (clockSkewMs.value != v) { clockSkewMs.value = v; diagContextVersion.value++ }
    }

    /** "Tag is silent": past the expected report (next_in, or the interval; the heartbeat after QUIET) + 30 min. */
    private suspend fun watchSilence() {
        while (true) {
            delay(5 * 60_000L)
            checkSilence()
        }
    }

    /** the last status line logged per tag (field log `status`, on every change) */
    private val statusLogged = java.util.concurrent.ConcurrentHashMap<String, String>()

    fun checkSilence() {
        val now = System.currentTimeMillis()
        store.lastSilenceCheck = now
        for (t in store.trackers.value) {
            val s = Status.of(t, now)
            val link = app.libretag.data.QuietPlan.link(t)
            val deadline = Status.silentAt(t, now)
            val key = "${s.kind}|$link|${deadline?.div(60_000)}|${t.anchor.known}"
            if (statusLogged.put(t.id, key) != key) DiagLog.ev("status", "tag" to t.id, "state" to s.kind.name,
                "link" to link.name.lowercase(), "deadline" to deadline, "schedule_known" to t.anchor.known, "missed" to s.missed)
            // overdue (also in Lost, which outranks Silent in the status) or never heard: maybe past the window
            val overdue = Status.nextAt(t, now)?.let { now > it + Status.SILENT_MARGIN_MS } ?: (t.lastN < 0 && now - t.createdAt > 3600_000L)
            if (overdue) maybeResync(t, now)
            val c = diagContext(t, now)
            val d = app.libretag.data.Diagnosis.of(t, s, c, now)
            // 0.12: receipts for the counters the app has not seen (4.4)
            if (overdue) maybeAskAhead(t, now)
            // 0.14.0 (R13): before "silent", is the bridge that heard it offline?
            if (overdue || Status.of(t, now).missed > 0) maybeCheckBridges(t, now)
            // "Car keeps restarting": once per episode, also while it reports
            app.libretag.data.SilentNotify.restartNotice(t, now)?.let { start ->
                store.updateTracker(t.id) { it.copy(restartNotified = start) }
                if (t.alerts.silent) notify(t.id, KIND_RESTART, getString(R.string.notif_restart_title, t.name), getString(R.string.notif_restart_text))
            }
            if (app.libretag.data.SilentNotify.updateNotice(t, d, now)) {
                store.updateTracker(t.id) { it.copy(dfuNotified = true) }
                if (t.alerts.silent) notify(t.id, KIND_SILENT, getString(R.string.notif_update_title, t.name), getString(R.string.notif_update_text))
            }
            val last = t.last ?: continue
            when (app.libretag.data.SilentNotify.decide(t.silentAlerted, t.alerts.silent, s, d,
                due = app.libretag.data.SilentNotify.dueAt(t, now)?.let { now >= it } == true)) {
                app.libretag.data.SilentNotify.Out.POST -> {
                    store.updateTracker(t.id) { it.copy(silentAlerted = true) }
                    val title = getString(R.string.notif_silent_title, t.name, Format.duration(this, s.silentForMs))
                    val ps = posSummary(t, t.lastFix ?: last)
                    val text = if (d == null || d.cause == app.libretag.data.Diagnosis.Cause.UNKNOWN) {
                        getString(R.string.notif_silent_text, Format.every(this, s.intervalS ?: (t.reportPeriodMin * 60)), ps)
                    } else {
                        val rawCause = app.libretag.ui.DiagText.row(this, t, s, d, now)
                        val cause = if (d.cause in setOf(
                                app.libretag.data.Diagnosis.Cause.OUT_OF_RANGE,
                                app.libretag.data.Diagnosis.Cause.MAYBE_WITH_YOU,
                                app.libretag.data.Diagnosis.Cause.MAYBE_QUIET_PLACE) && " · " in rawCause) {
                            rawCause.substringAfter(" · ").replaceFirstChar { it.uppercaseChar() }
                        } else rawCause
                        getString(R.string.notif_silent_cause, cause, ps)
                    }
                    // silence is ordinary, so it makes no sound; a guarded tag's silence is an alert
                    notify(t.id, KIND_SILENT, title, text, channel = if (t.guarding) CH_ALERT else CH_SILENT, alarm = t.guarding)
                }
                app.libretag.data.SilentNotify.Out.CANCEL -> {
                    store.updateTracker(t.id) { it.copy(silentAlerted = false) }
                    cancel(t.id, KIND_SILENT)
                }
                app.libretag.data.SilentNotify.Out.HOLD, app.libretag.data.SilentNotify.Out.NONE -> {}
            }
        }
        // a guarded tag and the phone can't receive: say so once per blind stretch
        val list = store.trackers.value
        list.firstOrNull()?.let { first ->
            val c = diagContext(first, now)
            if (app.libretag.data.SilentNotify.blindNotice(list, c, now, prefs.blindNotifiedFor)) {
                prefs.blindNotifiedFor = c.blindFrom ?: 0
                notify("app", KIND_BLIND, getString(R.string.notif_blind_title), getString(R.string.notif_blind_text),
                    channel = CH_ALERT, alarm = false)
            }
        }
    }

    private val bridgeCheckAt = java.util.concurrent.ConcurrentHashMap<String, Long>()

    /**
     * R13: the bridges that heard the tag's last reports, with their newest announcements: when all
     * of them are offline (announcement older than 2 h, or radio down), the diagnosis says "the
     * bridge that hears it is offline" instead of an alarm. Asked at most every 15 minutes.
     */
    private fun maybeCheckBridges(t: Tracker, now: Long) {
        if (now - (bridgeCheckAt[t.id] ?: 0L) < BRIDGE_CHECK_MS || relays.connected.value.first == 0) return
        if (t.last?.via != "nostr" && t.last?.alsoVia != "nostr") return
        bridgeCheckAt[t.id] = now
        scope.launch {
            val chain = chainFor(t) ?: return@launch
            val ys = app.libretag.nostr.BridgeTargets.recentYs(t.lastN, null, { n, j ->
                chain.view(LibreTag.epoch(n))?.let { LibreTag.bytesToHex(LibreTag.reportTag(it, n, j)) } }, count = 3).keys
            val anns = runCatching { bridges.hearers(ys) }.getOrDefault(emptyList())
            val nowS = System.currentTimeMillis() / 1000
            val down = anns.mapNotNull { a -> a.offlineSince(nowS)?.let { a to it } }
            val seen = if (anns.isNotEmpty() && down.size == anns.size) down.maxBy { it.second }.let { (a, since) ->
                app.libretag.data.BridgeDownSeen(since * 1000, a.name, a.radioUp == false, now) } else null
            DiagLog.ev("bridge_check", "tag" to t.id, "bridges" to anns.size, "offline" to down.size, "since" to seen?.sinceMs)
            val cur = bridgeDown.value
            if (seen != null) bridgeDown.value = cur + (t.id to seen) else if (t.id in cur) bridgeDown.value = cur - t.id
            diagContextVersion.value++
            if (seen != null) DiagLog.ev("notify", "tag" to t.id, "kind" to "bridge_offline", "value" to seen.sinceMs, "shown" to "diagnosis")
        }
    }

    /**
     * "Car left Home at 22:01" / "Car arrived at Home at 18:40" on the Places channel: information
     * at default importance, never an alarm. [place] may be [WifiZoneTransit.UNNAMED].
     */
    private fun notifyPlace(t: Tracker, place: String, leave: Boolean, atMs: Long, pos: Position) {
        val at = Format.at(this, atMs)
        val title = if (place == app.libretag.data.WifiZoneTransit.UNNAMED)
            getString(if (leave) R.string.notif_left_wifi else R.string.notif_arrived_wifi, t.name, at)
        else getString(if (leave) R.string.notif_left else R.string.notif_arrived, t.name, place, at)
        // leaving and arriving replace each other: one place notification per tag
        val ps = posSummary(t, pos)
        val ns = nextSummary(t)
        notify(t.id, KIND_PLACE, title, if (ns.isNotEmpty()) getString(R.string.notif_place_text, ps, ns) else ps, channel = CH_PLACES, alarm = false)
    }

    private fun notify(id: String, kind: Int, title: String, text: String, channel: String = CH_ALERT, onlyOnce: Boolean = false, alarm: Boolean = true) {
        DiagLog.ev("notify", "tag" to id, "kind" to kind, "channel" to channel, "alarm" to alarm)
        noteNotify(id) // MORE for 30 s: the owner may answer with a command

        val intent = Intent(this, MainActivity::class.java).putExtra(MainActivity.EXTRA_TAG, id)
            .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)
        val pi = PendingIntent.getActivity(this, (id + kind).hashCode(), intent,
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val n = NotificationCompat.Builder(this, channel)
            .setSmallIcon(R.drawable.ic_notify)
            .setContentTitle(title)
            .setContentText(text)
            .setStyle(NotificationCompat.BigTextStyle().bigText(text))
            .setPriority(if (alarm) NotificationCompat.PRIORITY_HIGH else NotificationCompat.PRIORITY_DEFAULT)
            .setCategory(if (alarm) NotificationCompat.CATEGORY_ALARM else NotificationCompat.CATEGORY_STATUS)
            .setDefaults(NotificationCompat.DEFAULT_ALL)
            .setOnlyAlertOnce(onlyOnce)
            .setContentIntent(pi)
            .setAutoCancel(true)
            .build()
        try {
            NotificationManagerCompat.from(this).notify((id + kind).hashCode(), n)
        } catch (e: SecurityException) {
            DiagLog.w(TAG, "notification permission missing")
        }
    }

    /** The tag answered the wake advert while no screen that connects is open. */
    fun notifyBleListening(t: Tracker) {
        notify(t.id, KIND_BLE_WAKE, getString(R.string.blecon_wake_notif_title, t.name), getString(R.string.blecon_wake_notif_text),
            onlyOnce = true, alarm = false)
    }

    fun cancelBleListening(id: String) = runCatching { cancel(id, KIND_BLE_WAKE) }

    private fun cancel(id: String, kind: Int) = NotificationManagerCompat.from(this).cancel((id + kind).hashCode())

    /** Notification preview from Settings (sample text, no real tag). */
    fun previewNotification() {
        notify("preview", KIND_BATT, getString(R.string.notif_battery_title, "Keys"), getString(R.string.notif_preview_text))
    }

    // ---------------------------------------------------------------- tags

    private var removed: Pair<Tracker, Int>? = null
    /** tags removed since the app started: the deletions of their mailbox entries are signed with their keys */
    private val gone = java.util.concurrent.ConcurrentHashMap<String, Tracker>()

    /**
     * The app forgets the tag. A command still on its way is cancelled first: nobody would see its result, and a bridge
     * would go on sending it.
     */
    fun removeTag(id: String) {
        val list = store.trackers.value
        val i = list.indexOfFirst { it.id == id }
        if (i < 0) return
        removed = list[i] to i
        gone[id] = list[i]
        cancelCommand(id)
        store.remove(id)
        forgetWindow(id)
        anchorBook.forget(id)
        for (k in TAG_KINDS) cancel(id, k)
    }

    /** The removed tag comes back; a command that had not been sent yet goes out again. */
    fun undoRemove(): Boolean {
        val (t, i) = removed ?: return false
        removed = null
        gone.remove(t.id)
        val p = t.pending
        store.restore(t.copy(pending = null, ended = app.libretag.data.QuietPlan.endCommand(t.ended, p, "cancelled", System.currentTimeMillis())), i)
        val kind = p?.takeIf { it.sentAt == null }?.let { CommandKind.of(it.kind) }
        val body = p?.let { LibreTag.hexToBytes(it.body) }?.let { Command.decode(it) }
        if (kind != null && body != null) queueBuilt(t.id, kind, blind = false) { seq -> body.copy(seq = seq) }
        return true
    }

    /**
     * The tag has the new K0 [keyHex] ([Tracker.rekeyed]). The mailbox entries of a waiting command are sealed and signed
     * with the old key, which only the caller's state before the change still has, so their deletions go out with it.
     */
    fun rekeyed(id: String, keyHex: String) {
        val old = store.get(id) ?: return
        store.updateTracker(id) { it.rekeyed(keyHex) }
        forgetWindow(id)
        anchorBook.forget(id)
        timedAckSets.remove(id)
        earlyAckNotes.keys.removeIf { it.startsWith("$id:") }
        dropReceipt(id)
        cancel(id, KIND_SILENT)
        val p = old.pending ?: return
        DiagLog.ev("cmd_ended", "tag" to id, "seq" to p.seq, "why" to "new_key", "tries" to p.tries)
        scope.launch {
            val keys = mailboxKeys.cancel(id, p.seq)
            publishDeletions(keys, signer = old)
            // the new key can't delete what is left; the tag can't read it either
            mailboxKeys.remove(id, p.seq)
        }
    }

    companion object {
        const val TAG = "LibreTag"
        /** relay-list indexers asked when our relays have no inbox list for a DM recipient */
        val INBOX_INDEXERS = listOf("wss://purplepag.es")
        const val CH_SERVICE = "service"
        /** the bridge stays on this long after the node session dropped */
        const val BRIDGE_GRACE_MS = 15 * 60_000L
        /** the own node's near ACK goes after 100 to 600 ms; past this the app falls back to timed entries */
        const val NODE_ACK_WAIT_MS = 4_000L
        /** a replacement for a tag on 0.11.x waits this long at most for the old command's deletions (PROTOCOL.md 3) */
        const val OLD_TAG_DELETION_WAIT_MS = 15_000L
        const val CH_ALERT = "alerts"
        /** a tag not heard for [app.libretag.data.AlertPrefs.silentAfterH]: no sound */
        const val CH_SILENT = "silent"
        const val CH_LOST = "lost"
        /** 0.9: a tag left or arrived at a place (per-place choice, Tracker.notifies) */
        const val CH_PLACES = "places"
        const val KIND_BATT = 1
        const val KIND_ALARM = 2
        const val KIND_SILENT = 3
        const val KIND_LOST = 4
        /** 0.9: left / arrived at a place (its own notification id, so a guard alarm is never replaced) */
        const val KIND_PLACE = 5
        /** 0.12: "keeps restarting" (once per episode) and "can't receive reports" (blind with a guarded tag) */
        const val KIND_RESTART = 6
        const val KIND_BLIND = 7
        /** 0.13.1: the tag answered the wake advert, tap to connect */
        const val KIND_BLE_WAKE = 8
        /** 0.14.0: Lost or Track ended; a command did not reach the tag */
        const val KIND_MODE_END = 9
        const val KIND_NOT_DELIVERED = 10
        /** the notifications that belong to one tag */
        val TAG_KINDS = listOf(KIND_BATT, KIND_ALARM, KIND_SILENT, KIND_LOST, KIND_PLACE, KIND_RESTART, KIND_BLE_WAKE, KIND_MODE_END, KIND_NOT_DELIVERED)
        /** the tracker raises LOW_BATT itself; this is the app's own threshold for older reports */
        const val LOW_BATT_PCT = 20
        /** the first firmware that seals LT3 reports (PROTOCOL.md 2) */
        const val REPORT_LT3_FIRMWARE = "0.11.0"
        /** the oldest tracker firmware the app works with (LT3); older shows "update the firmware" */
        const val MIN_FIRMWARE = "0.11.0"
        const val LOW_BATT_RESET_PCT = 40
        /** the tracker listens 60 s after a report; leave margin for the flood back */
        const val CMD_FRESH_MS = 40_000L
        /** timed mailbox entries for at most this many slots per grid (a bridge keeps 12 per via) */
        const val MAILBOX_CHECKS = 12
        const val CHECK_IDLE_POLL_MS = 60_000L
        /** own-node slot sends: retried every 3 s until t_k + 20 s (R9) */
        const val SLOT_RETRY_MS = 3_000L
        const val SLOT_RETRY_UNTIL_MS = 20_000L
        /** R11: frames in the first 20 s after the node connected are approximate */
        const val NODE_QUEUED_MS = 20_000L
        /** how far back a queued frame may lie when the app never saw the node go down */
        const val NODE_QUEUED_GUESS_MS = 3600_000L
        /** MailboxKeys seq of ACK entries (commands use 1..255) */
        const val ACK_SEQ = 0
        /** the ACK first, the command 300 ms later (PROTOCOL.md 4.3) */
        const val ACK_BEFORE_CMD_MS = 300L
        /** a receipt names the bridge of a live ACK only within 500 ms (4.3) */
        const val RECEIPT_WAIT_MS = 500L
        /** no "ack sent" note within 10 s: timed ACKs follow */
        const val ACK_NOTE_WAIT_MS = 10_000L
        /** between events of one publish run (P9) */
        const val PUBLISH_GAP_MS = 150L
        /** the clock offset against the relays is applied above this (R17) */
        const val CLOCK_APPLY_MS = 2_000L
        const val COMMAND_LOOP_MS = 30_000L
        const val DOZE_GAP_MS = 90_000L
        /** blind Lost: at most 3 tries (PROTOCOL.md 4.3) */
        const val BLIND_TRIES = 3
        const val BRIDGE_CHECK_MS = 15 * 60_000L
        const val CHECK_SLOT_TTL_S = 600L
        /** bridge claims older than this are not news (bridges ignore them after 30 s) */
        const val CLAIM_MAX_AGE_S = 120L
        const val GUARD_M = 300.0
        /** leaving a zone counts only this far outside its edge (a bad first fix after waking) */
        const val ZONE_HYST_M = 50
        const val MAX_ESTIMATES_PER_RUN = 60
        /** reports of a newly added tag are looked for this far back (relays keep them 14 days) */
        const val FIRST_SYNC_S = 14 * 86400L
        /** the fetch-all live subscription is renewed, and the backlog fetched, this often */
        const val SYNC_EVERY_MS = 30 * 60_000L
        /** tags per window REQ */
        const val WINDOW_CHUNK = 256
        const val UNMATCHED_MAX = 20_000
        const val RESYNC_EVERY_MS = 6 * 3600_000L
        /** a fix the tag kept while quiet (history j = 3), never sent */
        const val VIA_USB_QUIET = "usb-quiet"
        /** receipts ahead: how often a late tag's relays are asked (detail open / otherwise) */
        const val AHEAD_DETAIL_MS = 15 * 60_000L
        const val AHEAD_EVERY_MS = 3600_000L
        lateinit var instance: LibreTagApp
            private set
    }
}
