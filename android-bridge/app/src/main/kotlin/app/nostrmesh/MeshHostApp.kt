package app.nostrmesh

import android.content.Intent
import android.content.pm.PackageManager

/** The app that serves the MeshCore Local API on this phone: MeshCore Hub (MeshCore Open with the
 *  Local API, published on Zapstore), else MeshCore Open itself. */
object MeshHostApp {
    val PACKAGES = listOf("today.cypherpunk.meshcorehub", "com.meshcore.meshcore_open")

    fun launchIntent(pm: PackageManager): Intent? = PACKAGES.firstNotNullOfOrNull { pm.getLaunchIntentForPackage(it) }
}
