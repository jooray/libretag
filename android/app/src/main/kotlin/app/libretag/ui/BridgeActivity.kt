package app.libretag.ui

import android.content.Intent
import android.hardware.usb.UsbManager
import android.os.Bundle
import android.text.InputType
import android.widget.FrameLayout
import android.widget.LinearLayout
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import app.libretag.R
import app.libretag.usb.BridgeAreas
import app.libretag.usb.BridgeRelay
import app.libretag.usb.BridgeStatus
import app.libretag.usb.UsbFind
import app.libretag.usb.UsbSerial
import app.libretag.usb.UsbState
import app.libretag.usb.dfu.BundledFirmware
import app.libretag.usb.dfu.FirmwareUpdate
import com.google.android.material.dialog.MaterialAlertDialogBuilder
import com.google.android.material.progressindicator.LinearProgressIndicator
import com.google.android.material.textfield.TextInputEditText
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/**
 * A standalone LibreTag bridge (Heltec) on the cable (0.18.1): what it is doing (Wi-Fi, relays, radio,
 * regions) and buttons for its console commands (docs/design/fw-bridge-esp32.md): Wi-Fi from a scan,
 * the area (radio preset and flood scopes), relays, counters, restart and the bridge firmware.
 * The phone only talks to the bridge over USB; the bridge's Wi-Fi password is write-only.
 */
