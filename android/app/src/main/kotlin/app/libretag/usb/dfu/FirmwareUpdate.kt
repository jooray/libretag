package app.libretag.usb.dfu

import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.hardware.usb.UsbDevice
import android.hardware.usb.UsbManager
import android.os.Build
import androidx.core.content.ContextCompat
import app.libretag.BuildConfig
import app.libretag.usb.ConsoleParsers
import app.libretag.usb.Via
import app.libretag.DiagLog
import app.libretag.LibreTagApp
import app.libretag.data.Tracker
import app.libretag.usb.UsbFind
import app.libretag.usb.UsbSerial
import app.libretag.usb.esp.EspLoader
import app.libretag.usb.UsbState
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import kotlin.coroutines.resume

/**
 * The firmware packages bundled in the APK, one per board, pinned by SHA-256 at build time (no
 * downloads). BuildConfig.FIRMWARE_DFU_PACKAGES is "board:sha256:version;board:sha256:version".
 */
object BundledFirmware {
    private class Entry(val board: String, val sha256: String, val version: String)

    private val entries: List<Entry> = BuildConfig.FIRMWARE_DFU_PACKAGES.split(';').filter { it.isNotBlank() }
        .mapNotNull { e -> e.split(':').takeIf { it.size == 3 }?.let { Entry(it[0], it[1], it[2]) } }

    fun assetFor(board: String) = "firmware/tracker-dfu-$board.zip"

    val available: Boolean get() = entries.isNotEmpty() || BuildConfig.FIRMWARE_ESP_IMAGES.isNotBlank()
    /** The lowest version this app ships, for a tag whose board is not known: boards can ship different versions. */
    val version: String? get() = lowest((entries + espEntries).map { it.version })

    internal fun lowest(versions: List<String>): String? =
        versions.reduceOrNull { a, b -> if (ConsoleParsers.isOlder(b, a)) b else a }

    /** ESP32 boards (Heltec): a merged flash image for the ROM loader, "board:sha256:version;…". */
    private val espEntries: List<Entry> = BuildConfig.FIRMWARE_ESP_IMAGES.split(';').filter { it.isNotBlank() }
        .mapNotNull { e -> e.split(':').takeIf { it.size == 3 }?.let { Entry(it[0], it[1], it[2]) } }

    fun isEsp(board: String?): Boolean = board != null && espEntries.any { it.board == board }

    fun availableFor(board: String?): Boolean = board != null && (entries.any { it.board == board } || isEsp(board))
    fun versionFor(board: String?): String? = (entries + espEntries).firstOrNull { it.board == board }?.version
    /** What a tag on [board] can be updated to: its bundled package, else the source's version (computer guide). */
    fun latestFor(board: String?): String =
        (if (board == null) version else versionFor(board)) ?: BuildConfig.FIRMWARE_LATEST

    /** Flash size of an ESP32 board, for the ROM loader's SPI parameters. */
    fun espFlashBytes(board: String): Int = when (board) {
        "heltec_wifi_lora32_v3" -> 8 * 1024 * 1024
        else -> 4 * 1024 * 1024
    }

    /** The ESP32 image and its version, checked against the SHA-256 pinned at build time. */
    fun loadEsp(ctx: Context, board: String): Pair<ByteArray, String> {
        val e = espEntries.firstOrNull { it.board == board } ?: throw DfuPackageException("this build carries no firmware for $board")
        val bin = ctx.assets.open("firmware/tracker-esp-$board.bin").use { it.readBytes() }
        if (!DfuPackage.sha256Hex(bin).equals(e.sha256, ignoreCase = true))
            throw DfuPackageException("bundled firmware does not match its pinned SHA-256")
        return bin to e.version
    }

    /** 0.18.1: the standalone bridge image per ESP32 board, "board:sha256:version;…" like the tag's. */
    private val bridgeEntries: List<Entry> = BuildConfig.FIRMWARE_BRIDGE_IMAGES.split(';').filter { it.isNotBlank() }
        .mapNotNull { e -> e.split(':').takeIf { it.size == 3 }?.let { Entry(it[0], it[1], it[2]) } }

    fun bridgeFor(board: String?): Boolean = board != null && bridgeEntries.any { it.board == board }
    fun bridgeVersion(board: String?): String? = bridgeEntries.firstOrNull { it.board == board }?.version

