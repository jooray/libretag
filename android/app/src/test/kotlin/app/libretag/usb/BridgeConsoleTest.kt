package app.libretag.usb

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class BridgeConsoleTest {
    // the answer of a fresh Heltec V3 bridge (0.18.0), as printed on 2026-12-21
    private val fresh = listOf(
        "status",
        "LIBRETAG BRIDGE d816bf8d2591f0b9",
        "npub npub1mqttlrf9j8ctnfwywtjku6yl77y605vvnztnsccjv28v5qrm6cmswz8pch",
        "wifi unconfigured ssid=- ip=none",
        "clock unsynced 0",
        "relays 0/2",
        "radio cz 869.432 62.5 7 5 tx=22",
        "regions cz-jmk,cz-vys,cz-pak,cz-olk,cz-zlk,cz",
        "road uplink=on downlink=off lt2_open=on dm4x=on note=off tls=off",
        "geo off",
        "uptime 3",
    )

    @Test fun parsesStatus() {
        val b = BridgeStatus.parse(fresh)!!
        assertEquals("d816bf8d2591f0b9", b.id)
        assertEquals("unconfigured", b.wifi)
        assertNull(b.ssid)
        assertNull(b.ip)
        assertEquals(0, b.relaysUp); assertEquals(2, b.relaysTotal)
        assertEquals("cz", b.preset); assertEquals("869.432", b.freq); assertEquals(7, b.sf); assertEquals(5, b.cr); assertEquals(22, b.txDbm)
        assertEquals(listOf("cz-jmk", "cz-vys", "cz-pak", "cz-olk", "cz-zlk", "cz"), b.regions)
        assertEquals(true, b.roadUplink); assertEquals(false, b.roadDownlink)
        assertNull(b.geo)
        assertEquals(3L, b.uptimeS)
        assertFalse(b.online)
    }

    @Test fun ssidWithSpacesAndOnline() {
        val b = BridgeStatus.parse(listOf("LIBRETAG BRIDGE 0011223344556677", "wifi connected ssid=My Home Net ip=192.168.1.20", "clock synced 1766300000", "relays 2/2"))!!
        assertEquals("My Home Net", b.ssid)
        assertEquals("192.168.1.20", b.ip)
        assertTrue(b.clockSynced)
        assertTrue(b.online)
    }

    @Test fun aTagIsNotABridge() {
        assertNull(BridgeStatus.parse(listOf("LIBRETAG ID b5cee5b3165e9d4e", "battery 100% (4367 mV)")))
    }

    @Test fun version() {
        assertEquals("1.18.2-zephcore" to "heltec_wifi_lora32_v3", BridgeStatus.parseVersion(listOf("LibreTag Bridge fw=1.18.2-zephcore board=Heltec V3")))
        assertEquals("heltec_wifi_lora32_v43", BridgeStatus.parseVersion(listOf("LibreTag Bridge fw=x board=Heltec V4.3")).second)
        assertEquals(null to null, BridgeStatus.parseVersion(listOf("LibreTag tracker 0.12.0")))
    }

    @Test fun scanKeepsStrongestPerSsid() {
        val aps = BridgeAp.parse(listOf("wifi scan", "AP -70 wpa Home", "AP -50 wpa Home", "AP -80 open Café Wi Fi", "END 3"))
        assertEquals(listOf("Home", "Café Wi Fi"), aps.map { it.ssid })
        assertEquals(-50, aps[0].rssi)
        assertTrue(aps[1].open)
    }

    @Test fun relays() {
        val r = BridgeRelay.parse(listOf("RELAY 0 idle wss://nostr.cypherpunk.today", "RELAY 1 up wss://relay.primal.net (tls)", "END 2"))
        assertEquals(2, r.size); assertEquals("up", r[1].state); assertEquals("wss://relay.primal.net", r[1].url)
    }

    @Test fun areas() {
        assertEquals(listOf("sk-ba", "sk-tt", "sk-zapad", "sk"), BridgeAreas.regionsFor("sk-ba"))
        assertEquals(listOf("cz-jmk", "cz-vys", "cz-pak", "cz-olk", "cz-zlk", "cz-jhc", "cz"), BridgeAreas.regionsFor("cz-jmk"))
        // never more than the firmware's 8, the country always last
        val stc = BridgeAreas.regionsFor("cz-stc")
        assertEquals(8, stc.size); assertEquals("cz", stc.last())
        BridgeAreas.countries.flatMap { it.areas }.forEach { assertTrue(BridgeAreas.regionsFor(it.scope, BridgeAreas.bordersOf(it.scope)).size <= 8) }
    }

    @Test fun countriesWithoutKrajeAndBorders() {
        // Austria uses the EU narrow preset and one country scope; near Germany it listens there too
        assertEquals("eu", BridgeAreas.country("at")!!.preset)
        assertEquals(listOf("at"), BridgeAreas.regionsFor("at"))
        assertEquals(listOf("at", "de"), BridgeAreas.regionsFor("at", listOf("de")))
        // a Slovak kraj on the Hungarian border: home levels first, the neighbour's scope last
        assertEquals(listOf("hu"), BridgeAreas.bordersOf("sk-ke"))
        assertEquals(listOf("sk-ke", "sk-po", "sk-bb", "sk-vychod", "sk", "hu"), BridgeAreas.regionsFor("sk-ke", listOf("hu")))
        assertEquals(emptyList<String>(), BridgeAreas.bordersOf("sk-po"))
        // Czechia has its own radio: no same-radio neighbours
        assertTrue(BridgeAreas.countries.first { it.code == "cz" }.areas.all { it.borders.isEmpty() })
        // Austria: Bundesland, neighbours, macro-region, country, then the same-radio neighbour
        assertEquals(listOf("at-vbg", "at-t", "at-west", "at", "de", "ch"), BridgeAreas.regionsFor("at-vbg", BridgeAreas.bordersOf("at-vbg")))
        assertEquals(listOf("de-sn", "de-bb", "de-st", "de-th", "de-by", "de", "pl"), BridgeAreas.regionsFor("de-sn", listOf("pl")))
        assertTrue(BridgeAreas.country("nl")!!.areas.all { it.borders.isEmpty() })
        // the presets the bridge firmware knows (bridge_config.cpp)
        val known = setOf("sk", "hu", "cz", "eu", "de", "pl", "ch", "nl")
        assertTrue(BridgeAreas.countries.all { it.preset in known })
    }
}
