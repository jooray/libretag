package app.libretag.usb.dfu

/**
 * Which USB device on the cable is what. The tag's firmware is Zephyr's 2fe3:0007; its bootloader
 * (Adafruit nRF52 bootloader, Seeed build for the Wio Tracker L1) enumerates with Seeed's VID and
 * a different PID, so Android asks for the USB permission again. The exact PIDs are not verified
 * on our hardware yet (docs/design/dfu.md, test plan): 0x1667/0x1668 are the Wio Tracker L1 IDs
 * PlatformIO/Meshtastic list; Adafruit's own boards use VID 0x239A.
 */
object DfuDevices {
    const val TRACKER_VID = 0x2fe3
    const val TRACKER_PID = 0x0007
    const val SEEED_VID = 0x2886
    const val ADAFRUIT_VID = 0x239A
    val WIO_L1_PIDS = setOf(0x1667, 0x1668)
    /**
     * MeshTracker X1, seen on the bench 2026-12-04: `dfu serial` gives Seeed 2886:0057 "MeshTracker_X1"
     * (serial DFU, acks); the button-and-cable mode is Adafruit 239A:8029 "X1-BOOT" (CDC only, no
     * acknowledgement until the port is touched at 1200 baud).
     */
    val X1_PIDS = setOf(0x0057)
    /** Elecrow ThinkNode M3, seen on the bench 2026-12-21: Adafruit 239A:00DA "ThinkNode_M3", serial DFU only. */
    val M3_PIDS = setOf(0x00DA)
    /** Adafruit-VID firmware that is no bootloader: Meshtastic on the ThinkNode M3 ("elecrow_eink"). */
    val NOT_BOOTLOADER_PIDS = setOf(0x4405)

    const val BOARD_WIO = "wio_tracker_l1"
    const val BOARD_X1 = "meshtracker_x1"
    const val BOARD_M3 = "thinknode_m3"

    /** Which tag a bootloader belongs to; null when it can't be told (the update then needs the tag's own `version`). */
    fun boardOf(vid: Int, pid: Int, product: String?): String? = when {
        product?.contains("ThinkNode", ignoreCase = true) == true -> BOARD_M3
        vid == ADAFRUIT_VID && pid in M3_PIDS -> BOARD_M3
        product?.contains("X1", ignoreCase = true) == true -> BOARD_X1
        vid == SEEED_VID && pid in X1_PIDS -> BOARD_X1
        product?.contains("TRACKER L1", ignoreCase = true) == true -> BOARD_WIO
        vid == SEEED_VID && pid in WIO_L1_PIDS -> BOARD_WIO
        else -> null
    }

    fun isTracker(vid: Int, pid: Int) = vid == TRACKER_VID && pid == TRACKER_PID

    /**
     * A tag in its bootloader (serial DFU over CDC, with or without the UF2 drive). [product] is the
     * USB product string when Android gives it ("TRACKER L1" on Seeed's build). Meshtastic on the same
     * board uses a Seeed VID too; the transfer then simply gets no answer and fails safely.
     */
    fun isBootloader(vid: Int, pid: Int, product: String?): Boolean = when (vid) {
        SEEED_VID -> pid in WIO_L1_PIDS || pid in X1_PIDS || product?.contains("TRACKER L1", ignoreCase = true) == true ||
            product?.contains("MeshTracker", ignoreCase = true) == true
        ADAFRUIT_VID -> pid !in NOT_BOOTLOADER_PIDS
        else -> false
    }
}