    /** The bridge image and its version, checked against the SHA-256 pinned at build time. */
    fun loadBridge(ctx: Context, board: String): Pair<ByteArray, String> {
        val e = bridgeEntries.firstOrNull { it.board == board } ?: throw DfuPackageException("this build carries no bridge firmware for $board")
        val bin = ctx.assets.open("firmware/bridge-esp-$board.bin").use { it.readBytes() }
        if (!DfuPackage.sha256Hex(bin).equals(e.sha256, ignoreCase = true))
            throw DfuPackageException("bundled bridge firmware does not match its pinned SHA-256")
        return bin to e.version
    }

    fun load(ctx: Context, board: String): DfuPackage {
        val e = entries.firstOrNull { it.board == board } ?: throw DfuPackageException("this build carries no firmware for $board")
        val zip = ctx.assets.open(assetFor(board)).use { it.readBytes() }
        if (!DfuPackage.sha256Hex(zip).equals(e.sha256, ignoreCase = true))
            throw DfuPackageException("bundled firmware does not match its pinned SHA-256")
        val p = DfuPackage.parse(zip)
        if (p.board != board) throw DfuPackageException("bundled package is for ${p.board}, not $board")
        if (p.version != e.version) throw DfuPackageException("bundled firmware version mismatch")
        return p
    }
}

enum class DfuFail {
    /** no package in this build, or it failed its checks */
    NO_FIRMWARE,
    /** no tag of ours on the cable */
    NOT_CONNECTED,
    /** the console would not unlock or refused `dfu` */
    LOCKED,
    /** the tag did not come back as its bootloader */
    NO_BOOTLOADER,
    /** the USB permission was refused or not answered */
    PERMISSION,
    /** the transfer stopped; the tag stays in its bootloader */
    TRANSFER,
    /** after the transfer the firmware did not come back on the cable */
    NO_RETURN,
    /** it came back, but with another version than the one sent */
    WRONG_VERSION,
}

sealed interface DfuStep {
    data object Idle : DfuStep
    data object Rebooting : DfuStep
    data object WaitingBootloader : DfuStep
    data class Permission(val bootloader: Boolean) : DfuStep
    data object Erasing : DfuStep
    data class Sending(val sent: Int, val total: Int) : DfuStep
    data object Finishing : DfuStep
    data object Restarting : DfuStep
    data object Reading : DfuStep
    /** [paired]: the tag unlocked with our key again (its keys survived); null when it was not paired */
    data class Done(val version: String, val paired: Boolean?) : DfuStep
    data class Failed(val why: DfuFail, val detail: String? = null) : DfuStep
}

/**
 * Firmware update over the USB cable: unlock → `dfu serial` → the bootloader enumerates (USB
 * permission again) → serial DFU ([SerialDfu]) → the tag restarts → read `version`, unlock.
 * Runs in the app's scope so that it survives the screen; one at a time.
 */
object FirmwareUpdate {
    private const val TAG = "FirmwareUpdate"
    private const val ACTION_PERMISSION = "app.libretag.DFU_USB_PERMISSION"
    private const val BOOTLOADER_WAIT_MS = 20_000L
    private const val RETURN_WAIT_MS = 45_000L
    private const val PERMISSION_WAIT_MS = 120_000L

    private val _state = MutableStateFlow<DfuStep>(DfuStep.Idle)
    val state: StateFlow<DfuStep> = _state
    private var job: Job? = null

    /** While true, the screens' USB helpers leave the cable alone. */
    @Volatile var active = false
        private set

    private val app get() = LibreTagApp.instance

    fun reset() { if (!active) _state.value = DfuStep.Idle }

    /** The board the owner picked for a board with other firmware (MeshCore, ZephCore, Meshtastic); kept for a retry from the bootloader. */
    @Volatile private var foreignBoard: String? = null

    /**
     * Install LibreTag on a board running other firmware: the 1200 baud touch takes it to its bootloader,
     * then the usual transfer. [board] is the owner's pick; a bootloader that names its board wins.
     */
    fun startForeign(ctx: Context, board: String) {
        if (active) return
        foreignBoard = board
        bridgeMode = false
        start(ctx, fromBootloader = false, foreign = true)
    }

    /** 0.18.1: the next ESP flow writes the bridge image, not the tag's. */
    @Volatile var bridgeMode = false
        private set

    /**
     * Install (or update) the standalone bridge on a Heltec on its CP2102: from other firmware, from
     * LibreTag tag firmware or from an older bridge. Whatever the image does not reach stays; a tag's
     * keys simply go unused.
     */
    fun startBridge(ctx: Context, board: String) {
        if (active) return
        foreignBoard = board
        bridgeMode = true
        start(ctx, fromBootloader = false, foreign = true)
    }

