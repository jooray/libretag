package app.libretag.ui.map

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.osmdroid.util.BoundingBox

/** Fit: everything lands between a label's height at the top and the buttons and the sheet at the bottom. */
class MapFitTest {
    private fun merc(lat: Double) = Math.log(Math.tan(Math.PI / 4 + Math.toRadians(lat) / 2))

    /** the y of [lat] on a map [h] px high centred on [centre] at zoom [z] */
    private fun y(lat: Double, centre: Double, z: Double, h: Double) =
        h / 2 - (merc(lat) - merc(centre)) * 256.0 * Math.pow(2.0, z) / (2 * Math.PI)

    @Test fun pointsStayOffTheButtonsAndTheSheet() {
        val box = BoundingBox(48.73, 21.255, 48.68, 21.245) // taller than wide: the height decides the zoom
        val w = 1080.0; val h = 1000.0; val top = 126.0; val bottom = 260.0
        val z = TagMap.zoomFor(box, w, h, 294.0, top + bottom, 210.0, 17.0)
        val c = TagMap.centreLat(box, z, (bottom - top) / 2)
        assertEquals(top, y(box.latNorth, c, z, h), 1.0)
        assertEquals(h - bottom, y(box.latSouth, c, z, h), 1.0)
    }

    @Test fun aSinglePointKeepsTheZoomLimit() {
        val box = BoundingBox(48.70, 21.25, 48.70, 21.25)
        val z = TagMap.zoomFor(box, 1080.0, 1000.0, 294.0, 386.0, 210.0, 17.0)
        assertTrue("$z", z <= 17.0)
        assertEquals(48.70, TagMap.centreLat(box, z, 0.0), 1e-6)
    }
}
