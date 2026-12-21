package app.libretag.usb

/**
 * The standalone LibreTag bridge on a Heltec board (ZephCore `main_bridge.cpp`, docs/design/fw-bridge-esp32.md):
 * its `status`, `version`, `wifi scan` and `relay list` answers, and the areas the app offers for its
 * radio preset and flood scopes. Pure, unit tested.
 */
data class BridgeStatus(
    val id: String,
    val npub: String? = null,
    /** connected, disconnected or unconfigured */
    val wifi: String? = null,
    val ssid: String? = null,
    val ip: String? = null,
    val clockSynced: Boolean = false,
    val relaysUp: Int? = null,
    val relaysTotal: Int? = null,
    val preset: String? = null,
    val freq: String? = null,
    val bw: String? = null,
    val sf: Int? = null,
    val cr: Int? = null,
    val txDbm: Int? = null,
    val regions: List<String> = emptyList(),
    val roadUplink: Boolean? = null,
    val roadDownlink: Boolean? = null,
    val geo: String? = null,
    val uptimeS: Long? = null,
) {
    val wifiConnected: Boolean get() = wifi == "connected"
    val online: Boolean get() = wifiConnected && (relaysUp ?: 0) > 0

    companion object {
        private val ID = Regex("""LIBRETAG BRIDGE ([0-9a-fA-F]{16})""")

        /** Null when the lines are not a bridge's `status` (a tag prints `LIBRETAG ID`). */
        fun parse(lines: List<String>): BridgeStatus? {
            val id = lines.firstNotNullOfOrNull { ID.find(it)?.groupValues?.get(1) } ?: return null
            var s = BridgeStatus(id.lowercase())
            for (l in lines) {
                val w = l.split(' ').filter { it.isNotEmpty() }
                if (w.isEmpty()) continue
                fun kv(key: String) = w.firstOrNull { it.startsWith("$key=") }?.substringAfter('=')?.takeIf { it != "-" && it != "none" }
                s = when (w[0]) {
                    "npub" -> s.copy(npub = w.getOrNull(1))
                    "wifi" -> s.copy(wifi = w.getOrNull(1), ssid = l.substringAfter("ssid=", "").substringBefore(" ip=").takeIf { it.isNotEmpty() && it != "-" }, ip = kv("ip"))
                    "clock" -> s.copy(clockSynced = w.getOrNull(1) == "synced")
                    "relays" -> w.getOrNull(1)?.split('/')?.let { p -> s.copy(relaysUp = p.getOrNull(0)?.toIntOrNull(), relaysTotal = p.getOrNull(1)?.toIntOrNull()) } ?: s
                    "radio" -> if (w.size >= 6) s.copy(preset = w[1], freq = w[2], bw = w[3], sf = w[4].toIntOrNull(), cr = w[5].toIntOrNull(),
                        txDbm = kv("tx")?.toIntOrNull()) else s
                    "regions" -> s.copy(regions = w.getOrNull(1)?.split(',')?.filter { it.isNotEmpty() } ?: emptyList())
                    "road" -> s.copy(roadUplink = kv("uplink")?.let { it == "on" }, roadDownlink = kv("downlink")?.let { it == "on" })
                    "geo" -> s.copy(geo = w.getOrNull(1)?.takeIf { it != "off" })
                    "uptime" -> s.copy(uptimeS = w.getOrNull(1)?.toLongOrNull())
                    else -> s
                }
            }
            return s
        }

        /** `LibreTag Bridge fw=<ver> board=<name>` → (version, board id the app's firmware tables use) */
        fun parseVersion(lines: List<String>): Pair<String?, String?> {
            val l = lines.firstOrNull { it.startsWith("LibreTag Bridge") } ?: return null to null
            val fw = l.substringAfter("fw=", "").substringBefore(' ').takeIf { it.isNotEmpty() }
            val name = l.substringAfter("board=", "").trim()
            return fw to boardId(name)
        }

        /** ZephCore's CONFIG_ZEPHCORE_BOARD_NAME to the build's board id. */
        fun boardId(name: String): String? = when {
            name.contains("V4.3", true) || name.contains("v43", true) -> "heltec_wifi_lora32_v43"
            name.contains("V3", true) -> "heltec_wifi_lora32_v3"
            else -> null
        }
    }
}