    /** A tag in its bootloader on the cable now (double-tap reset, or an update that stopped). */
    fun bootloaderOnCable(ctx: Context): UsbDevice? =
        ctx.getSystemService(UsbManager::class.java)?.deviceList?.values?.firstOrNull { isBootloader(it) }

    fun isBootloader(d: UsbDevice): Boolean =
        DfuDevices.isBootloader(d.vendorId, d.productId, runCatching { d.productName }.getOrNull())

    /** [fromBootloader]: the tag is already in its bootloader, skip the console part. */
    fun start(ctx: Context, fromBootloader: Boolean) {
        // an update of a LibreTag tag forgets an earlier pick; going on from the bootloader keeps it
        if (!fromBootloader) foreignBoard = null
        bridgeMode = false
        start(ctx, fromBootloader, foreign = false)
    }

    private fun start(ctx: Context, fromBootloader: Boolean, foreign: Boolean) {
        if (active) return
        val c = ctx.applicationContext
        launchRun { flow(c, fromBootloader, foreign) }
    }

    private fun launchRun(work: suspend (UsbManager) -> Unit) {
        active = true
        job = app.scope.launch {
            try {
                run(work)
            } catch (e: CancellationException) {
                _state.value = DfuStep.Idle
            } catch (e: Exception) {
                DiagLog.w(TAG, "update: ${e.message}")
                _state.value = DfuStep.Failed(DfuFail.TRANSFER, e.message)
            } finally {
                active = false
            }
        }
    }

    /** An ESP32 update that started and did not finish: which board and image, for which tag. */
    data class EspStopped(val board: String, val tagId: String?, val fresh: Boolean, val bridge: Boolean)

    @Volatile private var espLast: EspStopped? = null

    /**
     * An ESP32 board whose update stopped can't say what it is (the image on it may be half written), and its CP2102 looks
     * the same in every state. [last]: the update this process started; after a restart of the app, the tag that is still
     * marked as being updated ([Tracker.dfuStartedAt]) and has sent nothing since.
     */
    fun espStoppedOf(last: EspStopped?, trackers: List<Tracker>, isEsp: (String?) -> Boolean): EspStopped? =
        last ?: trackers.filter { t -> t.dfuStartedAt?.let { it > (t.last?.receivedAt ?: 0) } == true && isEsp(t.board) }.maxByOrNull { it.dfuStartedAt!! }
            ?.let { EspStopped(it.board!!, it.id, fresh = false, bridge = false) }

    /** The stopped ESP32 update that can go on now: its board is on the cable and does not answer as a tag or a bridge. */
    fun espStopped(ctx: Context): EspStopped? {
        if (active || app.usb.connected?.version != null) return null
        if (ctx.getSystemService(UsbManager::class.java)?.deviceList?.values?.none { UsbSerial.isCp210x(it) } != false) return null
        return espStoppedOf(espLast, app.store.trackers.value, BundledFirmware::isEsp)
    }

    /** Write the image of [s] again, from the start: the ROM loader answers whatever is in the flash. */
    fun resumeEsp(ctx: Context, s: EspStopped) {
        if (active) return
        foreignBoard = s.board.takeIf { s.fresh }
        bridgeMode = s.bridge
        launchRun { usbFlow -> espFlow(ctx.applicationContext, usbFlow, s.board, s.fresh, s.bridge, s.tagId) }
    }

    /** Only before the transfer starts: the screen offers it while waiting. */
    fun cancel() { job?.cancel() }

    private class Stop(val step: DfuStep.Failed) : Exception(step.detail)

    private fun fail(why: DfuFail, detail: String? = null): Nothing = throw Stop(DfuStep.Failed(why, detail))

    private suspend fun run(work: suspend (UsbManager) -> Unit) {
        try {
            work(app.getSystemService(UsbManager::class.java) ?: fail(DfuFail.NOT_CONNECTED))
        } catch (s: Stop) {
            DiagLog.w(TAG, "update failed: ${s.step.why} ${s.step.detail ?: ""}")
            _state.value = s.step
        }
    }