class BridgeActivity : ScreenActivity() {
    private lateinit var usbh: UsbHelper
    private var busy: String? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        usbh = UsbHelper(this) { render() }
        lifecycleScope.launch { repeatOnLifecycle(Lifecycle.State.STARTED) { app.usb.state.collect { render() } } }
        // the bridge's status changes by itself (Wi-Fi joins, relays come up): read it every 5 s while shown
        lifecycleScope.launch {
            repeatOnLifecycle(Lifecycle.State.STARTED) {
                while (true) {
                    delay(5000)
                    if (busy == null && !FirmwareUpdate.active) app.usb.refreshBridge()
                }
            }
        }
        usbh.start()
    }

    private fun bridge(): BridgeStatus? = app.usb.connected?.takeIf { it.find == UsbFind.BRIDGE }?.bridge

    private fun render() {
        content.removeAllViews()
        val b = bridge()
        val st = app.usb.state.value
        setTitles(getString(R.string.br_title), b?.let { getString(if (it.online) R.string.br_online else R.string.br_offline) })
        if (b == null) {
            content.addView(card(getString(R.string.br_plug), R.drawable.ic_usb) {
                addView(text(R.style.TextAppearance_LibreTag_BodyMedium, when (st) {
                    is UsbState.Connecting -> getString(R.string.wz_connecting)
                    is UsbState.NeedPermission -> getString(R.string.wz_permission)
                    is UsbState.Failed -> getString(R.string.wz_failed, st.message)
                    is UsbState.Connected -> getString(R.string.br_not_bridge)
                    else -> getString(R.string.br_plug_text)
                }, R.color.ink2), lp().margins(t = dp(6), b = dp(12)))
                if (st !is UsbState.Connected) addView(LinearProgressIndicator(this@BridgeActivity).apply { isIndeterminate = true })
            })
            return
        }
        val conn = app.usb.connected!!
        busy?.let { msg ->
            content.addView(card(msg, R.drawable.ic_sync) {
                addView(LinearProgressIndicator(this@BridgeActivity).apply { isIndeterminate = true }, lp().margins(t = dp(12)))
            })
        }
        // what it is doing
        h3(getString(R.string.br_state))
        pad(listItem(if (b.wifiConnected) R.drawable.ic_wifi else R.drawable.ic_wifioff, when (b.wifi) {
            "connected" -> getString(R.string.br_wifi_on, b.ssid ?: "")
            "disconnected" -> getString(R.string.br_wifi_trying, b.ssid ?: "")
            else -> getString(R.string.br_wifi_none)
        }, b.ip?.let { getString(R.string.br_ip, it) }))
        pad(listItem(R.drawable.ic_cloud, getString(R.string.br_relays, b.relaysUp ?: 0, b.relaysTotal ?: 0),
            getString(if (b.clockSynced) R.string.br_clock_ok else R.string.br_clock_wait)))
        pad(listItem(R.drawable.ic_sig, getString(R.string.br_radio, presetName(b.preset), b.freq ?: "?"),
            listOfNotNull(b.bw?.let { "$it kHz" }, b.sf?.let { "SF$it" }, b.cr?.let { "CR$it" }, b.txDbm?.let { "$it dBm" }).joinToString(" · ")))
        pad(listItem(R.drawable.ic_zone, getString(R.string.br_regions),
            if (b.regions.isEmpty()) getString(R.string.br_regions_none) else b.regions.joinToString(", ")))
        pad(listItem(R.drawable.ic_chip, getString(R.string.br_fw, conn.version ?: "?"),
            listOfNotNull(conn.board?.let { boardName(it) }, b.uptimeS?.let { getString(R.string.br_uptime, uptime(it)) }).joinToString(" · ")))
        pad(listItem(R.drawable.ic_key, getString(R.string.br_id, b.id), b.npub, button(getString(R.string.copy), Btn.TEXT) {
            copyText(getString(R.string.br_title), b.npub ?: b.id)
        }))
        // what it can do
        h3(getString(R.string.br_actions))
        pad(FlowRow(this).apply {
            addView(button(getString(R.string.br_wifi_btn), Btn.FILLED, R.drawable.ic_wifi) { wifi() })
            addView(button(getString(R.string.br_area_btn), Btn.TONAL, R.drawable.ic_zone) { area() })
            addView(button(getString(R.string.br_relays_btn), Btn.TONAL, R.drawable.ic_cloud) { relays() })
            addView(button(getString(R.string.br_stats_btn), Btn.TONAL, R.drawable.ic_diag) { stats() })
            addView(button(getString(R.string.br_refresh_btn), Btn.OUTLINED, R.drawable.ic_sync) { run(getString(R.string.br_reading)) { app.usb.refreshBridge() } })
            addView(button(getString(R.string.br_reboot_btn), Btn.OUTLINED, R.drawable.ic_bolt) { reboot() })
        })
        // the firmware: only over the CP2102 (Heltec V3), which the app's ROM loader drives
        val board = conn.board
        if (BundledFirmware.bridgeFor(board) && cp2102OnCable()) {
            h3(getString(R.string.br_fw_title))
            para(getString(R.string.br_fw_text, BundledFirmware.bridgeVersion(board) ?: ""))
            pad(hbox { addView(button(getString(R.string.br_fw_btn, BundledFirmware.bridgeVersion(board) ?: ""), Btn.OUTLINED, R.drawable.ic_download) { flash(board!!) }) })
        }
        para(getString(R.string.br_unplug_hint))
    }

    private fun cp2102OnCable() = getSystemService(UsbManager::class.java)?.deviceList?.values?.any { UsbSerial.isCp210x(it) } == true

    /** The bridge's preset by the country it is named after (in the phone's language), "EU narrow" for eu. */
    private fun presetName(p: String?) = when (p) {
        null -> "?"
        "eu" -> getString(R.string.br_preset_eu)
        else -> countryName(p)
    }

    private fun countryName(code: String) =
        java.util.Locale("", code.uppercase()).getDisplayCountry(resources.configuration.locales[0]).ifEmpty { code.uppercase() }

    private fun boardName(b: String) = when (b) {
        "heltec_wifi_lora32_v3" -> getString(R.string.board_heltec_v3)
        "heltec_wifi_lora32_v43" -> "Heltec WiFi LoRa 32 V4.3"
        else -> b
    }

    private fun uptime(s: Long): String = when {
        s >= 86400 -> getString(R.string.br_days, s / 86400)
        s >= 3600 -> getString(R.string.br_hours, s / 3600)
        else -> getString(R.string.br_minutes, maxOf(1, s / 60))
    }

    /** Runs [block] with a progress card, then reads the status again. */
    private fun run(msg: String, block: suspend () -> Unit) {
        if (busy != null) return
        busy = msg; render()
        lifecycleScope.launch {
            try { block() } finally {
                busy = null
                app.usb.refreshBridge()
                render()
            }
        }
    }

    private fun ok(lines: List<String>?): Boolean = lines?.any { it.startsWith("OK") } == true

    private fun said(lines: List<String>?) {
        val msg = when {
            lines == null -> getString(R.string.br_no_answer)
            ok(lines) -> getString(R.string.br_saved)
            else -> lines.firstOrNull { it.startsWith("ERR") } ?: getString(R.string.br_no_answer)
        }
        content.snack(msg)
    }

    // ---- Wi-Fi: scan, pick, password ----

    private fun wifi() {
        run(getString(R.string.br_scanning)) {
            val aps = app.usb.bridgeScan()
            if (aps == null) { content.snack(getString(R.string.br_no_answer)); return@run }
            val labels = aps.map { "${it.ssid}  ·  ${bars(it.rssi)}${if (it.open) "  ·  " + getString(R.string.br_open) else ""}" } +
                getString(R.string.br_wifi_other)
            MaterialAlertDialogBuilder(this).setTitle(R.string.br_wifi_pick)
                .setItems(labels.toTypedArray()) { _, i ->
                    if (i < aps.size) password(aps[i].ssid, aps[i].open) else password(null, false)
                }
                .setNeutralButton(R.string.br_wifi_clear) { _, _ -> confirmClearWifi() }
                .setNegativeButton(R.string.cancel, null).show()
        }
    }

    private fun bars(rssi: Int) = when {
        rssi >= -55 -> "▂▄▆█"
        rssi >= -67 -> "▂▄▆"
        rssi >= -78 -> "▂▄"
        else -> "▂"
    }

    private fun password(ssid: String?, open: Boolean) {
        val form = vbox {
            setPadding(dp(24), dp(8), dp(24), 0)
        }
        val name = TextInputEditText(this).apply { setSingleLine(); ssid?.let { setText(it) } }
        if (ssid == null) form.addView(OutlinedField(this).apply { hint = getString(R.string.br_wifi_name); addView(name) }, lp().margins(b = dp(8)))
        val pass = TextInputEditText(this).apply {
            setSingleLine(); inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
        }
        if (!open) form.addView(OutlinedField(this).apply {
            hint = getString(R.string.br_wifi_password)
            endIconMode = com.google.android.material.textfield.TextInputLayout.END_ICON_PASSWORD_TOGGLE
            addView(pass)
        })
        form.addView(text(R.style.TextAppearance_LibreTag_BodySmall, getString(R.string.br_wifi_note), R.color.ink2), lp().margins(t = dp(8)))
        MaterialAlertDialogBuilder(this).setTitle(ssid ?: getString(R.string.br_wifi_other)).setView(FrameLayout(this).apply { addView(form) })
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(R.string.br_connect) { _, _ ->
                val s = name.text?.toString()?.trim().orEmpty()
                val p = pass.text?.toString().orEmpty()
                if (s.isEmpty()) return@setPositiveButton
                setWifi(s, p)
            }.show()
    }

    private fun setWifi(ssid: String, psk: String) {
        // the firmware takes quoted tokens; a quote inside cannot be sent
        if (ssid.contains('"') || psk.contains('"')) { content.snack(getString(R.string.br_wifi_quote)); return }
        val cmd = if (psk.isEmpty()) "wifi set \"$ssid\"" else "wifi set \"$ssid\" \"$psk\""
        run(getString(R.string.br_wifi_joining, ssid)) {
            val r = app.usb.bridgeCommand(cmd)
            if (!ok(r)) { said(r); return@run }
            // up to 30 s for the join and the relays
            repeat(15) {
                delay(2000)
                val b = app.usb.refreshBridge() ?: return@repeat
                if (b.online) { content.snack(getString(R.string.br_wifi_done)); return@run }
            }
            content.snack(getString(R.string.br_wifi_slow))
        }
    }

    private fun confirmClearWifi() {
        MaterialAlertDialogBuilder(this).setTitle(R.string.br_wifi_clear).setMessage(R.string.br_wifi_clear_text)
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(R.string.br_wifi_clear) { _, _ -> run(getString(R.string.working)) { said(app.usb.bridgeCommand("wifi clear")) } }.show()
    }

    // ---- area: radio preset + flood scopes ----

    private fun area() {
        val loc = resources.configuration.locales[0]
        val cs = BridgeAreas.countries.sortedBy { java.text.Collator.getInstance(loc).getCollationKey(countryName(it.code)) }
        val names = cs.map { countryName(it.code) }.toTypedArray()
        MaterialAlertDialogBuilder(this).setTitle(R.string.br_area_country)
            .setItems(names) { _, i -> if (cs[i].areas.isEmpty()) borders(cs[i], cs[i].code) else kraj(cs[i]) }
            .setNegativeButton(R.string.cancel, null).show()
    }

    private fun kraj(c: BridgeAreas.Country) {
        val areas = c.areas
        val names = areas.map { scopeName(it.scope) }.toTypedArray()
        val cur = bridge()?.regions?.firstOrNull()
        var pick = areas.indexOfFirst { it.scope == cur }.coerceAtLeast(0)
        MaterialAlertDialogBuilder(this).setTitle(R.string.br_area_kraj)
            .setSingleChoiceItems(names, pick) { _, i -> pick = i }
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(R.string.next) { _, _ -> borders(c, areas[pick].scope) }
            .show()
    }

    /** Neighbour countries on the same radio: a tag near the border floods in their scope too (the cascade's border level). */
    private fun borders(c: BridgeAreas.Country, scope: String) {
        val nb = BridgeAreas.bordersOf(scope)
        if (nb.isEmpty()) { confirmArea(c, scope, emptyList()); return }
        val current = bridge()?.regions.orEmpty()
        val checked = BooleanArray(nb.size) { nb[it] in current }
        MaterialAlertDialogBuilder(this).setTitle(R.string.br_border_title)
            .setMultiChoiceItems(nb.map { countryName(it) }.toTypedArray(), checked) { _, i, on -> checked[i] = on }
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(R.string.next) { _, _ -> confirmArea(c, scope, nb.filterIndexed { i, _ -> checked[i] }) }
            .show()
    }

    private fun confirmArea(c: BridgeAreas.Country, scope: String, borders: List<String>) {
        val regions = BridgeAreas.regionsFor(scope, borders)
        MaterialAlertDialogBuilder(this).setTitle(if (scope == c.code) countryName(c.code) else scopeName(scope))
            .setMessage(getString(R.string.br_area_confirm, presetName(c.preset), regions.joinToString(", ")))
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(R.string.save) { _, _ ->
                run(getString(R.string.working)) {
                    val a = app.usb.bridgeCommand("radio preset ${c.preset}")
                    if (!ok(a)) { said(a); return@run }
                    said(app.usb.bridgeCommand("region set " + regions.joinToString(" ")))
                }
            }.show()
    }

    /** "sk-ba" → "Bratislavský kraj (sk-ba)" from the scope tables in strings, else the scope itself. */
    private fun scopeName(scope: String): String {
        val id = when (scope) {
            "sk-ba" -> R.string.scope_sk_ba
            "sk-tt" -> R.string.scope_sk_tt
            "sk-tn" -> R.string.scope_sk_tn
            "sk-nr" -> R.string.scope_sk_nr
            "sk-za" -> R.string.scope_sk_za
            "sk-bb" -> R.string.scope_sk_bb
            "sk-po" -> R.string.scope_sk_po
            "sk-ke" -> R.string.scope_sk_ke
            "cz-pha" -> R.string.scope_cz_pha
            "cz-stc" -> R.string.scope_cz_stc
            "cz-jhc" -> R.string.scope_cz_jhc
            "cz-plz" -> R.string.scope_cz_plz
            "cz-kvk" -> R.string.scope_cz_kvk
            "cz-ulk" -> R.string.scope_cz_ulk
            "cz-lbk" -> R.string.scope_cz_lbk
            "cz-hkk" -> R.string.scope_cz_hkk
            "cz-pak" -> R.string.scope_cz_pak
            "cz-vys" -> R.string.scope_cz_vys
            "cz-jmk" -> R.string.scope_cz_jmk
            "cz-olk" -> R.string.scope_cz_olk
            "cz-zlk" -> R.string.scope_cz_zlk
            "cz-msk" -> R.string.scope_cz_msk
            "at-bgld" -> R.string.scope_at_bgld
            "at-ktn" -> R.string.scope_at_ktn
            "at-noe" -> R.string.scope_at_noe
            "at-ooe" -> R.string.scope_at_ooe
            "at-sbg" -> R.string.scope_at_sbg
            "at-stmk" -> R.string.scope_at_stmk
            "at-t" -> R.string.scope_at_t
            "at-vbg" -> R.string.scope_at_vbg
            "at-w" -> R.string.scope_at_w
            "de-bb" -> R.string.scope_de_bb
            "de-be" -> R.string.scope_de_be
            "de-bw" -> R.string.scope_de_bw
            "de-by" -> R.string.scope_de_by
            "de-hb" -> R.string.scope_de_hb
            "de-he" -> R.string.scope_de_he
            "de-hh" -> R.string.scope_de_hh
            "de-mv" -> R.string.scope_de_mv
            "de-ni" -> R.string.scope_de_ni
            "de-nw" -> R.string.scope_de_nw
            "de-rp" -> R.string.scope_de_rp
            "de-sh" -> R.string.scope_de_sh
            "de-sl" -> R.string.scope_de_sl
            "de-sn" -> R.string.scope_de_sn
            "de-st" -> R.string.scope_de_st
            "de-th" -> R.string.scope_de_th
            "nl-dr" -> R.string.scope_nl_dr
            "nl-fl" -> R.string.scope_nl_fl
            "nl-fr" -> R.string.scope_nl_fr
            "nl-ge" -> R.string.scope_nl_ge
            "nl-gr" -> R.string.scope_nl_gr
            "nl-li" -> R.string.scope_nl_li
            "nl-nb" -> R.string.scope_nl_nb
            "nl-nh" -> R.string.scope_nl_nh
            "nl-ov" -> R.string.scope_nl_ov
            "nl-ut" -> R.string.scope_nl_ut
            "nl-ze" -> R.string.scope_nl_ze
            "nl-zh" -> R.string.scope_nl_zh
            else -> null
        }
        return if (id != null) "${getString(id)} ($scope)" else scope
    }

    // ---- relays ----

    private fun relays() {
        run(getString(R.string.br_reading)) {
            val lines = app.usb.bridgeCommand("relay list")
            if (lines == null) { content.snack(getString(R.string.br_no_answer)); return@run }
            val rs = BridgeRelay.parse(lines)
            val labels = rs.map { "${it.url}  ·  ${it.state}" }.toTypedArray()
            MaterialAlertDialogBuilder(this).setTitle(R.string.br_relays_btn)
                .setItems(labels) { _, i -> removeRelay(rs[i]) }
                .setPositiveButton(R.string.br_relay_add) { _, _ -> addRelay() }
                .setNeutralButton(R.string.br_relay_reset) { _, _ -> run(getString(R.string.working)) { said(app.usb.bridgeCommand("relay reset")) } }
                .setNegativeButton(R.string.cancel, null).show()
        }
    }

    private fun removeRelay(r: BridgeRelay) {
        MaterialAlertDialogBuilder(this).setTitle(r.url).setMessage(R.string.br_relay_remove_text)
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(R.string.br_relay_remove) { _, _ -> run(getString(R.string.working)) { said(app.usb.bridgeCommand("relay del ${r.index}")) } }.show()
    }

    private fun addRelay() {
        val field = TextInputEditText(this).apply { setSingleLine(); setText("wss://"); inputType = InputType.TYPE_TEXT_VARIATION_URI }
        val box = OutlinedField(this).apply { hint = getString(R.string.br_relay_url); addView(field) }
        MaterialAlertDialogBuilder(this).setTitle(R.string.br_relay_add).setView(FrameLayout(this).apply { setPadding(dp(24), dp(8), dp(24), 0); addView(box) })
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(R.string.br_relay_add) { _, _ ->
                val u = field.text?.toString()?.trim().orEmpty()
                if (!u.startsWith("wss://") || u.length < 9 || u.contains(' ')) { content.snack(getString(R.string.br_relay_bad)); return@setPositiveButton }
                run(getString(R.string.working)) { said(app.usb.bridgeCommand("relay add $u")) }
            }.show()
    }

    // ---- counters, restart, firmware ----

    private fun stats() {
        run(getString(R.string.br_reading)) {
            val lines = app.usb.bridgeCommand("stats")
            if (lines == null) { content.snack(getString(R.string.br_no_answer)); return@run }
            MaterialAlertDialogBuilder(this).setTitle(R.string.br_stats_btn)
                .setMessage(lines.joinToString("\n"))
                .setNeutralButton(R.string.copy) { _, _ -> copyText(getString(R.string.br_stats_btn), lines.joinToString("\n")) }
                .setPositiveButton(R.string.ok, null).show()
        }
    }

    private fun reboot() {
        MaterialAlertDialogBuilder(this).setTitle(R.string.br_reboot_btn).setMessage(R.string.br_reboot_text)
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(R.string.br_reboot_btn) { _, _ ->
                run(getString(R.string.br_rebooting)) {
                    app.usb.bridgeCommand("reboot")
                    delay(1000)
                    usbh.reconnect()
                    delay(6000)
                }
            }.show()
    }

    private fun flash(board: String) {
        MaterialAlertDialogBuilder(this).setTitle(R.string.br_fw_title)
            .setMessage(getString(R.string.br_fw_confirm, BundledFirmware.bridgeVersion(board) ?: ""))
            .setNegativeButton(R.string.cancel, null)
            .setPositiveButton(R.string.wz_flash_go) { _, _ ->
                FirmwareUpdate.startBridge(this, board)
                startActivity(Intent(this, FirmwareUpdateActivity::class.java))
            }.show()
    }
}