/** One network from `wifi scan`: `AP <rssi> <open|wpa> <ssid…>`. */
data class BridgeAp(val rssi: Int, val open: Boolean, val ssid: String) {
    companion object {
        fun parse(lines: List<String>): List<BridgeAp> = lines.mapNotNull { l ->
            if (!l.startsWith("AP ")) return@mapNotNull null
            val p = l.split(' ', limit = 4)
            if (p.size < 4) return@mapNotNull null
            BridgeAp(p[1].toIntOrNull() ?: return@mapNotNull null, p[2] == "open", p[3])
        }.groupBy { it.ssid }.map { (_, v) -> v.maxBy { it.rssi } }.sortedByDescending { it.rssi }
    }
}

/** One relay from `relay list`: `RELAY <idx> <state> <url> [(note)]`. */
data class BridgeRelay(val index: Int, val state: String, val url: String) {
    companion object {
        fun parse(lines: List<String>): List<BridgeRelay> = lines.mapNotNull { l ->
            val p = l.split(' ').filter { it.isNotEmpty() }
            if (p.size < 4 || p[0] != "RELAY") return@mapNotNull null
            BridgeRelay(p[1].toIntOrNull() ?: return@mapNotNull null, p[2], p[3])
        }
    }
}

/**
 * Where a bridge stands: the radio preset of the country and the flood scopes to listen in, narrowest
 * first (docs/nostr-mesh-bridge.md, "Regions to configure"): the bridge's own kraj, the neighbouring
 * kraje it may hear tags from, the Slovak macro-region, then the country. At most 8 (the firmware's limit).
 */
object BridgeAreas {
    /** A kraj: its neighbours inside the country, the macro-region, and the neighbour countries on the same radio it borders. */
    data class Area(val scope: String, val neighbours: List<String>, val macro: String? = null, val borders: List<String> = emptyList())
    /**
     * A country the firmware knows (lt_country_grid.c, bridge_config.cpp): its ISO code, the bridge's preset name,
     * its kraje (only SK and CZ have them) and, for a country without kraje, the neighbours on the same radio.
     */
    data class Country(val code: String, val iso: String, val preset: String, val areas: List<Area> = emptyList(), val borders: List<String> = emptyList())

    // Slovakia and Hungary share the radio (869.618, SF7): a tag near that border also floods in the other's scope
    private val SK = Country("sk", "SK", "sk", listOf(
        Area("sk-ba", listOf("sk-tt"), "sk-zapad", listOf("hu")),
        Area("sk-tt", listOf("sk-ba", "sk-tn", "sk-nr"), "sk-zapad", listOf("hu")),
        Area("sk-tn", listOf("sk-tt", "sk-nr", "sk-za", "sk-bb"), "sk-zapad"),
        Area("sk-nr", listOf("sk-tt", "sk-tn", "sk-bb"), "sk-zapad", listOf("hu")),
        Area("sk-za", listOf("sk-tn", "sk-bb", "sk-po"), "sk-stred"),
        Area("sk-bb", listOf("sk-nr", "sk-tn", "sk-za", "sk-po", "sk-ke"), "sk-stred", listOf("hu")),
        Area("sk-po", listOf("sk-ke", "sk-za", "sk-bb"), "sk-vychod"),
        Area("sk-ke", listOf("sk-po", "sk-bb"), "sk-vychod", listOf("hu")),
    ))

