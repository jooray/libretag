package app.libretag.ui

import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.widget.LinearLayout
import androidx.appcompat.app.AppCompatActivity
import app.libretag.LibreTagApp
import app.libretag.R
import app.libretag.data.Marks
import app.libretag.data.Tracker
import app.libretag.keys.OwnerChain
import app.libretag.keys.ShareLink
import app.libretag.keys.ShareMatch
import app.libretag.proto.LibreTag
import com.google.android.material.dialog.MaterialAlertDialogBuilder
import com.google.android.material.textfield.TextInputEditText
import com.google.android.material.textfield.TextInputLayout
import com.journeyapps.barcodescanner.ScanContract
import com.journeyapps.barcodescanner.ScanOptions

/**
 * A tag shared by its owner: `libretag://share?…` ([ShareLink]) carries `V_e` (and `C_e` for view
 * and control; also `usb_key` and `id` for full access) from epoch e, never K0, so the past before
 * e stays closed (PROTOCOL.md 1, sharing).
 */
object ShareImport {
    fun parse(s: String): ShareLink.Shared? = ShareLink.parse(s)

    fun scan(c: Context) = c.startActivity(Intent(c, ShareImportActivity::class.java).setAction(ShareImportActivity.ACTION_SCAN))
}

/** Scans a share QR code, or opens a `libretag://share` link, and adds the tag after a confirmation. */
class ShareImportActivity : AppCompatActivity() {
    private val scanner = registerForActivityResult(ScanContract()) { r ->
        val c = r.contents
        if (c == null) finish() else handle(c)
    }

    /** the link on screen (from the intent or the scan) and the fields, kept over a rotation */
    private var link: String? = null
    private var nameField: TextInputEditText? = null
    private var byField: TextInputEditText? = null

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        outState.putString("link", link)
        outState.putString("name", nameField?.text?.toString())
        outState.putString("by", byField?.text?.toString())
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val s = savedInstanceState?.getString("link") ?: intent?.data?.toString()
        if (s != null) {
            handle(s)
            savedInstanceState?.getString("name")?.let { nameField?.setText(it) }
            savedInstanceState?.getString("by")?.let { byField?.setText(it) }
        } else if (savedInstanceState == null) // else the scanner is still open and answers this instance
            scanner.launch(ScanOptions().setDesiredBarcodeFormats(ScanOptions.QR_CODE)
            .setPrompt(getString(R.string.share_scan_prompt)).setBeepEnabled(false).setOrientationLocked(false))
    }

    private fun handle(s: String) {
        link = s
        val sh = ShareImport.parse(s)
        if (sh == null) {
            MaterialAlertDialogBuilder(this).setTitle(R.string.share_import_bad_title).setMessage(R.string.share_import_bad)
                .setPositiveButton(R.string.ok) { _, _ -> finish() }.setOnCancelListener { finish() }.show()
            return
        }
        val app = LibreTagApp.instance
        val name = TextInputEditText(this).apply { setText(sh.name) }
        val by = TextInputEditText(this)
        nameField = name; byField = by
        val box = vbox {
            setPadding(dp(24), dp(8), dp(24), 0)
            addView(text(R.style.TextAppearance_LibreTag_BodyMedium,
                getString(when { sh.admin -> R.string.share_import_admin; sh.control -> R.string.share_import_control; else -> R.string.share_import_view }), R.color.ink2))
            addView(OutlinedField(this@ShareImportActivity).apply { hint = getString(R.string.field_name); addView(name) }, lp().margins(t = dp(12)))
            addView(OutlinedField(this@ShareImportActivity).apply { hint = getString(R.string.share_import_by); addView(by) }, lp().margins(t = dp(8)))
        }
        MaterialAlertDialogBuilder(this)
            .setTitle(R.string.share_import_title)
            .setView(box)
            .setNegativeButton(R.string.cancel) { _, _ -> finish() }
            .setPositiveButton(R.string.share_import_ok) { _, _ ->
                val existing = app.store.trackers.value.firstOrNull { ShareMatch.sameShared(it, sh) }
                if (existing != null) {
                    // the same tag shared again, maybe from a later epoch: what the new link adds (say full access now)
                    app.store.updateTracker(existing.id) { ShareMatch.merged(it, sh) }
                    app.forgetWindow(existing.id)
                } else if (app.store.trackers.value.none { t -> app.keysFor(t)?.let { ShareMatch.ownTag(OwnerChain(it), sh) } == true }) {
                    val used = app.store.trackers.value.map { it.markColor to it.markSymbol }
                    val mark = if (sh.color.isNotEmpty() && (sh.color to sh.symbol) !in used) sh.color to sh.symbol else Marks.free(used)
                    app.store.add(Tracker(name = name.text?.toString()?.trim().orEmpty().ifBlank { sh.name }, keyHex = "",
                        type = sh.type, markColor = mark.first, markSymbol = mark.second,
                        sharedBy = by.text?.toString()?.trim().orEmpty().ifBlank { getString(R.string.share_import_someone) },
                        sharedControl = sh.control, sharedEpoch = sh.epoch, sharedViewHex = sh.view, sharedCmdHex = sh.cmd ?: "",
                        sharedUsbHex = sh.usb ?: "", sharedIdHex = sh.id ?: "",
                        lastN = sh.epoch * LibreTag.EPOCH_REPORTS - 1, createdAt = System.currentTimeMillis()))
                }
                startActivity(Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP))
                finish()
            }
            .setOnCancelListener { finish() }
            .show()
    }

    companion object { const val ACTION_SCAN = "app.libretag.SCAN_SHARE" }
}
