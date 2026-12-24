import java.io.File
import java.util.Properties
import java.security.MessageDigest
import java.util.zip.ZipFile

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.serialization")
}

// Shared publisher key (zapstore-android): never a per-app key.
val keystoreProperties = Properties().apply {
    val path = System.getenv("APP_SIGNING_PROPERTIES")
        ?: "${System.getProperty("user.home")}/.apk-signing-keystore/signing.properties"
    File(path).takeIf { it.exists() }?.inputStream()?.use { load(it) }
}

// Tracker firmware for the update over USB (docs/design/dfu.md): the DFU .zip that
// host/tools/dfu.py packs. Bundled as an asset and pinned by its SHA-256 in BuildConfig; the app
// refuses a package that does not match. Without the file the build carries no firmware.
// One package per board (dist/libretag-tracker-<board>-dfu.zip); `-Plibretag.dfuDir=…` points elsewhere.
// A board without its file is simply not offered an update by this build.
val dfuBoards = listOf("wio_tracker_l1", "meshtracker_x1", "thinknode_m3")
val dfuDir: File = (findProperty("libretag.dfuDir") as String?)?.let { file(it) } ?: File(rootDir, "../dist")
val dfuAssetsDir = layout.buildDirectory.dir("generated/dfuAssets")
fun dfuVersionOf(zip: File): String = ZipFile(zip).use { z ->
    z.getEntry("libretag.json")?.let { e -> z.getInputStream(e).bufferedReader().readText() }
        ?.let { Regex("\"version\"\\s*:\\s*\"([^\"]+)\"").find(it)?.groupValues?.get(1) }
} ?: ""
val dfuZips: Map<String, File> = dfuBoards.associateWith { File(dfuDir, "libretag-tracker-$it-dfu.zip") }.filterValues { it.isFile }
// "board:sha256:version;…", read by BundledFirmware
val dfuPackages: String = dfuZips.entries.joinToString(";") { (board, zip) ->
    "$board:" + MessageDigest.getInstance("SHA-256").digest(zip.readBytes()).joinToString("") { "%02x".format(it) } + ":" + dfuVersionOf(zip)
}
// ESP32 boards (Heltec): the merged flash image written at 0x0 by the app's ROM loader client
// (usb/esp/EspLoader.kt). dist/libretag-tracker-<board>.bin. Its version is dist/VERSION_TRACKER_<board> when the
// image is older than the source (a board not tested with the newest firmware yet), else firmware/VERSION.
val espBoards = listOf("heltec_wifi_lora32_v3")
val espImages: Map<String, File> = espBoards.associateWith { File(dfuDir, "libretag-tracker-$it.bin") }.filterValues { it.isFile }
val firmwareVersion = File(rootDir, "../firmware/VERSION").takeIf { it.exists() }?.readText()?.trim() ?: "0.0.0"
val espPackages: String = espImages.entries.joinToString(";") { (board, bin) ->
    "$board:" + MessageDigest.getInstance("SHA-256").digest(bin.readBytes()).joinToString("") { "%02x".format(it) } + ":" +
        (File(dfuDir, "VERSION_TRACKER_$board").takeIf { it.exists() }?.readText()?.trim() ?: firmwareVersion)
}
// 0.18.1: the standalone bridge for the same boards (ZephCore nostr_bridge build), dist/libretag-bridge-<board>.bin,
// installed from the app over the CP2102 like the tag image. Its version is the release's (VERSION_BRIDGE in dist/, else the app's).
val bridgeBoards = listOf("heltec_wifi_lora32_v3")
val bridgeImages: Map<String, File> = bridgeBoards.associateWith { File(dfuDir, "libretag-bridge-$it.bin") }.filterValues { it.isFile }
val bridgeVersion: String = File(dfuDir, "VERSION_BRIDGE").takeIf { it.exists() }?.readText()?.trim() ?: "0.0.0"
val bridgePackages: String = bridgeImages.entries.joinToString(";") { (board, bin) ->
    "$board:" + MessageDigest.getInstance("SHA-256").digest(bin.readBytes()).joinToString("") { "%02x".format(it) } + ":" + bridgeVersion
}
val bundleDfuFirmware = tasks.register<Sync>("bundleDfuFirmware") {
    dfuZips.forEach { (board, zip) -> from(zip) { rename { "tracker-dfu-$board.zip" } } }
    espImages.forEach { (board, bin) -> from(bin) { rename { "tracker-esp-$board.bin" } } }
    bridgeImages.forEach { (board, bin) -> from(bin) { rename { "bridge-esp-$board.bin" } } }
    into(dfuAssetsDir.map { it.dir("firmware") })
}

android {
    namespace = "app.libretag"
    compileSdk = 34

    defaultConfig {
        applicationId = "app.libretag"
        minSdk = 26
        targetSdk = 34
        versionCode = 74
        versionName = "0.19.1"
        // the newest tracker firmware this app knows about (Service: "up to date" / "x.y.z available")
        buildConfigField("String", "FIRMWARE_DFU_PACKAGES", "\"$dfuPackages\"")
        buildConfigField("String", "FIRMWARE_ESP_IMAGES", "\"$espPackages\"")
        buildConfigField("String", "FIRMWARE_BRIDGE_IMAGES", "\"$bridgePackages\"")
        buildConfigField("String", "FIRMWARE_LATEST", "\"${File(rootDir, "../firmware/VERSION").takeIf { it.exists() }?.readText()?.trim() ?: "0.0.0"}\"")
    }

    signingConfigs {
        if (keystoreProperties.containsKey("storeFile")) {
            create("release") {
                storeFile = file(keystoreProperties.getProperty("storeFile"))
                storePassword = keystoreProperties.getProperty("storePassword")
                keyAlias = keystoreProperties.getProperty("keyAlias")
                keyPassword = keystoreProperties.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfigs.findByName("release")?.let { signingConfig = it }
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }

    buildFeatures {
        buildConfig = true
    }

    sourceSets["main"].assets.srcDir(dfuAssetsDir)
}

tasks.named("preBuild") { dependsOn(bundleDfuFirmware) }

dependencies {
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.7.3")
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.6.2")
    implementation("androidx.core:core-ktx:1.12.0")
    implementation("androidx.appcompat:appcompat:1.6.1")
    implementation("androidx.activity:activity-ktx:1.8.2")
    implementation("androidx.recyclerview:recyclerview:1.3.2")
    implementation("androidx.viewpager2:viewpager2:1.1.0")
    implementation("androidx.window:window:1.2.0")
    implementation("com.google.android.material:material:1.11.0")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.7.0")
    implementation("androidx.lifecycle:lifecycle-service:2.7.0")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("com.github.jooray:meshcore-local-api:${providers.gradleProperty("meshcoreLocalApi.commit").get().take(10)}")
    implementation(project(":bridge"))
    implementation("org.osmdroid:osmdroid-android:6.1.18")
    implementation("com.journeyapps:zxing-android-embedded:4.3.0")
    implementation("fr.acinq.secp256k1:secp256k1-kmp:0.15.0")
    implementation("fr.acinq.secp256k1:secp256k1-kmp-jni-android:0.15.0")

    testImplementation("junit:junit:4.13.2")
    testImplementation("fr.acinq.secp256k1:secp256k1-kmp-jni-jvm:0.15.0")
}