    // meshcore.cz has no macro-regions: kraj, then the country (SPEC.md, flood scope). Its radio (869.432) is its own.
    private val CZ = Country("cz", "CZ", "cz", listOf(
        Area("cz-pha", listOf("cz-stc")),
        Area("cz-stc", listOf("cz-pha", "cz-jhc", "cz-plz", "cz-ulk", "cz-lbk", "cz-hkk", "cz-pak", "cz-vys")),
        Area("cz-jhc", listOf("cz-stc", "cz-plz", "cz-vys", "cz-jmk")),
        Area("cz-plz", listOf("cz-kvk", "cz-ulk", "cz-stc", "cz-jhc")),
        Area("cz-kvk", listOf("cz-plz", "cz-ulk")),
        Area("cz-ulk", listOf("cz-kvk", "cz-plz", "cz-stc", "cz-lbk")),
        Area("cz-lbk", listOf("cz-ulk", "cz-stc", "cz-hkk")),
        Area("cz-hkk", listOf("cz-lbk", "cz-stc", "cz-pak")),
        Area("cz-pak", listOf("cz-hkk", "cz-stc", "cz-vys", "cz-jmk", "cz-olk")),
        Area("cz-vys", listOf("cz-stc", "cz-jhc", "cz-jmk", "cz-pak")),
        Area("cz-jmk", listOf("cz-vys", "cz-pak", "cz-olk", "cz-zlk", "cz-jhc")),
        Area("cz-olk", listOf("cz-pak", "cz-jmk", "cz-zlk", "cz-msk")),
        Area("cz-zlk", listOf("cz-jmk", "cz-olk", "cz-msk")),
        Area("cz-msk", listOf("cz-olk", "cz-zlk")),
    ))

    // Austria: Bundesländer with the macro-regions ost, süd and west (lt_subregion_grid.c at_macros);
    // EU narrow radio, shared with Germany and Switzerland
    private val AT = Country("at", "AT", "eu", listOf(
        Area("at-bgld", listOf("at-noe", "at-stmk"), "at-ost"),
        Area("at-ktn", listOf("at-stmk", "at-sbg", "at-t"), "at-sued"),
        Area("at-noe", listOf("at-w", "at-ooe", "at-stmk", "at-bgld"), "at-ost"),
        Area("at-ooe", listOf("at-noe", "at-stmk", "at-sbg"), "at-west", listOf("de")),
        Area("at-sbg", listOf("at-ooe", "at-stmk", "at-ktn", "at-t"), "at-west", listOf("de")),
        Area("at-stmk", listOf("at-noe", "at-ooe", "at-sbg", "at-ktn", "at-bgld"), "at-sued"),
        Area("at-t", listOf("at-sbg", "at-ktn", "at-vbg"), "at-west", listOf("de", "ch")),
        Area("at-vbg", listOf("at-t"), "at-west", listOf("de", "ch")),
        Area("at-w", listOf("at-noe"), "at-ost"),
    ))

    // Germany: Länder, no macro-regions; EU narrow radio like Austria, Switzerland and Poland
    private val DE = Country("de", "DE", "de", listOf(
        Area("de-bb", listOf("de-be", "de-mv", "de-ni", "de-st", "de-sn"), borders = listOf("pl")),
        Area("de-be", listOf("de-bb")),
        Area("de-bw", listOf("de-by", "de-he", "de-rp"), borders = listOf("ch", "at")),
        Area("de-by", listOf("de-bw", "de-he", "de-th", "de-sn"), borders = listOf("at")),
        Area("de-hb", listOf("de-ni")),
        Area("de-he", listOf("de-ni", "de-th", "de-by", "de-bw", "de-rp", "de-nw")),
        Area("de-hh", listOf("de-sh", "de-ni")),
        Area("de-mv", listOf("de-sh", "de-ni", "de-bb"), borders = listOf("pl")),
        Area("de-ni", listOf("de-hb", "de-hh", "de-sh", "de-mv", "de-bb", "de-st", "de-th", "de-he", "de-nw")),
        Area("de-nw", listOf("de-ni", "de-he", "de-rp")),
        Area("de-rp", listOf("de-nw", "de-he", "de-bw", "de-sl")),
        Area("de-sh", listOf("de-hh", "de-ni", "de-mv")),
        Area("de-sl", listOf("de-rp")),
        Area("de-sn", listOf("de-bb", "de-st", "de-th", "de-by"), borders = listOf("pl")),
        Area("de-st", listOf("de-ni", "de-bb", "de-sn", "de-th")),
        Area("de-th", listOf("de-ni", "de-st", "de-sn", "de-by", "de-he")),
    ))

