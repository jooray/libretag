package app.libretag.usb.dfu

import app.libretag.BuildConfig
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** Boards may ship different firmware versions: a tag is only offered what its own board's package holds. */
class BundledFirmwareTest {
    @Test fun `an unknown board gets the lowest bundled version`() {
        assertEquals("0.12.0", BundledFirmware.lowest(listOf("0.12.1", "0.12.0", "0.12.0")))
        assertEquals("0.9.7", BundledFirmware.lowest(listOf("0.9.7", "0.12.1")))
        assertNull(BundledFirmware.lowest(emptyList()))
    }

    @Test fun `every bundled board is offered its own version`() {
        for (e in (BuildConfig.FIRMWARE_DFU_PACKAGES + ";" + BuildConfig.FIRMWARE_ESP_IMAGES).split(';').filter { it.isNotBlank() }) {
            val (board, _, version) = e.split(':')
            assertEquals(version, BundledFirmware.latestFor(board))
        }
        assertEquals(BuildConfig.FIRMWARE_LATEST, BundledFirmware.latestFor("a_board_without_a_package"))
    }
}