    private suspend fun flow(ctx: Context, fromBootloader: Boolean, foreign: Boolean) {
        val usb = ctx.getSystemService(UsbManager::class.java) ?: fail(DfuFail.NOT_CONNECTED)
        // which build: the bootloader on the cable says (X1, Wio), else the tag's own `version` line
        val board = (if (fromBootloader) bootloaderOnCable(ctx)?.let { DfuDevices.boardOf(it.vendorId, it.productId, runCatching { it.productName }.getOrNull()) } else null)
            ?: (if (!foreign) app.usb.connected?.board else null)
            ?: foreignBoard
            ?: fail(DfuFail.NO_FIRMWARE, "unknown board")
        if (bridgeMode) return espFlow(ctx, usb, board, fresh = true, bridge = true)
        if (BundledFirmware.isEsp(board)) return espFlow(ctx, usb, board, fresh = foreign || foreignBoard != null)
        val pkg = try { withContext(Dispatchers.IO) { BundledFirmware.load(ctx, board) } } catch (e: Exception) { fail(DfuFail.NO_FIRMWARE, e.message) }
        DiagLog.i(TAG, "update to ${pkg.version} (${pkg.image.size} B, sha256 ${pkg.imageSha256.take(16)}…), from bootloader: $fromBootloader")
        val fresh = foreign || foreignBoard != null // a board with other firmware belongs to no tag yet
        val tagId = if (fresh) null else app.usb.connected?.tagId
        // 0.12: the diagnosis links a silent tag to an update that did not finish (UPDATE_UNFINISHED)
        val started = System.currentTimeMillis()
        (tagId ?: if (fresh) null else app.cableTagId())?.let { id -> app.store.updateTracker(id) { it.copy(dfuStartedAt = started, dfuNotified = false) } }

        if (foreign && !fromBootloader) {
            _state.value = DfuStep.Rebooting
            val dev = usb.deviceList.values.firstOrNull { UsbSerial.isCdc(it) && !UsbSerial.isCp210x(it) && !isBootloader(it) }
                ?: fail(DfuFail.NOT_CONNECTED)
            app.usb.disconnected()
            withContext(Dispatchers.IO) {
                val port = try { UsbSerial.open(usb, dev) } catch (e: Exception) { fail(DfuFail.NOT_CONNECTED, e.message) }
                try { port.touch1200() } finally { runCatching { port.close() } }
            }
            DiagLog.i(TAG, "1200 baud touch on %04x:%04x %s".format(dev.vendorId, dev.productId, runCatching { dev.productName }.getOrNull() ?: ""))
        } else if (!fromBootloader) {
            val tag = app.usb.connected?.takeIf { it.via == Via.USB } ?: fail(DfuFail.NOT_CONNECTED) // never over Bluetooth
            if (tag.find != UsbFind.MINE && tag.find != UsbFind.NEW) fail(DfuFail.LOCKED, tag.find.name)
            _state.value = DfuStep.Rebooting
            val keys = tag.tagId?.let { app.store.get(it) }?.let { app.consoleFor(it) }
            val reply = app.usb.session { c ->
                // the unlock lasts a while only: unlock again right before the command
                if (c.status().locked && (keys == null || !c.unlock(keys.usbKey))) return@session listOf("ERR locked")
                c.port().write("dfu serial\r".toByteArray())
                var r = c.collect(2500, 300) { it.startsWith("dfu:") || it.startsWith("ERR") }
                if (r.any { it.startsWith("ERR unknown") || it.startsWith("usage") }) {
                    // older firmware: plain `dfu` (UF2 mode, which takes serial DFU too)
                    c.port().write("dfu\r".toByteArray())
                    r = c.collect(2500, 300) { it.startsWith("dfu:") || it.startsWith("ERR") }
                }
                r
            } ?: emptyList()
            DiagLog.i(TAG, "dfu: ${reply.filter { it.startsWith("dfu") || it.startsWith("ERR") }}")
            reply.firstOrNull { it.startsWith("ERR") }?.let { fail(DfuFail.LOCKED, it) }
            app.usb.disconnected()
        }

        _state.value = DfuStep.WaitingBootloader
        val boot = waitFor(usb, BOOTLOADER_WAIT_MS) { isBootloader(it) } ?: fail(DfuFail.NO_BOOTLOADER)
        DiagLog.i(TAG, "bootloader %04x:%04x %s".format(boot.vendorId, boot.productId, runCatching { boot.productName }.getOrNull() ?: ""))
        _state.value = DfuStep.Permission(bootloader = true)
        if (!permission(ctx, usb, boot)) fail(DfuFail.PERMISSION)

        _state.value = DfuStep.Erasing
        withContext(Dispatchers.IO) {
            val port = try { UsbSerial.open(usb, boot) } catch (e: Exception) { fail(DfuFail.TRANSFER, e.message) }
            try {
                val link = object : DfuLink {
                    override fun write(bytes: ByteArray) = port.write(bytes)
                    override fun read(timeoutMs: Int) = port.read(timeoutMs)
                }
                val dfu = SerialDfu(link)
                try {
                    dfu.run(pkg.image, pkg.initPacket,
                        onPhase = { p ->
                            when (p) {
                                DfuPhase.ERASING, DfuPhase.START, DfuPhase.INIT -> _state.value = DfuStep.Erasing
                                DfuPhase.FINISHING -> _state.value = DfuStep.Finishing
                                else -> {}
                            }
                        },
                        onProgress = { sent, total ->
                            // one update per percent is plenty for the screen
                            val cur = _state.value
                            if (cur !is DfuStep.Sending || 100L * cur.sent / total != 100L * sent / total) _state.value = DfuStep.Sending(sent, total)
                        })
                } catch (e: DfuTransferException) {
                    fail(DfuFail.TRANSFER, "${e.phase}: ${e.message}")
                }
                DiagLog.i(TAG, "transfer done, ${dfu.resends} resends")
            } finally {
                runCatching { port.close() }
            }
        }

        _state.value = DfuStep.Restarting
        val back = waitFor(usb, RETURN_WAIT_MS) { DfuDevices.isTracker(it.vendorId, it.productId) } ?: fail(DfuFail.NO_RETURN)
        _state.value = DfuStep.Permission(bootloader = false)
        if (!permission(ctx, usb, back)) fail(DfuFail.PERMISSION, "tracker")
        _state.value = DfuStep.Reading
        val st = app.usb.connect(usb, back)
        val tag = (st as? UsbState.Connected)?.tag ?: fail(DfuFail.NO_RETURN, (st as? UsbState.Failed)?.message)
        val v = tag.version ?: fail(DfuFail.WRONG_VERSION, "no version")
        if (v != pkg.version) fail(DfuFail.WRONG_VERSION, v)
        val paired = when {
            tagId == null && tag.tagId == null -> null
            else -> tag.find == UsbFind.MINE
        }
        DiagLog.i(TAG, "tag back on $v, find ${tag.find}")
        (tag.tagId ?: tagId)?.let { id -> app.store.updateTracker(id) { it.copy(dfuStartedAt = null, dfuNotified = false) } }
        foreignBoard = null
        _state.value = DfuStep.Done(v, paired)
    }

