# Czech copy for the LibreTag website (T: main page, B: bridge page, OG: social card).
# Translated from EN; SK used as a tone reference. Tykání, „dolní a horní“ quotes, no em dashes.
from content_bridge import A, REPO, CERT
from content import NPUB

T = {
    "og_locale": "cs_CZ",
    "title": "LibreTag: otevřený GPS lokátor v síti MeshCore",
    "desc": "Otevřený GPS lokátor, který se hlásí přes mosty Nostr, a ty může provozovat kdokoli. Nepotřebuje SIM kartu ani účet a uprostřed nestojí žádný firemní server. Polohy přečtou jen tvoje klíče.",
    "og_alt": "LibreTag: GPS lokátor na infrastruktuře, kterou může provozovat kdokoli. Kde je, přečteš jen ty.",
    "skip": "Přeskočit na obsah",
    "nav_label": "Hlavní navigace",
    "nav_how": "Jak to funguje", "nav_privacy": "Soukromí", "nav_features": "Funkce", "nav_hw": "Hardware", "nav_news": "Novinky", "nav_get": "Získej", "nav_bridge": "Provozuj most",
    "news_h": "Co je v&nbsp;projektu nového",
    "news_p": "Nová vydání a&nbsp;poznámky z&nbsp;testování, které zveřejňujeme na účtu projektu na Nostru.",

    "h1": "GPS lokátor na infrastruktuře, kterou může provozovat kdokoli. Kde je, přečteš jen ty.",
    "lede": "LibreTag se většinou hlásí nejbližšímu mostu Nostr, tedy malému rádiovému uzlu s&nbsp;programem, který může provozovat kdokoli a&nbsp;kdekoli. Nepotřebuje SIM kartu ani účet a&nbsp;uprostřed nestojí žádný firemní server. Polohy přečtou jen klíče majitele. Rádiový spoj je LoRa MeshCore a&nbsp;lokátor jde přes širší síť, až když nablízku nikdo neodpoví. Když nemá GPS, aplikace ukáže oblast, ve které asi je.",
    "cta_get": "Získat aplikaci", "cta_how": "Jak to funguje",
    "status": "Stav: funkční prototyp. Lokátor běží na skutečném hardwaru. Aplikace a&nbsp;mosty jsou zatím v&nbsp;rané fázi.",
    "hero_alt": "Kmen břízy s červenobílým turistickým značením a malým visačkovým lokátorem na větvi, v pozadí mlžné kopce.",
    "plates_label": "Ukázka dvou lokátorů v aplikaci",
    "plates_cap": "Dva lokátory tak, jak je ukazuje aplikace (ukázka)",
    "p1_name": "Auto", "p1_kind": "věc", "p1_st": "Ozval se před 12&nbsp;min · další hlášení ~14:31", "p1_age": "12&nbsp;min",
    "p1_ticket": "Pípnutí · odejde ~14:31",
    "p2_name": "Batoh", "p2_kind": "věc", "p2_st": "Ozval se před 41&nbsp;min · další hlášení ~14:50",
    "p2_pos": "Bez GPS · oblast ±1,2&nbsp;km (68&nbsp;%)", "p2_age": "41&nbsp;min",

    "start_h": "Začni tady",
    "start1_h": "Pořiď si desku", "start1_p": "LibreTag běží na malých deskách LoRa s&nbsp;GPS. Testujeme na Wio Tracker L1 Pro, MeshTracker X1 má velikost karty.", "start1_a": "Podívej se na desky",
    "start2_h": "Připoj ji k&nbsp;telefonu", "start2_p": "Nainstaluj aplikaci pro Android a&nbsp;připoj desku kabelem USB-C. Aplikace do ní nahraje firmware a&nbsp;spáruje ji s&nbsp;telefonem.", "start2_a": "Získat aplikaci",
    "start3_h": "Měj poblíž most", "start3_p": "Most v&nbsp;rádiovém dosahu lokátoru předává jeho hlášení tvé aplikaci přes internet. Pokud ho tam nikdo neprovozuje, postačí telefon s&nbsp;Androidem nebo malý počítač s&nbsp;uzlem MeshCore.", "start3_a": "Spusť si most",

    "what_h": "Co to je",
    "what_p": "LibreTag je malý lokátor do auta, tašky nebo dítěti do batohu. Skoro pořád spí, probudí se, aby nahlásil, kde je, a&nbsp;než znovu usne, poslouchá tvoje příkazy.",
    "what1_h": "Rádio místo mobilní sítě",
    "what1_p": "Lokátor mluví přes LoRa protokolem MeshCore. SIM kartu nekupuješ a&nbsp;za datový balíček neplatíš. Většinou mu stačí most nebo tvůj vlastní uzel v&nbsp;dosahu.",
    "what2_h": "Žádná firma uprostřed",
    "what2_p": "Mezi lokátorem a&nbsp;telefonem jsou mosty a&nbsp;relaye Nostr a&nbsp;provozovat je může kdokoli, kdekoli. Polohy nedrží žádný firemní server a&nbsp;účet si nezakládáš. Hlášení jsou šifrovaná, takže je přečtou jen klíče majitele.",
    "what3_h": "Spárování kabelem",
    "what3_p": "Lokátor spáruješ kabelem USB-C. Pozdější změny jdou přes kabel nebo přes Bluetooth.",

    "how_h": "Jak to funguje",
    "how_p": "Lokátor většinu času spí, aby šetřil baterii. Probuzení, při kterém se hlásí, probíhá takhle.",
    "c1_h": "Spánek", "c1_p": "Většinu času. Čas probuzení se mírně mění, takže z&nbsp;něj nikdo nevyčte pravidelnost.",
    "c2_h": "Hledání GPS", "c2_p": "Chvíli čeká na polohu a&nbsp;poznamená si, které repeatery slyší.",
    "c3_h": "Hlášení", "c3_p": "Odejde jeden zapečetěný paket, nejdřív jako tichý pozdrav, který slyší jen rádia v&nbsp;dosahu. Nic jiného se nevysílá.",
    "c4_h": "Poslech", "c4_p": "Krátké okno. Přijde sem potvrzení z&nbsp;tvé aplikace i tvůj příkaz, přes mesh síť nebo, když je telefon nablízku, přes Bluetooth.",
    "c5_h": "Zase spánek", "c5_p": "Pokud přišel příkaz, provede se teď. Pokud pozdrav nikdo nepotvrdil a&nbsp;lokátor se pohnul nebo je dlouho bez potvrzení, hlášení půjde nejdřív do širší sítě.",
    "mesh_h": "Přes mesh síť",
    "mesh_p": "První paket je pozdrav bez skoků: slyší ho rádia v&nbsp;dosahu a&nbsp;repeatery ho neposílají dál. Aplikace odpoví přes tvůj uzel nebo most krátkým potvrzením, které umí vytvořit jen klíče majitele.",
    "nostr_h": "Přes mosty do Nostru",
    "nostr_p": "Most je uzel MeshCore a&nbsp;malý program, který to, co slyší, publikuje na relaye Nostru, takže aplikace najde lokátor i&nbsp;v&nbsp;jiném městě nebo jiné zemi. Nic nedešifruje a&nbsp;provozovat ho může kdokoli. <a href=\"bridge/\">Spusť vlastní most</a>.",
    "more": "Více",
    "mesh_more": "Když pozdrav nikdo nepotvrdí nebo se stane něco důležitého, pošle lokátor hlášení dál přes repeatery, nejdřív v&nbsp;nejužší oblasti, ve které most poslouchá. Je to záloha: lokátor, který zůstává u&nbsp;mostu nebo u&nbsp;tvého uzlu, ji obvykle nepotřebuje. Telefon připojený k&nbsp;tvému uzlu slyší pozdrav přímo a&nbsp;uzel umí poslat příkaz rovnou lokátoru v&nbsp;dosahu. Zatím na to potřebuješ MeshCore Hub, viz <a href=\"#own-node\">Vlastní uzel</a>.",
    "nostr_more": "Most podepisuje každé hlášení náhodným klíčem. Potvrzení a&nbsp;příkazy jdou stejnou cestou: aplikace nechá příkaz ve schránce na Nostru a&nbsp;most, který lokátor slyšel, ho pošle, když lokátor poslouchá. Mosty se na Nostru ohlašují, takže aplikace umí adresovat příkaz těm, které tvůj lokátor slyšely. Čím víc mostů, tím odolnější je síť a&nbsp;tím tišší mesh.",
    "cmd_more": "V&nbsp;režimu Ztracený se lokátor omezenou dobu hlásí častěji. Sledování dělá totéž v&nbsp;intervalu, který si vybereš. Oba se dají ukončit dřív. „Otevřít Bluetooth na dálku“ požádá lokátor, aby poslouchal přes Bluetooth. Aplikace také ukazuje, kam se příkaz dostal: „Pípnutí · odejde ~14:31“ a&nbsp;potom „potvrzeno“, jakmile lokátor odpoví. Je-li telefon u&nbsp;lokátoru, příkaz jde přes Bluetooth, jinak z&nbsp;tvého vlastního uzlu, pokud je lokátor v&nbsp;jeho dosahu, a&nbsp;přes mosty, pokud nedosáhne ani jeden.",
    "shot_tag_alt": "Aplikace LibreTag s otevřeným jedním lokátorem: jeho poslední poloha na mapě a příkaz čekající na příští probuzení lokátoru.",
    "shot_tag_cap": "Příkaz čeká, až se lokátor probudí.",
    "shot_map_alt": "Aplikace LibreTag zobrazuje lokátor bez GPS jako dva kruhy na mapě, pro 68 a 95 procent.",
    "shot_map_cap": "Bez GPS aplikace nakreslí oblast.",
    "how_note": "Bez vlastního uzlu aplikace funguje přes kabel USB nebo Bluetooth (spárování a&nbsp;nastavení) a&nbsp;přes Nostr. Hlášení a&nbsp;příkazy pak jdou přes mosty mezi MeshCore a&nbsp;Nostrem, takže most musí být v&nbsp;dosahu lokátoru, v&nbsp;jeho zemi nebo oblasti. Když žádný most nablízku není, přes Nostr žádná hlášení nedorazí.",
    "cmd_h": "Příkazy",
    "cmd_p": "Můžeš zapnout režim Ztracený, na chvíli zapnout Sledování, nechat lokátor pípnout nebo vyhledat zařízení Bluetooth v&nbsp;jeho okolí. Lokátor spí, takže příkaz odejde, až bude příště poslouchat, a&nbsp;aplikace ti řekne kdy.",

    "nogps_h": "Bez GPS dostaneš oblast a&nbsp;míru jistoty",
    "nogps_p1": "V garáži nebo pod hustým porostem může lokátor ztratit GPS. Každé hlášení proto nese až pět repeaterů MeshCore, které lokátor zachytil, a&nbsp;jeho poslední polohu GPS s&nbsp;časem.",
    "nogps_p2": "Aplikace je porovná s&nbsp;veřejnou mapou repeaterů (asi 55&nbsp;000 repeaterů, stáhne se jednou a&nbsp;po 30&nbsp;dnech se obnoví) a&nbsp;nakreslí dvě oblasti, jednu na 68&nbsp;% a&nbsp;druhou na 95&nbsp;%. Když si kód sdílí víc repeaterů, aplikace řekne, že to neumí určit, a&nbsp;nehádá.",
    "nogps_p3": "Na skutečných datech se odhad mýlil asi o&nbsp;1 až 1,4&nbsp;km. Ber ho jako místo, kde začít hledat. Tvoje polohy se nikdy neposílají geokódovací službě.",
    "map_title": "Mapa s odhadnutou oblastí", "map_desc": "Mapa se čtyřmi repeatery, značkou lokátoru uprostřed a dvěma přerušovanými kruhy, vnitřním na 68 procent a vnějším na 95 procent.",
    "map_cap": "Ilustrace se syntetickými daty. Čtverce jsou repeatery, které lokátor zachytil.",

    "priv_h": "Přečíst to může jen majitel",
    "priv_p": "Každou funkci posuzujeme podle toho, co se z&nbsp;ní dozví zloděj se zařízením v&nbsp;ruce, provozovatel relaye nebo někdo s&nbsp;rádiem. Technické podrobnosti jsou v <a href=\"https://github.com/jooray/libretag/blob/main/PROTOCOL.md\" rel=\"noopener\" target=\"_blank\">PROTOCOL.md</a>.",
    "priv1_h": "Zapečetěná hlášení",
    "priv1_p": "Hlášení jsou šifrovaná tak, aby z&nbsp;jednoho na druhé nebyl vidět žádný vzor.",
    "priv2_h": "Pokaždé nová značka",
    "priv2_p": "Každé hlášení nese značku, která se pořád mění, místo stálé identity. Jen ty umíš říct, ke kterému lokátoru paket patří.",
    "priv3_h": "Račna",
    "priv3_p": "Klíče se posouvají dál, jak lokátor hlásí, a&nbsp;staré se v&nbsp;lokátoru přepíšou. Kdo lokátor ukradne a&nbsp;vyčte, starší hlášení nepřečte.",
    "priv4_h": "Zamčený port USB",
    "priv4_p": "Po spárování klíč lokátor opustí a&nbsp;jeho konzole USB se zamkne. Odemknout ji umí jen tvoje aplikace.",
    "honest_h": "Co vidí pozorovatel s&nbsp;rádiem",
    "honest_p": "Že se vysílalo hlášení LibreTag a&nbsp;zhruba odkud, podle prvního repeateru na cestě. Nevidí, o&nbsp;který lokátor šlo, ani co hlášení říká. Samotný kanál #libretag je veřejný. Dokud lokátor poslouchá přes Bluetooth, telefon nablízku vidí zařízení, které vysílá ze soukromé adresy, ale ne který lokátor to je, a&nbsp;bez tvého klíče lokátor na nic neodpoví.",
    "priv5_h": "Podepsané příkazy",
    "priv5_p": "Každé hlášení odkazuje na klíč, kterým můžeš podepisovat jen ty a&nbsp;lidé, kterým jsi dal ovládání lokátoru. Mosty posílají jen příkazy jím podepsané, takže cizí člověk nedonutí most poslat lokátoru cokoli.",

    "feat_h": "Co funguje dnes",
    "features": [
        ("Tiché zóny a&nbsp;tichá zařízení", "Označ místo, kde lokátor obvykle bývá, třeba doma nebo v&nbsp;garáži, a&nbsp;lokátor tam mlčí: rádia nablízku slyší krátký pozdrav a&nbsp;jakmile místo opustí, hned se ohlásí. Vybereš si, jestli ti aplikace řekne, když lokátor odejde a&nbsp;když přijde. Zaparkované auto ztichne stejně. Lokátor může mlčet i&nbsp;tehdy, když je nablízku zařízení, které nosíš a&nbsp;které má stálou identitu Bluetooth, třeba prsten, hodinky nebo naslouchátko. Pro případ, že by ho ukradli spolu s&nbsp;lokátorem, zřídka pošle kontrolní hlášení. Telefon mění adresu Bluetooth, takže se na to hodí jen výjimečně."),
        ("Režim Ztracený a&nbsp;Sledování", "Režim Ztracený nutí lokátor hlásit se častěji, na omezenou dobu, a&nbsp;přežije restart. Sledování hlásí v&nbsp;intervalu, který si vybereš, také na omezenou dobu. U&nbsp;mostu nebo u&nbsp;tvého uzlu hlášení zůstávají místní, jinde jdou přes repeatery. Režim Ztracený zatěžuje mesh nejvíc, zapni ho tedy, jen když ho potřebuješ. V&nbsp;běžném režimu si vybereš, jak často lokátor hlásí, a&nbsp;může se probudit i&nbsp;častěji, než hlásí, jen aby poslouchal příkazy, což šetří baterii. Sken Bluetooth na příkaz ti řekne, jaká zařízení jsou kolem lokátoru, a&nbsp;režim Ztracený ho přidá sám."),
        ("Ohleduplnost k&nbsp;mesh síti", "Většinu času lokátor nevysílá nic, co by repeatery přenášely. Hlášení je pozdrav bez skoků, který žádný repeater neposílá dál, takže lokátor u&nbsp;mostu nebo u&nbsp;tvého uzlu síť vůbec nezatěžuje. Přes repeatery ho posílá jen výjimečně, a&nbsp;čím víc mostů, tím vzácněji. Lokátor omezuje, kolik vysílá, i&nbsp;při Sledování a&nbsp;v&nbsp;režimu Ztracený, na příkazy pořád odpovídá a&nbsp;při příliš slabé baterii mlčí."),
        ("Historie a&nbsp;časová osa", "Připoj lokátor kabelem nebo přes Bluetooth a&nbsp;aplikace zkopíruje historii uloženou v&nbsp;něm, šifrovaně. Procházíš ji po dnech posuvníkem přes hlášení a&nbsp;mapa i&nbsp;stav jdou za posuvníkem."),
        ("Nastavení přes Bluetooth", "Po restartu lokátor několik minut poslouchá přes Bluetooth. Aplikace se připojí bez kabelu a&nbsp;zvládne všechno, co kabel, kromě aktualizace firmwaru, nového klíče a&nbsp;zrušení spárování. Restart můžeš i&nbsp;vynechat: Otevřít Bluetooth na dálku požádá lokátor, aby poslouchal při nejbližší kontrole, a&nbsp;aplikace ukáže, kdy to bude. Potřebuješ Android 12 nebo novější."),
        ("Baterie", "Když má aplikace dost dat, odhadne, jak dlouho ještě baterie vydrží. Tento odhad jsme zatím neověřili měřením na stole. Při slabé baterii ti aplikace pošle přímou zprávu přes Nostr z&nbsp;vlastního klíče lokátoru a&nbsp;skoro vybitý lokátor ji pošle sám přes mesh, přes kterýkoli most."),
        ("Upozornění", "Střež místo a&nbsp;aplikace spustí alarm, když se lokátor pohne o&nbsp;víc než 300&nbsp;m. Je to jediný alarm. Mlčící lokátor aplikace ukáže hned a&nbsp;upozorní tě po době, kterou si pro něj zvolíš. Dá ti vědět i&nbsp;o&nbsp;slabé baterii."),
    ],

    "next_h": "Testujeme",
    "next_plan_label": "Postavené, čeká na testy v&nbsp;terénu",
    "next_plan": [
        ("Lokátor bez GPS, který pozná místa podle Wi-Fi", "Malá deska s&nbsp;ESP32-S3 (Heltec Wireless Stick Lite V3) běží s&nbsp;firmwarem na stole. GPS nemá. Místo uložíš, když je lokátor na kabelu, a&nbsp;od té doby ho pozná podle sítí Wi-Fi, které slyší, a&nbsp;je tam potichu. Na stole to funguje. Odchod z&nbsp;místa se zatím jen simuloval a&nbsp;desku na baterii ještě nikdo nespustil. X1 ani Wio Tracker L1 Pro Wi-Fi nemají."),
        ("Poloha přes Wi-Fi", "Hlášení z&nbsp;této desky obsahuje seznam sítí Wi-Fi, které zachytila. Aplikace z&nbsp;nich umí určit polohu přes BeaconDB, proxy GrapheneOS nebo Apple: jen když klepneš, v&nbsp;režimu Ztracený, nebo u&nbsp;každého hlášení bez GPS. Každé vyhledání prozradí službě, jaké sítě jsou u&nbsp;lokátoru, proto je vypnuté, dokud si službu nevybereš."),
        ("Příkazy přes Bluetooth", "Když je telefon blízko lokátoru, může mu čekající příkaz předat přes Bluetooth, takže příkaz dorazí při nejbližší kontrole bez průchodu mesh sítí. Aplikace takto doručila příkaz do MeshTracker X1. Ostatní lokátory a&nbsp;telefony je ještě potřeba otestovat."),
    ],

    "uses_h": "Věci a&nbsp;lidé",
    "uses_p": "Stejný lokátor, v&nbsp;aplikaci nastavený jinak.",
    "things_h": "Věci: auto, taška, klíče",
    "things_ul": "<li>Dokud máš nablízku zařízení, které nosíš, lokátor mlčí, protože jste spolu. Zloděj tvoje hodinky nenosí.</li><li>Zřídkavé kontrolní hlášení pokryje případ, kdy to zařízení ukradli spolu s&nbsp;autem.</li><li>Ticho po zaparkování zabrání zaparkovanému autu rozesílat „pořád tu“ přes repeatery. Zóny ho utiší doma.</li>",
    "things_limit": "Krádeži nezabrání. Řekne ti, kde věc byla při posledním hlášení, a&nbsp;kde je teď, pokud se ještě hlásí. Zloděj, který lokátor najde a&nbsp;vyndá, stopu přeruší.",
    "people_h": "Lidé: dítě nebo ty",
    "people_ul": "<li>Tvůj telefon lokátor neutiší, protože telefon může někdo vzít s&nbsp;sebou. Mlčí jen ve svých zónách.</li><li>Ticho po zaparkování je vypnuté.</li><li>V běžném režimu se hlásí v&nbsp;intervalu, který si nastavíš. Když někdo mešká nebo se ztratil v&nbsp;horách, přepni na Sledování v&nbsp;krátkém intervalu.</li>",
    "people_limit": "LibreTag není certifikované bezpečnostní zařízení a&nbsp;neslibujeme, že před čímkoli někoho ochrání. Řekni to člověku, který ho nosí. Lokátor na dospělém potřebuje jeho souhlas.",

    "cta_video": "Podívej se na video (9 min, slovensky)",
    "video_h": "Podívej se na video (9 minut, slovensky)",
    "video_p": "O čem LibreTag je a&nbsp;jak se hlášení dostane k&nbsp;tvému telefonu. Video je ve slovenštině.",
    "video_label": "Vysvětlující video o LibreTagu, slovensky",
    "video_fallback": "Tvůj prohlížeč toto video nepřehraje.",

    "hw_h": "Hardware",
    "hw_p": "Firmware LibreTag je sada záplat na ZephCore. K&nbsp;instalaci nepotřebuješ počítač: připoj desku kabelem USB-C k&nbsp;telefonu s&nbsp;Androidem a&nbsp;aplikace LibreTag do ní firmware nahraje.",
    "x1_role": "Běží, ještě se testuje",
    "x1_p": "Lokátor velikosti karty s&nbsp;dvoupásmovým GNSS, USB-C a&nbsp;tělem s&nbsp;krytím IP66. Je to deska, kolem které je LibreTag navržený. Firmware LibreTag na ní běží: aplikace ji spárovala, přijala její hlášení a&nbsp;poslala jí příkazy. Jak dlouho vydrží na jedno nabití a&nbsp;jak si v&nbsp;terénu vede její GPS, je potřeba ještě testovat déle. Nabídka Seeed zmiňuje Meshtastic, protože s&nbsp;ním se prodává.",
    "x1_dl": "<dt>Čip</dt><dd>nRF52840 a&nbsp;rádio LR2021</dd><dt>Baterie</dt><dd>1100&nbsp;mAh (Seeed)</dd><dt>Wi-Fi</dt><dd>nemá</dd>",
    "l1_role": "Otestované",
    "l1_p": "Deska, na které se LibreTag vyvíjí a&nbsp;testuje. Je větší než X1 a&nbsp;má displej, takže se hodí spíš do auta nebo do tašky než do kapsy. Kromě aplikace můžeš firmware nainstalovat i&nbsp;z&nbsp;počítače: dvakrát stiskni reset a&nbsp;zkopíruj soubor .uf2 na disk USB, který se objeví.",
    "l1_dl": "<dt>Čip</dt><dd>nRF52840 a&nbsp;rádio SX1262, GPS L76K</dd><dt>Baterie</dt><dd>2000&nbsp;mAh (Seeed)</dd><dt>Wi-Fi</dt><dd>nemá</dd>",
    "m3_note": "Firmware pokusně běží i&nbsp;na desce <b>Elecrow ThinkNode M3</b>. Na našem stole měla slabší rádio než Wio a&nbsp;její GPS fix, odběr ve spánku ani dosah jsme zatím neměřili.",
    "hw_buy": "Podívej se na něj u&nbsp;Seeed",
    "hw_disclose": "Oba odkazy na Seeed jsou affiliate odkazy. Když přes ně nakoupíš, projekt může dostat provizi a&nbsp;ty nic nepřiplatíš. Kupónový kód Seeed: <span class=\"coupon\">56BZ8WER</span> (u pokladny si ověř, na co platí). Odkaz na L1 Pro vede na verzi desky pro MeshCore.",

    "get_h": "Získej ho",
    "get1_h": "Aplikace pro Android", "get1_p": "Na <a href=\"https://zapstore.dev/apps/app.libretag\" rel=\"noopener\" target=\"_blank\">Zapstore</a>, který ji také aktualizuje, nebo jako podepsaný APK. Běží i na telefonech bez služeb Google, například s&nbsp;GrapheneOS. K připojení k&nbsp;vlastnímu uzlu MeshCore potřebuješ MeshCore Hub (<a href=\"#own-node\">níže</a>).", "get1_btn": "Stáhnout APK",
    "get1b_h": "Webová aplikace", "get1b_p": "Běží v&nbsp;prohlížeči přes Nostr, pro chvíle, kdy nemáš po ruce telefon. Potřebuje most blízko lokátoru.", "get1b_btn": "Otevřít webovou aplikaci",
    "get2_h": "Zdrojový kód", "get2_p": "Otevřený kód pod licencí MIT. Repozitář zatím není veřejný.", "get2_p_rel": "Otevřený kód pod licencí MIT: firmware, aplikace, mosty i tento web.", "get2_btn": "Zdrojový kód",
    "get3_h": "Provozuj most", "get3_p": "Mostem může být telefon s&nbsp;Androidem s&nbsp;aplikací LibreTag připojenou k&nbsp;tvému uzlu MeshCore, uzel na portu USB počítače s&nbsp;malým programem, nebo samostatná deska Heltec. Přes Nostr aplikace slyší lokátor jen tam, kde je most v&nbsp;jeho dosahu, takže čím víc mostů, tím víc míst, kde se dá lokátor najít.", "get3_btn": "Návod na most",
    "get4_h": "Podpoř projekt", "get4_p": "LibreTag je zdarma. Pokud ti je užitečný, můžeš podpořit jeho vývoj.", "get4_btn": "Podpořit LibreTag",
    "soon": "brzy",
    "support_url": "https://hackyourself.io/support/s/libre-tag?lang=cs&amp;ref=web",
    "foot_support": "Podpořit projekt",

    "own_h": "Vlastní uzel: MeshCore Hub",
    "own_p": "LibreTag umí používat tvoje vlastní rádio MeshCore (companion). Aplikace pak slyší hlášení lokátoru přímo a&nbsp;příkazy posílá z&nbsp;tvého uzlu. K tomu potřebuje <a href=\"https://github.com/jooray/meshcore-local-api\" rel=\"noopener\" target=\"_blank\">Local API</a>, díky kterému mohou rádio sdílet i další aplikace v&nbsp;telefonu. Oficiální MeshCore Open ho zatím nemá. <a href=\"https://cypherpunk.today/meshcorehub/cs/\" rel=\"noopener\">MeshCore Hub</a> je MeshCore Open s&nbsp;touto jednou malou změnou: stejná aplikace, sestavená z <a href=\"https://github.com/zjs81/meshcore-open/pull/628\" rel=\"noopener\" target=\"_blank\">pull requestu do MeshCore Open</a>, jen pod vlastním názvem a&nbsp;ikonou. Až změnu převezmou, bude to umět i oficiální aplikace.",
    "own_steps": "<li>Nainstaluj MeshCore Hub ze <a href=\"https://zapstore.dev/apps/today.cypherpunk.meshcorehub\" " + A + ">Zapstore</a>, který ho také aktualizuje, nebo jako APK (<a href=\"https://github.com/jooray/meshcore-open/releases/latest\" " + A + ">GitHub</a>). SHA-256 jeho podpisového certifikátu je <code class=\"fp\">" + CERT + "</code></li>"
                     "<li>Nainstaluje se vedle oficiálního MeshCore Open. K tvému rádiu může být najednou připojený jen jeden z&nbsp;nich, takže ten druhý odpoj. Kanály a&nbsp;kontakty jsou uložené v&nbsp;uzlu a&nbsp;tam také zůstanou.</li>"
                     "<li>V MeshCore Hub se připoj ke svému uzlu a&nbsp;v&nbsp;nastavení zapni <i>Zůstat připojen na pozadí</i>. Local API je zapnuté od začátku.</li>"
                     "<li>Otevři LibreTag a&nbsp;povol mu přístup, když se MeshCore Hub zeptá.</li>",
    "own_note": "Je to nepovinné. Bez toho jdou hlášení a&nbsp;příkazy přes mosty Nostr a&nbsp;nastavení přes kabel nebo Bluetooth.",

    "nostr_sec_h": "Najdeš nás na Nostru",
    "nostr_sec_p": "Novinky a&nbsp;otázky jdou přes účet projektu na Nostru.",
    "copy": "Kopírovat", "copied": "Zkopírováno",

    "foot_1": "LibreTag dělá jooray. Licence MIT.",
    "foot_2": "Tato stránka tě nesleduje: nenastavuje cookies a&nbsp;nemá analytiku. Písma a&nbsp;obrázky jsou hostované tady, kromě kanálu novinek: když se k&nbsp;němu posuneš, příspěvky a&nbsp;jejich obrázky se načtou z&nbsp;relayů Nostru a&nbsp;ze serverů s&nbsp;obrázky.",
    "foot_license": "Hardware, firmware i protokol jsou otevřené.",
}