    // the Netherlands: provinces, no macro-regions; its radio (SF7) differs from Germany's
    private val NL = Country("nl", "NL", "nl", listOf(
        Area("nl-dr", listOf("nl-gr", "nl-fr", "nl-ov")),
        Area("nl-fl", listOf("nl-ov", "nl-ge", "nl-ut", "nl-nh", "nl-fr")),
        Area("nl-fr", listOf("nl-gr", "nl-dr", "nl-ov", "nl-fl")),
        Area("nl-ge", listOf("nl-ov", "nl-fl", "nl-ut", "nl-zh", "nl-nb", "nl-li")),
        Area("nl-gr", listOf("nl-fr", "nl-dr")),
        Area("nl-li", listOf("nl-nb", "nl-ge")),
        Area("nl-nb", listOf("nl-ze", "nl-zh", "nl-ge", "nl-li")),
        Area("nl-nh", listOf("nl-zh", "nl-ut", "nl-fl")),
        Area("nl-ov", listOf("nl-dr", "nl-fr", "nl-fl", "nl-ge")),
        Area("nl-ut", listOf("nl-nh", "nl-zh", "nl-ge", "nl-fl")),
        Area("nl-ze", listOf("nl-zh", "nl-nb")),
        Area("nl-zh", listOf("nl-nh", "nl-ut", "nl-ge", "nl-nb", "nl-ze")),
    ))

    // the kraje / Länder of SK, CZ, AT, DE, NL (lt_subregion_grid.c); HU, PL and CH have one scope each
    val countries: List<Country> = listOf(
        SK, CZ, AT, DE, NL,
        Country("hu", "HU", "hu", borders = listOf("sk")),
        Country("pl", "PL", "pl", borders = listOf("de")),
        Country("ch", "CH", "ch", borders = listOf("de", "at")),
    )

    const val MAX_REGIONS = 8

    fun country(code: String): Country? = countries.firstOrNull { it.code == code }

    /** Neighbour countries on the same radio a bridge at [scope] (a kraj or a country) may border. */
    fun bordersOf(scope: String): List<String> {
        val c = countryOf(scope) ?: return emptyList()
        return if (scope == c.code) c.borders else c.areas.firstOrNull { it.scope == scope }?.borders ?: emptyList()
    }

    /**
     * The scope list for a bridge at [scope] (a kraj, or a country without kraje): own kraj, neighbours,
     * macro-region, country, then the neighbour countries in [borders] it is close to (the tag's border level,
     * PROTOCOL.md 2.7). At most 8; the country and the borders are always kept.
     */
    fun regionsFor(scope: String, borders: List<String> = emptyList()): List<String> {
        val c = countryOf(scope) ?: return listOf(scope) + borders
        val tail = listOf(c.code) + borders.filter { it != c.code }.distinct()
        if (scope == c.code) return tail.take(MAX_REGIONS)
        val a = c.areas.firstOrNull { it.scope == scope } ?: return (listOf(scope) + tail).distinct().take(MAX_REGIONS)
        val head = (listOf(a.scope) + a.neighbours + listOfNotNull(a.macro)).distinct().take(maxOf(1, MAX_REGIONS - tail.size))
        return (head + tail).take(MAX_REGIONS)
    }

    fun countryOf(scope: String): Country? = countries.firstOrNull { scope == it.code || scope.startsWith(it.code + "-") }
}