    /**
     * An ESP32 board (Heltec V3) on its CP2102: reset into the ROM loader, write the merged image at 0x0
     * (the storage partition with the tag's keys lies far above it and stays), check its MD5, reset
     * into the new firmware and read `version`.
     */
    private suspend fun espFlow(ctx: Context, usb: UsbManager, board: String, fresh: Boolean, bridge: Boolean = false, resumed: String? = null) {
        val (image, version) = try {
            withContext(Dispatchers.IO) { if (bridge) BundledFirmware.loadBridge(ctx, board) else BundledFirmware.loadEsp(ctx, board) }
        } catch (e: Exception) { fail(DfuFail.NO_FIRMWARE, e.message) }
        DiagLog.i(TAG, "ESP ${if (bridge) "bridge" else "tag"} image $version (${image.size} B) on $board")
        val tagId = if (fresh) null else resumed ?: app.usb.connected?.tagId
        espLast = EspStopped(board, tagId, fresh, bridge)
        tagId?.let { id -> app.store.updateTracker(id) { it.copy(dfuStartedAt = System.currentTimeMillis(), dfuNotified = false) } }
        val dev = usb.deviceList.values.firstOrNull { UsbSerial.isCp210x(it) } ?: fail(DfuFail.NOT_CONNECTED)
        if (!usb.hasPermission(dev)) {
            _state.value = DfuStep.Permission(bootloader = false)
            if (!permission(ctx, usb, dev)) fail(DfuFail.PERMISSION)
        }
        app.usb.disconnected()
        _state.value = DfuStep.WaitingBootloader
        withContext(Dispatchers.IO) {
            val port = try { UsbSerial.open(usb, dev) } catch (e: Exception) { fail(DfuFail.NOT_CONNECTED, e.message) }
            try {
                val loader = EspLoader(object : EspLoader.EspLink {
                    override fun write(bytes: ByteArray) = port.write(bytes)
                    override fun read(timeoutMs: Int) = port.read(timeoutMs)
                    override fun setLines(dtr: Boolean, rts: Boolean) = port.cpLines(dtr, rts)
                    override fun setBaud(baud: Int) = port.cpBaud(baud)
                })
                try { loader.connect() } catch (e: Exception) { fail(DfuFail.NO_BOOTLOADER, e.message) }
                try {
                    loader.spiAttach()
                    loader.setFlashSize(BundledFirmware.espFlashBytes(board))
                    loader.changeBaud(ESP_BAUD)
                    loader.flash(image, 0,
                        onPhase = { p ->
                            when (p) {
                                EspLoader.Phase.ERASE, EspLoader.Phase.SYNC -> _state.value = DfuStep.Erasing
                                EspLoader.Phase.VERIFY -> _state.value = DfuStep.Finishing
                                else -> {}
                            }
                        },
                        onProgress = { done, total ->
                            val cur = _state.value
                            if (cur !is DfuStep.Sending || 100L * cur.sent / total != 100L * done / total) _state.value = DfuStep.Sending(done, total)
                        })
                } catch (e: Exception) { fail(DfuFail.TRANSFER, e.message) }
                _state.value = DfuStep.Restarting
                loader.hardReset()
            } finally {
                runCatching { port.close() }
            }
        }
        DiagLog.i(TAG, "ESP image written and verified, restarting")
        _state.value = DfuStep.Reading
        delay(ESP_BOOT_MS)
        var st: UsbState? = null
        repeat(3) {
            if ((st as? UsbState.Connected)?.tag?.version != null) return@repeat
            st = app.usb.connect(usb, dev)
            if ((st as? UsbState.Connected)?.tag?.version == null) delay(2000)
        }
        val tag = (st as? UsbState.Connected)?.tag ?: fail(DfuFail.NO_RETURN, (st as? UsbState.Failed)?.message)
        if (bridge) {
            // the bridge prints ZephCore's version, not the release's: the MD5 check above proved the image
            if (tag.find != UsbFind.BRIDGE) fail(DfuFail.WRONG_VERSION, tag.version ?: "no bridge")
            espLast = null
            foreignBoard = null
            bridgeMode = false
            _state.value = DfuStep.Done(version, null)
            return
        }
        val v = tag.version ?: fail(DfuFail.WRONG_VERSION, "no version")
        if (v != version) fail(DfuFail.WRONG_VERSION, v)
        espLast = null
        val paired = if (tagId == null && tag.tagId == null) null else tag.find == UsbFind.MINE
        (tag.tagId ?: tagId)?.let { id -> app.store.updateTracker(id) { it.copy(dfuStartedAt = null, dfuNotified = false) } }
        foreignBoard = null
        _state.value = DfuStep.Done(v, paired)
    }