B = {
    "b_title": "Provozuj vlastní most LibreTag",
    "b_desc": "Most LibreTag posílá šifrovaná hlášení lokátorů z mesh sítě MeshCore na relaye Nostr a odpovědi majitele vrací lokátoru. Spusť ho na telefonu s Androidem, na malém počítači nebo na samostatné desce ESP32-S3.",
    "b_og_alt": "Provozuj vlastní most LibreTag: uzel MeshCore a malý program.",
    "b_nav_what": "Co dělá", "b_nav_why": "Proč", "b_nav_phone": "Telefon", "b_nav_pc": "Počítač", "b_nav_esp": "ESP32-S3",
    "b_nav_check": "Ověření", "b_nav_tell": "Dej vědět", "b_nav_agents": "AI agenti",
    "b_back": "Zpět na LibreTag",

    "b_h1": "Provozuj vlastní most",
    "b_lede": "Most je rádiový uzel MeshCore a&nbsp;malý program, nebo samostatná deska ESP32-S3, která zvládne obojí. Přenáší hlášení LibreTagu z&nbsp;mesh sítě na relaye Nostru a&nbsp;potvrzení a&nbsp;příkazy majitele vrací lokátoru. Provozovat ho může kdokoli a&nbsp;každý další most dělá síť odolnější a&nbsp;komunitní mesh tišší.",
    "b_cta_phone": "Nastavit na telefonu",
    "b_cta_pc": "Nastavit na počítači",
    "b_cta_esp": "Samostatné ESP32-S3",
    "b_status": "Aktuální verze: aplikace Nostr most 0.8.2 a&nbsp;most v&nbsp;Pythonu 0.9.2 (obě zatím ukázkové) a&nbsp;experimentální firmware 0.20.0 pro samostatné desky Heltec. Aplikace LibreTag je mostem od verze 0.15.0.",

    "b_what_h": "Co most dělá",
    "b_what_p": "Stojí mezi LoRa mesh sítí MeshCore a&nbsp;relayi Nostr na internetu a&nbsp;přenáší provoz oběma směry.",
    "b_what1_h": "Poslouchá mesh síť",
    "b_what1_p": "Poslouchá na kanálu <code>#libretag</code>. Hlášení jsou šifrovaná pro majitele lokátoru, takže je most přečíst neumí. Každé publikuje na relayích Nostr, podepsané novým náhodným klíčem.",
    "b_what2_h": "Vrací odpovědi",
    "b_what2_p": "Když aplikace majitele hlášení potvrdí, most, který ho slyšel, pošle potvrzení zpátky bez skoků, takže ho žádný repeater neposílá dál. Lokátoru, který je pár repeaterů daleko, odpoví po té krátké cestě. Příkazy čekají ve schránce na Nostru a&nbsp;odejdou, když lokátor poslouchá.",
    "b_what3_h": "Kontroluje, co posílá",
    "b_what3_p": "Posílá jen příkazy podepsané klíčem, na který odkazuje hlášení samotného lokátoru, takže přes tvůj most nemůže cizí člověk mluvit s&nbsp;cizím lokátorem. Drží si vlastní limity vysílacího času. Když stejné hlášení slyší víc mostů, odpoví jeden z&nbsp;nich: každý před odesláním krátce poslouchá, jestli stejnou odpověď už nevysílá někdo jiný.",

    "b_why_h": "Proč ho provozovat",
    "b_why_p": "Lokátor většinu času nevysílá nic, co by repeatery přenášely. Hlášení je tichý pozdrav bez skoků, který slyší jen rádia v&nbsp;dosahu. Když je v&nbsp;dosahu most nebo uzel majitele, potvrzení se vrátí stejnou cestou a&nbsp;lokátor zase usne. Přes repeatery lokátor hlášení rozesílá, jen když ho nikdo nepotvrdil, a&nbsp;to má zůstat vzácná záložní cesta.",
    "b_why": [
        ("Tišší mesh", "Každý most je další místo, kde lokátor dostane odpověď, aniž by hlášení posílal dál přes repeatery. Čím víc mostů, tím méně provozu lokátory kladou na komunitní mesh, který sdílí každý uživatel MeshCore."),
        ("Lokátory se dají najít", "Přes Nostr aplikace slyší lokátor jen tam, kde ho slyší nějaký most. Most ve tvém městě znamená, že lokátory z&nbsp;tvého města se dostanou k&nbsp;majitelům, ať jsou kdekoli."),
        ("Bez registrace", "Most nedrží klíče žádného lokátoru a&nbsp;nic nedešifruje. Jeho jedinou identitou je klíč mostu, který si vytvoří sám. Ohlašuje jím sebe na Nostru a&nbsp;domlouvá se jím s&nbsp;ostatními mosty, kdo odpoví."),
        ("Může ho mít kdokoli", "Mosty nespravuje žádná firma. Ohlašují se na Nostru a&nbsp;aplikace adresuje příkazy těm, které lokátor slyšely. Pokud máš uzel MeshCore a&nbsp;telefon nebo počítač, který zůstává zapnutý, můžeš přidat další."),
    ],

    "b_need_h": "Vyber si způsob",
    "b_need_p": "Všechny tři se řídí stejnými pravidly mostů. Telefon se nastaví rychleji. Na počítači běží most jako služba, která se po poruše sama restartuje. Samostatná deska ESP32-S3 nepotřebuje počítač ani telefon a&nbsp;zatím je experimentální.",
    "b_need_phone_role": "Možnost A",
    "b_need_phone_h": "Telefon s&nbsp;Androidem",
    "b_need_phone_p": "Uzel MeshCore (companion) přes Bluetooth a&nbsp;telefon s&nbsp;Androidem poblíž, s&nbsp;MeshCore Hub a&nbsp;aplikací LibreTag. Vlastní lokátor nepotřebuješ. Rádio zůstává v&nbsp;MeshCore Hub, takže můžeš dál chatovat.",
    "b_need_pc_role": "Možnost B",
    "b_need_pc_h": "Počítač",
    "b_need_pc_p": "Uzel MeshCore (companion) na USB a&nbsp;počítač, který zůstává zapnutý: Raspberry Pi, domácí server nebo Mac. Most v&nbsp;Pythonu běží jako služba, která se sama restartuje.",
    "b_need_esp_role": "Možnost C · Experimentální",
    "b_need_esp_h": "Samostatné ESP32-S3",
    "b_need_esp_p": "Jediná LoRa deska Heltec ESP32-S3 (V4.3 nebo V3 / Wireless Stick Lite V3) se ZephCore přímo na Wi-Fi. Raspberry Pi ani telefon k&nbsp;ní nepotřebuješ.",
    "b_need_btn": "Postup",

    "b_fw_h": "Nejdřív: uzel companion",
    "b_fw_p": "Možnosti A a&nbsp;B potřebují uzel MeshCore s&nbsp;firmwarem <b>companion</b>, ne s&nbsp;firmwarem repeateru. Pro telefon nahraj build companion pro Bluetooth (BLE) pro svou desku. Pro počítač nahraj build companion pro USB. Můžeš použít i roli companion ze <a href=\"https://github.com/liquidraver/ZephCore\" " + A + ">ZephCore</a> (MeshCore na Zephyru), na kterém stojí i samotný LibreTag. Možnost C tento krok přeskočí a&nbsp;nahraje přímo vlastní firmware mostu ze ZephCore.",
    "b_fw_list": "<li>MeshCore se nejsnáze nahrává přes <a href=\"https://meshcore.io/flasher\" " + A + ">webový flasher MeshCore</a> v&nbsp;prohlížeči s&nbsp;podporou Web Serial, například v&nbsp;Chrome. Vyber svou desku a&nbsp;firmware companion (USB nebo BLE).</li>"
                     "<li>Nastav rádio uzlu na preset, který používá místní síť. Na Slovensku a&nbsp;v&nbsp;Maďarsku je to 869,618&nbsp;MHz, 62,5&nbsp;kHz, SF7, CR5. Česko používá 869,432&nbsp;MHz a&nbsp;stejné SF7 / 62,5&nbsp;kHz / CR5. Jinde se zeptej místní komunity MeshCore.</li>"
                     "<li>Most na počítači potřebuje vlastní uzel. Most v&nbsp;Pythonu čte celou frontu zpráv uzlu, takže se o&nbsp;uzel nemůže dělit s&nbsp;telefonem, na kterém chatuješ.</li>",

    "b_phone_h": "Možnost A: most na telefonu s&nbsp;Androidem",
    "b_phone_p": "Aplikace LibreTag je také most. Dokud je připojená k&nbsp;tvému uzlu, předává hlášení všech lokátorů, které uzel slyší, nejen tvého. K&nbsp;uzlu se dostane přes <a href=\"https://github.com/jooray/meshcore-local-api\" " + A + ">Local API</a> v&nbsp;MeshCore Hub. MeshCore Hub je MeshCore Open s&nbsp;touto jednou malou změnou, sestavený z <a href=\"https://github.com/zjs81/meshcore-open/pull/628\" " + A + ">pull requestu do MeshCore Open</a>.",
    "b_phone_steps": "<li>Nainstaluj MeshCore Hub ze <a href=\"https://zapstore.dev/apps/today.cypherpunk.meshcorehub\" " + A + ">Zapstore</a>, který ho také aktualizuje, nebo jako APK z&nbsp;<a href=\"https://github.com/jooray/meshcore-open/releases/latest\" " + A + ">GitHubu</a>. Nainstaluje se vedle MeshCore Open, ale s&nbsp;rádiem může být najednou spojená jen jedna z&nbsp;nich.</li>"
                     "<li>V&nbsp;MeshCore Hub se připoj ke svému uzlu companion. Pak otevři <i>Nastavení</i> &gt; <i>Nastavení aplikace</i> a&nbsp;zapni <i>Zůstat připojen na pozadí</i>. Local API je zapnuté od začátku.</li>"
                     "<li>Nainstaluj LibreTag ze <a href=\"https://zapstore.dev/apps/app.libretag\" " + A + ">Zapstore</a> nebo jako APK z <a href=\"" + REPO + "/releases/latest\" " + A + ">posledního vydání</a>. Obě aplikace jsou podepsané stejným certifikátem, SHA-256 <code class=\"fp\">" + CERT + "</code></li>"
                     "<li>Otevři LibreTag a&nbsp;povol mu běžet na pozadí. Když se MeshCore Hub zeptá, povol LibreTag a&nbsp;nech ho přidat kanál <code>#libretag</code>. Pokud otázku nevidíš, přepni se do MeshCore Hub.</li>"
                     "<li>Ověř to. Nahoře v&nbsp;LibreTagu má být <i>mesh</i> a&nbsp;položka menu <i>Most pro cizí lokátory</i> má ukazovat, že most je zapnutý a&nbsp;kolik už odeslal. Most je ve výchozím stavu zapnutý a&nbsp;můžeš ho tam vypnout.</li>",
    "b_phone_note": "Most funguje, dokud je telefon online a&nbsp;aplikace je připojená k&nbsp;tvému uzlu. Když se toto spojení přeruší, po 15 minutách se zastaví a&nbsp;po návratu uzlu se spustí znovu. Vše podepisuje novými klíči, takže nemá vlastní npub.",
    "b_phone_alt_h": "Samostatná aplikace Nostr most",
    "b_phone_alt": "Aplikace Nostr most dělá totéž bez LibreTagu. Přenáší i&nbsp;zprávy jiných zařízení na <code>#nostr</code> a&nbsp;oblast rozeslání se nastavuje přímo v&nbsp;ní. Nainstaluj <code>nostrmesh-bridge-&lt;version&gt;.apk</code> z <a href=\"" + REPO + "/releases/latest\" " + A + ">posledního vydání</a>, zapni její přepínač a&nbsp;povol ji v&nbsp;MeshCore Hub. Na Androidu 12 a&nbsp;novějším povol i <i>Alarms &amp; reminders</i> (Nastavení &gt; Aplikace &gt; Speciální přístup aplikací), jinak mohou příkazy v&nbsp;nastaveném čase odejít pozdě. Pokud je LibreTag na stejném telefonu, vypni most v&nbsp;jedné z&nbsp;aplikací: dva mosty na jednom uzlu posílají stejné pakety dvakrát.",

    "b_pc_h": "Možnost B: most na počítači",
    "b_pc_p": "Most v&nbsp;Pythonu, <code>nostrmesh</code>, běží na Linuxu a&nbsp;macOS. Potřebuje <code>git</code> a&nbsp;<a href=\"https://docs.astral.sh/uv/\" " + A + ">uv</a> a&nbsp;k&nbsp;uzlu se umí dostat třemi způsoby:",
    "b_pc_adapters": "<li><b>companion_serial</b>: uzel companion na USB. Nejjednodušší volba. Lokátorům odpovídá bez skoků, ale po cestě odpovědět neumí, protože mu companion cestu slyšeného paketu neřekne. Když posílá přes repeatery, jde to v&nbsp;oblasti nastavené v&nbsp;uzlu.</li>"
                     "<li><b>kiss</b>: uzel s&nbsp;firmwarem modemu KISS. Most pak vidí každý paket v&nbsp;původní podobě, umí odpovědět po krátké cestě a&nbsp;oblast rozeslání si nastavuje sám.</li>"
                     "<li><b>local_api</b>: MeshCore Hub na telefonu s&nbsp;Androidem připojeném přes USB, přes <code>adb forward</code>. Rádio zůstává v&nbsp;MeshCore Hub.</li>",
    "b_pc_s1_h": "Stáhni kód",
    "b_pc_s1_p": "Šablony služeb počítají s&nbsp;tím, že repozitář je v <code>~/libre-tag</code>.",
    "b_pc_s2_h": "Najdi port uzlu",
    "b_pc_s2_p": "Na Linuxu musí tvůj uživatel patřit do skupiny, které port patří, obvykle <code>dialout</code> nebo <code>uucp</code>. Pokud nepatří, přidej ho jednou příkazem <code>sudo usermod -aG dialout $USER</code> a&nbsp;přihlas se znovu. Je to jediný krok, který potřebuje sudo.",
    "b_pc_s3_h": "Vytvoř konfiguraci a&nbsp;klíč mostu",
    "b_pc_s3_p": "<code>bridge-key</code> zapíše klíč s&nbsp;právy 600 a&nbsp;vypíše jen jeho npub. Soubor s&nbsp;klíčem nikomu nedávej.",
    "b_pc_s4_h": "Nastav rádio, oblasti a&nbsp;relaye",
    "b_pc_s4_p": "Otevři <code>~/.config/nostrmesh/bridge.toml</code> a&nbsp;změň tyto řádky. Všechna ostatní nastavení vysvětluje <code>bridge.example.toml</code> a&nbsp;výchozí hodnoty stačí.",
    "b_pc_s4_list": "<li><code>regions</code> uvádí oblasti rozeslání, které most obsluhuje, od nejužší: nejdřív kraj a&nbsp;sousední kraje, pak makroregion (pokud jej země má), nakonec zemi. Na Slovensku jsou kraje <code>sk-ba</code>, <code>sk-tt</code>, <code>sk-tn</code>, <code>sk-nr</code> (oblast <code>sk-zapad</code>), <code>sk-za</code>, <code>sk-bb</code> (<code>sk-stred</code>), <code>sk-ke</code>, <code>sk-po</code> (<code>sk-vychod</code>) a&nbsp;země je <code>sk</code>. V Česku jsou to <code>cz-pha</code>, <code>cz-stc</code>, <code>cz-jhc</code>, <code>cz-plz</code>, <code>cz-kvk</code>, <code>cz-ulk</code>, <code>cz-lbk</code>, <code>cz-hkk</code>, <code>cz-pak</code>, <code>cz-vys</code>, <code>cz-jmk</code>, <code>cz-olk</code>, <code>cz-zlk</code> a <code>cz-msk</code> a&nbsp;země je <code>cz</code>. Uveď svůj kraj, sousední, ze kterých slyšíš lokátory, oblast a&nbsp;zemi. Most je uvádí ve svém ohlášení a&nbsp;na hlášení odpovídá v&nbsp;jeho oblasti.</li>"
                    "<li><code>[airtime]</code> se musí shodovat s&nbsp;presetem uzlu. Příklad má SF7 / 62,5&nbsp;kHz / CR&nbsp;4/5. S <code>local_api</code> si most preset přečte z&nbsp;uzlu a&nbsp;upozorní, když se konfigurace liší.</li>"
                    "<li><code>[relays]</code>: výchozí jsou stejné relaye, které používá aplikace a&nbsp;most pro Android.</li>",
    "b_pc_s5_h": "Spusť ho jednou ručně",
    "b_pc_s5_p": "Sleduj log minutu nebo dvě (co hledat, je <a href=\"#check\">níže</a>) a&nbsp;pak ho zastav přes Ctrl-C.",
    "b_pc_s6_h": "Spusť ho jako službu",
    "b_pc_s6_p": "<code>host/deploy/</code> obsahuje dvě šablony. Nic je za tebe nenainstaluje. Jednotka systemd po poruše most restartuje a&nbsp;nikdy to nevzdá. Na Linuxu:",
    "b_pc_s6_mac": "Na macOS přes launchd (ten nerozbaluje <code>~</code>, takže napiš celou cestu):",
    "b_pc_adb_h": "Přes MeshCore Hub na telefonu",
    "b_pc_adb_p": "Připoj telefon k&nbsp;počítači a&nbsp;přesměruj port Local API. MeshCore Hub se zeptá, jestli povolit most, a&nbsp;ukáže otisk. Stejný vypíše <code>nostrmesh pairing</code>.",

    "b_esp_h": "Možnost C: samostatná deska ESP32-S3 (experimentální)",
    "b_esp_p": "Tato experimentální možnost spouští most přímo na desce ESP32-S3 + SX1262 LoRa s&nbsp;rolí <code>nostr_bridge</code> ze <a href=\"https://github.com/liquidraver/ZephCore\" " + A + ">ZephCore</a>. Desku stačí napájet přes USB a&nbsp;připojit na Wi-Fi.",
    "b_esp_facts": "<li>Běží na deskách Heltec WiFi LoRa 32 V4.3 (s 2&nbsp;MB PSRAM), Heltec WiFi LoRa 32 V3 a&nbsp;Heltec Wireless Stick Lite V3.</li>"
                   "<li>Na Wi-Fi a&nbsp;k&nbsp;relayím Nostr (přes <code>wss://</code>) se deska připojuje sama.</li>"
                   "<li>Přenáší <code>#libretag</code> (LT2 Quiet Mesh), <code>#roadstr</code> (<code>0x0150</code>) a <code>#nostr</code> (<code>dm4x.full</code>).</li>",
    "b_esp_s1_h": "Nahraj firmware",
    "b_esp_s1_p": "Heltec WiFi LoRa 32 V3 nepotřebuje počítač. Připoj ho k&nbsp;telefonu s&nbsp;Androidem kabelem USB, otevři LibreTag a&nbsp;když se aplikace zeptá, čím se má deska stát, vyber most. Pro ostatní desky nebo z&nbsp;počítače stáhni obraz mostu z <a href=\"" + REPO + "/releases/latest\" " + A + ">posledního vydání</a> a&nbsp;nahraj ho přes USB nástrojem <code>esptool</code>: soubor <code>heltec_wifi_lora32_v43</code> pro V4.3, soubor <code>heltec_wifi_lora32_v3</code> pro Heltec WiFi LoRa 32 V3 a&nbsp;Wireless Stick Lite V3. Příkazy pro <code>west</code> potřebuješ, jen když si ho chceš sestavit ze zdrojového kódu.",
    "b_esp_s2_h": "Nastav Wi-Fi, rádio a&nbsp;oblasti přes USB",
    "b_esp_s2_p": "Nejjednodušší je to v&nbsp;aplikaci LibreTag. Připoj desku k&nbsp;telefonu a&nbsp;aplikace otevře obrazovku mostu: vyber síť Wi-Fi (jen 2,4 GHz) a&nbsp;zadej její heslo, pak v&nbsp;části <i>Oblast a&nbsp;rádio</i> vyber zemi a&nbsp;oblast. Z&nbsp;počítače použij <code>nostrmesh hw</code> v <code>~/libre-tag/host</code> jako výše. Pak desku odpoj a&nbsp;napájej z&nbsp;libovolné nabíječky USB.",
    "b_esp_note": "Firmware je experimentální. Počítej s&nbsp;drobnými mouchami a&nbsp;dalšími aktualizacemi.",

    "b_check_h": "Ověř, že funguje",
    "b_check_p": "Po spuštění mostu by log měl ukázat uzel, relaye a&nbsp;ohlášení:",
    "b_check_list": "<li><b>Rádio.</b> <code>companion ready, channels</code> a&nbsp;v&nbsp;seznamu <code>#libretag</code>. S Local API uvidíš místo toho preset a&nbsp;oblasti nalezené v&nbsp;katalogu uzlu.</li><li><b>Relaye.</b> <code>connected wss://…</code> pro každý z&nbsp;nich.</li><li><b>Ohlášení.</b> <code>announcement … accepted by N relay(s)</code>. Je to událost Nostr (kind 38244) podepsaná klíčem mostu, s&nbsp;oblastmi a&nbsp;stavem rádia. Most ji pošle při startu, pravidelně a&nbsp;hned, jakmile rádio vypadne nebo se vrátí. Aplikace z&nbsp;ní zjistí, že most blízko lokátoru je offline, a&nbsp;řekne to majiteli dřív, než spustí alarm.</li><li><b>Varování.</b> <code>the node runs SF… but [airtime] says …</code> znamená, že konfigurace nesedí s&nbsp;presetem uzlu. <code>radio down (…)</code> znamená, že most uzel ztratil. Běží dál, napíše to ve svém ohlášení a&nbsp;snaží se uzel obnovit.</li>",
    "b_check_status": "Most pravidelně zapisuje kontrolní záznam: co slyšel a&nbsp;publikoval, použitý vysílací čas a&nbsp;stav rádia. Tento příkaz ho vypíše a&nbsp;skončí s&nbsp;kódem 1, když je záznam zastaralý, takže tě může upozornit úloha v&nbsp;cronu:",
    "b_check_android": "Na Androidu otevři v&nbsp;menu LibreTagu položku <i>Most pro cizí lokátory</i>: ukáže, jestli je most zapnutý a&nbsp;kolik už odeslal. Aplikace Nostr most ukazuje na hlavní obrazovce stav MeshCore Hub a&nbsp;relayí, statistiky a&nbsp;seznam událostí. Samostatný Heltec připoj k&nbsp;telefonu a&nbsp;LibreTag ukáže jeho stav, nebo na počítači spusť <code>uv run nostrmesh hw status</code>.",

    "b_tell_h": "Dej nám vědět, že ho provozuješ",
    "b_tell_p": "Když tvůj most běží, dej nám vědět. Chceme vědět, které oblasti most pokrývá a&nbsp;kde ještě chybí, abychom lidem uměli říct, co čekat, a&nbsp;požádat o&nbsp;pomoc tam, kde je pokrytí slabé. Pošli oblast, kterou obsluhuje, a&nbsp;npub mostu, pokud ho má. Stačí oblast, přesnou adresu neposílej.",
    "b_tell_nostr": "Napiš projektu na Nostru",
    "b_tell_issue": "Otevři issue na GitHubu",

    "b_ai_h": "Pro AI agenty",
    "b_ai_p": "Pokud používáš Claude Code nebo jiného programovacího agenta, spusť ho na počítači, do kterého je uzel zapojený, a&nbsp;vlož mu tento prompt. Nastaví most v&nbsp;Pythonu s&nbsp;uzlem companion na USB od začátku do konce, zeptá se tě jen na to, co sám nezjistí, a&nbsp;tajné údaje nevypisuje.",
    "b_ai_note": "",
    "b_ai_label": "Prompt pro programovacího agenta",

    "b_more": "Úplný popis mostu, se všemi nastaveními a&nbsp;formátem zpráv, je v&nbsp;<a href=\"" + REPO + "/blob/main/docs/nostr-mesh-bridge.md\" " + A + ">docs/nostr-mesh-bridge.md</a>.",
}

OG = [
    "GPS lokátor na síti, kterou může provozovat kdokoli.",
    "Kde je, přečteš jen ty. Mosty Nostr, bez SIM karty, cloudu a účtu.",
    "Auto",
    "Ozval se před 12 min · další ~14:31",
]
