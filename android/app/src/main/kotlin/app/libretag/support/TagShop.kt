package app.libretag.support

/**
 * "No tag yet?": the Hardware section of the website, in the app's language. The section names the two
 * Seeed boards with the project's affiliate links, their disclosure and the coupon, so the app itself
 * carries no shop link. Opened in the browser with ACTION_VIEW; the app sends nothing itself.
 */
object TagShop {
    private const val SITE = "https://cypherpunk.today/libretag/"
    private val SITE_LANGUAGES = setOf("sk", "cs", "de", "es", "nl")

    fun url(language: String): String {
        val lang = language.lowercase().take(2)
        return SITE + (if (lang in SITE_LANGUAGES) "$lang/" else "") + "#hardware"
    }
}