    private const val ESP_BAUD = 460_800
    private const val ESP_BOOT_MS = 4_000L

    private suspend fun waitFor(usb: UsbManager, ms: Long, match: (UsbDevice) -> Boolean): UsbDevice? = withTimeoutOrNull(ms) {
        var d: UsbDevice? = null
        while (d == null) {
            d = usb.deviceList.values.firstOrNull(match)
            if (d == null) delay(250)
        }
        d
    }

    private suspend fun permission(ctx: Context, usb: UsbManager, d: UsbDevice): Boolean {
        if (usb.hasPermission(d)) return true
        return withTimeoutOrNull(PERMISSION_WAIT_MS) {
            suspendCancellableCoroutine { cont ->
                val r = object : BroadcastReceiver() {
                    override fun onReceive(context: Context, intent: Intent) {
                        runCatching { ctx.unregisterReceiver(this) }
                        if (cont.isActive) cont.resume(intent.getBooleanExtra(UsbManager.EXTRA_PERMISSION_GRANTED, false))
                    }
                }
                ContextCompat.registerReceiver(ctx, r, IntentFilter(ACTION_PERMISSION), ContextCompat.RECEIVER_NOT_EXPORTED)
                cont.invokeOnCancellation { runCatching { ctx.unregisterReceiver(r) } }
                val flags = if (Build.VERSION.SDK_INT >= 31) PendingIntent.FLAG_MUTABLE else 0
                usb.requestPermission(d, PendingIntent.getBroadcast(ctx, 7, Intent(ACTION_PERMISSION).setPackage(ctx.packageName), flags))
            }
        } ?: false
    }
}
