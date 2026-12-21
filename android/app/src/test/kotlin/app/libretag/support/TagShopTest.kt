package app.libretag.support

import org.junit.Assert.assertEquals
import org.junit.Test

class TagShopTest {
    @Test
    fun hardwareSectionInTheAppLanguage() {
        assertEquals("https://cypherpunk.today/libretag/#hardware", TagShop.url("en"))
        assertEquals("https://cypherpunk.today/libretag/sk/#hardware", TagShop.url("sk"))
        assertEquals("https://cypherpunk.today/libretag/de/#hardware", TagShop.url("de-AT"))
        assertEquals("https://cypherpunk.today/libretag/nl/#hardware", TagShop.url("NL"))
        assertEquals("https://cypherpunk.today/libretag/#hardware", TagShop.url("fr"))
    }
}
